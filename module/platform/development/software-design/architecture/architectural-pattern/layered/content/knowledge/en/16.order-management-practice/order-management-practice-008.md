# Adding Background Jobs That Reuse Existing Use Cases

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, in the **Order Management Practice** chapter. The module focuses on organizing software using a layered architecture, where presentation accepts requests, application orchestrates use cases, business/domain protects rules, and data access/infrastructure interacts with databases or external systems. When adding a background job, the goal is to introduce another way to trigger work while reusing existing application behavior, preserving business rules, and properly managing transactions, errors, idempotency, and consistency.

A background job can be triggered by a schedule, a broker message, an operational request, or another workflow. Even though the trigger source differs from HTTP, it can invoke the same application use case that a controller uses. Thus, an action such as confirming an order, releasing a reservation, or generating an invoice has a single place for orchestration and rule enforcement.

## 1. Why should background jobs reuse use cases?

Suppose the order system already has an order confirmation feature. Users can confirm via a REST API after condition checks. Later, the business adds a requirement to automatically confirm eligible orders at a certain time, or process orders emitted from a message.

If the team writes a separate processing flow inside the scheduler, it can accidentally duplicate steps:

- Load the order and inspect status.
- Check permissions or business conditions.
- Compute related data.
- Update inventory or status.
- Persist data and emit events.

Over time, the HTTP flow may be updated with new rules while the background job retains old logic. The result is the same business action yielding different outcomes depending on how it was triggered.

Clearly separate two responsibilities:

- **Trigger/adapter:** decides when work is invoked, reads the payload or queries candidates to process, and maps it into a command.
- **Application use case:** executes the use case, coordinates repositories/gateways, invokes domain logic, and defines the transaction boundary.

Background jobs should not call controllers to reuse business logic. A controller is an HTTP adapter responsible for URLs, headers, requests/responses, and status codes. A scheduler or message consumer is simply another adapter. Both invoke the application contract.

## 2. View the flow through a layered architecture

A synchronous flow and a background flow can both enter the same use case:

```text
                 +----------------------+
HTTP request --->| OrderController      |
                 +----------+-----------+
                            |
                            |
                            v
                 +----------------------+
                 | ConfirmOrderUseCase  |
                 | Application          |
                 +----------+-----------+
                            |
                            v
                 +----------------------+
                 | Domain: Order        |
                 | Business rules       |
                 +----------+-----------+
                            |
                            v
                 +----------------------+
                 | Repository / Outbox  |
                 | Data access adapter  |
                 +----------+-----------+
                            |
                            v
                         Database

                 +----------------------+
Scheduler ------>| OrderConfirmationJob |
                 +----------+-----------+
                            |
                            +-----------> ConfirmOrderUseCase

                 +----------------------+
Message -------->| OrderMessageConsumer |
                 +----------+-----------+
                            |
                            +-----------> ConfirmOrderUseCase
```

Controllers, schedulers, and message consumers differ only in how they receive signals and convert data. The use case does not need to know whether it was invoked from HTTP, cron, or a broker. The domain does not need to know which thread or schedule triggered the operation.

This is a logical boundary. Adapters can run inside the same Spring Boot application, or workers can be packaged as a separate deployable process. Separating processes is a deployment decision; it does not require rewriting use cases.

## 3. Design application use cases usable by multiple adapters

A use case should accept a command containing sufficient data to perform the action. Do not pass `HttpServletRequest`, HTTP DTOs, `SecurityContext`, or raw message payloads directly into the domain/application core.

For example:

```java
public record ConfirmOrderCommand(
        OrderId orderId,
        ActorId actorId,
        String correlationId
) {}

public record ConfirmOrderResult(
        OrderId orderId,
        OrderStatus status
) {}

public interface ConfirmOrderUseCase {
    ConfirmOrderResult handle(ConfirmOrderCommand command);
}
```

The command expresses the intent to confirm an order. `actorId` tells the use case who or what component performed the action; `correlationId` enables tracing an execution across logs and traces. If a field is needed neither by business logic nor observability, do not add it merely to mirror an HTTP request.

The implementation can orchestrate business logic and persist data:

```java
@Service
class ConfirmOrderService implements ConfirmOrderUseCase {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    ConfirmOrderService(
            OrderRepository orders,
            OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Override
    @Transactional
    public ConfirmOrderResult handle(ConfirmOrderCommand command) {
        Order order = orders.findById(command.orderId())
                .orElseThrow(() ->
                        new OrderNotFoundException(command.orderId()));

        order.confirm(command.actorId());

        orders.save(order);
        outbox.save(OrderConfirmedEvent.from(
                order, command.correlationId()));

        return new ConfirmOrderResult(order.id(), order.status());
    }
}
```

This example assumes `Order.confirm` enforces appropriate invariants and business permissions, and that `OrderRepository` and `OutboxRepository` share the same database and transaction manager. Then updating the order and writing the outbox record can commit or roll back together.

If events are sent to a broker, avoid sending them directly before the database transaction commits. Writing an outbox record within the same transaction durably records the intent to publish. A dispatcher publishes afterward; this is covered in the consistency section.

The use case should not depend on a scheduler, Kafka, RabbitMQ, or Spring MVC. Frameworks may appear in adapters or application orchestration depending on project choices, yet the use case contract should express business actions.

## 4. Keep controllers and background jobs as separate adapters

The controller translates an HTTP request into a command and turns the result into a response:

```java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final ConfirmOrderUseCase confirmOrder;
    private final CurrentActor currentActor;

    OrderController(
            ConfirmOrderUseCase confirmOrder,
            CurrentActor currentActor) {
        this.confirmOrder = confirmOrder;
        this.currentActor = currentActor;
    }

    @PostMapping("/{id}/confirm")
    ResponseEntity<ConfirmOrderResponse> confirm(
            @PathVariable UUID id) {
        var command = new ConfirmOrderCommand(
                new OrderId(id),
                currentActor.id(),
                UUID.randomUUID().toString());

        var result = confirmOrder.handle(command);

        return ResponseEntity.ok(
                new ConfirmOrderResponse(
                        result.orderId().value(),
                        result.status().name()));
    }
}
```

The background job can query due orders and invoke the exact same use case:

```java
@Component
class OrderConfirmationJob {
    private static final int BATCH_SIZE = 100;

    private final OrderCandidateQuery candidates;
    private final ConfirmOrderUseCase confirmOrder;

    OrderConfirmationJob(
            OrderCandidateQuery candidates,
            ConfirmOrderUseCase confirmOrder) {
        this.candidates = candidates;
        this.confirmOrder = confirmOrder;
    }

    @Scheduled(fixedDelayString = "${jobs.order-confirmation.delay:30000}")
    public void runBatch() {
        List<OrderId> ids =
                candidates.findDueOrderIds(BATCH_SIZE);

        for (OrderId id : ids) {
            try {
                var command = new ConfirmOrderCommand(
                        id,
                        ActorId.system("order-confirmation-job"),
                        UUID.randomUUID().toString());

                confirmOrder.handle(command);
            } catch (OrderNotEligibleException exception) {
                // Order changed status or is no longer eligible.
                // Record skipped outcome per job policy.
            } catch (RuntimeException exception) {
                // Log error by orderId; do not mark as succeeded.
                // Retry is decided by error type and job policy.
                log.error("Unable to confirm order {}", id, exception);
            }
        }
    }
}
```

This is a condensed example; add logging, scheduling configuration, and proper error classification in a real application. `OrderCandidateQuery` only finds candidates that appear due; it does not replace business checks. Between the query and use case execution, the order may have been cancelled by a user or processed by another worker. The use case/domain must re-verify current state.

The key point is that the job does not mutate entities directly or duplicate confirmation rules. It selects work to attempt and calls `ConfirmOrderUseCase`. The controller and job share the same use case while potentially differing in actors, permissions, correlation IDs, and error policies.

## 5. Place transactions at the boundary of each execution

A common design mistake is opening one transaction around an entire batch and processing thousands of orders inside it. If the batch runs long, the transaction holds connections, locks, and the persistence context for a long time; a single error near the end can roll back all previously processed work while increasing timeout risk.

Normally, the job orchestrates the batch while the use case processes each order in its own transaction:

```text
OrderConfirmationJob (does not open a transaction for the entire batch)
       |
       +--> ConfirmOrderUseCase.handle(order-1)
       |       BEGIN -> load -> validate -> update -> COMMIT
       |
       +--> ConfirmOrderUseCase.handle(order-2)
       |       BEGIN -> load -> validate -> update -> COMMIT
       |
       +--> ConfirmOrderUseCase.handle(order-3)
               BEGIN -> load -> validate -> update -> COMMIT
```

With Spring, `@Transactional` on the use case implementation applies when calls go through the Spring proxy. The job should inject the use case interface/bean and call it from a separate bean as shown. Do not place `@Transactional` on a method and invoke it internally via `this.handle(...)` expecting a proxy transaction per call; self-invocation usually bypasses the proxy in default proxy mode.

If a small batch genuinely requires all records to succeed or fail together, chunk-level transactions can be a deliberate choice. In that case, define chunk size, runtime limits, locking, rollback, and rerun behavior explicitly. Do not default to making an entire job a single transaction.

### 5.1. Distinguish use case transactions from trigger transactions

- Schedulers do not need to hold a transaction while waiting on a schedule or iterating lists.
- Queries fetching candidates can use a short read transaction.
- Each use case invocation opens its own write transaction when it is an independent business unit.
- Message consumers must ensure the data-processing transaction finishes before acknowledging messages per broker/container configuration.
- Outbound HTTP or email calls do not automatically join database transactions.

A database transaction cannot roll back an HTTP request that already reached another service or an email already sent. If a use case must trigger external effects, record an outbox entry or design appropriate compensation/idempotency workflows.

### 5.2. When to use `@Async`?

`@Async` can be useful for offloading an operation to an executor within the same application when a durable queue is unnecessary. However:

- Work typically resides in process memory; an abrupt process shutdown can lose queued tasks.
- Never assume the calling thread's transaction carries over to the background thread.
- Configure executors, bounded queues, and rejection policies under overload.
- Errors in async methods do not propagate directly as errors to an already-finished request; observability and error handling are required.
- Calls must go through the proxy properly; self-invocation can bypass `@Async`.

Pass IDs or immutable commands rather than passing managed JPA entities or a persistence context across threads. When work needs durability, post-restart retries, multi-worker distribution, or backlog management, a message broker or job table is generally more suitable than `@Async`.

## 6. Choose the trigger mechanism: scheduler, queue, or job table?

Not every background job needs a message broker. Choose based on how work originates and recovery requirements.

| Mechanism | Best suited when | Trade-offs |
|---|---|---|
| `@Scheduled` polling | Periodic tasks where candidates can be queried from the database | Every instance may run the schedule; coordination needed when scaling horizontally |
| Message broker | Event-driven tasks needing buffering and independent workers | Duplicate deliveries, retries, DLQs, and broker operations |
| Database job table | Need to store status, schedules, leases, and progress | Requires designing claiming, polling, cleanup, and scalability |
| `@Async`/executor | Short tasks not requiring durability across restarts | In-memory tasks; resource limits and error handling rest on the app |

You can start with simple scheduler polling under low traffic. As workload grows or event-driven async processing and multiple workers are needed, move to a queue or job table. Even when swapping the trigger mechanism, the application use case keeps its contract and rules.

## 7. Running multiple instances and avoiding duplicate processing

In environments with multiple application replicas, each instance can trigger the same `@Scheduled` method. For example, three pods running every 30 seconds may query the same list of orders and call the use case concurrently.

An in-memory `boolean` flag cannot fully solve this, because every instance has separate state and can restart. Coordinate in shared storage or make processing safe under repeated delivery.

### 7.1. Locks or leases for scheduled runs

A distributed lock or scheduler lock can ensure only one instance runs a scheduled tick within a given window. Set the lock duration longer than expected runtime, support renewal if needed, and handle processes dying while holding the lock.

A schedule lock only reduces multiple instances running the same batch together. It does not replace per-order idempotency: jobs can re-run after restarts, lock expiration, or when a previous execution committed before the worker recorded completion.

### 7.2. Claiming individual jobs via the database

With multiple workers, you can use `PENDING`, `PROCESSING`, `COMPLETED`, and `FAILED` statuses alongside a lease or expiration timestamp. Workers atomically claim a batch of records and then process each task.

