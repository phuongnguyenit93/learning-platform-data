# Transactions

In a **Domain-Specific Language (DSL)** used to describe business logic, workflows, queries, or data operations, a command often does more than compute a single value. It may read multiple records, update state, create orders, record payments, or emit events. If the program stops partway through, the system can be left in a partially completed state. **Transactions** provide a boundary to group multiple operations into a single processing unit with a consistent outcome.

For example, a DSL handling fund transfers might describe:

~~~text
transaction "transfer" {
    debit account(source) by amount
    credit account(destination) by amount
    record transfer(source, destination, amount)
}
~~~

The intent of the transaction is that the amount is deducted from the source account, added to the destination account, and the transfer history is recorded as one unit. If an operation fails before the transaction completes, the system must handle it according to the defined policy so partial updates are not retained.

In the context of DSL execution, a transaction is a contract among the language, the runtime, and the services the program uses. It specifies which operations belong to the same unit, when changes take effect, how errors are handled, and how to coordinate with external data or systems.

## 1. What is a Transaction?

A **transaction** is a unit of work comprising one or more operations managed as a single whole. The system typically provides two primary outcomes:

- **Commit:** confirms the transaction succeeded and makes the changes accepted according to the storage policy.
- **Rollback:** discards uncommitted changes and returns managed data to an appropriate pre-transaction state.

A transaction typically follows this sequence:

1. Begin the transaction.
2. Read data and perform operations.
3. Verify conditions and invariants.
4. Commit if all required conditions are satisfied.
5. Roll back if an error occurs or conditions are not met.

In a DSL, transaction boundaries can be expressed via blocks, statements, or annotations:

~~~text
transaction {
    let order = createOrder(input)
    reserveInventory(order)
    calculateTotal(order)
    commit
}
~~~

This syntax is illustrative. Another DSL might not let authors call `commit` explicitly; the runtime automatically commits when the block exits normally and rolls back when the block throws an error.

Transactions are not necessarily tied only to databases. They can manage a set of in-memory changes, a group of operations on a data store, a state update process, or a distributed workflow. However, the level of guarantee varies depending on the participating resources and mechanisms.

## 2. Why Do DSLs Need Transaction Support?

DSLs typically let users describe business logic at a high level. When a rule or workflow comprises multiple related operations, the language needs to express how they succeed or fail together.

Example order creation process:

~~~text
process order(input) {
    let order = createOrder(input)
    reserveStock(order.items)
    chargePayment(order.payment)
    markOrderConfirmed(order)
}
~~~

If payment fails after the warehouse has reserved stock, the system needs to know whether the reserved stock must be released. If order creation succeeds yet the confirmation step fails, how should order status be handled? Those questions are transaction and orchestration problems, not merely syntax problems.

Supporting transactions helps a DSL:

- Group data operations into one business unit.
- Protect invariants when updating multiple records.
- Specify behavior when a step fails.
- Manage conflicts between concurrent executions.
- Coordinate data updates and event emission.
- Clarify responsibilities between the runtime and the host application.
- Provide a consistent notation for atomic operations.

Not every operation in a DSL needs a transaction. A pure expression that only computes a value typically needs no commit boundary. Transactions matter when state or effects must be managed as a unit.

## 3. The Four ACID Properties

Transaction management systems typically describe four ACID properties: Atomicity, Consistency, Isolation, and Durability. This is an essential model when designing transactions in a DSL, especially when the runtime interacts with databases.

### 3.1. Atomicity

Atomicity means the transaction is accepted as a single unit: changes belonging to the transaction are committed together or rolled back according to the capabilities of participating systems.

Fund transfer example:

~~~text
transaction {
    withdraw(source, 100)
    deposit(destination, 100)
}
~~~

If `withdraw` succeeds but `deposit` fails, the system must not leave money deducted without crediting the destination account. A transaction manager can roll back both updates if they reside within the same transaction resource supporting atomic commit.

Atomicity cannot automatically undo an email already sent, a message already published externally, or an operation on an API that does not support rollback. For such side effects, other mechanisms like outbox, retries, or saga compensation must be designed.

### 3.2. Consistency

Consistency means a transaction must move the system from one valid state to another valid state, adhering to defined invariants.

Example:

~~~text
invariant account.balance >= 0
invariant order.total == sum(order.items.amount)
~~~

A transaction updating a balance must ensure the balance remains non-negative if that is a domain rule. A transaction updating an order must keep the total matching line items and discounts.

