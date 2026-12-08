# Cross-Boundary Transactions

## What Is a Cross-Boundary Transaction in Application Integration?

A DSL (domain-specific language) is often embedded into a host application to describe rules, workflows, queries, actions, or business processes. When the DSL executes, it may interact with multiple components: in-memory data, the host's database, a message broker, external APIs, the filesystem, payment services, or deployment systems.

A **cross-boundary transaction** is a unit of work whose steps affect multiple components or different transaction-management scopes. For example, a workflow described in a DSL might update an order in a database, reserve inventory in another service, request payment through an external gateway, and then emit an event to a shipping system.

The core issue is that these components do not necessarily share a single transaction manager or the same rollback mechanism. A database may support ACID transactions, whereas a payment provider's HTTP API cannot automatically enlist in that transaction. A message broker may receive an event after the database commits, yet those two operations typically do not lie inside the same transaction unless the system uses a suitable integration mechanism.

For example, a DSL describing order confirmation:

~~~text
WORKFLOW confirmOrder(orderId) {
  order = orders.load(orderId)
  inventory.reserve(order.items)
  payment.capture(order.paymentIntent)
  orders.markConfirmed(orderId)
  events.publish("order.confirmed", orderId)
}
~~~

If inventory reservation succeeds but payment capture fails, the system must know what to do with the reservation. If payment capture succeeds but the database commit fails, the customer may be charged while the order remains unconfirmed. If the database commit succeeds but event publishing fails, the shipping system may never receive the order details.

A cross-boundary transaction must answer these questions:

- Which operations belong to the same business unit of work?
- Which boundaries can commit or roll back atomically?
- Which component owns the transaction?
- When one step succeeds and a later step fails, can it be rolled back or does it need compensation?
- Can a retry re-run an action that already succeeded?
- How do we avoid processing duplicate events or commands?
- When a process or network is interrupted, how is state recovered?
- Can operators tell which step the transaction is on and why it failed?

In an application integration DSL, these questions must be reflected in the semantics of actions, transaction scopes, retries, compensation, and persistence. You cannot simply wrap an entire workflow in a `TRANSACTION` block and assume all external side effects will roll back.

## Why Do Transaction Boundaries Matter?

A transaction boundary defines the scope within which a system can guarantee that a set of changes commits or aborts under a consistent rule. When a workflow crosses multiple boundaries, that guarantee can change.

Common boundaries include:

- **Memory boundary:** a single expression or a single DSL evaluation.
- **Runtime boundary:** a single invocation of an interpreter or workflow engine.
- **Application boundary:** a single request or host use case.
- **Database boundary:** a transaction on a single database connection.
- **Service boundary:** an API call to an independent service.
- **Message boundary:** publishing or consuming a message via a broker.
- **Resource boundary:** writing a file, uploading an object, creating a cloud resource, or running a command.
- **Time boundary:** a workflow spanning multiple requests, process restarts, or days.

A single operation can cross multiple boundaries at once. For instance, an HTTP request calls a host application, the host opens a database transaction, the DSL invokes a function, the function calls an external service, and then the workflow emits an event via a broker.

### Technical Boundaries vs. Business Boundaries

Technical boundaries describe which component manages commits. Business boundaries describe which actions must be treated as a meaningful goal.

For example, placing an order may involve:
1. Creating an order record.
2. Reserving inventory.
3. Capturing payment.
4. Creating a shipment.
5. Sending confirmation.

Technically, each step may belong to a different system. From a business perspective, they serve a single goal: confirming the order. Such a long-running business transaction typically requires orchestration and compensation rather than a single database transaction.

### Why Can't Everything Be Rolled Back?

A database rollback can undo uncommitted changes in that database. It cannot automatically:
- Recall an email already sent.
- Delete a message already processed by a consumer.
- Undo a payment already captured.
- Recall an HTTP request already executed by another service.
- Delete a file already downloaded by another machine.
- Reverse an action taken by a user.
- Restore cloud resource state if an external operation already completed.

For external side effects, the system typically needs a compensating action (compensation), or the execution step must be designed to be safely retryable.

## ACID and Limits of Local Transactions

ACID describes the key properties of a database transaction:

- **Atomicity:** changes in the transaction commit together or roll back together.
- **Consistency:** the transaction preserves defined constraints and invariants.
- **Isolation:** concurrent transactions do not see intermediate states according to the isolation level.
- **Durability:** committed data is stored durably per database guarantees.

Example:

~~~text
BEGIN TRANSACTION

UPDATE accounts
SET balance = balance - 100
WHERE id = "A"

UPDATE accounts
SET balance = balance + 100
WHERE id = "B"

COMMIT
~~~

If one statement fails before commit, the database can roll back both changes. This is a local transaction on a single transaction manager.

### Local Transactions

A local transaction typically belongs to a single database or resource manager. The host application can open a transaction, run multiple repository operations, and then commit or roll back.

The DSL can participate in the active transaction by calling host services that share the same connection or transaction context. That holds only if host bindings are explicitly designed to share transactions.

### Transaction Boundaries Are Not Function Boundaries

One DSL function may call multiple host APIs. An API may open its own transaction. Unless clearly defined, a DSL author might assume actions inside the same block are atomic even when each action commits independently.

Conversely, multiple functions can participate in a host-managed transaction. In that case, the transaction scope must be passed via context and kept consistent.

### What Is Consistency?