```text
PENDING
   |
   | claim atomically, set owner + lease
   v
PROCESSING
   |                 |
   | success         | retryable failure
   v                 v
COMPLETED          PENDING (nextAttemptAt)
                     |
                     | permanent failure / retry limit
                     v
                   FAILED
```

The exact claiming query depends on the database. Some databases support `SELECT ... FOR UPDATE SKIP LOCKED`; check DBMS and driver support. Another option is a conditional update statement checking affected row counts. Never read status and update separately without locking or version checks, because two workers can both believe they claimed the job.

Leases must expire so work does not stay stuck permanently if a worker crashes. If processing runs longer than the lease, the worker can extend it or let another worker reclaim it. In that case, fencing tokens/versions or idempotency are required so a stale worker cannot overwrite a newer worker's results after its lease expired.

## 8. Idempotency and business state

A background job can execute multiple times because:

- A scheduler reruns after an application restart.
- A message broker redelivers because the consumer did not acknowledge.
- A worker succeeds in processing but crashes before updating job status.
- A client or dispatcher retries after a timeout.
- An operator triggers a rerun of a failed job.

Therefore, repeated execution is a normal scenario to design for, not a rare edge case to ignore.

### 8.1. Guard via valid state transitions

If a use case only allows confirming draft orders, calling it again once an order is already confirmed must yield a deterministic outcome: return the completed result, treat it as an idempotent no-op, or return a business error depending on contract. It must never create an extra order or record payment twice.

Optimistic locking can be used:

```java
@Entity
class OrderJpaEntity {
    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Version
    private long version;
}
```

If two transactions read the same version and both attempt updates, one can commit while the other receives an optimistic locking failure. Application must classify the conflict error, reload state, and decide whether to skip, retry the entire use case in a new transaction, or fail.

For state requiring stricter mutual exclusion, use pessimistic locks or conditional updates. The choice depends on conflict frequency and database capabilities.

### 8.2. Idempotency keys for logical tasks

For work with a unique ID such as `jobId`, `messageId`, or `paymentRequestId`, store a processing record with a suitably scoped unique constraint. When seeing the same ID again:

- If already completed, return or reuse the stored outcome.
- If currently processing, prevent launching an unauthorized parallel duplicate.
- If transiently failed, schedule a retry per policy.
- If the payload differs while reusing the same ID, reject or route to error handling because the contract was violated.

Do not merely check "does it exist yet?" before inserting, as two workers can both check and see nothing. Unique constraints and transactions must protect acquiring processing ownership.

Idempotency must cover actual side effects. If a use case updates the database and then charges a payment provider, database deduplication alone does not prevent the provider from charging twice. Use provider-supported idempotency keys or lookup/reconciliation workflows.

## 9. Consistency when emitting events after a use case

A use case may need to both update an order and notify a shipping service or emit an `OrderConfirmed` event. Updating the database and publishing a message directly leaves two failure cases:

- Database commits successfully, but publish fails: other services never learn the order was confirmed.
- Publish succeeds, but database rolls back: other services receive an event for a change that never persisted.

### 9.1. Transactional outbox

With a database supporting local transactions, write business changes and an outbox record in the same transaction:

```java
@Transactional
public ConfirmOrderResult handle(ConfirmOrderCommand command) {
    Order order = loadAndConfirm(command);

    orders.save(order);
    outbox.save(OutboxMessage.of(
            "OrderConfirmed",
            order.id().value(),
            command.correlationId()));

    return resultOf(order);
}
```

After commit, a dispatcher reads unpublished outbox records, sends messages, and updates delivery status. If the transaction rolls back, neither the order nor the outbox record commits. If it commits, the intent to emit the event is durably persisted.

An outbox does not create an atomic transaction spanning database and broker. A dispatcher can publish successfully and crash before marking the record sent, causing redelivery. Consumers still need idempotency or deduplication.

### 9.2. Consumer processing and message acknowledgement

A consumer can turn a message into a command and invoke the same use case:

```java
@Component
class PaymentCapturedConsumer {
    private final ConfirmOrderUseCase confirmOrder;

    PaymentCapturedConsumer(ConfirmOrderUseCase confirmOrder) {
        this.confirmOrder = confirmOrder;
    }

    // Listener signature and acknowledgement depend on broker/framework.
    public void onMessage(PaymentCapturedMessage message) {
        var command = new ConfirmOrderCommand(
                new OrderId(message.orderId()),
                ActorId.system("payment-event-consumer"),
                message.correlationId());

        confirmOrder.handle(command);
        // Acknowledge success only after the use case call completes.
    }
}
```