Database constraints can protect some invariants, while DSLs often need to verify additional business rules. The runtime must determine whether checks occur before commit, in the database, or inside a domain service.

### 3.3. Isolation

Isolation controls how concurrent transactions observe each other's changes. The goal is to prevent executions from interleaving in ways that produce invalid states.

For example, two requests both read an inventory count of 1 and both place an order for one item. If both decide they can place the order based on the same stale data, the system may oversell inventory.

Isolation does not necessarily mean every transaction must run strictly serially. Systems can use locks, MVCC, or conflict detection to achieve the advertised isolation level.

### 3.4. Durability

Durability means that after a successful commit, changes are stored persistently per the system's guarantees, even if the process or server crashes.

A DSL runtime typically does not guarantee durability on its own. It relies on the database, durable log, or storage service participating in the transaction. When the runtime reports a successful commit, it is critical to understand exactly what the storage service confirmed.

### 3.5. ACID Summary

| Property | Question to Answer | Example |
|---|---|---|
| Atomicity | Are changes accepted or discarded as a unit? | Do not debit if unable to credit |
| Consistency | Does post-transaction state preserve invariants? | Balance is non-negative |
| Isolation | By what rules do concurrent transactions see each other? | No overselling inventory |
| Durability | Does a successful commit survive a crash? | Committed order remains saved |

ACID is a set of guarantees provided by a transaction mechanism, not a syntax keyword. Having a `transaction` block in a DSL does not automatically prove that the runtime or database delivers all four properties.

## 4. Transaction Boundaries in a DSL

A transaction boundary defines which operations belong to the same unit of commit or rollback. Boundary design should align with business units and the limits of storage resources.

Example:

~~~text
transaction "confirm-order" {
    let order = loadOrder(orderId)
    require order.status == "PENDING"
    reserveInventory(order.items)
    updateOrderStatus(order, "CONFIRMED")
}
~~~

In this example, reserving inventory and transitioning order status must be considered together. If both operations share a single database transaction, they can commit atomically. If `reserveInventory` calls an independent inventory service, a single database transaction cannot guarantee atomicity across both systems by itself.

### 4.1. Transaction Blocks

Block syntax typically makes scope visible to readers:

~~~text
transaction {
    operationA()
    operationB()
    operationC()
}
~~~

The runtime can automatically:

- Open a transaction before running the block.
- Attach the transaction context to calls inside.
- Commit when the block finishes normally.
- Roll back on exceptions or errors designated as fatal.
- Release locks and resources on exit.

### 4.2. Explicit Commit vs. Auto-Commit

**Explicit commit** allows the program to indicate the confirmation point:

~~~text
transaction {
    updateAccount()
    validateTransfer()
    commit
}
~~~

**Auto-commit** typically uses the rule: normal block exit commits; error exit rolls back:

~~~text
transaction {
    updateAccount()
    validateTransfer()
}
~~~

Auto-commit makes syntax cleaner and reduces the risk of forgetting to commit. Explicit commit can be useful when a DSL has multiple branches or needs to express confirmation timing explicitly. Whichever option is chosen, behavior on `return`, `break`, cancellation, and exceptions must be specified.

### 4.3. Overly Broad or Overly Narrow Boundaries

An overly broad transaction can hold locks too long, increase contention, and roll back excessive work. An overly narrow transaction can expose invalid intermediate states.

For example, if each order line item updates in a separate transaction, another reader might observe an order with only partial line items. If an entire process involving external API calls lasting several minutes is held inside one database transaction, locks may be held far too long.

Good boundaries should encompass updates that must be atomic together and keep execution duration as short as possible.

## 5. Lifecycle of a Transaction

A transaction typically passes through these states:

~~~mermaid
stateDiagram-v2
    [*] --> Active: begin
    Active --> Preparing: commit requested
    Preparing --> Committed: checks succeed
    Preparing --> RollingBack: validation or commit fails
    Active --> RollingBack: exception or rollback
    RollingBack --> RolledBack
    Committed --> [*]
    RolledBack --> [*]
~~~

Meanings:

- **Active:** operations execute within the transaction context.
- **Preparing:** the runtime or resource participants check commit conditions.
- **Committed:** changes are confirmed.
- **RollingBack:** the system is undoing rollback-capable changes.
- **RolledBack:** the transaction has been discarded.

Some databases have additional states such as `prepared`, `failed`, or `in-doubt` in distributed transactions. A DSL does not necessarily expose all internal states, yet the runtime must handle them.