Consistency does not mean every external system updates at the exact same instant. It means invariants are upheld according to the system's contract.

In a distributed workflow, there may be a period where an order is created while payment is not yet captured. This intermediate state must be validly modeled, such as `OrderPendingPayment`. If the system cannot allow intermediate states, it requires a stronger commit mechanism or a different design.

## Classifying Transactions by Scope

Transactions can be classified by the number of resource managers and lifetime.

| Type | Scope | Typical handling |
|---|---|---|
| In-memory transaction | A single evaluation or state snapshot | Copy-on-write, undo log |
| Local database transaction | A single database | ACID, commit/rollback |
| Multi-resource transaction | Multiple cooperating resource managers | Two-phase commit or XA |
| Distributed business transaction | Multiple independent services | Saga, compensation, outbox |
| Long-running transaction | Multiple steps spanning time | Durable workflow, state machine |
| File/resource transaction | Database combined with files or object store | Staging, atomic rename, manifest |
| Event-driven transaction | Database and message broker | Transactional outbox/inbox, CDC |

Do not pick a mechanism based solely on its name. Examine whether resources share a transaction protocol, execution duration, consistency requirements, and compensation capabilities.

## Transaction Context in DSL and Host Application

For a DSL to participate in a host transaction, the runtime needs a way to represent the transaction context.

Example:

~~~text
ExecutionContext
  principal
  tenant
  requestId
  transaction
  cancellationToken
  clock
  services
~~~

The transaction context may carry a handle or abstraction for the current transaction. The DSL generally does not manipulate connections directly; it calls host APIs configured to enlist in the transaction.

### Who Owns the Transaction?

One component must be designated responsible for starting, committing, and rolling back:

- Host request handler.
- Application service.
- Workflow engine.
- Transaction coordinator.
- A dedicated resource adapter.

If the DSL opens its own transaction while the host is also managing one, nested transactions or unintended commits can occur. A clear contract states who is the owner and who merely participates.

### Propagation

Transaction propagation governs how a function or action handles an existing transaction when invoked.

Common modes:

| Mode | Conceptual behavior |
|---|---|
| REQUIRED | Join current transaction; create a new one if none exists |
| REQUIRES_NEW | Suspend current transaction and start a new one |
| SUPPORTS | Join if present; otherwise run non-transactionally |
| MANDATORY | Require an active transaction |
| NEVER | Reject if a transaction is active |
| NOT_SUPPORTED | Suspend transaction and run outside a transaction |
| NESTED | Use nested scope or savepoint if supported by the resource |

Exact names and semantics depend on the framework. The DSL should use a uniform vocabulary or hide propagation details behind host APIs.

### REQUIRES_NEW and Uncommitted Data

A new transaction normally cannot see uncommitted changes from an outer transaction. If a DSL calls a `REQUIRES_NEW` action to log an audit record before the parent transaction commits, the audit record can persist even if the parent rolls back. That may be right for recording an attempt, but wrong if the audit implies a completed business action.

### Context Propagation Across Async Boundaries

Transactions are typically bound to a specific thread or execution context. When a DSL spawns an async task, the transaction context may not propagate or may no longer be valid.

Never carry an open database connection across to another thread by default. Instead:
- Complete the local transaction before enqueueing the task.
- Pass needed data rather than the connection.
- Open a new transaction inside the worker.
- Use durable workflow state to coordinate subsequent steps.

### Transaction Timeouts

Transaction contexts need timeouts or deadlines. A long-running DSL script can hold locks and connections for too long. The host should cap duration and abort or roll back when exceeded, ensuring cancellation propagates down to cancellable operations.

## DSL Syntax for Transaction Scope

A DSL can provide explicit syntax:

~~~text
TRANSACTION {
  orderRepository.insert(order)
  inventoryRepository.reserve(order.items)
  orderRepository.markReserved(order.id)
}
~~~

This syntax should only be supported if the operations inside truly share the same transaction manager. If `inventoryRepository` is a remote service, wrapping it in this block does not magically make an HTTP call rollbackable.

### Transaction Declarations

A declaration can specify scope and policies:

~~~text
TRANSACTION orderCreation {
  SCOPE LOCAL
  PROPAGATION REQUIRED
  ISOLATION READ_COMMITTED
  TIMEOUT 5 SECONDS

  DO {
    orderRepository.insert(order)
    auditRepository.recordCreation(order.id)
  }
}
~~~

Fields such as isolation and timeout must map to host database capabilities. If the backend does not support a requested setting, the compiler or runtime must report an error rather than silently ignoring it.

### Action Metadata

Every host action should declare metadata:

~~~text
HOST_ACTION orderRepository.insert(order) {
  TRANSACTIONAL
  IDEMPOTENT
  RESOURCE database.orders
}

HOST_ACTION payment.capture(intentId) {
  NON_TRANSACTIONAL
  IDEMPOTENCY_KEY REQUIRED
  COMPENSATION payment.refund
}
~~~

Metadata tells the planner which actions participate in transactions, which have side effects that cannot roll back directly, and which require idempotency keys.

### Static Validation

The compiler or analyzer can warn on:
- A transaction block containing a non-transactional action.
- An action requiring a transaction called outside any scope.
- An async boundary dropping the transaction context.
- An action with side effects missing a retry/compensation policy.
- An overly broad transaction scope or unreasonable timeout.
- Nested scopes unsupported by the host.