When the use case's transaction is managed via a Spring proxy, transaction commit/rollback completes before the proxy call returns normally or throws an exception. Listener/container configuration must acknowledge messages only after successful processing according to broker semantics. Acknowledgement, transaction integration, and redelivery details vary across Kafka, RabbitMQ, and other platforms; do not assume merely putting `@Transactional` on a listener makes the database and broker commit atomically together.

Even when acknowledging after database commit, there remains a window where the consumer commits data and crashes before the broker receives the acknowledgement. The broker can redeliver the message, so consumers must be idempotent. Some systems store processed message IDs in the same transaction as business data.

## 10. Retries, permanent errors, and dead-letter queues

Not every error merits a retry. Background jobs should distinguish:

- **Transient errors:** timeouts, connection resets, database deadlocks, or temporarily overloaded dependencies; eligible for bounded retries.
- **Business errors:** order already cancelled, ineligible, invalid data; typically skip or transition status per rules rather than retrying infinitely.
- **Configuration/programming errors:** wrong endpoints, incompatible schemas, or bugs; raise alerts and investigate.
- **Indeterminate-outcome errors:** timeouts after an operation may have committed; require idempotency or status lookup before rerunning.

A retry policy should define max attempts, exponential backoff, jitter, deadlines, and exception classification. With queues, messages exceeding max attempts can route to a dead-letter queue (DLQ) for investigation and manual handling or data remediation.

Never catch every exception, log it, and continue as if the task succeeded. When processing fails, job/message state must reflect failure so the system can retry or alert operators. Also avoid stacking retries at multiple layers without accounting for total attempts, which can amplify load.

## 11. Propagating identity, tenant, and background context

HTTP requests normally carry security context, tenant, locale, correlation ID, and user details on the active thread. Background jobs do not receive these naturally. Do not assume `SecurityContextHolder`, `RequestContextHolder`, or MDC are automatically populated on scheduler/worker threads.

Decide explicitly:

- **Actor:** is the action performed by a user, the system, or a service account? Record meaningful actors for auditing.
- **Authorization:** does the use case enforce permissions? System jobs need dedicated, narrow permissions rather than bypassing checks simply because they run in the background.
- **Tenant:** does the job handle a single tenant or multiple tenants? Pass tenant IDs explicitly and always scope queries appropriately.
- **Correlation/trace:** create or propagate correlation IDs to link logs across schedulers, workers, use cases, and downstream calls.
- **Sensitive data:** do not log payloads, tokens, or personal information just to monitor jobs.

If a use case is called from both HTTP and background jobs, do not fetch the actor by reading thread-locals inside the domain. Adapters should resolve the actor and pass it via the command or an explicit application context. System jobs can use an appropriately scoped service identity.

## 12. Backpressure, batching, and worker lifecycle

Background jobs can generate heavier load than synchronous requests because they run continuously or drain backlogs. Bound work to protect databases and dependencies.

- Fetch candidates in pages or bounded batches; never load entire tables into memory.
- Cap concurrent workers to match database and dependency capacity.
- Use bounded queues and backpressure policies; never grow threads unboundedly.
- Set timeouts on outbound calls and duration limits on jobs.
- Keep transactions short; avoid holding an entity manager across network waits.
- Pause pulling new work when dependencies are overloaded.
- On shutdown, stop claiming new work, allow in-flight work a bounded grace period to finish, and let leases/message redelivery pick up unfinished tasks.
- Track the age of the oldest item in the backlog, not just total message count.

For large batches, split into pages or chunks and persist checkpoints. Checkpoints must follow clear semantics: updating a checkpoint before processing commits risks skipping work; updating after commit but before acknowledgement risks duplicate processing. Idempotent design makes duplicate processing safe.

## 13. Observing and operating background jobs

A background job has no user staring at a screen, yet it still requires diagnosability. Record:

- Job/consumer name, batch ID, or message ID.
- Start time, end time, and duration.
- Counts of items found, claimed, completed, skipped, and failed.
- Retry counts, errors by category, and messages routed to DLQ.
- Backlog age and timestamp of the latest processed item.
- Tenant or data scope in a safe format.
- Correlation ID for cross-component tracing.

Logs need enough context to locate an order without exposing unnecessary sensitive data. Metrics should use bounded-cardinality labels; never place unique order IDs or message IDs into metric labels. Those IDs belong in logs or traces.

Set alerts for when a job fails to run within its expected window, backlogs grow continuously, leases expire abnormally, error rates cross thresholds, or new messages enter the DLQ. A job can throw zero exceptions yet fail to do useful work if its candidate query returns empty due to a bad predicate; monitor business progress and throughput, not just process health.

## 14. Testing when adding background jobs

You do not need full E2E tests for every case. Test each boundary and key risk directly.

| Test level | What to verify |
|---|---|
| Use case/domain unit test | Confirmation rules, invalid states, permissions, and outcomes |
| Scheduler/job unit test | Candidate lookup, batch limits, use case invocation, and error classification |
| Message adapter test | Payload-to-command conversion, schema handling, and acknowledgement/error handling |
| Transaction integration test | Each use case commits/rolls back properly; failures leave no partial data |
| Concurrency test | Two workers claiming or processing the same order produce no duplicate effects |
| Outbox/consumer integration test | Outbox commits with data; duplicate messages are handled safely |
| Operational test | Retries, DLQ, shutdown, lease expiration, and backlog visibility |

For example, a unit test for the job can verify it invokes the use case for each selected ID without mutating order status directly. A fake query and mocked use case suffice for orchestration logic.

Integration tests must verify real transaction behavior. For instance, force outbox persistence to fail after modifying the order in the persistence context; after rollback, read in a new transaction to verify the order status remained unchanged and no outbox record exists. For message consumers, deliver the same message ID twice and verify only one business effect occurred.

Multi-instance tests should simulate concurrent claims or run against a real database matching locking behavior. Mocked repositories cannot prove `SKIP LOCKED`, unique constraints, or optimistic locking work as intended.

## 15. Pre-release checklist for background jobs

Before enabling a job or consumer, check:

1. Does the job invoke an existing application use case instead of duplicating business rules?
2. Does the command carry the necessary actor, tenant, and correlation context?
3. Does the trigger only discover/receive work and convert payloads without making business decisions?
4. Are transactions placed at the right processing unit: per item, chunk, or full batch? Is the rationale clear?
5. Are there any network calls or external side effects inside transactions?
6. When running multiple instances, how is work claimed or locked?
7. If the same ID is delivered twice, is the outcome safe and deterministic?
8. If a worker crashes after commit but before acknowledgement, how is redelivery handled?
9. Do retries have caps, backoff, jitter, and error classification? Where do permanent failures go?
10. When emitting post-commit events, is an outbox or equivalent mechanism preventing lost emit intent?
11. Are batch sizes, concurrency, timeouts, and shutdown gracefully bounded?
12. Are logs, metrics, traces, alerts, and DLQ/backlog runbooks in place?
13. Do unit, integration, and concurrency tests cover key risks?

## 16. Key takeaways

- Schedulers, message consumers, and controllers are different adapters; they can all call shared application use cases.
- Background jobs should translate signals into clear commands, pass necessary actor/tenant/correlation context, and let use cases/domain execute rules.
- Never call controllers to reuse business logic, and never duplicate logic inside schedulers.
- Place transactions at the appropriate unit of work, usually one use case per record; avoid holding transactions across entire long batches unless strict all-or-nothing atomicity is required.
- `@Transactional` requires calls through the Spring proxy; do not rely on self-invocation to start new per-item transactions.
- `@Async` suits short tasks not needing durability; queues or job tables are better when recovery, retries, and worker distribution are needed.
- Multiple instances can run the same schedule or receive the same message; use claim/lease, locking, versioning, or idempotency mechanisms.
- Database transactions do not cover brokers, email, or HTTP services; use an outbox and idempotent consumers when reliable event emission is required.
- Retries must classify errors and be bounded; business errors should not be retried infinitely.
- Background jobs require backpressure, controlled shutdown, operational observability, and real transaction/concurrency testing.