### 5.1. Transaction Manager Pseudocode

~~~text
executeTransaction(block):
    tx = transactionManager.begin()

    try:
        result = block.execute(context.withTransaction(tx))
        transactionManager.commit(tx)
        return result
    catch error:
        transactionManager.rollback(tx)
        throw error
    finally:
        transactionManager.release(tx)
~~~

This is pseudocode. A real implementation must handle errors during commit, errors during rollback, cancellation, timeouts, and indeterminate states when the connection drops right as the server commits.

## 6. Commit and Rollback

### 6.1. Commit

Commit is the step asking the system to confirm the changes made. Before committing, the runtime may run:

- Business invariant checks.
- Constraint checks.
- Read/write set validation.
- Concurrency conflict checks.
- Preparing log or durable storage writes.
- Asking resource participants to confirm.

Upon successful commit, the runtime can return the result to the caller or emit notifications per the designed policy.

### 6.2. Rollback

Rollback discards uncommitted changes within the scope of rollback-capable resources. Example:

~~~text
transaction {
    createInvoice(order)
    reserveStock(order.items)

    if order.isBlocked {
        rollback
    }
}
~~~

If `rollback` is an explicit statement, the DSL must define how the block terminates afterward: stop immediately, return a special result, or allow another handling branch. A `rollback` statement should not allow subsequent write operations to keep running as if the transaction were still active.

### 6.3. Errors During Commit

A difficult scenario is when a client sends a commit request and loses connection before receiving a response. The client does not know whether the transaction committed. This is an **in-doubt outcome**.

One should not automatically conclude that commit failed merely because no response arrived. The system may need a transaction ID, idempotency key, or status query to determine the outcome.

## 7. Isolation and Concurrency Anomalies

When multiple transactions run concurrently, reads and writes can interleave. Isolation levels describe the degree to which transactions are isolated.

### 7.1. Dirty Read

A transaction reads data written by another transaction that has not yet committed. If the writing transaction later rolls back, the reading transaction used data that was never confirmed.

### 7.2. Non-Repeatable Read

A transaction reads the same record twice and receives different values because another transaction committed an update in between.

### 7.3. Phantom Read

A transaction reruns a conditional query and sees additional or missing rows because another transaction inserted or deleted data matching that condition.

### 7.4. Lost Update

Two transactions both read a value, compute a new value, and overwrite each other. An update can be lost without locking or version checking.

Example:

~~~text
T1 reads balance = 100
T2 reads balance = 100
T1 writes balance = 90
T2 writes balance = 80
~~~

If the intent was to subtract 10 and subtract 20, the right answer should be 70. Sequential overwrites based on stale reads yield the wrong result.

### 7.5. Write Skew

Two transactions read the same dataset, each updates a different record, and both satisfy a condition based on the stale snapshot. The combined outcome can violate an invariant.

For instance, a rule requires at least one doctor on call at all times. Two concurrent transactions verify the other doctor is still on call and each turns off their own on-call status. Without sufficiently strong isolation, both can commit and leave zero doctors on call.

## 8. Isolation Levels

Databases typically provide several isolation levels. Exact names and guarantees can vary across database engines.

| Level | Idea | Common Trade-off |
|---|---|---|
| Read Uncommitted | Can read uncommitted data | Permits many anomalies |
| Read Committed | Reads only committed data | Same transaction may read two different values |
| Repeatable Read | Protects repeated reads per system definition | Phantoms or write skew may remain depending on engine |
| Serializable | Outcome equivalent to some serial execution order | May increase locking, conflicts, or retries |

A DSL may allow specifying isolation:

~~~text
transaction isolation serializable {
    let stock = readInventory(productId)
    require stock >= quantity
    decrementInventory(productId, quantity)
}
~~~

This syntax is illustrative. The runtime must pass this choice to the resource manager and report an error if the backend does not support the requested level. It should not silently downgrade to a weaker level without an explicit policy.

### 8.1. Serializable

Serializable is a strong guarantee: the result of concurrent transactions is equivalent to some serial execution order. Actual mechanisms may use locking, serialization validation, or other methods.

### 8.2. Snapshot Isolation

Snapshot isolation typically lets a transaction read a consistent snapshot at a point in time. It reduces many read conflicts yet is not equivalent to serializable in all cases; write skew can still happen.

### 8.3. Choosing Isolation Based on Invariants