Static analysis cannot know every behavior of dynamic plugins, so the runtime must still enforce contracts.

## Multiple Resource Managers and Two-Phase Commit

When multiple resource managers support the same distributed transaction protocol, commits can be coordinated using Two-Phase Commit (2PC).

Key roles:
- Coordinator: orchestrates the transaction.
- Participants: participating resource managers.
- Transaction ID: identifies the transaction across participants.

### Phase 1: Prepare

The coordinator asks every participant to prepare to commit. Each participant checks whether it can commit and persists enough state to finish later.

~~~text
Coordinator -> Participant A: PREPARE
Coordinator -> Participant B: PREPARE
Participant A -> Coordinator: READY
Participant B -> Coordinator: READY
~~~

If all participants reply `READY`, the coordinator can decide to commit. If any participant refuses or fails per protocol, the coordinator decides to roll back.

### Phase 2: Commit or Rollback

~~~text
Coordinator -> Participant A: COMMIT
Coordinator -> Participant B: COMMIT
~~~

If prepare did not succeed:

~~~text
Coordinator -> Participant A: ROLLBACK
Coordinator -> Participant B: ROLLBACK
~~~

Participants must store prepared state durably so they can complete after coordinator recovery.

### Advantages

- Can achieve atomic commit across compatible resource managers.
- Applications get a commit/rollback model close to local transactions.
- Fits certain enterprise environments with XA-capable transaction managers.

### Limitations

- Participants must support a compatible protocol.
- Transactions can hold locks or resources for long periods.
- The coordinator becomes a critical component requiring recovery.
- Participants can remain stuck in a prepared state awaiting decisions.
- Network partitions can block transactions.
- Many HTTP APIs and SaaS services do not support XA.
- Operations and troubleshooting are complex.

### When Should 2PC Be Used?

2PC can fit when all resource managers support the same transaction protocol, strict atomicity is mandatory, and the organization accepts the operational overhead. It is usually not the default choice for workflows spanning multiple independent microservices.

### XA and Transaction Managers

XA is an interface standard for distributed transactions between transaction managers and resource managers. The host can use JTA or an equivalent transaction manager to coordinate XA-capable resources.

A DSL should not implement the XA protocol itself. It should only declare transaction scopes using the host's abstractions. Enlisting resources, preparing, committing, and recovering belong to the transaction infrastructure.

## Sagas for Distributed Business Transactions

When services do not share a distributed transaction protocol, a Saga is a common pattern. A saga splits a business process into multiple local transactions. Each step commits independently and may have a corresponding compensation.

Order placement example:

~~~text
CreateOrder
    |
    v
ReserveInventory
    |
    v
CapturePayment
    |
    v
CreateShipment
    |
    v
ConfirmOrder
~~~

If `CreateShipment` fails after payment has been captured, the saga can:
1. `RefundPayment`.
2. `ReleaseInventory`.
3. `MarkOrderFailed` or `ManualReview`.

### Local Transactions and Compensation

Each saga step should perform a well-bounded local transaction. Compensation is a compensating business action, not a technical rollback.

For example:
- `ReserveInventory` is compensated by `ReleaseInventory`.
- `CapturePayment` is compensated by `RefundPayment`.
- `CreateShipment` is compensated by `CancelShipment` if the carrier still permits it.

Compensation can fail, may require retries, and may not restore the exact initial state. Therefore, sagas need state to track completed steps and pending compensations.

### Orchestration

In orchestration, a coordinator or workflow engine decides the next step:

~~~text
SAGA checkout {
  STEP reserveInventory {
    DO inventory.reserve(order.items)
    COMPENSATE inventory.release(order.items)
  }

  STEP capturePayment {
    DO payment.capture(order.paymentIntent)
    COMPENSATE payment.refund(order.paymentId)
  }

  STEP createShipment {
    DO shipping.create(order)
    COMPENSATE shipping.cancel(order.shipmentId)
  }
}
~~~

The orchestrator stores saga state and sends commands to services. It fits when business flows have branching, timeouts, and recovery that need centralized management.

### Choreography

In choreography, each service reacts to events from the previous service and emits the next event. No single coordinator controls the entire flow.

For example:
- `OrderCreated` triggers the inventory service.
- `InventoryReserved` triggers the payment service.
- `PaymentCaptured` triggers the shipping service.
- `ShipmentCreated` triggers the order service to confirm.

Choreography reduces dependence on a coordinator, though overall flows become harder to observe as events and branches multiply. Correlation, event schemas, idempotency, and cross-service tracing are required.

### Choosing Orchestration vs. Choreography

| Criterion | Orchestration | Choreography |
|---|---|---|
| Flow control | Centralized in coordinator | Distributed via events |
| End-to-end observability | Usually easier | Requires tracing and event correlation |
| Coupling | Services know coordinator | Services depend on event contracts |
| Branching and compensation | Easy to model centrally | Can get complex as flow grows |
| Failure recovery | Coordinator manages state | Each participant and event flow handles itself |
| Suitable for | Long, multi-step processes needing audit | Simple, loosely coupled event flows |

Neither choice fits every system. A workflow DSL usually supports orchestration well; an event DSL or integration DSL can describe choreography.

## Transactional Outbox

A common bug is updating a database and publishing an event in two independent operations:

~~~text
BEGIN
  UPDATE orders SET status = "CONFIRMED"
COMMIT

