# Durable Task Execution with Broker-Managed Queues or Background Processors

## Goals and context

A service broker often has to run long-lived tasks such as creating databases, configuring backups, creating volumes, setting up network policies, or deprovisioning cloud resources. These operations can take anywhere from several seconds to several minutes and depend on provider APIs. If all work is handled synchronously inside the HTTP thread, requests can easily exceed platform, load balancer, or broker timeouts; processes can also lose work when the application restarts.

In the Spring Cloud Service Broker module, the broker needs to accept OSB API requests, persist durable state, and hand off work to a broker-managed queue or background processor. Workers execute tasks, update operations, and let the platform query progress. This organization decouples the lifetime of the HTTP request from the lifetime of resource provisioning or deprovisioning work.

This lesson focuses on durable task execution using queues or background processors. After this lesson, you will be able to:

- Distinguish synchronous processing from asynchronous processing.
- Design persistent operation records and events.
- Use a transactional outbox so no work is lost between the database and the queue.
- Build workers with retries, idempotency, timeouts, and error handling.
- Map internal progress to OSB API operation states.
- Operate multiple workers without duplicate execution or corrupted state updates.
- Test restart, queue outage, and backend timeout scenarios.

## 1. Why are queues or background processors needed?

A provision request can consist of multiple steps:

1. Validate service, plan, parameters, and quota.
2. Create a service instance record.
3. Create a database or cloud resource.
4. Configure networking, backups, and monitoring.
5. Save backend references.
6. Mark the instance READY.

If creating the database takes 90 seconds, holding the HTTP connection open for that entire period increases timeout risk and ties up request-handling threads. If the broker returns an error because the client timed out while the backend continues creating the resource, the platform and broker can end up with conflicting views of the outcome.

The asynchronous model splits work into two phases:

- **Acceptance:** authenticate the request, validate data, persist the instance/operation, and write a durable work request.
- **Execution:** a worker picks up the work, calls the backend, and updates progress and results.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant API as Broker API
    participant DB as Broker Database
    participant Q as Queue / Outbox
    participant W as Background Worker
    participant B as Resource Backend

    P->>API: PUT service_instances
    API->>DB: Save instance + operation
    API->>DB: Write outbox event
    API-->>P: 202 Accepted + operation token
    Q->>W: Dispatch work
    W->>DB: Claim operation
    W->>B: Create resource
    B-->>W: Result
    W->>DB: Update instance + operation
    P->>API: GET last_operation
    API->>DB: Read state
    API-->>P: in progress / succeeded / failed
~~~

Important point: the broker returns HTTP 202 Accepted only after durably persisting enough information to continue the work. Never return 202 merely because you pushed a message into memory or submitted a task to a thread pool.

## 2. Choosing a queue vs. a background processor

There are two common ways to organize this. They can also be combined within the same system.

| Approach | How it works | Suitable when |
|---|---|---|
| Message queue | Broker writes an event, publisher sends a message to RabbitMQ, Kafka, or another queue system; workers consume messages | You have multiple workers and need load distribution, retries, and independent scaling |
| Database-backed processor | Workers periodically query due operations/outbox rows and claim work in the database | Smaller systems wanting fewer operational components where jobs fit in database tables |
| Scheduler + queue | A scheduler finds due operations and publishes messages for workers | You need scheduling, timeout scans, or reconciliation combined with a queue |

No single choice fits every broker. Weigh operational complexity, workload volume, execution duration, throughput needs, retry capabilities, and infrastructure availability.

### 2.1. Message queue

A queue decouples producers from consumers. The broker API produces events; workers consume events and perform tasks. You can scale worker count independently without scaling HTTP API instances.

Advantages:

- Distributes work across multiple workers.
- Supports configurable retries, dead-letter queues, and consumer concurrency limits.
- Decouples API lifecycle from backend workers.
- Allows tuning concurrency to match backend capacity.

You must additionally manage message broker infrastructure, access permissions, monitoring, message schemas, and queue recovery. Message brokers typically deliver messages with at-least-once semantics; workers must tolerate duplicate messages.

### 2.2. Database-backed processor

Workers can periodically poll for operations in PENDING or RETRY_WAIT state, then claim an operation inside a transaction and update it to RUNNING. One PostgreSQL implementation uses FOR UPDATE SKIP LOCKED so multiple workers grab distinct rows.

Conceptual query example:

~~~sql
SELECT operation_id
FROM broker_operation
WHERE state IN ('PENDING', 'RETRY_WAIT')
  AND next_attempt_at <= CURRENT_TIMESTAMP
ORDER BY created_at
FOR UPDATE SKIP LOCKED
LIMIT 20;
~~~

After selecting operations, the worker must update state and lease within the same transaction before committing. Never hold row locks while calling backend APIs. Other workers can pick up the remaining operations.

A database-backed processor has fewer infrastructure dependencies, though it requires careful design around polling intervals, leases, indexes, query load, and stuck-operation handling.

## 3. Durable operation model

An operation represents a single business execution such as provision, update, or deprovision. Do not rely solely on an in-memory variable or message queue state to determine the final outcome.

A reference broker_operation table:

| Field | Meaning |
|---|---|
| operation_id | Unique, opaque ID used as the operation token |
| instance_id | Affected service instance |
| operation_type | PROVISION, UPDATE, or DEPROVISION |
| state | PENDING, RUNNING, RETRY_WAIT, SUCCEEDED, or FAILED |
| current_step | Current workflow step |
| attempt | Number of worker attempts |
| next_attempt_at | Timestamp when retry is allowed |
| lease_owner | Worker currently holding processing ownership |
| lease_expires_at | Lease expiration timestamp |
| request_ref | Reference to normalized request |
| error_code | Normalized error code |
| description | Safe status description for display |
| created_at / updated_at | Creation and update timestamps |
| completed_at | Completion timestamp |

You can also store an operation_step table if an operation has multiple steps. This table tracks which steps completed, which are running, and which need compensation.

### 3.1. State machine

An internal state machine might look like:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> RETRY_WAIT
    RUNNING --> FAILED
    RETRY_WAIT --> RUNNING
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> COMPENSATING
    COMPENSATING --> FAILED
    COMPENSATING --> RETRY_WAIT
~~~

Meaning:

- PENDING: job is recorded and waiting for a worker.
- RUNNING: worker is executing.
- RETRY_WAIT: transient error; waiting until retry time.
- SUCCEEDED: operation completed and postconditions are confirmed.
- FAILED: operation ended in failure with no further automatic retries.
- CANCEL_REQUESTED: workflow cancellation was requested.
- COMPENSATING: rolling back changes already applied.

These are internal states, not the mandatory OSB API state list. The broker maps internal states to in progress, succeeded, or failed when answering the last operation endpoint.

### 3.2. Instance state and operation state are two different things

A service instance has its own lifecycle such as PROVISIONING, READY, UPDATING, DEPROVISIONING, DELETED, or FAILED. An operation describes one specific execution. A READY instance may have many completed operations in its history.

Do not overwrite instance state to SUCCEEDED just because an operation succeeded. For example, when an UPDATE operation succeeds, the instance returns to READY with the new configuration; the operation has state SUCCEEDED, while the instance has state READY.

## 4. Accepting requests and persisting work durably

When receiving an OSB request, the broker should run a short transaction to save:

- The service instance or desired state change.
- The operation record with a stable ID.
- Validated and normalized request parameters.
- An event requesting worker execution.

If the broker writes to the database and then publishes a message as two independent actions, two failures can happen:

1. Database commit succeeds, but publish fails: the operation hangs with no worker receiving it.
2. Publish succeeds, but the database transaction rolls back: a worker receives a message with no valid operation found.

### 4.1. Transactional outbox

A transactional outbox solves this by writing both the operation and the event within the same database transaction. A separate publisher reads unpublished outbox events and publishes them to the queue.

~~~mermaid
flowchart LR
    API[OSB API] --> TX[Database Transaction]
    TX --> I[(Service Instance)]
    TX --> O[(Operation)]
    TX --> E[(Outbox Event)]
    E --> PUB[Outbox Publisher]
    PUB --> Q[Message Queue]
    Q --> W[Worker]
    W --> B[Backend Adapter]
    W --> DB[(Operation Result)]
~~~

Example outbox structure:

| Field | Meaning |
|---|---|
| event_id | Unique ID of the event |
| aggregate_id | Associated instance or operation |
| event_type | PROVISION_REQUESTED, UPDATE_REQUESTED, DEPROVISION_REQUESTED |
| payload | Reference to operation and required data |
| created_at | Creation timestamp |
| published_at | Successful publish timestamp |
| publish_attempt | Number of publish attempts |
| next_attempt_at | Next publish attempt timestamp |

The payload should be compact, versioned, and prefer carrying operation_id instead of copying sensitive data. Workers read the operation from the database by ID to obtain authoritative data.