Isolation levels should not be chosen solely for speed. One must identify which invariants must hold, which anomalies could violate them, and which guarantees the database/runtime provides. Some operations require atomic updates or database constraints instead of simply reading and checking in the DSL.

## 9. Locking and MVCC

Runtimes typically rely on databases or transaction resources to coordinate concurrent access.

### 9.1. Pessimistic Locking

Pessimistic locking assumes conflicts may occur and locks resources before or during updates.

~~~text
transaction {
    let account = select accountId for update
    require account.balance >= amount
    account.balance = account.balance - amount
}
~~~

Locks prevent other transactions from incompatibly modifying the same resource while held. However, long locks can cause waiting, deadlocks, and lower throughput.

### 9.2. Optimistic Concurrency Control

Optimistic concurrency control allows multiple transactions to work without acquiring exclusive locks upfront. On write, the system checks versions or read/write sets to detect conflicts.

Example:

~~~text
transaction {
    let account = readAccount(id)
    let newBalance = account.balance - amount
    updateAccount(
        id,
        expectedVersion = account.version,
        balance = newBalance
    )
}
~~~

If the version has changed, the update fails and the transaction can be retried per policy.

### 9.3. MVCC

Multi-Version Concurrency Control maintains multiple versions of data so readers can read snapshots while writers create new versions. MVCC can increase concurrency, though conflict detection and old-version cleanup rules are still needed.

DSLs usually do not need to expose MVCC details. However, the runtime should understand which mechanism the backend uses so it can interpret conflict errors and retries accurately.

## 10. Deadlocks and Conflict Handling

Deadlocks occur when transactions hold resources and wait on each other's resources in a cycle.

Example:

~~~text
T1 locks account A, waits for account B
T2 locks account B, waits for account A
~~~

A database may detect the deadlock and abort one transaction as a victim. The runtime needs to classify this error so it can retry the entire transaction if the operation is safe to repeat.

Ways to reduce risk:

- Access resources in a consistent order.
- Keep transactions short.
- Avoid calling external APIs while holding locks.
- Limit the number of locked records.
- Choose isolation matching the invariants.
- Retry with bounds and backoff on retryable errors.

Not every commit error is a deadlock. Constraint errors, permission errors, or invalid data typically cannot be resolved by retrying as-is.

## 11. Nested Transactions and Savepoints

A DSL may permit one transaction block inside another:

~~~text
transaction {
    updateCustomer()

    transaction {
        createInvoice()
    }
}
~~~

However, "nested transaction" has multiple interpretations.

### 11.1. Joining the Parent Transaction

The child block participates in the parent block's transaction. If the child fails and the error propagates up, the whole parent transaction can roll back. Committing inside the child does not actually commit independently; the parent decides the final outcome.

### 11.2. Savepoints

Some databases support creating savepoints inside a transaction. A child block can roll back to a savepoint while keeping changes made before the savepoint in the parent transaction:

~~~text
transaction {
    updateCustomer()

    savepoint "invoice-step"
    try {
        createInvoice()
    } catch InvoiceError {
        rollbackTo "invoice-step"
    }

    updateAuditRecord()
}
~~~

A savepoint is not equivalent to an independently committed transaction. Changes after the savepoint still belong to the parent transaction and can be rolled back if the parent fails.

### 11.3. Independent Transactions

Some systems allow a child block to run in its own separate transaction. This means the child block can commit even if the parent transaction rolls back. This must be designed explicitly because it breaks the assumption that all operations in the outermost block succeed or fail together.

### 11.4. Rules to Declare

The DSL needs to specify:

- Do nested transactions join, create a savepoint, or run independently?
- Does a child block's commit take effect immediately?
- Does a child block error roll back the parent block?
- Which savepoints can be rolled back to?
- Is the isolation level inherited?
- How does the runtime handle transaction context across nested function calls?

If there is no clear need, supporting a single transaction context plus savepoints can be easier to reason about than simulating independent nested transactions.

## 12. Exceptions, Errors, and Rollback

A transaction must define which errors trigger rollback. Categories can include:

- **Fatal error:** an error making continuation impossible, such as a constraint failure or invalid data.
- **Retryable error:** a conflict or transient failure where the entire transaction can be retried.
- **Business rejection:** a business condition not met, which may return a rejection outcome without being treated as a system error.
- **Recoverable error:** can be handled within the transaction if state remains valid.

Example:

~~~text
transaction {
    let order = loadOrder(id)

    try {
        reserveStock(order)
    } catch OutOfStock {
        return Rejected("Insufficient inventory")
    }

    confirmOrder(order)
}
~~~

The DSL must define whether `return` inside a transaction auto-commits or rolls back. If exiting the block normally auto-commits, `return` might be considered a normal exit; however, if a business rejection needs rollback, the program must have a clear way to express it.

Another approach:

~~~text
transaction {
    let result = tryReserveStock(order)

    if result is Rejected {
        rollback
        return result
    }

    confirmOrder(order)
}
~~~

The key point is that exception handling and transaction handling must have a clear order of precedence. Catching an error and continuing does not automatically mean the transaction remains valid; the runtime or database may have already marked the transaction as aborted.

## 13. Transaction Retries

Some errors such as serialization conflicts or deadlocks can be resolved by re-running the entire transaction.

A DSL can express:

~~~text
transaction retry {
    maxAttempts = 3
    backoff = exponential(100ms, 2s)

    updateInventory(productId, quantity)
    createReservation(orderId)
}
~~~

### 13.1. Why Retry the Whole Block?

If a transaction fails because data changed, values read earlier may be stale. Re-running only the last statement may fail to preserve original logic. Typically, the whole block must rerun to read a fresh snapshot and recompute decisions.

### 13.2. Retry Only Appropriate Errors

Retry errors classified as transient or conflicts. Do not retry indefinitely for errors such as:

- Type mismatches or schema violations.
- Insufficient permissions.
- Invalid input data.
- Business invariant violations that cannot change on their own.
- Nonexistent resources.

### 13.3. Backoff and Jitter

If many transactions retry immediately together, they may continue colliding. Exponential backoff increases wait time after each attempt; jitter adds a random offset to reduce synchronized client retries.

### 13.4. Retry Limits

The runtime must cap attempt counts and total duration. When limits are exhausted, it returns an error or appropriate outcome for the host application to decide.

## 14. Idempotency and Retry Safety

An **idempotent** operation is one where repeating the exact same request produces no additional effects beyond the intended outcome. Idempotency is especially critical when the client does not know whether a request committed.

For example, a payment creation API can accept an idempotency key:

~~~text
transaction {
    chargePayment(
        orderId = order.id,
        amount = order.total,
        idempotencyKey = request.id
    )
}
~~~

If the request is resent due to a timeout, the system can recognize the already-processed key and return the previous result instead of creating a new charge.

### 14.1. Idempotency Keys

Keys should bind to a single business operation, with defined scope and retention duration. If the same key is reused with a different payload, the system must reject it or have clear rules.

### 14.2. Do Not Confuse Retry with Idempotency

Retry is the mechanism of executing again. Idempotency is the property or contract ensuring repetition does not duplicate effects. Retrying a non-idempotent operation can produce duplicate records or side effects.

### 14.3. Transaction ID and Outcome Status

When the commit outcome is unknown, the runtime can use a transaction ID or request ID to query status. The system must distinguish not started, in progress, committed, rolled back, and indeterminate states.

## 15. Side Effects Outside the Transaction

A database transaction can roll back database changes, but cannot automatically undo every external side effect.

Example:

~~~text
transaction {
    createOrder()
    sendEmail("Order created")
    updateInventory()
}
~~~

If `sendEmail` succeeded and then `updateInventory` fails, rolling back the database cannot recall the sent email. The recipient still receives a notice for an unconfirmed order.

### 15.1. Operation Classification

When designing a DSL, effects can be classified:

- Transactional data operation: managed by a transaction resource.
- Read-only external operation: reads data from an external service.
- Non-transactional side effect: sending emails, calling webhooks, or publishing messages.
- Compensatable operation: has a reverse business action to compensate.

The runtime can use effect metadata to warn when a transaction block contains non-rollbackable side effects.

### 15.2. Transactional Outbox

A common pattern writes business data and an event record in the same database transaction:

~~~text
transaction {
    createOrder(order)
    insertOutboxEvent(
        type = "OrderCreated",
        payload = order.id
    )
}
~~~

A separate worker reads the outbox and dispatches events after the transaction commits. If dispatch fails, the worker can retry. Consumers should process messages idempotently since delivery may repeat.

An outbox binds data changes with the intent to emit an event in the same storage transaction. It does not by itself guarantee the message is delivered only once.

### 15.3. Dispatching Side Effects After Commit

A DSL can provide a hook:

~~~text
transaction {
    createOrder(order)

    afterCommit {
        publish OrderCreated(order.id)
    }
}
~~~

The `afterCommit` hook runs only after a successful commit. However, if the process stops after commit yet before the hook executes, the event can be lost. For high reliability requirements, an outbox is typically more suitable than an in-memory callback.

## 16. Distributed Transactions

When a DSL workflow interacts with multiple independent systems, a single database transaction cannot automatically guarantee atomicity across all services.

Example:

~~~text
process checkout {
    createOrder()
    reserveWarehouseStock()
    chargePaymentProvider()
    scheduleDelivery()
}
~~~

Operations may span separate databases, warehouses, payment providers, and shipping services. Each system has its own transaction manager.

### 16.1. Two-Phase Commit (2PC)

Two-phase commit coordinates participants across two phases:

1. **Prepare:** the coordinator asks participants to prepare to commit and hold required state.
2. **Commit/Abort:** if all participants are ready, the coordinator asks them to commit; otherwise, it asks them to abort.

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant A as Participant A
    participant B as Participant B
    C->>A: Prepare
    C->>B: Prepare
    A-->>C: Ready
    B-->>C: Ready
    C->>A: Commit
    C->>B: Commit
    A-->>C: Committed
    B-->>C: Committed
~~~

2PC can provide atomic commit for resource participants supporting the protocol, but introduces coordination overhead and blocking wait states. Failures in the coordinator or participants can leave transactions stuck in-doubt. Many external APIs do not support 2PC.

### 16.2. Sagas

A saga splits a distributed process into multiple local transactions. Each step can have a compensating action if a subsequent step fails.

Example:

~~~text
saga "checkout" {
    step createOrder {
        do createOrder()
        compensate cancelOrder()
    }

    step reserveStock {
        do reserveStock()
        compensate releaseStock()
    }

    step chargePayment {
        do chargePayment()
        compensate refundPayment()
    }
}
~~~

If `chargePayment` fails, the saga can run compensations for `reserveStock` and then `createOrder` in reverse order. Compensation is a new business operation, not a physical rollback of already-committed transactions. It can also fail and require retries or manual handling.

### 16.3. Choosing Between 2PC and Sagas

| Criterion | Two-phase commit | Saga |
|---|---|---|
| Model | Single distributed transaction | Sequence of local transactions |
| Undo | Abort before global commit | Compensation after committed steps |
| Participants | Must support protocol | Can be independent services |
| Intermediate state | Held during prepare phase | Explicit per-step business state |
| Best suited for | Tightly coordinated resources | Long workflows and distributed systems |

The DSL must accurately represent the level of guarantee. A saga should not be called an ACID transaction when steps commit individually and are only compensated later.

## 17. Transactions in Long-Running Workflows

A workflow can run for minutes or days. Keeping a database transaction open for that entire duration is usually inappropriate because locks and snapshots are held too long, resources are tied up, and network failures make recovery difficult.

Instead, long-running workflows typically use:

- Short local transactions for each step.
- Durable persistence of process progress.
- Events or messages to resume subsequent steps.
- Bounded retries.
- Timeouts and cancellation.
- Compensation for completed steps.
- Idempotency for repeatable operations.

Example:

~~~text
workflow "onboard-customer" {
    step createProfile {
        transaction {
            saveProfile(customer)
        }
    }

    step verifyIdentity {
        call identityProvider()
    }

    step activateAccount {
        transaction {
            activate(customer)
        }
    }
}
~~~

Here, each short transaction protects a local group of updates. The overall workflow is orchestrated by a state machine or saga rather than keeping one database transaction open across every step.

## 18. Propagating Transaction Context Across Calls

One DSL function can call another:

~~~text
transaction {
    confirmOrder(orderId)
}

function confirmOrder(id) {
    reserveStock(id)
    updateStatus(id, "CONFIRMED")
}
~~~

The runtime needs to decide whether inner calls automatically join the active transaction.

### 18.1. Context Propagation

Transaction context can be passed implicitly via the execution context or explicitly via parameters. Implicit propagation keeps syntax concise, but must ensure context is not lost across async boundaries, callbacks, or new tasks.

### 18.2. Async Execution

If the DSL allows:

~~~text
transaction {
    await reserveStock(order)
    await updateOrder(order)
}
~~~

The runtime must define whether the transaction persists across the `await`, whether the connection stays held, and how cancellation is handled. Some resources do not allow sharing the same transaction context concurrently across multiple tasks.