PUBLISH "order.confirmed"
~~~

If the database commits but publishing fails, data and messages fall out of sync. If publishing succeeds but the database rolls back, consumers receive an event for an uncommitted business action.

The Transactional Outbox solves this by writing business data and the event record in the same database transaction.

~~~text
BEGIN TRANSACTION
  UPDATE orders SET status = "CONFIRMED"
  INSERT INTO outbox(event_id, event_type, payload, status)
COMMIT
~~~

A background publisher reads the outbox and sends events to the broker. Once sent, it marks the record published or records the corresponding status.

### Advantages

- Business updates and publish intent commit atomically in the same database.
- If the process crashes after commit, the outbox record remains for the publisher to process.
- Publishing can retry when the broker is temporarily unavailable.
- Database and broker do not need to participate in 2PC.

### Delivery Semantics

An outbox publisher can still send duplicates if it crashes after the broker accepts the message but before marking the outbox record published. Consequently, consumers still need idempotent processing or inbox deduplication.

Outbox does not automatically guarantee exactly-once delivery. It guarantees event intent is stored durably alongside business changes; delivery is typically at-least-once.

### Polling vs. Change Data Capture

The publisher can poll the outbox table or use CDC to read the transaction log. Polling is simpler to implement but requires managing query load and locking. CDC avoids polling, at the cost of running connectors and log stream offsets.

### Ordering

If event ordering matters, the outbox needs sequence numbers or aggregate versions. Publishers and brokers must preserve ordering by an appropriate key. Do not assume global ordering if the system uses multiple partitions.

## Transactional Inbox and Idempotent Consumers

A consumer reading from a broker may process a message and crash before acknowledging it. The broker may redeliver the message. The consumer must avoid applying side effects multiple times.

A Transactional Inbox records the processed message ID alongside the business update within a single local transaction:

~~~text
BEGIN TRANSACTION
  INSERT INTO inbox(message_id)
  UPDATE account SET balance = balance + amount
COMMIT
ACK MESSAGE
~~~

If the message ID already exists, the consumer recognizes a duplicate message and skips repeating the business update.

### Inbox Keys

An inbox key must stably identify a message within the right scope. It may include:
- Producer or source.
- Message ID.
- Consumer or handler.
- Tenant, if namespaces are partitioned.

Do not use a payload hash as the sole unique ID if two identical payloads still represent two distinct business events.

### Idempotent Handlers

An idempotent handler can be called multiple times while producing the same final effect. For example, setting an order status to `Confirmed` can be idempotent if guarded by a version condition. Deducting an amount from a balance is generally not idempotent without deduplication.

### Acknowledge Timing

Acking before committing the business transaction can lose messages if the process crashes after acking. Acking after committing can create duplicates, which the inbox handles. Therefore, committing the inbox and business state before acking is generally preferred.

## Idempotency for Cross-Boundary Actions

Idempotency is the ability to handle the same request multiple times without causing unintended extra business effects.

For example, `payment.capture` succeeds on the first call, but the response is lost to a network timeout. The client does not know whether payment was captured. Retrying as a brand-new operation risks charging the customer twice.

A stable idempotency key helps the service recognize retries of the same logical operation:

~~~text
payment.capture(
  intentId = "pi-123",
  idempotencyKey = "order-456-capture-v1"
)
~~~

### Rules for Generating Keys

Keys should:
- Be tied to one logical operation.
- Stay identical across retries.
- Never be reused for a different operation.
- Be scoped appropriately by tenant and service.
- Contain no secrets or sensitive data.
- Be retained long enough for retries and reconciliation.

Never generate a new key on each retry, or the service will treat every attempt as a separate operation.

### Idempotency in Host Actions

DSL host bindings can combine execution ID and step ID to form an operation key. However, the key must stay stable if the workflow resumes or retries on another worker.

### Idempotency and Concurrency

Two concurrent requests sharing one key must be serialized or guarded by a unique constraint. If both observe the key absent and execute side effects, deduplication fails.

### Responses to Duplicate Requests

The service must define what it returns when receiving an already-processed key:
- Return the original result.
- Return an in-progress status.
- Reject if the payload differs from the original request.
- Allow querying operation status.

Never allow reusing the same key with a different payload without detecting the conflict.

## Consistency Models and Intermediate States

A cross-boundary transaction usually cannot update every service at the exact same instant. The system must model consistency and intermediate states.

### Strong Consistency Within One Resource

Inside a database transaction, changes commit atomically per isolation level. Reads after commit observe the committed state according to the database's consistency guarantees.

### Eventual Consistency

In event-driven systems, other services may update after receiving events. During that interval, two services may observe different states.

For example:
- Order is `Confirmed`.
- Shipping service has not yet received `OrderConfirmed`.
- Shipment has not been created yet.

This can be a valid temporary state under eventual consistency. UIs and APIs should expose states like `ProcessingShipment` instead of assuming all services are already synchronized.

### Read-Your-Writes

A caller may need to see changes it just made. Reading from a replica or a downstream service that has not processed the event yet can return stale data. Returning a version or operation status lets callers track progress.

### Monotonic State Progression

Workflows should avoid unintended backward state transitions. Versions, transition preconditions, and state machines ensure an older event cannot overwrite a newer state.

### Reconciliation