Example recording inside a transaction:

~~~java
@Transactional
public AcceptedOperation acceptProvision(ProvisionCommand command) {
    ServiceInstance instance =
            instanceRepository.save(
                    ServiceInstance.provisioning(command)
            );

    BrokerOperation operation =
            operationRepository.save(
                    BrokerOperation.pendingProvision(
                            command.instanceId()
                    )
            );

    outboxRepository.save(
            OutboxEvent.provisionRequested(
                    operation.id(),
                    instance.id()
            )
    );

    return new AcceptedOperation(operation.id());
}
~~~

This is pseudocode illustrating the transaction boundary. Actual entities and repositories depend on your application's persistence layer. All three records must commit or roll back together.

### 4.2. When to return 202 Accepted?

Return 202 only when all of these conditions are met:

- The request has been authenticated and validated.
- The service instance and operation have been durably persisted.
- The outbox event or job record has been committed.
- The broker can resume work after a process restart.
- The platform permitted asynchronous execution via accepts_incomplete=true.

If the platform does not accept incomplete operations and the broker cannot finish synchronously, the broker must return an error per the OSB API contract, typically AsyncRequired with HTTP 422. Never return 202 for a task that exists only in RAM.

## 5. Outbox publisher and message delivery

The publisher reads unpublished outbox events, claims them via lease or lock, sends messages, and updates published_at upon success.

Process:

1. Find due unpublished events.
2. Claim events in a short transaction.
3. Commit the claimed state.
4. Send the message to the queue.
5. Wait for publish confirmation per queue mechanism.
6. Update published_at.
7. On failure, increment publish_attempt and set next_attempt_at.

If the publisher sends the message successfully but crashes before updating published_at, the message may be sent again. This is normal behavior under at-least-once delivery. Consumers must be idempotent based on operation_id or event_id.

Never mark an event as published before the queue confirms receipt of the message. Doing so can lose events on network failures while the database marks them sent.

## 6. Worker claiming and executing jobs

Workers should not blindly trust message contents. Upon receiving an operation_id, the worker loads the operation from the database, checks its state, claims processing ownership, and verifies the instance is still in a valid state.

Worker workflow:

1. Receive message.
2. Load operation by operation_id.
3. Skip if operation is already SUCCEEDED or FAILED.
4. Claim operation using a lease or conditional update.
5. Load the instance and normalized configuration.
6. Execute each step via the backend adapter.
7. Persist progress and external resource references after each step.
8. Update instance and operation on completion.
9. ACK the message after the result is durably saved.

Pseudocode:

~~~java
public void handle(OperationMessage message) {
    Optional<BrokerOperation> claimed =
            operationRepository.claim(
                    message.operationId(),
                    workerId,
                    leaseDuration
            );

    if (claimed.isEmpty()) {
        return;
    }

    BrokerOperation operation = claimed.get();

    try {
        OperationResult result =
                workflowExecutor.execute(operation);

        transactionTemplate.executeWithoutResult(status -> {
            operationRepository.markSucceeded(
                    operation.id(),
                    result.safeDescription()
            );
            instanceRepository.applyResult(
                    operation.instanceId(),
                    result
            );
        });
    } catch (RetryableBackendException failure) {
        retryScheduler.schedule(operation, failure);
    } catch (Exception failure) {
        operationRepository.markFailed(
                operation.id(),
                classify(failure),
                safeDescription(failure)
        );
    }
}
~~~

This is pseudocode. In a real implementation, ensure the message is only ACKed after the corresponding state has been persisted. If retries are scheduled via the database, save RETRY_WAIT and next_attempt_at before ACKing the current message.

### 6.1. Leases and hung workers

A worker can die after claiming an operation. If only RUNNING state is set without a lease, the operation can get stuck permanently.

A lease includes:

- lease_owner: worker holding the operation.
- lease_expires_at: timestamp when ownership expires.
- heartbeat_at: timestamp of the worker's last heartbeat.

Workers renew leases while executing long tasks. Another worker may reclaim the operation only once the lease has expired and it is verified no valid process still owns it.

Leases do not replace idempotency. An old worker might resume running after its lease expired due to a pause or temporary disconnect. Therefore, updates require a fencing token or monotonically increasing version so stale workers cannot overwrite newer workers' results.

## 7. Retries, backoff, and error classification

Not every error should be retried. Infinite retries can clog queues and amplify load on a struggling backend.