### 18.3. Child Tasks

If a transaction block spawns multiple parallel tasks, it must specify:

- Do tasks share the same transaction?
- Are concurrent writes allowed on the same connection?
- When one task fails, are others cancelled or allowed to continue?
- Does commit occur only after all tasks complete?

Transaction contexts should not automatically be shared across parallel tasks if the resource manager does not support that usage pattern.

## 19. Read-Only Transactions

A read-only transaction can guarantee consistent reads according to a snapshot or selected isolation level without performing updates.

Example:

~~~text
transaction readOnly isolation repeatableRead {
    let account = loadAccount(id)
    let transactions = loadTransactions(id)
    return buildStatement(account, transactions)
}
~~~

Read-only transactions can help:

- Generate consistent reports across multiple queries.
- Prevent accidental writes.
- Allow the database to optimize execution.
- Separate read permissions from write permissions.

Read-only does not mean results never change over time across transactions. It specifies only how the current transaction reads data and depends on supported isolation.

## 20. Timeouts, Cancellation, and Transaction Limits

Transactions can wait on locks, invoke services, or execute many operations. The runtime needs time and resource limits:

~~~text
transaction timeout 5s {
    reserveInventory(order)
    updateOrder(order)
}
~~~

On timeout:

- The runtime requests cancellation of the running operation if possible.
- The transaction is rolled back if still possible.
- Resources and locks are released.
- The caller receives a timeout error or appropriate status.

Cancellation is more complex than halting an execution thread. An external service call may have already completed even if the caller cancelled the request. Hence, the runtime needs to define cancellation propagation and handling of indeterminate outcomes.

Other limits may include:

- Number of statements or records processed.
- Number of service calls.
- Size of read/write sets.
- Number of locks.
- Temporary memory.
- Retry counts.

## 21. Transactions and Effects in DSL Semantics

A DSL can model operations using effects to determine which actions are allowed inside a transaction.

Example:

~~~text
effect ReadDatabase
effect WriteDatabase
effect SendMessage
effect ExternalCall
~~~

A database transaction block might permit only `ReadDatabase` and `WriteDatabase`. `SendMessage` or `ExternalCall` must move to `afterCommit` or be handled via outbox/saga.

A function declaration can declare effects:

~~~text
function updateOrder(order): Order
    effects { ReadDatabase, WriteDatabase }
~~~

The compiler can verify whether functions called inside a transaction have compatible effects. This catches early any case where an allegedly atomic block contains non-rollbackable side effects.

An effect system is a design choice, not mandatory for every DSL. Smaller languages can use simpler metadata or runtime checks.

## 22. Diagnostics for Transactions

Error messages must pinpoint where the transaction failed and what kind of issue occurred.

Constraint error example:

~~~text
orders.dsl:18:5
Transaction rejected: order total must be greater than zero.
No changes were committed.
~~~

Isolation conflict example:

~~~text
Transaction conflict while updating account 42.
The record changed after it was read.
Retry the whole transaction if the operation is safe to repeat.
~~~

Disallowed side-effect example:

~~~text
workflow.dsl:12:9
Sending an external message inside this database transaction
is not rollback-safe.
Move the operation to afterCommit or use an outbox event.
~~~

Timeout example:

~~~text
Transaction exceeded its 5-second deadline.
The runtime requested rollback; external operations may need
their own cancellation or compensation handling.
~~~

Good diagnostics should distinguish:

- Business logic errors.
- Constraint violations.
- Concurrency conflicts.
- Deadlocks or timeouts.
- Resource connection failures.
- Commit errors with indeterminate outcomes.
- Side effects incompatible with transactions.

## 23. Testing Transactions

Transaction testing must confirm both success outcomes and failure behavior.

### 23.1. Commit Tests

- Valid operations commit.
- Post-commit data reflects all changes.
- Return results match expectations.
- Events or outbox records are written properly.

### 23.2. Rollback Tests

- Errors midway roll back managed changes.
- Constraint failures leave no partial data.
- Exceptions propagate per contract.
- Resources and locks are released.

### 23.3. Isolation Tests

- Two transactions updating the same record.
- Check for lost updates and conflicts.
- Check snapshot or repeatable read per supported level.
- Verify invariants under concurrent load.

### 23.4. Retry and Idempotency Tests

- Retries trigger only for errors classified as retryable.
- Attempt counts and backoff follow configuration.
- Repeated requests with the same idempotency key do not create duplicate side effects.
- Indeterminate commit outcomes resolve via transaction/request IDs.

