# Operation Journal, Transactional Outbox, and Preventing Lost Tasks

A service broker often has to coordinate multiple systems within a single lifecycle action. When the platform requests provisioning, the broker may need to save the service instance, record the operation, dispatch work to a worker, call the provider's API, and then update state so the platform can query it via `last_operation`. These steps do not live inside a single database transaction. If the process stops right between two steps, the broker may have recorded the request without sending the job, or sent the job without saving the outcome.

An operation journal and transactional outbox/inbox solve this problem. The operation journal stores the state and history of actions. The outbox writes the event to be sent in the same transaction as the business data change. A publisher forwards events from the outbox to a queue or message broker. An inbox on the consumer side identifies already-processed messages so redeliveries do not produce duplicate side effects.

In a Spring Cloud service broker, these patterns help the broker accept OSB requests durably, return asynchronous responses when appropriate, recover after restarts, and handle retries safely. This lesson focuses on data design, transaction boundaries, relays, workers, idempotency, observability, and failure recovery.

## 1. Why are an operation journal and outbox needed?

Suppose the platform sends a request to create a PostgreSQL service instance. The broker needs to perform these steps:

1. Save the service instance in the `PROVISIONING` state.
2. Create an operation so the platform can track it.
3. Send a job to a worker.
4. The worker calls the provider to create the database.
5. Save the provider resource ID and new state.
6. Return the outcome via the `last_operation` endpoint.

If the broker simply saves the instance and calls the queue separately, the database transaction could commit successfully while sending the message fails. The instance gets stuck in `PROVISIONING` with no worker continuing it.

The reverse scenario can also occur: the broker sends the message successfully, while the transaction saving the instance rolls back. The worker receives a job with no corresponding business record.

Another failure occurs when the broker saves the operation and returns HTTP 202 before the job is durably recorded. If the process stops after the response, the platform keeps polling while no worker processes the action.

The transactional outbox closes the gap between writing to the database and sending a message by storing the event to emit inside the same transaction as the business change. The operation journal holds state so both workers and the `last_operation` endpoint see a single source of truth.

~~~mermaid
flowchart LR
    P[Platform] --> H[OSB Handler]
    H --> T[Database transaction]
    T --> I[(Service instance)]
    T --> O[(Operation journal)]
    T --> X[(Outbox)]
    X --> R[Outbox relay]
    R --> Q[Message queue]
    Q --> W[Background worker]
    W --> V[Provider API]
    W --> I
    W --> O
    P --> L[Last operation]
    L --> O
~~~

Each component has a distinct role:

- Service instance stores the state and identifiers of the broker-managed resource.
- Operation journal stores each provision, update, or deprovision action.
- Outbox stores events to be delivered to background processing.
- Relay moves events from the database to the queue.
- Worker performs business work and updates state.
- Inbox or an idempotency table on the consumer records already-processed messages.

## 2. Distinguishing operation journal, outbox, and inbox

These three concepts are related but do not replace each other.

| Component | Question it answers | Typical data |
|---|---|---|
| Operation journal | What state is the lifecycle action in and what steps has it gone through? | Operation ID, instance ID, action type, state, error, timestamps |
| Outbox | Which events have been committed and need to be sent to consumers? | Event ID, aggregate ID, event type, payload, publish state |
| Inbox | Which messages has the consumer already received and processed? | Consumer name, event ID, processed timestamp |
| Service instance | What state and mapping does the service resource currently have? | Instance ID, service/plan ID, tenant, provider resource ID |

The operation journal is business data. The outbox is a reliable event publishing mechanism. The inbox supports handling duplicate messages at the consumer.

One operation can generate multiple outbox events, such as `OperationAccepted`, `ProviderResourceCreated`, and `OperationCompleted`. An outbox event may be resent multiple times; the consumer uses the inbox or an idempotency key so it does not apply duplicate side effects.

Do not use the outbox table as the sole place to expose operation status to the platform. The outbox is usually cleaned up after publishing and does not necessarily keep full business history.

## 3. Operation journal for a service broker

An OSB action should have its own identifier and link to the service instance. For example, a provision operation can store:

