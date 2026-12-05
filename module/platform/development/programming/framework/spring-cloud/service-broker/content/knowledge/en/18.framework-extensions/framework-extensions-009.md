# Boundary Between In-Application Event Flows and Durable Task Mechanisms

A service broker commonly combines two styles of processing. Inside a Spring process, components can emit events to announce changes, coordinate processing steps, or compose publishers with Reactor. At the service lifecycle level, however, the broker must execute long-running work such as provisioning a database, changing a plan, creating a binding, or deprovisioning resources. That work must survive restarts, retries, and multiple replicas.

The two styles serve different purposes. In-application event flows let components communicate within runtime scope; durable tasks/workflows record a business request so it can continue after a process stops. If an in-memory Spring application event or Reactor sink is used as the sole queue for provisioning, the broker may tell the platform an operation was accepted yet lose the work if the process crashes.

In the **SPRING_CLOUD_SERVICE_BROKER** module, this boundary is especially critical because the Open Service Broker API (OSB API) defines the lifecycle for provision, update, bind, unbind, and deprovision; Spring Cloud Open Service Broker (SCOSB) provides service abstractions and request/response models; and the broker application is responsible for persisting state and dispatching work to providers.

This lesson distinguishes events, commands, and durable operations; explains the limits of Spring `ApplicationEvent` and Reactor; covers designing a transactional outbox, queue, and worker; organizes state machines, retries, idempotency, and recovery; and shows how to combine these mechanisms in a Spring broker.

## 1. Two Flow Types Solve Two Different Problems

An **in-application event flow** is a notification or coordination flow among components running inside a single application. For instance, after a binding is saved successfully, a service can publish an event to update metrics or refresh a cache. Participating components typically live in the same process or runtime.

A **durable task** is a business request that has been persisted durably and must be driven until it reaches a terminal outcome or enters a state requiring intervention. For example, a request to provision a database must continue processing even if a broker pod restarts or a queue consumer goes down temporarily.

| Criterion | In-application event flow | Durable task/workflow |
|---|---|---|
| Goal | Notify or coordinate within runtime | Complete a business job |
| Storage | Typically in memory or internal messages | Durable database and/or durable broker |
| Lifecycle | Usually tied to the current process | Independent of any single process lifecycle |
| Restart | Unprocessed events may be lost | Recoverable from persisted state |
| Retry | Depends on executor or caller code | Explicit policy, attempts, backoff, and outcome |
| Tracking | Logs, metrics, or traces | Operation ID, state, history, and polling endpoint |
| Guarantee | Typically best-effort within runtime | Designed to tolerate failures and reprocess safely |
| Example | Refreshing a cache after a binding changes | Provisioning a database and tracking until completion |

Not every event needs to be durable. An event used purely to refresh a cache can be reconstructed from the database after a restart. By contrast, a request to create an external resource with side effects that the platform must track requires a durable record.

## 2. Distinguishing Command, Event, and Operation

Three concepts frequently appear together but are not synonymous:

- **Command** expresses what the system should do, e.g. `ProvisionInstance` or `RotateBindingCredential`.
- **Event** expresses what has happened, e.g. `InstanceProvisionRequested`, `ProviderResourceCreated`, or `BindingActivated`.
- **Operation** is the lifecycle record of one business execution, carrying an ID, state, timestamps, errors, and a link to the instance.

Example of a provision request:

~~~mermaid
flowchart LR
    A["Platform sends provision request"] --> B["Command: ProvisionInstance"]
    B --> C["Operation persisted"]
    C --> D["Event: InstanceProvisionRequested"]
    D --> E["Worker executes provider call"]
    E --> F["Event: ProviderResourceCreated"]
    F --> G["Operation: SUCCEEDED"]
    G --> H["Instance: READY"]
~~~

A command can be rejected before creating an operation if the request violates the schema, the caller lacks permission, or the instance ID conflicts. Once a command is accepted for asynchronous processing, the broker creates a durable operation and links every resulting event/work item to that operation.

An event is typically an immutable fact: it records something that happened at a point in time. Do not mutate an old event from requested to succeeded; emit a new event or update the operation state instead. The operation models the current status of a job, whereas event history can preserve milestones for auditing and investigation.

## 3. Where Does Spring `ApplicationEvent` Fit?