| Error type | Example | Handling |
|---|---|---|
| Transient error | Timeout, HTTP 429, HTTP 503 | Retry with backoff |
| Auth/configuration error | Wrong backend credentials, wrong endpoint | Stop automatic retries and alert |
| Business error | Invalid plan, quota exceeded | FAILED, require client correction |
| Conflict | Instance already has another operation | Coordinate or return conflict |
| Indeterminate outcome | Timeout after backend may have created resource | Query backend before retrying |
| Data error | Invalid schema or payload | Route to dead-letter or FAILED |

A retry schedule can use exponential backoff:

~~~text
delay = min(maxDelay, baseDelay * 2^attempt) + jitter
~~~

Jitter prevents many workers from retrying in lockstep after a widespread outage. If the backend returns Retry-After, respect that value when compatible with policy limits.

Example:

- First retry: after 2 seconds.
- Second retry: after 4 seconds.
- Third retry: after 8 seconds.
- Past limit: transition to FAILED or await intervention per policy.

Actual values depend on backend type and SLAs. Do not use a single retry schedule for every resource type.

### 7.1. Dead-letter queue

Messages that cannot be processed after maximum retries or have malformed payloads can be routed to a dead-letter queue. Dead-lettering preserves evidence for investigation, though it does not resolve the operation on its own.

Operational procedures needed:

- Record operation_id and event_id.
- Record normalized failure reasons.
- Mask sensitive data in payloads.
- Alert when dead-letter volume spikes unexpectedly.
- Allow operators to retry after fixing configuration issues.
- Avoid replaying old messages if the operation has already reached a terminal state.

Never delete the operation record just because its message moved to dead-letter. The operation is the source of truth for the platform and auditing.

## 8. Mapping worker state to the OSB API

The OSB API defines how the platform tracks asynchronous operations. For asynchronously accepted provision, update, and deprovision, the broker returns an operation token in the response and provides the last operation endpoint.

Example:

~~~http
GET /v2/service_instances/instance-123/last_operation?service_id=service-postgresql&plan_id=plan-standard&operation=op-789
Authorization: Basic <broker-credentials>
X-Broker-API-Version: <supported-version>
~~~

While the worker is still running:

~~~json
{
  "state": "in progress",
  "description": "Creating database and configuring backup"
}
~~~

When completed:

~~~json
{
  "state": "succeeded",
  "description": "Service instance is ready"
}
~~~

When failed:

~~~json
{
  "state": "failed",
  "description": "Could not create database because backend rejected configuration"
}
~~~

The operation token should be an opaque, stable, unpredictable ID. The platform only uses the token to reference the operation; it does not need to know queue names, worker IDs, or internal structures.

The last operation endpoint should read from the operation database rather than querying the queue to infer state. The queue only distributes work; the operation database is the authoritative source of state.

### 8.1. Polling and query frequency

Platforms usually poll last operation until receiving succeeded or failed. The broker needs to:

- Return status quickly from a properly indexed database.
- Avoid calling the backend on every poll.
- Never alter attempt counts or cause side effects on GET last operation.
- Return concise, safe descriptions.
- Retain operation records long enough per audit policies and platform requirements.
- Consider request limits and short-term caching if needed, without letting caches hide newer state.

The broker does not fully control the platform's polling cadence. Therefore, this endpoint must stay lightweight and handle many concurrent requests.

## 9. Idempotency across publisher, worker, and backend adapter

An event may be published multiple times, a worker may receive duplicate messages, and the backend may execute a command before a response is lost. Idempotency must be enforced across multiple layers.

| Layer | Key or identifier | Protection |
|---|---|---|
| API | instance_id + operation type + request fingerprint | Prevents duplicate operations for the same request |
| Outbox | event_id | Identifies already-published events |
| Worker | operation_id + step_key | Prevents re-running completed steps |
| Backend adapter | idempotency key or external resource name | Prevents creating duplicate resources |
| Persistence | unique constraint and version | Prevents duplicate inserts or racing overwrites |

For example, an idempotency key for each step can be derived from instance ID and step key. Never generate a new key on each retry.

Workers should check step state before calling the backend. If a step is already SUCCEEDED, skip it. If state is UNKNOWN, query the backend by external ID or tag before issuing a new command.

Exactly-once semantics cannot be guaranteed by queues or database transactions alone when the backend is an independent system. Practical designs pair at-least-once delivery with idempotent handlers and reconciliation.

## 10. Concurrency control and backpressure