| Field | Purpose |
|---|---|
| operation_id | Action ID the broker uses for tracking |
| service_instance_id | Target instance of the action |
| operation_type | PROVISION, UPDATE, or DEPROVISION |
| state | Current state |
| description | Safe description to return via `last_operation` |
| request_fingerprint | Request fingerprint to detect retries |
| target_plan_id | Target plan if an update |
| provider_operation_id | Provider task ID if available |
| attempt_count | Number of processing attempts |
| created_at | Time request was received |
| started_at | Time processing started |
| completed_at | Time processing finished |
| last_error_code | Normalized error code |

Example SQL schema:

~~~sql
CREATE TABLE broker_operation (
    operation_id VARCHAR(255) PRIMARY KEY,
    service_instance_id VARCHAR(255) NOT NULL,
    operation_type VARCHAR(40) NOT NULL,
    state VARCHAR(40) NOT NULL,
    description VARCHAR(500),
    request_fingerprint VARCHAR(128),
    target_plan_id VARCHAR(255),
    provider_operation_id VARCHAR(512),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    last_error_code VARCHAR(100),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE INDEX idx_operation_instance_created
    ON broker_operation(service_instance_id, created_at);
CREATE INDEX idx_operation_state_created
    ON broker_operation(state, created_at);
~~~

An instance can have many operations over time. Therefore, never use `service_instance_id` as the primary key of the operation journal. You need a dedicated `operation_id` to distinguish multiple updates or sequential actions on the same instance.

If policy requires only one resource-modifying action running per instance at a time, add a constraint or locking mechanism so only one operation in active states exists for an instance at any moment.

## 4. State transition history

A single `state` column only shows the current state. When investigating incidents, operators often need to know which steps the action went through, when, which worker processed it, and why it failed.

You can add `operation_event` to store history:

~~~sql
CREATE TABLE operation_event (
    event_id VARCHAR(255) PRIMARY KEY,
    operation_id VARCHAR(255) NOT NULL,
    previous_state VARCHAR(40),
    next_state VARCHAR(40) NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    details JSON,
    occurred_at TIMESTAMP NOT NULL,
    FOREIGN KEY (operation_id)
        REFERENCES broker_operation(operation_id)
);

CREATE INDEX idx_operation_event_time
    ON operation_event(operation_id, occurred_at);
~~~

Example history of a provision run:

| Timestamp | Event | State |
|---|---|---|
| 10:00:00 | Request accepted | ACCEPTED |
| 10:00:01 | Job enqueued | QUEUED |
| 10:00:03 | Worker claimed | RUNNING |
| 10:00:08 | Provider create submitted | WAITING_PROVIDER |
| 10:01:12 | Provider resource ready | SUCCEEDED |

This history helps answer whether the request was accepted, whether the job was dispatched, whether a worker started, and whether the provider created the resource.

The operation journal and event history should be updated in a consistent transaction. Updating state without saving an event, or writing an event without changing state, makes data hard to interpret. You can use a single transition service to validate current state, write the new state, and append the event in the same transaction.

Do not put passwords, tokens, private keys, connection strings with credentials, or sensitive payloads into event details. Operation history is typically accessible to more operational tools than a secret store.

## 5. How does the outbox close the transaction gap?

A database transaction usually cannot span both the broker's database and an external message broker. If the broker executes:

~~~text
BEGIN DATABASE TRANSACTION
  INSERT service_instance
  INSERT broker_operation
COMMIT

SEND MESSAGE TO QUEUE
~~~

then the process can stop after `COMMIT` but before `SEND MESSAGE`. Data is saved, but the message was never sent.

If you reverse the order:

~~~text
SEND MESSAGE TO QUEUE

BEGIN DATABASE TRANSACTION
  INSERT service_instance
  INSERT broker_operation
COMMIT
~~~

then the message could be processed by a consumer while the database transaction fails.

The transactional outbox places the message to be sent into a table in the same database. The business records and outbox event are committed or rolled back together:

~~~text
BEGIN DATABASE TRANSACTION
  INSERT service_instance
  INSERT broker_operation
  INSERT outbox_event
COMMIT
~~~

After commit, the relay reads the outbox and sends the message. If the transaction rolls back, neither business data nor the event exists. If commit succeeds, the event is durably persisted so the relay can resend it after a restart.

This is a critical guarantee: the broker never loses track of pending work between writing to the database and sending the message.

## 6. Outbox table design

A basic outbox table may include:

~~~sql
CREATE TABLE outbox_event (
    event_id VARCHAR(255) PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(255) NOT NULL,
    event_type VARCHAR(150) NOT NULL,
    payload JSON NOT NULL,
    created_at TIMESTAMP NOT NULL,
    published_at TIMESTAMP,
    publish_attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP,
    last_error_code VARCHAR(100)
);

CREATE INDEX idx_outbox_pending
    ON outbox_event(published_at, next_attempt_at, created_at);
~~~

Field meanings:

- `event_id` is a unique ID preserved across all redeliveries.
- `aggregate_type` indicates which data type the event belongs to, e.g., `ServiceInstance` or `BrokerOperation`.
- `aggregate_id` is usually the instance ID or operation ID.
- `event_type` identifies the job type, e.g., `ProvisionRequested`.
- `payload` holds the minimal data needed by the consumer to execute the work.
- `published_at` indicates whether the relay recorded a successful send.
- `publish_attempts` and `next_attempt_at` support retries with backoff.
- `last_error_code` stores a normalized error code, never secret info.

The payload should contain reference identifiers and data required by the worker, such as operation ID, instance ID, and action type. The worker can load the latest business data from the database by ID. This avoids putting a large or sensitive copy of the entire request into the message.

If the payload must store a request snapshot, canonicalize it, bound its size, and strip secrets. The broker can store secret references rather than secret values.

## 7. Writing operation and outbox in the same transaction

When the platform sends provision, the handler validates the request and prepares the operation. Within one database transaction, the broker creates the instance, operation, and outbox event.

Java example using Spring:

~~~java
@Service
public class ProvisionAcceptanceService {

    private final ServiceInstanceRepository instances;
    private final OperationRepository operations;
    private final OutboxRepository outbox;

    public ProvisionAcceptanceService(
            ServiceInstanceRepository instances,
            OperationRepository operations,
            OutboxRepository outbox) {
        this.instances = instances;
        this.operations = operations;
        this.outbox = outbox;
    }

    @Transactional
    public AcceptedOperation accept(ProvisionCommand command) {
        var instance = ServiceInstanceEntity.provisioning(command);
        instances.save(instance);

        var operation = BrokerOperation.accepted(
                command.serviceInstanceId(),
                "PROVISION");
        operations.save(operation);

        var event = OutboxEvent.provisionRequested(
                operation.getOperationId(),
                command.serviceInstanceId());
        outbox.save(event);

        return new AcceptedOperation(
                operation.getOperationId());
    }
}
~~~

The factory methods in the example represent application constructors or mappers. The key point is that all three writes reside inside the same Spring-managed transaction.

After the method commits successfully, the handler can convert the operation ID into an OSB 202 response if the request permits asynchronous operations. If the commit fails, never return 202 because the broker has not persisted a recoverable request.

Do not call the provider API or publish directly to the queue inside this transaction. Calling external systems while holding a transaction can prolong database locks and still fails to create an atomic distributed transaction.

## 8. Outbox relay forwarding events to the queue

The relay is a process that reads unpublished events and sends them to the message broker. The relay can run periodically or continuously.

A basic cycle:

1. Fetch a batch of unpublished events whose retry time has arrived.
2. Claim events to avoid multiple relays processing them simultaneously.
3. Send messages to the queue.
4. Once the message broker acknowledges receipt, mark the events published.
5. If sending fails, increment the attempt count and schedule a retry.
6. Proceed with the next batch.

~~~mermaid
sequenceDiagram
    participant DB as Outbox Database
    participant R as Relay
    participant Q as Message Queue
    R->>DB: Claim pending events
    DB-->>R: Event batch
    R->>Q: Publish event
    Q-->>R: Broker acknowledgment
    R->>DB: Mark published
~~~

Pay attention to the failure window between publishing and marking published. If the queue received the message but the relay crashes before updating the database, the event is still considered pending. The relay will resend it after restarting. Therefore, an outbox relay generally provides **at-least-once** delivery, not exactly-once.

Consumers must handle duplicate messages safely. Do not try to eliminate all duplicates solely via the outbox `published` state, because you cannot atomically commit database state and queue acknowledgment when the two systems do not share a transaction.

## 9. Claiming events safely with multiple relays

In a multi-replica environment, multiple relays can read the outbox concurrently. If all select the same pending row before it is updated, an event can be published multiple times nearly simultaneously.

You can use row locking and `SKIP LOCKED` on PostgreSQL so each relay claims its own batch:

~~~sql
BEGIN;

WITH picked AS (
    SELECT event_id
    FROM outbox_event
    WHERE published_at IS NULL
      AND (next_attempt_at IS NULL
           OR next_attempt_at <= CURRENT_TIMESTAMP)
    ORDER BY created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 100
)
UPDATE outbox_event o
SET publish_attempts = publish_attempts + 1
FROM picked
WHERE o.event_id = picked.event_id
RETURNING o.*;

COMMIT;
~~~

This is a simple claim example. In production, use a lease or a `CLAIMED` state with owner and expiration. If a relay dies after claiming but before publishing, the event must automatically return to a claimable state when the lease expires.

Do not hold a transaction and row lock while making the network call to the queue. Claim briefly, commit, publish outside the transaction, and then update the result in a separate transaction. When updating, check the lease owner or fencing token so a stale relay cannot overwrite results from a new relay that took over.

Another design uses `claimed_until`, `claimed_by`, and `claim_token` columns. `claim_token` increments or changes on each claim; the final update succeeds only if the token still matches.

## 10. Inbox helps consumers handle duplicate messages

A queue can deliver the same message multiple times when a consumer finishes processing without acking, or when the ack is lost. The inbox stores already-processed event IDs so consumers detect duplicates.

Schema example:

~~~sql
CREATE TABLE inbox_message (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(255) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The consumer inserts into the inbox and updates business data in the same transaction:

~~~java
@Transactional
public void handle(ProvisionRequested event) {
    boolean firstDelivery = inboxRepository
            .insertIfAbsent("provision-worker", event.eventId());

    if (!firstDelivery) {
        return;
    }

    operationService.markQueuedForExecution(event.operationId());
    jobRepository.createWorkItem(event.operationId());
}
~~~

`insertIfAbsent` must be implemented with an atomic conflict-handling statement, such as `INSERT ... ON CONFLICT DO NOTHING` in PostgreSQL. Do not run `SELECT` first and `INSERT` afterward, because two concurrent consumers can both see it as absent.

If business processing and inbox insertion share a transaction, when the transaction rolls back both roll back together. When the queue redelivers, the consumer can retry. When the transaction commits, the event ID is recorded and subsequent deliveries are skipped.

If a consumer must call a provider API directly, the inbox does not automatically guarantee the provider call executes only once. External side effects require idempotency keys, provider operation IDs, or a separate state machine. The inbox only prevents repeating processing inside the consumer's database transaction.

## 11. Outbox and inbox do not create system-wide exactly-once

A system may combine an outbox, queue acknowledgments, and an inbox, yet still cannot assume the entire chain `database -> queue -> provider` is a single exactly-once transaction.

For example, a worker calls the provider to create a database successfully and then stops before committing the result to the broker database. The queue redelivers the message. If the worker calls create again without idempotency, the provider may create a second database.

Multiple mechanisms must be combined:

- Outbox so events are not lost after committing business data.
- At-least-once delivery so events are eventually retried.
- Inbox to skip already-processed messages inside consumer transactions.
- Idempotency keys so the provider recognizes duplicate requests.
- Provider lookup or tags for reconciliation when it is unclear whether a previous call succeeded.
- Operation state machine to allow only valid transitions.
- Reconciliation to detect drift between broker and provider.

The practical goal is usually **effectively-once**: messages may be delivered multiple times, but side effects are controlled so the business outcome is recorded only once per operation identity.

## 12. Worker claiming and executing an operation

After a consumer receives an event, the worker needs to claim the operation so only one worker processes it at a time. You can store the `RUNNING` state, worker ID, lease expiration, and attempt count.

Example:

~~~sql
UPDATE broker_operation
SET state = 'RUNNING',
    started_at = COALESCE(started_at, CURRENT_TIMESTAMP),
    attempt_count = attempt_count + 1,
    version = version + 1
WHERE operation_id = :operation_id
  AND state IN ('ACCEPTED', 'QUEUED', 'RETRY_WAIT');
~~~

If the updated row count is 1, the worker claimed it successfully. If 0, the operation may already be claimed by another worker or finished. The worker must re-read state and decide whether to skip, wait, or handle according to policy.

Leases enable recovery when a worker dies. For example, worker A claims an operation and crashes. After the lease expires, worker B can take over. Use a fencing token or version so if worker A wakes up late, it cannot overwrite results already completed by worker B.

Workers should update the operation and instance in short transactions after each major step. Never hold a transaction open while calling the provider.

## 13. Transaction boundaries when calling the provider

The provider API and broker database are two separate systems. You cannot assume a single Spring `@Transactional` wraps both.

A provision workflow can be split as:

| Step | Database transaction | External side effect |
|---|---|---|
| Receive request | Save instance, operation, outbox | Provider not called yet |
| Worker starts | Claim operation | Provider not called yet |
| Create resource | Save pre-call state if needed | Call provider create |
| Record result | Save provider resource ID and state | Provider already created resource |
| Complete | Commit operation SUCCEEDED, instance ACTIVE | Can verify provider |

If provider create succeeds but the transaction saving the resource ID fails, the broker needs a way to track down the created resource. Idempotency keys, deterministic resource tags, or provider operation IDs can help.

If the provider API returns an operation ID, the worker stores that ID and continues polling or awaits a callback. Never mark an operation succeeded merely because the provider accepted the request; wait for business completion criteria.

This is a saga-style workflow: multiple independently committed steps, intermediate states, and compensating actions when necessary. Some steps cannot be rolled back completely, so reconciliation and operational intervention remain necessary.

## 14. Spring @Transactional and common pitfalls

Spring manages transactions via proxies or the corresponding configuration mechanism. Common implementation mistakes:

- Calling a `@Transactional` method from another method in the same object (self-invocation) can bypass the transaction proxy under default proxy configuration.
- Catching an exception without rethrowing or marking rollback-only can cause a transaction to commit despite business failure.
- Making network calls inside long transactions holds connections and locks unnecessarily.
- Using an in-memory after-commit event is not equivalent to a transactional outbox; the process can stop right after commit before the listener runs.
- Reactive transactions manage context differently from imperative transactions; use `TransactionalOperator` or a reactive transaction manager suited for R2DBC.

If the app uses blocking JPA/JDBC, transactions are typically thread-bound. If using reactive R2DBC, transaction context attaches to the reactive pipeline. Never mix the two models arbitrarily.

With R2DBC, you can use `TransactionalOperator`:

~~~java
return transactionalOperator.transactional(
        instanceRepository.save(instance)
                .then(operationRepository.save(operation))
                .then(outboxRepository.save(event))
);
~~~

This snippet places three repository operations into one reactive transaction if they share the same reactive connection factory and transaction manager. If repositories use JPA/JDBC, do not use this example as though it automatically creates a reactive transaction.

## 15. Why not just use @TransactionalEventListener?

Spring can emit an application event after a transaction commits via `@TransactionalEventListener`. This is useful for decoupling internal logic within the same process, but listeners do not guarantee message durability.

A scenario:

1. Transaction commits successfully.
2. Process stops right after commit.
3. Listener has not run or has not sent the message yet.
4. When the process restarts, the in-memory application event is gone.

If the requirement is never losing work after commit, an outbox is the better choice. You can use a listener to wake the relay early, while the outbox database remains the source of truth; the periodic relay must still pick up any unpublished events.

Do not rely on an event listener as the sole mechanism to hand an operation to a worker if the platform has already received 202 and expects the action to complete.

## 16. Retries, backoff, and dead-letter handling

Not all errors should be retried the same way.

| Error group | Example | Behavior |
|---|---|---|
| Transient errors | Network timeout, HTTP 503, rate limit | Retry with exponential backoff and jitter |
| Auth/config errors | Invalid provider credentials, invalid plan | Stop automatic retries, alert operations |
| Business errors | Quota exceeded, instance disallows update | Mark failed per contract |
| Uncertain outcome | Provider timeout after resource may have been created | Look up operation/resource before retrying |
| Unprocessable message | Payload missing required field or unsupported version | Route to dead-letter queue or quarantine |

Exponential backoff can be calculated as:

~~~text
delay = min(max_delay, base_delay * 2^attempt) + jitter
~~~

Jitter prevents multiple workers from retrying at the exact same instant. Cap the number of attempts, total retry duration, and business deadline.

When thresholds are exceeded, messages can be moved to a dead-letter queue for investigation. The operation should transition to `FAILED` or `NEEDS_ATTENTION` per policy, with a safe error code. Never leave an operation in `RUNNING` indefinitely simply because a worker keeps retrying.

## 17. Ensuring event ordering per instance

An instance may undergo multiple operations: provision, update, then deprovision. If events are processed out of order, a worker might execute deprovision before provision completes, or update a resource that does not yet exist.

Several strategies exist:

- Partition queues by `service_instance_id` so events for the same instance land on the same partition.
- Include a sequence number or `aggregate_version` in events.
- Allow only one active resource-modifying operation per instance.
- Verify expected state and version before every transition.
- Hold later events in a waiting state if the prior operation has not finished.

Do not rely solely on message delivery order. Many queues guarantee ordering within a specific partition or queue, yet retries, multiple consumers, and dead-lettering can disrupt effective ordering.

An event can carry `aggregate_version`. The consumer applies the event only if the next version matches the current state. If an event arrives late or misses a version, the consumer can defer it and request reconciliation.

## 18. Observing and operating the outbox

The outbox must be monitored as an operational component, not merely an auxiliary database table.

Useful metrics:

- Number of pending outbox events.
- Age of the oldest pending event.
- Publish retry count.
- Publish success/failure rate.
- Number of duplicate messages skipped by the inbox.
- Number of operations stuck in `RUNNING` past threshold.
- Time from operation accepted to worker started.
- Time from worker started to operation completed.
- Number of operations requiring operator intervention.

Alert when:

- Outbox backlog grows continuously.
- Events remain pending longer than SLA.
- Relay fails to publish for a period of time.
- Queue accumulates many dead-letter messages.
- Worker leases expire too frequently.
- Operations make no progress or provider operations hang.

Logs should include correlation ID, operation ID, service instance ID, and event ID to connect steps. These identifiers do not replace authorization, and sensitive data must be kept out of logs.

## 19. Data cleanup and history retention

Outbox, inbox, and operation journals grow at different rates. Establish retention policies:

- Published outbox events can be archived or purged after an appropriate audit window.
- Inbox records must be kept long enough so old messages are not reprocessed on queue replay.
- Operation journals may need longer retention to support `last_operation` retries, auditing, and investigation.
- Operation event history can be partitioned by time.
- Dead-letter messages should be kept until investigation and remediation complete.

Do not delete pending outbox events or active operations merely because they are old. Before cleanup, check state, leases, provider operations, and recovery procedures. For the inbox, retention must exceed the maximum window over which the system could replay messages; deleting inbox records too early allows old messages to re-trigger side effects.

Historical data should have restricted access. If operation details contain request parameters, strip secrets or encrypt sensitive fields before storing.

## 20. Failure scenarios and recovery examples

### 20.1. Database commit succeeds, relay has not sent message

- Operation and outbox committed.
- Relay has not run yet or process stopped.
- When the relay resumes, it finds the pending event and sends it.
- The platform still queries `last_operation` and sees the pending state.

No job is lost because the event was saved in the same transaction.

### 20.2. Queue receives message, relay has not marked published

- Queue received the event.
- Relay stopped before updating `published_at`.
- Relay resends the event upon restart.
- Consumer receives a duplicate and the inbox skips the already-committed processing.

Two deliveries may occur, but only one business execution inside the consumer transaction.

### 20.3. Worker calls provider successfully, fails before saving resource ID

- Provider created the database.
- Worker stopped before writing the mapping.
- Queue redelivers the event.
- Worker checks operation and provider idempotency key, or locates the resource by tag.
- Broker re-attaches the provider resource ID instead of creating a second resource.

If the provider supports neither lookup nor idempotency, a reconciliation process or manual intervention is needed; outbox alone cannot guarantee no duplicates.

### 20.4. Worker finishes but has not acked queue

- Worker committed operation `SUCCEEDED`.
- Process stops before acking.
- Queue redelivers the message.
- Inbox or operation state shows the work is already complete.
- Worker skips side effects and acks the message.

## 21. Complete provision flow example

Suppose the platform sends provision for `instance-123` and the broker needs to create PostgreSQL on the provider.

1. Handler validates request, service ID, plan ID, and tenant.
2. One transaction saves service instance `PROVISIONING`, operation `ACCEPTED`, and outbox event `ProvisionRequested`.
3. Transaction commits.
4. Handler returns 202 with operation ID if the platform sent `accepts_incomplete=true`.
5. Relay claims the event and publishes it to the queue.
6. Worker receives message, writes inbox, and claims the operation.
7. Worker calls provider with an idempotency key tied to the operation.
8. Provider returns an operation ID or resource ID.
9. Worker saves mapping and continues polling the provider if needed.
10. When the database is ready, worker updates instance `ACTIVE` and operation `SUCCEEDED`.
11. Platform calls `last_operation` and receives `succeeded`.
12. If the message is redelivered, inbox and operation state prevent creating a duplicate database.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant H as Broker Handler
    participant DB as Broker Database
    participant R as Outbox Relay
    participant Q as Queue
    participant W as Worker
    participant V as Provider
    P->>H: Provision request
    H->>DB: Instance + operation + outbox
    DB-->>H: Commit
    H-->>P: 202 Accepted + operation ID
    R->>DB: Read/claim outbox
    R->>Q: Publish event
    Q-->>W: ProvisionRequested
    W->>DB: Inbox + claim operation
    W->>V: Create database (idempotency key)
    V-->>W: Provider operation/resource ID
    W->>V: Check readiness
    V-->>W: Ready
    W->>DB: Instance ACTIVE, operation SUCCEEDED
    P->>H: GET last_operation
    H->>DB: Read operation
    DB-->>H: SUCCEEDED
    H-->>P: Operation completed
~~~

This flow decouples the HTTP request from long-running work while ensuring each stage has durable data for recovery.

## 22. Implementation checklist

- [ ] Operation journal has dedicated operation IDs linked to service instances.
- [ ] Current state and transition history are stored consistently.
- [ ] Service instance, operation, and outbox event are written in the same transaction.
- [ ] Return 202 only after the acceptance transaction has committed.
- [ ] Outbox relay has a claim/lease mechanism when running multiple replicas.
- [ ] Relay retries publishing safely and keeps event IDs stable.
- [ ] Consumers use an inbox or atomic idempotency mechanism.
- [ ] Provider calls use idempotency keys or lookup/reconciliation mechanisms.
- [ ] Workers claim operations with leases or optimistic locking.
- [ ] Provider calls are outside long-running database transactions.
- [ ] Message ordering and conflicting operations on the same instance are controlled.
- [ ] Exponential backoff, jitter, retry limits, and dead-letter handling are in place.
- [ ] `last_operation` reads state from a durable data store.
- [ ] Metrics exist for outbox backlog, worker lag, and stuck operations.
- [ ] Retention policies for outbox, inbox, and operation history are defined.
- [ ] No secrets or sensitive data are stored in event payloads and logs.
- [ ] Failure windows tested: commit before publish, publish before mark, provider success before DB update, and worker success before ack.

The operation journal, transactional outbox, and inbox form a reliable foundation for long-running tasks in a service broker. The journal tells you where an action stands; the outbox ensures work events are not lost between commit and publish; the inbox helps consumers tolerate redelivered messages. Combined with idempotent workers, provider reconciliation, and controlled state transitions, the broker can resume provision, update, or deprovision after timeouts, restarts, and network failures while maintaining consistent state for the platform to track.