Because sagas and event deliveries can encounter prolonged failures, systems need reconciliation processes:
- Finding unpublished outbox events.
- Finding operations stuck pending for too long.
- Comparing payment provider state against order state.
- Finding unreleased reservations.
- Retrying or routing to manual review.

Reconciliation is part of transaction design, not merely an optional operational add-on.

## Isolation, Concurrency, and Optimistic Locking

Cross-boundary transactions typically outlast a single database transaction. Holding database locks across a workflow spanning minutes or days is generally unsuitable.

Instead, workflows can use optimistic concurrency.

### Versioned Updates

A record carries a version:

~~~text
Order
  id
  status
  version
~~~

When updating:

~~~text
UPDATE orders
SET status = "CONFIRMED",
    version = version + 1
WHERE id = :id
  AND version = :expectedVersion
~~~

If 0 rows are updated, the record was changed by another transaction. The workflow must reload and decide whether to proceed, retry, or report a conflict.

### Lost Updates

Two processes both read a balance of 100. Process A deducts 10 and process B deducts 20. If both write values computed from the stale snapshot without concurrency control, one update can be lost.

Optimistic locking, atomic updates, or proper isolation prevent this error.

### Pessimistic Locking

Locks can suit short database transactions. For long workflows, holding locks across network calls increases contention and deadlock risk. Prefer reservations or versioned state transitions over long-lived database locks.

### Duplicate Commands and Competing Events

Two events may simultaneously try to transition `OrderPendingPayment` to `OrderPaid` or `OrderCancelled`. Transitions require preconditions on state/version so only one outcome commits. The losing event must be handled per policy rather than retried infinitely.

## Retries, Timeouts, and Unknown Errors

Retries are essential for temporary service or network failures, yet misusing retries can duplicate side effects.

### Classifying Errors

Errors can be categorized as:
- Transient: timeouts, connection resets, throttling.
- Permanent: invalid input, permission denied, unsupported operation.
- Conflict: version mismatch or changed state.
- Unknown outcome: the request may have been processed, but the response was lost.
- Dependency unavailable: the service is currently unreachable.

Transient errors can be retried with backoff. Permanent errors usually require fixing data or policy. Conflicts require reloading and re-evaluating. Unknown outcomes require querying operation status or retrying with the same idempotency key.

### Exponential Backoff and Jitter

Retries can use exponential backoff:

~~~text
delay = min(initialDelay * 2^attempt, maxDelay)
delay = applyJitter(delay)
~~~

Jitter prevents workers from retrying in lockstep and causing load spikes. Cap maximum attempts, total retry deadline, and retry budget.

### Do Not Retry Every Exception

If an action already performed its side effect but failed while recording the result, retrying may repeat the side effect. You must know whether the action is idempotent and whether the outcome is known.

### Timeout Does Not Mean the Operation Failed

A client timeout only states that the caller did not receive a response within the limit. The service may have completed the operation. For payments, deployments, or provisioning, use an operation ID to query status before deciding to retry.

### Circuit Breakers

If a dependency fails repeatedly, a circuit breaker can temporarily stop sending requests to protect the system. The workflow can move to `WaitingForDependency` or `RetryPending`. Circuit breakers do not replace retries or determine business outcomes.

### Cancellation

Cancelling a client request cannot necessarily cancel an operation already committed in an external service. The runtime must distinguish:
- Cancelling before the action begins.
- Cancelling while the request is in flight.
- Cancelling after the service received it.
- Cancelling after the side effect committed.
- Cancelling the workflow when compensation is still required.

## Compensation and Rollback

Both rollback and compensation address failures, yet operate differently.

| Characteristic | Rollback | Compensation |
|---|---|---|
| Scope | Uncommitted transaction | Committed side effects |
| Mechanism | Undo changes inside resource manager | Execute a new business action |
| Atomicity | Per transaction manager | Usually not globally atomic |
| Example | Roll back order update | Refund payment |
| Can fail? | Yes, depending on resource/recovery | Yes |
| Preserves history? | Usually leaves no trace of rolled-back change | Yes, because compensation is a new event |

### Compensation Does Not Erase History

If a payment was captured and then refunded, history must show both the capture and the refund. Never pretend the payment never happened by deleting the capture record.

### Compensation May Be Imperfect

A shipment already dispatched cannot simply be cancelled. Compensation might mean creating a return request or routing to staff handling. DSLs should allow compensation failures and transition to states needing intervention.

### Compensation Order

Typically, compensation runs in reverse order of committed steps:

~~~text
Forward:
  ReserveInventory
  CapturePayment
  CreateShipment

Compensate:
  CancelShipment
  RefundPayment
  ReleaseInventory
~~~

Exact order depends on dependencies and business rules. Not every step has a compensation or can be compensated immediately.

### Compensation Idempotency

Compensation itself can be retried. A refund needs its own idempotency key tied to the capture operation and compensation attempt. Otherwise, retrying compensation could issue multiple refunds.

## Transactions with Filesystems, Object Storage, and Artifacts

Not every resource is a database or service API. An integration DSL may write files, generate artifacts, upload objects, or update registries.

### Atomic File Writes

One pattern is writing to a temporary file, flushing contents, and then performing an atomic rename if the filesystem supports it:

~~~text
write temporary file
validate content
flush and close
rename temporary -> final
~~~

Verify whether atomic rename is guaranteed on the same filesystem. Renaming across different volumes may not be atomic.

### Object Staging