A broker may run multiple workers to increase throughput. However, two workers must never modify the same instance in conflicting ways simultaneously.

Measures:

- Allow only one compatible lifecycle operation to run on an instance at a time.
- Use unique constraints or conditional updates to claim operations.
- Use leases and fencing tokens to prevent stale workers from writing after newer workers.
- Bound concurrency per backend provider.
- Partition queues by instance ID when ordering must be preserved.
- Apply rate limiting to respect provider API quotas.

Backpressure regulates work intake to match processing capacity. If a backend only allows 50 concurrent requests, the broker should not scale workers into the hundreds unboundedly. Use bounded worker pools, per-provider semaphores, or queue consumer concurrency limits.

Monitor queue depth, oldest message age, count of RUNNING operations, and average wait time. Continuously growing queue depth signals that workers cannot keep up or the backend is bottlenecked.

## 11. Integrating workers with Spring

Spring Boot offers several ways to implement background processing:

- @Scheduled for periodic operation/outbox polling.
- @Async for simple in-application background tasks.
- Spring AMQP when using RabbitMQ.
- Spring for Apache Kafka when using Kafka.
- Executors or task schedulers with configured thread pools.
- A separately deployed worker service sharing the database and message contract.

Not all approaches are equally durable. In-memory @Async and task executors do not guarantee jobs survive process restarts. If used, they must be backed by persistent operation records or an outbox to recover and reschedule work.

### 11.1. Example worker using @Scheduled with database polling

~~~java
@Component
public class OperationPollingWorker {

    private final OperationClaimService claimService;
    private final WorkflowExecutor workflowExecutor;

    @Scheduled(fixedDelay = 1000)
    public void poll() {
        List<BrokerOperation> operations =
                claimService.claimBatch(10);

        for (BrokerOperation operation : operations) {
            workflowExecutor.execute(operation);
        }
    }
}
~~~

This example only illustrates triggering polls. claimBatch must claim rows via a transaction, lease, or SKIP LOCKED; never merely SELECT PENDING rows and update them in a later step. When multiple application instances run the scheduler, the claim mechanism must prevent them from picking up the same operation.

For long tasks, avoid executing everything on the single scheduler thread. The scheduler should claim a batch and hand items off to a concurrency-bounded worker executor.

### 11.2. Example consumer with a message queue

~~~java
@RabbitListener(queues = "broker.provision")
public void onProvisionMessage(OperationMessage message) {
    operationWorker.handle(message.operationId());
}
~~~

This is a Spring AMQP example. The consumer should only ACK after the worker has persisted completion state, scheduled a durable retry, or recorded a terminal error. ACK, retry, and dead-letter settings must align with how the queue is operated.

### 11.3. Reactive and blocking work

Spring Cloud Open Service Broker uses reactive APIs across many abstractions. Avoid running long blocking calls directly on the event loop. You can:

- Persist operation/outbox quickly on the request path.
- Let separate workers perform blocking backend calls.
- If calling from a reactive pipeline, shift to an appropriate scheduler and cap concurrency.
- Never call block() inside an HTTP-serving reactive flow without clear justification.

Separating workers from the API keeps endpoint latency low and allows independent control over backend load.

## 12. Graceful shutdown and crash recovery

When deploying a new version or stopping a container, workers need a safe shutdown procedure:

1. Stop accepting new messages or claiming new operations.
2. Allow in-flight work to finish within a grace period.
3. Renew leases if the worker is still validly executing.
4. If unable to finish, do not mark the operation succeeded.
5. Let the lease expire or explicitly release it safely.
6. When the new process starts, workers reclaim due operations.
7. Check the backend before repeating steps with unknown outcomes.

Do not use shutdown hooks to delete operation state or mark all running jobs FAILED. A process can stop between a backend call and a database write; state must carry enough detail for the new worker to verify and resume.

## 13. Worker observability and operations

Metrics to track:

| Metric | Meaning |
|---|---|
| broker_operations_pending | Number of pending operations |
| broker_operations_running | Number of running operations |
| broker_operation_duration_seconds | Operation execution duration |
| broker_operation_retry_total | Total number of retries |
| broker_outbox_pending | Number of unpublished outbox events |
| broker_queue_depth | Number of messages waiting in queue |
| broker_oldest_message_age_seconds | Age of the oldest message |
| broker_worker_lease_expired_total | Number of expired leases |
| broker_dead_letter_total | Number of messages moved to dead-letter |
| broker_backend_request_duration_seconds | Backend call latency |