Spring provides **ApplicationEventPublisher** so a bean can broadcast events to listeners within the application context. This is useful when components should be decoupled yet still operate within the same application.

For example, after a binding is activated, a service emits an internal event:

~~~java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BindingActivationService {

    private final BindingRepository bindingRepository;
    private final ApplicationEventPublisher eventPublisher;

    public BindingActivationService(
            BindingRepository bindingRepository,
            ApplicationEventPublisher eventPublisher) {
        this.bindingRepository = bindingRepository;
        this.eventPublisher = eventPublisher;
    }

    @Transactional
    public void activate(String bindingId) {
        BindingRecord binding = bindingRepository.activate(bindingId);
        eventPublisher.publishEvent(
                new BindingActivated(binding.bindingId(), binding.instanceId()));
    }
}

public record BindingActivated(
        String bindingId,
        String instanceId) {
}
~~~

A listener can perform auxiliary work:

~~~java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.stereotype.Component;

@Component
public class BindingMetricsListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onBindingActivated(BindingActivated event) {
        // Update metrics or emit non-critical internal signals.
    }
}
~~~

By default, Spring event listeners are invoked on the publishing thread via the default multicaster. If a listener runs slowly, it can extend the transaction or request response time. You can configure an executor or use **@Async** for auxiliary work, but that does not turn an event into a durable message.

Application events are suitable for activities such as:

- Updating metrics, caches, or rebuildable read models.
- Writing business logs or emitting signals within the same process.
- Cleaning up in-memory state after state has been persisted.
- Notifying other components in the application that a change occurred.
- Triggering a best-effort task where losing the event does not corrupt business state.

Never rely solely on a plain `ApplicationEvent` as the only guarantee that a provider task was recorded and will execute after a restart.

## 4. Why `@Async` Does Not Create a Durable Queue

**@Async** allows a method to execute on another executor instead of the caller thread. This can let an HTTP request return sooner, yet a standard executor is purely an in-process execution mechanism.

Example:

~~~java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
public class ProviderEventListener {

    @Async
    public void handle(InstanceProvisionRequested event) {
        // Execute processing on the current process executor.
    }
}
~~~

If the process stops before the executor finishes, tasks sitting in the in-memory queue can be lost. When the application runs multiple replicas, each replica also has its own executor; an event published on replica A is not automatically routed to replica B's executor.

Distinguish clearly:

| Mechanism | What it provides | What it does not guarantee on its own |
|---|---|---|
| `@Async` | Runs a method on an executor | Persisting jobs across restarts |
| `ThreadPoolTaskExecutor` | Manages threads and in-process queues | Recovering queues after a process crash |
| `ApplicationEventPublisher` | Broadcasts events inside the application context | Network delivery or event persistence |
| `@TransactionalEventListener` | Binds a listener to a transaction phase | Atomic durable delivery if the process crashes right after commit |
| Scheduled task | Runs jobs on a schedule | Tracking individual OSB operations without a state store |

You can use `@Async` for non-critical tasks if losing an event is acceptable and results can be reconstructed. For provision/update/deprovision, persist the operation and work item in a durable store before returning `202`.

## 5. Reactor `Mono` and `Flux` Are Not a Durable Task Store Either

Spring WebFlux and SCOSB use Reactor to represent asynchronous processing. **Mono** describes at most one result; **Flux** describes a stream of results. They compose non-blocking I/O and control execution flow while the application is running.

Example:

~~~java
Mono<ProviderResult> result =
        providerClient.createDatabase(command)
                .timeout(providerTimeout)
                .retryWhen(retryPolicy);
~~~

The publisher above describes how to perform the provider call. It does not persist the command, operation state, or checkpoints to a database. If the process stops while the subscription is running, that subscription does not automatically restart after the broker is redeployed.

A **Sinks.Many** or in-memory queue likewise holds data only in process memory. It is useful for fan-out or runtime coordination, but it does not replace a database, durable message broker, or workflow engine.

Reactor can be used inside a worker to execute a durable task. The boundary is: before starting any side effect, the task and operation must be durably persisted; only then does the worker create a subscription to execute it. If the worker stops, another worker picks up the unfinished task and resumes using checkpoints and idempotency policies.