With object storage, upload to a staging key, verify checksums and metadata, and then update a manifest or pointer to publish the artifact. If publishing fails, staging objects can be cleaned up later.

### Manifest Commits

A release may contain multiple artifacts. Instead of assuming per-file uploads form a transaction, upload all files first and write the release manifest last. Consumers treat a release as valid only when the manifest is committed and its signature is valid.

### Cleanup and Orphan Resources

If a workflow fails midway, staging files, temporary objects, or cloud resources may be left behind. Use retryable cleanup tasks, TTLs, or reconciliation jobs.

### Never Delete Unowned Resources

Cleanup must tie resources to execution IDs or ownership metadata. Never delete using overly broad name patterns that could touch another workflow's resources.

## Transactions with Message Brokers

Message brokers are a common boundary in integrated applications.

### Publish and Consume

Publishing a message and committing a database are two separate actions unless the broker shares the transaction. Outbox persists publish intent inside the database transaction.

Consuming a message and updating a database also require coordination. Inbox or broker transaction integration helps prevent lost or duplicated effects.

### Ordering

Ordering may be guaranteed within a partition or by key, though not necessarily across an entire topic. If a workflow requires order by order ID, use the corresponding key and check sequence/version in the consumer.

### Poison Messages

A message that consistently fails can retry forever. Enforce retry limits, dead-letter queues, and routing to `ManualReview`. Dead-lettering does not mean the business issue is resolved; it requires monitoring and handling.

### Message Schema Evolution

Producers and consumers may deploy at different times. Event schemas need versioning and compatibility policies. An older consumer should not crash on a new field if the contract permits unknown fields.

### Transactional Messaging

Some brokers support broker-scoped transactions, such as sending and consuming messages in a single broker transaction. That does not automatically turn a database transaction and a broker transaction into one global transaction.

## DSL Abstractions for Cross-Boundary Transactions

A DSL should express business intent and execution contracts without forcing authors to manage low-level connections or protocols.

A model may include:

~~~text
WorkflowTransaction
  id
  scope
  participants
  consistencyMode
  timeout
  retryPolicy
  compensationPlan
  idempotencyPolicy
  recoveryPolicy
~~~

### Local Transaction Block

~~~text
TRANSACTION localOrderUpdate {
  SCOPE LOCAL
  DO {
    orders.updateStatus(orderId, "PENDING_PAYMENT")
    audit.record(orderId, "payment-requested")
  }
}
~~~

### Saga Block

~~~text
SAGA placeOrder {
  STEP reserveStock {
    DO inventory.reserve(orderId)
    COMPENSATE inventory.release(orderId)
  }

  STEP charge {
    DO payment.capture(orderId)
    COMPENSATE payment.refund(orderId)
  }

  STEP notify {
    DO notifications.sendConfirmation(orderId)
  }
}
~~~

### Outbox Declaration

~~~text
PUBLISH AFTER COMMIT "order.created" {
  orderId = order.id
  version = order.version
}
~~~

### Retry and Idempotency Declaration

~~~text
ACTION payment.capture(orderId) {
  IDEMPOTENCY_KEY orderId + ":capture"
  RETRY ON TRANSIENT_ERROR
    MAX_ATTEMPTS 4
    BACKOFF EXPONENTIAL
}
~~~

These examples use illustrative syntax. A DSL must define concrete semantics, especially for side effects, transaction propagation, timeouts, and recovery.

### Compile-Time Checks

The compiler can:
- Classify actions by transaction capability.
- Detect non-transactional actions inside local transactions.
- Require compensation for saga steps per policy.
- Check idempotency keys when retries are configured.
- Verify transaction scopes do not exceed host limits.
- Detect unsupported nested transactions.
- Warn when async tasks use an expired transaction context.

### Runtime Enforcement

The runtime must:
- Start and finish local transactions per owner.
- Pass context to host adapters.
- Persist workflow state durably.
- Enforce retries and timeouts.
- Write outbox/inbox records.
- Execute compensation.
- Support cancellation and recovery.
- Prevent actions from exceeding capabilities.

## Host API Contracts and Transaction Participation

Every host binding must publish how it participates in transactions.

A contract may state:
- Does it join the current transaction?
- Does it create its own transaction or require an existing one?
- Does it cause side effects outside the database?
- Is it idempotent?
- Does it have compensation?
- Does it support cancellation?
- What is the maximum timeout?
- Can it be retried?
- Is its result durable?
- Which errors are transient, permanent, or unknown outcome?

Example:

~~~text
HostActionContract
  name: payment.capture
  transactionMode: NON_TRANSACTIONAL
  idempotent: true
  idempotencyKeyRequired: true
  compensation: payment.refund
  supportsCancellation: false
  timeout: 10s
  retryableErrors:
    - TEMPORARY_UNAVAILABLE
    - RATE_LIMITED
~~~

This contract can be registered in the function registry so both compiler and runtime understand capabilities.

### Do Not Hide Side Effects in Pure Functions

A function named `calculateTotal` may be treated as pure. If it also writes audit logs or calls a service, the optimizer or runtime might invoke it multiple times unintentionally. Side effects must be declared as separate actions.

### Adapter Boundaries

Host adapters are responsible for mapping DSL values to service requests and mapping responses/errors back to the DSL. They must also enforce authorization, timeouts, tracing, and idempotency. Do not let the DSL create arbitrary HTTP clients directly if consistent transaction and security management is desired.