### 23.5. Distributed Workflow Tests

- Compensations run in defined order.
- Compensations can be retried.
- Workflows recover after process restarts.
- Duplicate messages do not double effects.
- Saga state accurately reflects completed steps.

### 23.6. Unexpected Failure Tests

Simulate connection loss before, during, and after commit; runtime crashes between two operations; unresponsive participants; and timeouts while holding locks. These scenarios verify that the system makes no false promises about transaction outcomes.

## 24. Common Design Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Treating a transaction block as ACID by default | Runtime may not ensure atomicity or durability | Declare resources and actual guarantees |
| Holding transactions too long | Locks and snapshots held, increasing contention | Keep transactions short and split long workflows |
| Calling external APIs in a transaction expecting rollback | Side effects already occurred cannot auto-undo | Use outbox, `afterCommit`, or sagas |
| Retrying every exception | Repeats unrecoverable errors and side effects | Classify retryable errors |
| Retrying non-idempotent operations | May create duplicate payments or messages | Idempotency keys and status checks |
| Assuming nested transactions are always independent | Child commits may have no independent effect | Define join, savepoint, or independent transactions |
| Leaving `return` behavior undefined | Transactions may commit/roll back unexpectedly | Specify every exit path from the block |
| Silently downgrading isolation | Invariants can be violated | Check backend capability and report explicitly |
| Checking errors only before commit | Constraints or conflicts can still fail at commit | Handle commit errors and indeterminate outcomes |
| Sharing a transaction unsafely across parallel tasks | Races or connection errors | Define context propagation and concurrency |
| Emitting events before commit | Consumers may see nonexistent data | Write to outbox or emit after commit |
| Calling saga compensation a rollback | Users misunderstand guarantees | Describe compensation as a compensating business action |

## 25. Process for Designing Transactions for a DSL

When adding transactions to a DSL, follow these steps:

1. **Identify state kinds:** database, in-memory objects, files, services, or workflows.
2. **Identify invariants:** which conditions must hold before and after each unit of work?
3. **Choose boundaries:** which operations must commit or roll back together?
4. **Choose commit model:** automatic or explicit; how are `return` and exceptions handled?
5. **Identify resource participants:** which resources truly support transactions?
6. **Choose isolation:** which anomalies must be prevented and what levels does the backend support?
7. **Specify nested transactions:** join, savepoint, or independent transaction.
8. **Classify effects:** which operations are rollbackable, and which need outbox or compensation?
9. **Design retries:** which errors retry, attempt counts, backoff, and idempotency?
10. **Design distributed workflows:** use 2PC when participants support it, or sagas for multi-service processes.
11. **Define context propagation:** how do transactions traverse function calls, async boundaries, and child tasks?
12. **Design diagnostics and observability:** how are transaction IDs, states, errors, and traces recorded?
13. **Test failure modes:** commit, rollback, conflicts, timeouts, crashes, and indeterminate outcomes.

A transaction specification must state clearly which guarantees come from the DSL, runtime, database, and external services. Without this boundary, users may assume a transaction block protects side effects the runtime cannot control.

## 26. Criteria for a Good Transaction Mechanism

A good transaction mechanism helps DSL authors define units of work clearly, understand what commits, what rolls back, and how the system responds when multiple executions occur concurrently. The runtime must enforce that contract consistently, manage errors and resources, and distinguish local transactions from distributed workflows.

Key questions:

- Are transaction boundaries defined by blocks, statements, or context?
- How do normal completion, `return`, exceptions, and cancellation affect the transaction?
- Which resources participate in atomic commit?
- Which isolation levels are supported and which anomalies remain possible?
- Do nested blocks join the parent transaction or use savepoints?
- Are external side effects handled with outbox, `afterCommit`, or sagas?
- How are bounded retries and idempotency designed?
- How is transaction context propagated across calls and async boundaries?
- How are commit timeouts or dropped connections represented as outcomes?
- Do diagnostics provide enough information to identify the transaction and failure cause?

Transactions are the mechanism that lets a DSL describe state changes managed as a unit. When boundaries, ACID guarantees, isolation, commit/rollback, retries, and side effects are specified clearly, the runtime can execute business operations far more reliably. For distributed or long-running processes, a DSL should adopt orchestration patterns like outbox and sagas rather than promising an atomic transaction beyond what participating systems can deliver.