## 6. Where Does the OSB API Require Durability?

The OSB API permits brokers to process synchronously or asynchronously. When an operation finishes quickly, the broker can return a success response immediately. When an operation must run in the background and the platform accepts asynchronous operations, the broker returns **202 Accepted** along with an operation identifier per the endpoint contract.

Provision flow example:

~~~http
PUT /v2/service_instances/instance-100?accepts_incomplete=true
Content-Type: application/json
~~~

Illustrative response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
~~~

~~~json
{
  "operation": "provision-op-100"
}
~~~

The platform continues polling:

~~~http
GET /v2/service_instances/instance-100/last_operation?operation=provision-op-100
~~~

The broker returns the persisted state:

~~~json
{
  "state": "in progress",
  "description": "Creating database resources"
}
~~~

When the worker finishes, the operation is saved in its terminal state and subsequent polls return **succeeded** or **failed**.

Key takeaway: a broker must never return `202` before having both a durable operation record and a reliable way for a worker to receive the work. Publishing only an `ApplicationEvent` and returning `202` means a crash between those two steps leaves the platform polling an operation that will never execute.

## 7. Architecture Pattern: Request, Outbox, Queue, and Worker

A common architecture combines a database transaction, a **transactional outbox**, a durable message broker, and a worker:

~~~mermaid
flowchart TD
    P["OSB platform request"] --> H["SCOSB service handler"]
    H --> V["Validate and authorize"]
    V --> T["Database transaction"]
    T --> I["Service instance / operation"]
    T --> O["Outbox event"]
    T --> C["Commit"]
    C --> R["Return 202 + operation ID"]
    O --> X["Outbox publisher"]
    X --> Q["Durable message queue"]
    Q --> W["Background worker"]
    W --> D["Provider adapter"]
    D --> E["Cloud / Kubernetes provider"]
    E --> W
    W --> S["Persist operation and instance state"]
    L["Platform polling"] --> G["getLastOperation()"]
    G --> S
~~~

Each component has a distinct responsibility:

- **SCOSB service handler:** receives OSB requests, validates input, and calls the application service.
- **Database transaction:** atomically creates the operation, updates instance state, and inserts the outbox event.
- **Outbox publisher:** delivers committed events to the durable queue.
- **Durable queue:** retains messages while workers are temporarily unavailable, according to the system's durability configuration.
- **Worker:** claims operations, invokes the provider, and persists checkpoints/outcomes.
- **Provider adapter:** translates business commands into concrete API calls to the cloud or Kubernetes.
- **`getLastOperation()`:** reads the operation store to report status to the platform.

A durable queue does not eliminate the need to persist operations in a database. The queue coordinates work delivery; the database is the business source of truth for querying instances, operations, and outcomes. Even after a queue message has been processed, the broker still needs the operation record to answer continued platform polling.

## 8. The Transactional Outbox Closes the Commit/Publish Gap

A common mistake is writing the operation to the database and publishing a queue message in two independent steps:

1. The database commit succeeds.
2. The broker process crashes before sending the message.

As a result, the operation exists yet no worker ever receives the job.

Reversing the order is also broken:

1. The message is published.
2. The database transaction rolls back.
3. A worker receives the message but finds no valid operation.

A transactional outbox stores both the operation and the event within the same database transaction. A separate publisher reads unpublished events and forwards them to the queue.

Simplified schema example:

~~~sql
CREATE TABLE broker_operation (
    operation_id VARCHAR(128) PRIMARY KEY,
    instance_id VARCHAR(128) NOT NULL,
    operation_type VARCHAR(32) NOT NULL,
    state VARCHAR(32) NOT NULL,
    request_fingerprint VARCHAR(128),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE broker_outbox (
    event_id VARCHAR(128) PRIMARY KEY,
    operation_id VARCHAR(128) NOT NULL
        REFERENCES broker_operation(operation_id),
    event_type VARCHAR(128) NOT NULL,
    payload JSONB NOT NULL,
    publish_state VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    attempt_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
~~~

Inside the same transaction:

~~~java
@Transactional
public OperationAccepted acceptProvision(ProvisionCommand command) {
    ServiceInstance instance = instanceRepository.createProvisioning(command);
    Operation operation = operationRepository.createQueued(
            instance.instanceId(), "PROVISION");

    outboxRepository.insert(
            OutboxEvent.provisionRequested(operation.operationId()));

    return new OperationAccepted(instance.instanceId(), operation.operationId());
}
~~~

This snippet illustrates the transaction boundary. Queue publishing does not occur directly inside this transaction. After commit, the publisher forwards the outbox event.

The publisher can read in batches, send messages, and mark them `PUBLISHED`. If the publisher crashes after the queue accepted the message but before updating the outbox status, the event may be sent again. Thus, an outbox generally provides at-least-once delivery; consumers must be idempotent.

## 9. Workers Must Have Checkpoints and a State Machine

A worker should not simply pull a message and run a long block of code without recording progress. Providers may return their own operation IDs, time out, or require polling. The broker must record intermediate steps so work can resume after restarts.

An example internal state machine:

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> CLAIMED: Worker claims
    CLAIMED --> IN_PROGRESS: Start provider action
    IN_PROGRESS --> WAITING_PROVIDER: Provider returns operation ID
    WAITING_PROVIDER --> IN_PROGRESS: Provider still processing
    IN_PROGRESS --> SUCCEEDED: Provider result committed
    IN_PROGRESS --> FAILED: Terminal error
    WAITING_PROVIDER --> RECONCILIATION_REQUIRED: Provider outcome uncertain
    RECONCILIATION_REQUIRED --> IN_PROGRESS: Reconcile and resume
    RECONCILIATION_REQUIRED --> SUCCEEDED: Provider confirms success
    RECONCILIATION_REQUIRED --> FAILED: Confirmed terminal failure
~~~

Each state transition needs clear preconditions:

- `QUEUED` can only be claimed by a valid worker.
- `CLAIMED` must record the worker/lease and expiration timestamp.
- `IN_PROGRESS` is persisted before or after side effects according to designed checkpoints.
- `WAITING_PROVIDER` persists the provider operation ID so any worker can continue polling.
- `SUCCEEDED` is recorded only after both provider and broker have committed required data.
- `FAILED` is used only when a terminal error is confirmed; ambiguous timeouts may require reconciliation.

When a worker picks up a task after a lease expires, it must read the current operation and provider state before performing side effects. Never assume that because the previous worker died, the provider did not execute the command.

## 10. Using `ApplicationEvent` in the Right Place in the Architecture

`ApplicationEvent` remains valuable within a durable task architecture. For example, after a worker updates an operation to `SUCCEEDED`, the broker can emit an internal event to refresh a cache or update metrics.

~~~mermaid
flowchart TD
    A["Worker receives durable task"] --> B["Provider operation"]
    B --> C["Commit operation = SUCCEEDED"]
    C --> D["Publish local Spring event"]
    D --> E["Refresh cache"]
    D --> F["Update metrics"]
    D --> G["Notify in-process observer"]
~~~

In this flow, the success state is committed before publishing the local event. If the event is lost due to a process crash, caches or metrics can be rebuilt from the database. Auxiliary tasks do not govern the outcome of provisioning.

You can use **@TransactionalEventListener(phase = AFTER_COMMIT)** so the listener runs only after the transaction commits. Still, the listener runs in-process; the process can crash right after commit and before the listener finishes. If the listener's action requires guaranteed delivery, write an outbox event inside the transaction rather than relying solely on `AFTER_COMMIT`.

Practical guidelines:

- Best-effort, rebuildable events: use Spring `ApplicationEvent`.
- Work that must execute after restarts: use durable tasks/outbox/queues.
- Business state changes: persist to the database inside a transaction.
- Provider-dependent tasks: execute inside a worker with retries and idempotency.
- Post-commit internal notifications: use application events if losing the event does not corrupt business logic.

## 11. Combining Reactor Inside a Durable Worker

Reactor fits well for performing non-blocking I/O inside a worker. For instance, a worker can read the operation, acquire credentials, call the provider, and persist the outcome using a `Mono` chain.

~~~java
public Mono<Void> executeProvision(String operationId) {
    return operationRepository.findById(operationId)
            .switchIfEmpty(Mono.error(
                    new OperationNotFoundException(operationId)))
            .flatMap(operation -> operationRepository.claim(operation)
                    .thenReturn(operation))
            .flatMap(operation -> providerCredentialProvider
                    .acquire(operation.providerTarget())
                    .flatMap(session -> providerClient.provision(
                            operation.command(), session)))
            .flatMap(providerResult ->
                    persistProvisionResult(operationId, providerResult))
            .then();
}
~~~

This is architectural pseudocode. A real implementation must handle leases, versions, provider operation IDs, timeouts, and error classification. If the worker uses a reactive pipeline, the subscription must be triggered by the worker runtime after receiving the message; never create a detached subscription inside a request handler and expect it to survive restarts.

Reactor rules of thumb:

- Never call `block()` on the WebFlux event loop.
- Never use `publishOn`/`subscribeOn` as a substitute for persisting durable work.
- Never call `subscribe()` in a request handler for fire-and-forget work.
- Keep errors inside the pipeline so the worker can update operation status.
- Bound concurrency and prefetch so providers are not overwhelmed.
- Apply per-call timeouts and an overall operation deadline.
- If calling blocking APIs, isolate them on `boundedElastic` or use a suitable non-blocking client.

## 12. Retries, Idempotency, and At-Least-Once Delivery

Durable queues and outboxes can deliver the same message multiple times. A worker can crash after the provider executed the side effect but before the broker marked the operation succeeded. Therefore, never assume a message is processed strictly once.

Workers need idempotency at both layers:

1. **Broker-level idempotency:** the same operation ID must not create a new business operation or overwrite a different result.
2. **Provider-level idempotency:** if the provider supports idempotency keys, send the operation ID or a stable key so the provider recognizes repeated requests.

If the provider does not support idempotency keys, the broker must query resources by marker/metadata or provider operation ID before resending a creation command. A retry after a timeout must determine what the provider already did rather than blindly sending another create request.

Retry policies should distinguish:

| Failure | Handling |
|---|---|
| Provider throttling | Backoff with jitter, honor `Retry-After` |
| Network timeout, ambiguous outcome | Query provider operation/resource before retrying |
| Expired token | Refresh credentials then retry if side effect is safe |
| Permission denied | Stop automatic retries and raise policy alert |
| Invalid parameter | Mark terminal failure |
| Transient provider 5xx | Bounded retry if the operation is idempotent |
| Resource conflict | Read current state and reconcile |

Never retry indefinitely. Once the retry budget is exhausted, transition the operation to `FAILED` or `RECONCILIATION_REQUIRED` depending on outcome certainty and operational procedures.

## 13. Transaction Boundaries and Sagas

The broker database and external providers usually do not participate in a single ACID transaction. Never hold a database transaction open while calling a cloud API for minutes. Doing so holds locks too long, causes contention, and cannot roll back external side effects anyway.

Use short transactions to record intent and operations, then execute provider calls outside transactions. Once the provider responds, open a new transaction to persist external resource mappings, instance state, and operation results.

~~~mermaid
sequenceDiagram
    participant API as Broker handler
    participant DB as Broker database
    participant Q as Durable queue
    participant W as Worker
    participant P as Provider

    API->>DB: Transaction: instance + operation + outbox
    DB-->>API: Commit
    API-->>API: Return 202
    Q->>W: Deliver operation
    W->>P: Create external resource
    P-->>W: Resource ID / provider operation ID
    W->>DB: Transaction: mapping + operation result + instance state
    DB-->>W: Commit
~~~

If a workflow involves multiple side effects — such as creating a database, configuring a network policy, and creating a backup schedule — a saga can be used. Each step tracks its state and may define a compensating action:

- Creating the database succeeds.
- Creating the network policy fails.
- The broker retries the network policy step.
- If unrecoverable, the broker may execute a compensating action to delete the database per policy.
- The operation ends in a state reflecting the actual outcome.

Compensation is not an ACID rollback. A resource created and then deleted can still leave behind logs, billing charges, or audit records. Therefore, every step requires idempotency and explicit state.

## 14. Post-Restart Recovery and Competing Workers

When a broker restarts, new workers need to discover unfinished operations. Query operations in `QUEUED`, `IN_PROGRESS`, or `WAITING_PROVIDER` whose leases have expired.

A claiming strategy:

1. Worker reads a batch of eligible operations.
2. Executes a conditional update to transition `QUEUED` to `CLAIMED` or extend the lease.
3. Only the worker that claimed successfully executes side effects.
4. Every update checks a version/fencing token.
5. An old worker cannot overwrite results after its lease expires.
6. The new worker inspects provider state before resuming an interrupted operation.

Where supported by the database, use row locking or `SELECT ... FOR UPDATE SKIP LOCKED` so multiple workers pick up distinct operations. If using a distributed queue, the broker must still handle duplicate delivery and lease/visibility timeouts.

Never hold a database lock across a provider call. Use time-bounded leases with heartbeats or checkpoints; provider calls can outlive a lease, requiring renewal or fencing to prevent old and new workers from acting concurrently.

## 15. Distinguishing Event History from Current State

Some brokers need more detailed auditing than current state alone. You can store an append-only event history:

| Event | Meaning |
|---|---|
| `ProvisionRequested` | Platform requested instance creation |
| `ProvisionAccepted` | Broker accepted and created operation |
| `ProviderCreateStarted` | Worker started calling provider |
| `ProviderOperationPending` | Provider returned an in-progress operation ID |
| `ProviderResourceCreated` | Provider confirmed the resource |
| `InstanceReady` | Broker persisted instance as ready |
| `ProvisionFailed` | Operation ended in failure |

Event history supports auditing and analysis, while operation and instance tables store current state. Do not treat an event log as the sole source of truth without designing replay, ordering, schema evolution, and duplicate handling.

When events are emitted from multiple replicas, include an event ID, aggregate ID, sequence/version, and timestamp. Consumers must handle duplicates; if ordering matters, validate sequence numbers before applying events. Event payloads should not contain credentials or secrets.

## 16. Backpressure and Worker Load Limits

A durable queue can accumulate messages when a provider slows down or workers lack resources. If a worker pulls too many messages at once, the broker can open excessive connections, exceed provider quotas, or exhaust threads.

Bound the following:

- Concurrent operations claimed by a worker.
- Concurrent provider calls per provider account.
- Concurrent operations per tenant or plan.
- Queue prefetch and batch sizes.
- Maximum duration per provider call step.
- Retry count and total retry budget.
- Outbox publishing rate.

Reactor can limit concurrency within a pipeline, but those limits must align with queue consumers and provider quotas. For example, `flatMap` with bounded concurrency limits concurrent inner publishers within one subscription; it does not replace a distributed rate limiter across multiple replicas.

## 17. Observability for Durable Operations

An in-process event flow can be traced via logs and spans, while a durable workflow needs identifiers spanning multiple processes and retries.

Each operation should track:

- Stable operation ID.
- Service instance ID and operation type.
- Correlation ID or trace context propagated through messages.
- Appropriately masked tenant reference.
- Attempt count, worker ID, and lease expiry.
- Provider operation ID.
- Current state, start timestamp, and last-updated timestamp.
- Normalized error code and final outcome.

Useful metrics:

| Metric | Meaning |
|---|---|
| `broker_operations_queued` | Count of queued operations |
| `broker_operations_in_progress` | Count of active operations |
| `broker_operation_duration_seconds` | Operation completion duration |
| `broker_operation_retry_total` | Total retry attempts |
| `broker_outbox_pending` | Count of unpublished outbox events |
| `broker_queue_oldest_message_age_seconds` | Age of oldest queued message |
| `broker_provider_request_failures_total` | Provider failures by category |
| `broker_operation_reconciliation_total` | Operations requiring reconciliation |

Never log tokens, passwords, sensitive raw parameters, or full request bodies. Use operation IDs and correlation IDs to look up related logs.

## 18. Testing the Boundary Between Event Flows and Durable Tasks

Tests should verify that both mechanisms behave according to their roles.

| Scenario | Expected result |
|---|---|
| Application event published | Internal listener receives the event as configured |
| Listener runs `@Async` | Request does not wait on listener, yet queue is not treated as durable |
| Transaction rolls back | `AFTER_COMMIT` listener does not run |
| Process crashes after DB commit before publish | Outbox publisher still finds the `PENDING` event |
| Queue delivers the same message twice | Worker does not duplicate side effects |
| Worker crashes after provider success | New worker reconciles using provider operation/resource ID |
| Broker restarts while operation is `IN_PROGRESS` | Operation can still be resumed |
| Provider returns operation ID | Broker persists ID and worker continues tracking |
| Platform polling | `getLastOperation` reads persisted state without re-running provider |
| Retries exceed budget | Operation transitions to failure or reconciliation state |
| Multiple competing workers | Only the worker holding a valid claim executes side effects |
| Queue backlog grows | Concurrency and rate limits keep load bounded |

You can test the transactional outbox against a real database using Testcontainers, and test the message broker using its container or system test fixture. Mocking the publisher only verifies that code calls the publisher; it does not prove that database transactions and queue delivery coordinate reliably.

## 19. Mechanism Selection Process

When adding a processing flow to the broker, ask yourself:

1. If the process stops immediately after receiving the request, is it acceptable to lose the work?
2. Do the platform or operators need visibility into progress and final outcome?
3. Does the work call a provider or create external side effects?
4. Does it need retries after timeouts or recovery after restarts?
5. Might multiple replicas process work concurrently?
6. Are operation auditing and duplicate request detection required?

If the answer to losing work, tracking state, side effects, or recovery is yes, use a durable operation. `ApplicationEvent` can be used additionally for post-commit internal notifications, but it does not replace the operation store and queue.

Quick reference:

| Need | Appropriate mechanism |
|---|---|
| Internal notification within the same process | Spring `ApplicationEvent` |
| Non-blocking I/O inside a request/worker | Reactor `Mono`/`Flux` |
| Running a method on an in-process executor | `@Async` / `TaskExecutor` |
| Persisting business requests across restarts | Database operation store |
| Synchronizing DB commits with event publishing | Transactional outbox |
| Handing off work across multiple processes | Durable message broker |
| Coordinating multi-step work with checkpoints/compensation | Durable workflow or saga |
| Platform querying OSB operation status | `last_operation` reading the operation store |

## 20. Implementation Checklist for a Service Broker

Before deploying a provision/update/deprovision task to production, verify:

- Commands and operations carry stable identifiers.
- Operations are persisted before the broker returns `202`.
- Instance state and operation state are updated within appropriate transactions.
- Outbox events are written in the same transaction when work must be published to a queue.
- Publishers and workers handle duplicate deliveries.
- Workers implement claim/lease, checkpoints, and concurrency limits.
- Provider calls have timeouts, retry budgets, and idempotency.
- Provider operation IDs are persisted for polling or reconciliation.
- Operations can recover after a broker restart.
- `getLastOperation` only reads state and returns the exact operation the platform requested.
- Spring `ApplicationEvent` is used only for suitable internal events.
- `@Async`, executors, and Reactor are not mistaken for durable queues.
- Secrets never appear in event payloads, logs, or traces.
- Metrics track queue backlog, operation duration, retries, and provider errors.
- Integration tests cover transaction/outbox/worker behavior and crash scenarios.

## Conclusion

In-application Spring event flows and durable tasks solve two different problems. **ApplicationEvent**, **@Async**, and **Reactor Mono/Flux** coordinate runtime execution, but they do not persist work across restarts on their own. For OSB API operations with side effects such as provision, update, bind, or deprovision, the broker must persist operations durably and use a transactional outbox to hand work off to a durable queue and workers equipped with checkpoints, idempotency, and recovery. After state is committed, application events can notify internal components such as caches or metrics. Maintaining this boundary lets a broker leverage Spring's reactive model while keeping infrastructure work reliably tracked and recoverable.

## References

- [Spring Framework — Application Events and Listeners](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html) — event publication and listeners in the application context.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html) — `TaskExecutor`, `@Async`, and scheduling.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html) — `TransactionalEventListener` and transaction phases.
- [Project Reactor Reference Guide](https://projectreactor.io/docs/core/release/reference/) — `Mono`, `Flux`, `Sinks`, schedulers, and backpressure.
- [Open Service Broker API Specification](https://github.com/openservicebrokerapi/servicebroker/blob/master/spec.md) — provision, update, deprovision, and `last_operation`.
- [Spring Cloud Open Service Broker Reference Documentation](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/reference/) — service abstractions and operation handling in SCOSB.
- [Transactional Outbox pattern](https://microservices.io/patterns/data/transactional-outbox.html) — writing business data and events within the same transaction.