## Security and Tenant Isolation in Cross-Boundary Transactions

Transaction contexts may carry identities and tenants. When workflows call multiple services, these attributes must propagate properly without escalating privileges.

### Principal Propagation

The host must pass the authenticated principal or appropriate workload identity. Never trust a user ID declared in DSL source or an event payload.

### Tenant Boundaries

Every repository and service call must enforce tenant scope. A transaction ID or saga ID is not proof that the caller has permission to access the corresponding tenant.

### Delegation and Service Identity

A workflow may run after the initial request has finished. In that case, do not retain user access tokens indefinitely. Use workload identities and delegation records with scoped audiences and expirations.

### Secrets and Credentials

Secrets should be supplied only to the right action and never written to workflow history or event payloads. Logs and traces require redaction. Idempotency keys should not contain secrets.

### Per-Step Authorization

Permissions may be revoked while a saga is running. Before sensitive actions, the runtime may need to re-evaluate policies. If denied, the workflow must transition to a safe state with a clear recovery path.

## Observability and Auditing for Cross-Boundary Transactions

A multi-step workflow must be able to answer: where is the transaction right now, which steps committed, which step is retrying, which actions were compensated, and which resources are still pending.

### Correlation Identifiers

Common IDs:
- Workflow instance ID.
- Saga ID.
- Step ID.
- Transaction ID.
- Event ID.
- Idempotency key.
- Trace ID.
- Resource version.

Do not use one ID for every purpose. For instance, a trace ID lives for a single request, whereas a saga ID may live for days.

### Transaction Timeline

A timeline might record:

~~~text
10:00:00 OrderCreated committed
10:00:01 InventoryReserved committed
10:00:03 PaymentCapture requested
10:00:13 PaymentCapture outcome unknown
10:00:14 Payment status reconciled as captured
10:00:15 ShipmentCreated committed
10:00:16 OrderConfirmed committed
~~~

Timelines help operators understand intervals across boundaries and detect stalled operations.

### Metrics

You can track:
- Active workflow count.
- Saga duration.
- Step successes/failures.
- Compensation count and failures.
- Retry count.
- Outbox backlog.
- Inbox duplicate count.
- Message delivery lag.
- Transaction timeouts.
- Unknown outcome count.
- Reconciliation backlog.
- Workflow stuck duration.

Metric labels should have bounded sets of values such as workflow type, step name, outcome, and service class. Never put raw customer IDs or order IDs into metric labels.

### Logs and Traces

Logs should record transitions, operation IDs, reason codes, and policy versions. Traces can connect host requests, DSL evaluations, database calls, external APIs, and message publishes.

For long-running workflows, do not keep a single trace open for days. Create separate traces per execution segment and connect them via saga IDs or trace links.

### Auditing

Audit records must store business-meaningful changes:
- Who initiated the workflow.
- Which definition version ran.
- Which resources were modified.
- Which actions committed.
- Which compensations executed.
- Approvals and authorization decisions.
- Final outcome.

Never write secrets or full sensitive payloads to audit logs.

## Testing Cross-Boundary Transactions

Testing must cover success, partial failures, duplicates, timeouts, and recovery.

### Local Transaction Tests

Verify:
- All database changes commit on success.
- A mid-operation error rolls back per contract.
- Nested/propagation behavior works properly.
- Isolation and optimistic locking are enforced.
- Events are emitted only per commit semantics.

### Distributed Workflow Tests

Simulate every failure point:
- Inventory reservation succeeds, payment fails.
- Payment succeeds, but response times out.
- Database commit fails after an external action.
- Outbox publisher crashes after broker publish.
- Consumer finishes processing, then crashes before acking.
- Compensation fails.
- Workflow restarts while waiting on a timer or service.
- Policy is revoked before the next step.

### Idempotency Tests

Submit the same operation multiple times and verify:
- Only one business effect occurs.
- Retries receive the appropriate result.
- Same key with a different payload is detected.
- Two concurrent requests do not both execute side effects.
- Compensation does not repeat and cause multiple refunds.

### Outbox/Inbox Tests

Verify business updates and outbox records commit together. Simulate the publisher sending successfully and crashing before marking published. Consumers must handle duplicates without repeating side effects.

### Saga Tests

Verify:
- Forward path completes.
- Compensation executes in the right order.
- Compensation failures are persisted and retried.
- Processes enter manual intervention when self-recovery is impossible.
- Restarts do not lose step state.
- Old events do not regress state.

### Fault Injection

You can inject:
- Network timeouts.
- Connection resets.
- Database deadlocks.
- Broker unavailability.
- HTTP 429 or 503.
- Malformed responses.
- Process crashes.
- Disk full.
- Expired credentials.

Fault injection should run in isolated test environments. Never inject intentional failures against production resources.

### Deterministic Tests

Use fake clocks, deterministic schedulers, controllable message brokers, and stable IDs to test timeouts, ordering, and retries without relying on sleeps. Each test needs its own namespace to run concurrently.

## Operations and Recovery

A transaction design is only complete when there is an operational procedure for stuck or failed operations.

### Durable Workflow State

Long-running workflows must persist:
- Current state.
- Completed steps.
- Pending steps.
- Attempt count.
- Last error category.
- Compensation status.
- Next retry time.
- Deadline.
- Definition version.
- Correlation IDs.

If state resides only in memory, process restarts lose progress and leave it unknown which side effects occurred.