Logs and traces should carry operation_id, instance_id, step_key, worker_id, and correlation ID. Never put passwords, tokens, or sensitive parameters into logs or metric labels.

Set up alerts for these situations:

- Operation stays PENDING too long.
- Operation is RUNNING but its heartbeat or lease expired.
- Outbox fails to publish.
- Queue depth rises continuously.
- Dead-letter count spikes sharply.
- Retries exceed thresholds.
- Backend timeouts or 429s surge.

## 14. Testing durability

Testing only the happy path is insufficient. Simulate failures at the boundaries between database, queue, worker, and backend.

| Scenario | Expected outcome |
|---|---|
| API commits operation and outbox successfully | Publisher can dispatch event |
| Queue temporarily unavailable | Outbox remains saved; publisher retries |
| Publisher crashes after publishing but before marking | Event may be republished; worker is idempotent |
| Worker dies after claiming | Lease expires; another worker resumes |
| Worker receives duplicate message | Completed side effects are not repeated |
| Backend times out after creating resource | Step is UNKNOWN; query backend before retrying |
| Backend returns 429 | Retries with backoff and limits |
| Operation already SUCCEEDED yet message arrives again | Worker skips it |
| Broker restarts while operation is running | Operation is recovered from database |
| Platform polls continuously | last_operation returns status quickly without calling backend |
| Multiple workers claim concurrently | Exactly one worker owns the operation at a time |
| Shutdown mid-processing | Work is never falsely marked succeeded |

### 14.1. Testing the transactional outbox

An integration test should verify that the operation and outbox event commit together. If writing the outbox fails, the transaction must roll back both the operation and state changes. If the queue goes down after commit, the outbox remains so the publisher can resend once the queue recovers.

### 14.2. Testing worker idempotency

Deliver the same operation message twice and verify:

- The backend does not create two resources.
- Completed steps do not re-run side effects.
- The operation is not reverted from SUCCEEDED back to RUNNING.
- Leases and versions are not overwritten by stale workers.
- Duplicate messages are ACKed once the operation is confirmed finished.

## 15. Common design mistakes

- **Using only in-memory @Async:** work can be lost when the process restarts.
- **Returning 202 before saving the operation:** the platform gets an operation token, yet the broker cannot recover the job.
- **Non-atomic database write and queue publish:** risks lost jobs or orphaned messages.
- **ACKing messages before saving results:** worker crash can make work vanish from the queue.
- **No leases:** operations get stuck when a worker dies abruptly.
- **No idempotency:** duplicate messages create duplicate resources or side effects.
- **Retrying every error:** configuration and permission errors loop forever.
- **Holding transactions open during backend calls:** prolongs database locks and reduces throughput.
- **Using the queue as the source of state:** queues are not the source of truth for the last_operation endpoint.
- **Unbounded concurrency:** the broker can overwhelm backend quotas.
- **No dead-letter queue or alerts:** poison or unrecoverable failures go unnoticed.
- **Not testing restarts:** workflows may only work when processes stay uninterrupted.

## 16. Workflow for implementing a durable worker

When building a provision, update, or deprovision task, implement in this order:

1. Define business steps and success postconditions.
2. Design the operation state machine and step state machine.
3. Create the operation record alongside instance state in a transaction.
4. Write the outbox event in the same transaction.
5. Build a publisher with claiming, retries, and publish confirmation.
6. Build a worker with leases, concurrency limits, and idempotency.
7. Call the backend through an adapter with timeouts and error classification.
8. Persist external resource references and step-by-step progress.
9. Persist retry schedules or final outcomes before ACKing messages.
10. Expose last_operation reading state from the database.
11. Add reconciliation for stuck operations and indeterminate outcomes.
12. Test restarts, duplicate messages, queue outages, and backend timeouts.
13. Monitor queue depth, operation age, retries, and dead-letters in production.

## Conclusion

Broker-managed queues or background processors enable executing long-running tasks independently of the HTTP request lifetime. To be durable, the broker must persist the operation and work request before returning 202, use a transactional outbox to emit events, and build workers with claims/leases, retries, idempotency, and restart recovery.

In Spring Cloud Service Broker, the queue is solely a work-distribution mechanism; operation state in the database is the source of truth for answering the platform via last_operation. Combining concurrency-bounded workers, retry-safe backend adapters, reconciliation, and observability allows the broker to handle long-running provision, update, and deprovision flows while preserving consistent state and recoverability.