### Recovery Workers

Recovery workers can look for:
- Sagas pending for too long.
- Unpublished outbox records.
- Incomplete compensations.
- Operations with unknown outcomes.
- Stuck inbox records.
- Due timers not yet processed.

Workers must be idempotent and use concurrency controls so multiple instances do not handle the same recovery task simultaneously.

### Manual Intervention

Not every failure can be resolved automatically. Workflows can transition to `ManualReview` with:
- Current state.
- Completed steps.
- Side effects that occurred.
- Missing compensations.
- Evidence from external services.
- Actions permitted to operators.

Operator actions also require authorization and auditing.

### Reconciliation

Periodic comparison against source-of-truth systems catches discrepancies, such as a payment provider showing captured while the order remains `PendingPayment`. Reconciliation needs clear rules to fix state or route to manual review rather than guessing when data conflicts.

### Retention

Workflow history, outbox/inbox, and idempotency records need sufficient retention to support retries and audits. Deleting records too soon can cause an old retry to be treated as a new operation.

## Common Design Mistakes

### Wrapping an Entire Workflow in an Imaginary Transaction

A transaction block cannot roll back HTTP calls, emails, or payments unless those systems participate in a shared protocol. Distinguish local transactions from distributed workflows.

### Holding Database Transactions Open Across Long Network Calls

This holds locks and connections, increasing contention and timeouts. Commit local state first, then coordinate steps outside the transaction where appropriate.

### Publishing Events After Commit Without an Outbox

If the process crashes between database commit and publish, events can be lost. Use a transactional outbox or equivalent mechanism.

### Retrying Non-Idempotent Actions

Retrying payment or shipment creation can produce duplicate side effects. Use idempotency keys and operation status lookups.

### Treating Timeouts as Guaranteed Failures

The service may have committed while the response was lost. Query status or retry with the same key instead of creating a new operation.

### Leaving Compensation Unmodeled

If a workflow makes multiple local commits without compensation or manual recovery, mid-flight failures leave unresolvable business states.

### Failing to Persist Durable State

Process restarts can leave the engine unaware of which steps already ran. Persist state and event history durably.

### Confusing Exactly-Once with a Default Guarantee

Brokers or networks can often deliver duplicate messages. Combine at-least-once delivery with inboxes, deduplication, and idempotent actions.

### Skipping Version and Concurrency Control

Older events can overwrite newer state. Use process versions, expected states, and optimistic locking.

### Ignoring Reconciliation

Bounded retries do not cover every case. Run jobs to locate stuck operations and reconcile state with external systems.

### Conflating Transactions and Authorization

Having permission to call an action does not mean the action can join the current transaction. Separately verify permissions, resource scopes, and transaction capabilities.

## Process for Designing Cross-Boundary Transactions in a DSL

A practical workflow can follow these steps:

1. **Map the business workflow:** list steps, data, and side effects.
2. **Mark boundaries:** identify databases, services, brokers, filesystems, and resource managers per step.
3. **Choose the transaction owner:** designate whether the host, workflow engine, or transaction manager owns commits.
4. **Classify actions:** locally transactional, distributed protocol participant, idempotent external action, or non-idempotent action.
5. **Define consistency:** establish invariants, intermediate states, and eventual/strong consistency levels.
6. **Select coordination patterns:** local ACID, 2PC/XA, sagas, outbox/inbox, or a combination.
7. **Define compensation:** specify compensating actions, retries, and manual recovery for each committed step.
8. **Design idempotency:** operation keys, deduplication, inboxes, and responses to duplicate requests.
9. **Design concurrency:** versioning, locking, ordering, and conflict handling.
10. **Set timeouts and retry budgets:** error classification, backoff, jitter, and unknown outcomes.
11. **Design the DSL contract:** transaction scopes, propagation, action metadata, and static validation.
12. **Protect context:** principals, tenants, capabilities, secrets, and per-boundary authorization.
13. **Persist durable state:** saga state, outbox/inbox, timers, and definition versions.
14. **Add observability:** correlation IDs, timelines, metrics, traces, and audits.
15. **Test failure paths:** duplicates, crashes, timeouts, partial commits, compensation, and recovery.
16. **Prepare operations:** dashboards, reconciliation, manual intervention, and retention.

For every action, maintain a contract describing transaction mode, idempotency, retryable errors, timeout, cancellation, compensation, and affected resources. This information helps the compiler, runtime, and operators understand the action's boundaries.

## Conclusion

Cross-boundary transactions arise when a DSL process interacts with multiple components that have different transaction scopes or commit mechanisms. Local database transactions provide ACID within a resource manager, yet cannot automatically roll back side effects in services, brokers, filesystems, or cloud APIs.

A reliable design identifies the transaction owner, propagation, and consistency model; uses 2PC/XA when resources support it and atomic commit is genuinely required; or applies sagas, compensation, transactional outbox/inbox, and idempotency for distributed workflows. Durable state, versioning, timeouts, retries, cancellation, reconciliation, and manual intervention handle partial-failure states.

DSLs should explicitly declare the transaction capabilities of each host action so neither the compiler nor runtime sets false atomicity expectations. Host adapters are responsible for propagating contexts, enforcing policies, managing local transactions, and wiring recovery mechanisms. When boundaries, side effects, and failure paths are modeled explicitly, workflows can operate consistently across services while remaining observable, recoverable, and controllable.
