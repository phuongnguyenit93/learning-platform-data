# Resuming Task Tracking After an Application Restart

## Context

In the Open Service Broker API (OSB API), some service instance lifecycle operations can take longer than an HTTP request is allowed to hold a connection open. Provisioning a database cluster, changing a plan, migrating data, or deprovisioning resources can involve multiple steps and require waiting on a provider to finish. When the Platform sends accepts_incomplete=true, the broker can accept the job, return HTTP 202 Accepted, and continue processing asynchronously.

After returning 202, the broker still has to provide status through the last_operation endpoint. The Platform may poll many times during execution. In real-world environments, a broker process can restart due to a new release deployment, container replacement, host reboot, crash, or autoscaling. If operation state resides only in RAM, the broker loses the ability to answer accurately after a restart: the operation may disappear, the worker may never resume, or the provider resource may have been created without the broker database recording it.

Therefore, tracking operations across restarts must be designed as a durable workflow. The broker stores operations, instance state, checkpoints, provider operation metadata, and error history in a shared durable store. Workers can resume from a safe checkpoint or reconcile provider state before retrying. After restarting, API nodes simply read persisted state to answer the Platform consistently.

In the SPRING_CLOUD_SERVICE_BROKER module, this connects OSB asynchronous operations with the Spring Boot lifecycle, database transactions, transactional outbox, queues, worker recovery, idempotency, and Cloud Foundry/Kubernetes integration.

## 1. What must survive a restart?

An asynchronous operation has two related yet distinct lifecycles:

- **Protocol lifecycle:** the Platform receives 202, stores the operation reference, and polls last_operation until it receives a terminal state.
- **Execution lifecycle:** the broker coordinates workers, calls providers, saves checkpoints, handles retries, and succeeds or fails.

A process restart does not end either lifecycle. An accepted operation must remain queryable and resumable according to published policy.

Data that must be persisted durably:

| Data | Why it must be persisted |
|---|---|
| Operation ID | So the Platform can continue polling the right job |
| Platform ID and instance ID | Identifies exact scope and resource |
| Operation type | Distinguishes provision, update, and deprovision |
| Operation state | Consistently returns in progress, succeeded, or failed |
| Service instance state | Prevents treating an instance as READY before work completes |
| Request fingerprint | Detects retries of the same intent |
| Target configuration | Tells the worker what target state to achieve |
| Current phase/checkpoint | Resumes from a safe step after restart |
| Provider resource ID | Locates resources already created or being modified |
| Provider operation reference | Polls long-running tasks executed by the provider |
| Lease/worker ownership | Knows which worker currently holds processing ownership |
| Retry count and next attempt time | Controls retries and backoff |
| Error code/description | Explains failure outcomes to Platform and operators |
| Created/updated/completed timestamps | Auditing, timeouts, and retention |

You do not need to store every raw request object if you can store normalized data. Avoid storing credentials, passwords, or tokens in the operation record. If a worker needs secrets to call the provider, store only a secret reference pointing to a secret manager and fetch secrets at execution time.

## 2. Recommended architecture

A baseline architecture can include API nodes, a database, an outbox publisher, a queue, workers, and a provider adapter:

~~~mermaid
flowchart LR
    P[Platform] --> API[Broker API nodes]
    API --> DB[(Shared operation database)]
    DB --> OB[Transactional outbox]
    OB --> PUB[Outbox publisher]
    PUB --> Q[Durable queue]
    Q --> W1[Worker replica A]
    Q --> W2[Worker replica B]
    W1 --> PR[Provider adapter]
    W2 --> PR
    PR --> CLOUD[Cloud or Kubernetes provider]
    W1 --> DB
    W2 --> DB
    API --> DB
    API --> P
~~~

The database is the broker's authoritative state source. The queue distributes work; it is not the sole store holding operation state. If the queue redelivers a message, the worker must read the operation from the database and verify it is still valid. If a queue message is lost after database commit, the outbox publisher can replay it.

API nodes and workers may run inside the same Spring Boot application or as separate deployments. Either way, both must share the same repository and state transition rules. Never rely on a local cache or one replica's memory as the source of truth.

### Design principles

1. Persist the operation and enqueue intent in the same transaction.
2. Return 202 only after the operation is durably persisted.
3. Workers receiving messages can process duplicates without duplicating side effects.
4. Operation state only advances along valid state machine transitions.
5. Stale workers must not overwrite results from a new worker after losing their lease.
6. When provider outcomes are uncertain, reconcile before reissuing commands with side effects.
7. API polling reads from the durable state store, independent of whether workers are alive.

## 3. Recording the operation before returning 202

When receiving a provision/update/deprovision request with accepts_incomplete=true and policy decides background processing is needed, the broker must record the operation before returning a response. Returning 202 before saving the operation lets the Platform poll an operation the broker does not recognize.

An operation acceptance transaction can execute:

1. Authenticate caller and validate request.
2. Load service instance and check current state.
3. Compute request fingerprint and check for retries.
4. Create the operation in ACCEPTED state.
5. Transition the instance to PROVISIONING, UPDATING, or DEPROVISIONING.
6. Write an outbox event containing the operation ID.
7. Commit the transaction.
8. Return 202 Accepted with the operation ID.

Example response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operation": "provision-7f31a9"
}
~~~

If the database transaction fails, the broker must not return 202. If the commit succeeds but the API node crashes before sending the response, the Platform may retry the request. The broker must recognize the fingerprint and return the already-accepted operation instead of creating a second one.

### Why is a transactional outbox needed?

Suppose the broker performs two independent actions:

- Commit the operation to the database.
- Publish a message to the queue.

If the database commit succeeds but the process crashes before publishing, the operation exists yet no worker ever receives the job. If publishing happens first and the database transaction rolls back, a worker may receive a message pointing to a nonexistent operation.

A transactional outbox writes both the operation and the outbox event in the same transaction. The publisher reads unsent events, publishes them to the queue, and then marks them sent. If the publisher crashes after publishing but before marking, the event may be published again; workers must handle this idempotently.

## 4. Data model for recovery

A minimal model can include operations, service instances, and an outbox:

~~~sql
CREATE TABLE service_operation (
    operation_id          VARCHAR(128) PRIMARY KEY,
    platform_id           VARCHAR(128) NOT NULL,
    instance_id           VARCHAR(128) NOT NULL,
    operation_type        VARCHAR(32) NOT NULL,
    state                 VARCHAR(24) NOT NULL,
    phase                 VARCHAR(64) NOT NULL,
    request_fingerprint   VARCHAR(128) NOT NULL,
    target_payload_ref    VARCHAR(256),
    provider_resource_id  VARCHAR(256),
    provider_operation_id VARCHAR(256),
    checkpoint             TEXT,
    retry_count            INTEGER NOT NULL DEFAULT 0,
    next_attempt_at        TIMESTAMP,
    lease_owner            VARCHAR(128),
    lease_until            TIMESTAMP,
    fencing_token          BIGINT NOT NULL DEFAULT 0,
    error_code             VARCHAR(128),
    error_description      VARCHAR(1024),
    created_at             TIMESTAMP NOT NULL,
    updated_at             TIMESTAMP NOT NULL,
    completed_at           TIMESTAMP
);

CREATE TABLE operation_outbox (
    event_id       VARCHAR(128) PRIMARY KEY,
    operation_id   VARCHAR(128) NOT NULL,
    event_type     VARCHAR(64) NOT NULL,
    payload        TEXT NOT NULL,
    published_at   TIMESTAMP,
    created_at     TIMESTAMP NOT NULL
);
~~~

This is an illustrative schema; adjust column types, indexes, foreign keys, and encryption strategies for your actual database. If payloads contain sensitive data, store only references or encrypt with proper key management.

Important indexes:

- operation_id for lookups from last_operation.
- platform_id + instance_id to check scope and active operations.
- state + next_attempt_at to find operations needing recovery.
- lease_until to find expired worker leases.
- published_at + created_at for the publisher to find unsent outbox events.

The service instance should have current_operation_id and a version/generation column to prevent two conflicting operations from modifying the same instance simultaneously.

## 5. State machine and state meanings

Internal states should be more granular than the states returned by the OSB API. For example:

| Internal state | Meaning | OSB last_operation |
|---|---|---|
| ACCEPTED | Operation committed, waiting for worker | in progress |
| QUEUED | Event emitted or waiting in queue | in progress |
| RUNNING | Worker is executing | in progress |
| WAITING_PROVIDER | Waiting on provider operation | in progress |
| RETRY_WAIT | Waiting until retry time | in progress |
| RECONCILING | Reconciling provider result after error/timeout | in progress |
| SUCCEEDED | Desired outcome verified | succeeded |
| FAILED | Terminal error, cannot automatically continue | failed |
| CANCELLED | Cancelled per policy before completion | Mapped per contract and operation type |

Never mark an operation SUCCEEDED just because a worker sent a command to the provider. You must verify the resource reached its target state and record the corresponding instance state.

Example state machine:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> WAITING_PROVIDER
    WAITING_PROVIDER --> RUNNING
    RUNNING --> RETRY_WAIT
    RETRY_WAIT --> QUEUED
    RUNNING --> RECONCILING
    WAITING_PROVIDER --> RECONCILING
    RECONCILING --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RECONCILING --> FAILED
    SUCCEEDED --> [*]
    FAILED --> [*]
~~~

State transitions must be guarded by transactions and conditions on current state/version. For instance, only a RUNNING operation with the matching fencing token may write SUCCEEDED. A stale worker must never transition an operation already taken over by a new worker to FAILED or SUCCEEDED.

## 6. Recovery when the application restarts

After the Spring Boot process starts, the broker should not assume every non-terminal operation must restart from scratch. Recovery must classify them:

- Operations that are ACCEPTED/QUEUED with no worker yet.
- Operations that are RUNNING with an expired lease.
- Operations that are WAITING_PROVIDER with a provider-specific operation ID.
- Operations in RETRY_WAIT whose next_attempt_at has arrived.
- Operations in RECONCILING that need to re-read provider state.
- Terminal operations that are finished and only retained for Platform polling.

A startup recovery flow:

~~~mermaid
sequenceDiagram
    participant APP as Spring Boot app
    participant DB as Operation database
    participant Q as Durable queue
    participant W as Worker
    participant PR as Provider
    participant P as Platform

    APP->>DB: Load non-terminal operations
    DB-->>APP: ACCEPTED / expired lease / due retry
    APP->>DB: Reserve recoverable operations
    APP->>Q: Re-enqueue operation IDs
    Q-->>W: Deliver job
    W->>DB: Load operation and checkpoint
    W->>PR: Reconcile provider state
    PR-->>W: Current resource/operation status
    W->>DB: Resume phase and persist progress
    P->>APP: GET last_operation
    APP->>DB: Read durable operation state
    DB-->>APP: in progress / succeeded / failed
    APP-->>P: OSB last_operation response
~~~

### Startup sequence

1. Initialize configuration and database connections.
2. Apply database migrations before workers read the new schema.
3. Initialize repositories and provider adapters.
4. Enable API readiness according to deployment policy.
5. Start the outbox publisher and worker recovery.
6. Scan operations needing continuation in bounded batches.
7. Resume polling providers and updating status.

The API can become ready before every operation is recovered as long as last_operation can still read durable state. However, readiness policy must ensure the database and components needed to respond are operational. If the database is not ready yet, never return fabricated states to the Platform.

Never run all operation recovery synchronously in a constructor or block the ApplicationReady event until all provider jobs finish. Some operations can take hours; recovery must be paginated, concurrency-bounded, and executed via workers.

## 7. Leases, heartbeats, and fencing tokens

When multiple worker replicas run concurrently, the broker needs a mechanism to identify which worker holds execution rights for an operation. A time-bounded lease allows another worker to take over if the old process crashes.

Example:

1. Worker A picks up the operation and writes lease_owner=A, lease_until=now+30s.
2. Worker A renews the lease periodically while still processing.
3. Process A crashes and stops sending heartbeats.
4. The lease expires.
5. Worker B picks up the operation and increments fencing_token.
6. Worker B reconciles provider state and continues.

A lease alone is insufficient to stop stale Worker A from resuming if it paused for a long time and woke back up. Therefore, each takeover must increment a fencing token. Every database update must check the current token; the provider adapter should also use generation/idempotency keys when supported by the provider.

Example SQL to reserve an operation:

~~~sql
UPDATE service_operation
SET lease_owner = :worker_id,
    lease_until = :lease_until,
    fencing_token = fencing_token + 1,
    state = 'RUNNING',
    updated_at = CURRENT_TIMESTAMP
WHERE operation_id = :operation_id
  AND state IN ('ACCEPTED', 'QUEUED', 'RUNNING', 'RETRY_WAIT', 'RECONCILING')
  AND (lease_until IS NULL OR lease_until < CURRENT_TIMESTAMP);
~~~

The worker must check the updated row count. If it is 0, the worker does not own the operation and must not perform side effects. When writing checkpoints or results, include both operation ID and fencing token in the update predicate.

### Heartbeats and lease duration

The lease must be longer than the heartbeat interval with sufficient margin for network/database latency. Do not pick a lease so short that healthy workers keep losing ownership, nor so long that crash recovery becomes sluggish.

If a worker performs a long provider call, renew the lease while waiting or save the provider operation ID and yield the worker for later polling. Never hold a database transaction open across a long provider call.

## 8. Checkpoints and resuming at the right phase

An operation typically consists of multiple steps. A checkpoint records the last completed step and the data needed to continue. Database provisioning example:

~~~text
operation: provision-7f31a9
phase: WAIT_DATABASE_READY
checkpoint:
  database_resource_id: db-provider-8821
  network_configured: true
  credentials_created: false
  last_provider_state: CREATING
~~~

After a restart, the worker does not need to recreate the network or database if the provider already created them. It loads the checkpoint, checks the resource ID, and reads the current provider state. If the database is already READY, the worker moves to the next step; if still CREATING, it keeps polling; if the provider reports FAILED, it runs retries or compensation per policy.

### Checkpoints must be saved after verifiable steps

Do not record a checkpoint before the side effect completes. For example, do not mark DATABASE_CREATED right after sending a create request if the provider only returned 202. Save the provider operation ID and phase WAIT_DATABASE_READY. Once the provider confirms the resource is ready, update the phase to DATABASE_READY.

Checkpoints should include a version/schema version so new code can read operation data created by an older application version. During rolling updates, a new worker may take over operations started by a previous version's worker. If checkpoint structure changes, provide a migration or backward-compatible reader.

## 9. Reconciling state with the provider

A crash can occur right between a provider side effect and the database commit:

1. Worker sends a resource creation request.
2. Provider creates the resource successfully.
3. The response is lost or the worker crashes.
4. The broker database has not yet saved the provider resource ID.

If a new worker calls create again without reconciling, the broker might create two databases or two clusters for the same instance.

### Reconciliation procedure

Workers should use one or more of:

- A provider idempotency token tied to the operation ID.
- Resource tags containing the broker instance ID and operation ID.
- A provider operation ID saved before polling began.
- Looking up resources by deterministic name and owner metadata.
- Reading current resource state from the provider API.

Reconciliation outcomes:

| Provider state | Broker action |
|---|---|
| Resource not yet created | Send create request with the same idempotency identity |
| Resource is creating | Save provider operation reference and continue polling |
| Resource reached target state | Record provider resource ID/checkpoint and advance phase |
| Partially created or misconfigured resource | Continue fixing, clean up, or compensate per policy |
| Resource missing after a delete attempt | Treat cleanup step as achieved after verifying scope |
| Cannot be determined | Stay in RECONCILING, retry reading state, or alert operators |

Never infer that a provider operation failed merely because the broker received no response. A timeout is an indeterminate outcome; reconciliation must run before retrying a command that could produce side effects.

### Separate provider operations

Some providers have their own asynchronous operation ID. The broker should store both the OSB operation ID and the provider operation ID:

- The OSB operation ID is used by the Platform when polling the broker.
- The provider operation ID is used by the broker when polling a cloud API or Kubernetes controller.

These two IDs have different lifecycles and scopes. Never expose the provider operation ID directly to the Platform unless the OSB contract requires it. The broker acts as an adapter translating provider state into OSB state.

## 10. Retries, backoff, and failure limits

Worker recovery must classify errors:

| Error category | Handling |
|---|---|
| Transient network error | Retry with exponential backoff and jitter |
| Provider rate limit | Respect Retry-After or quota policy |
| Provider 5xx | Bounded retry, then reconcile |
| Misconfigured provider request | Mark FAILED if not self-correctable |
| Missing permissions or expired credentials | Fail fast on retries, alert operators |
| Provider operation already completed | Record outcome, do not re-invoke side effects |
| Indeterminate outcome | Transition to RECONCILING before deciding to retry |

Retry count, next_attempt_at, and error category must be persisted durably. If the broker restarts, retry timestamps must not reset to now and cause a thundering herd of jobs running all at once.

Exponential backoff can be calculated by the formula:

\[
delay_n = \min(delay_{max}, delay_{base} \times 2^n) + jitter
\]

Jitter prevents multiple workers from retrying simultaneously after a widespread provider outage. Cap total retry duration and provide dead-letter/manual intervention for operations that cannot self-recover.

## 11. Spring Boot and Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides abstractions for implementing the service instance lifecycle and mapping OSB API requests/responses. The application should separate API handlers from operation coordinators and workers.

A reference package structure:

~~~text
broker/
  osb/
    ServiceInstanceControllerAdapter
    LastOperationControllerAdapter
  application/
    ProvisioningService
    UpdatingService
    DeprovisioningService
    OperationCoordinator
    OperationRecoveryService
  domain/
    ServiceOperation
    OperationState
    OperationCheckpoint
    ServiceInstanceState
  persistence/
    OperationRepository
    InstanceRepository
    OutboxRepository
  messaging/
    OutboxPublisher
    OperationWorker
  provider/
    DatabaseProviderAdapter
    KubernetesProviderAdapter
~~~

Class names are illustrative application organization examples, not mandatory framework-provided classes. Exact interfaces and method signatures must be checked against your installed version of Spring Cloud Open Service Broker.

### Application service creating an operation

~~~java
public AcceptedOperation accept(
        OperationCommand command) {

    return transactionTemplate.execute(status -> {
        var instance = instanceRepository.lock(command.instanceId());
        operationPolicy.validate(instance, command);

        var fingerprint = requestFingerprinter.create(command);
        var existing = operationRepository.findActive(
                command.platformId(),
                command.instanceId(),
                command.operationType(),
                fingerprint);

        if (existing != null) {
            return AcceptedOperation.from(existing);
        }

        var operation = ServiceOperation.accepted(
                command, fingerprint);
        operationRepository.save(operation);
        instanceRepository.markOperationPending(
                instance.id(), operation.id());
        outboxRepository.append(
                OperationRequested.from(operation));

        return AcceptedOperation.from(operation);
    });
}
~~~

This snippet illustrates the transaction principle, not a built-in Spring Cloud Open Service Broker API. Do not call the provider inside this transaction. The transaction only persists broker state and work intent.

### Worker processing the operation

~~~java
public void handle(OperationRequested event) {
    var claim = operationRepository.tryAcquireLease(
            event.operationId(), workerId);

    if (claim.isEmpty()) {
        return;
    }

    var operation = claim.get().operation();
    var fencingToken = claim.get().fencingToken();

    try {
        var providerState = providerAdapter.reconcile(operation);
        var result = operationExecutor.resume(
                operation, providerState);

        operationRepository.saveProgress(
                operation.id(), fencingToken, result.checkpoint());

        if (result.isComplete()) {
            operationRepository.markSucceeded(
                    operation.id(), fencingToken, result.description());
            instanceRepository.markReady(
                    operation.instanceId(), operation.id());
        } else {
            operationRepository.scheduleNextAttempt(
                    operation.id(), fencingToken, result.nextAttemptAt());
        }
    } catch (RetryableProviderException ex) {
        operationRepository.scheduleRetry(
                operation.id(), fencingToken, ex.retryAt());
    } catch (PermanentProviderException ex) {
        operationRepository.markFailed(
                operation.id(), fencingToken, safeDescription(ex));
        instanceRepository.markOperationFailed(
                operation.instanceId(), operation.id());
    }
}
~~~

The worker must check the fencing token on every state write. The provider adapter reconciles before executing the next step. If the process crashes, the lease expires and the event is redelivered, allowing a new worker to load the checkpoint and continue.

### Last operation service

The last operation handler only reads persisted data:

~~~java
LastOperationResponse getLastOperation(
        String platformId,
        String instanceId,
        String operationId) {

    var operation = operationRepository.find(
            platformId, instanceId, operationId)
        .orElseThrow(OperationNotFoundException::new);

    return switch (operation.state()) {
        case SUCCEEDED -> response("succeeded", operation.description());
        case FAILED -> response("failed", operation.description());
        default -> response("in progress", operation.description());
    };
}
~~~

This is pseudocode explaining the mapping. In practice, use the framework's response model and exact endpoint semantics per operation type. Last operation must not call the provider directly or initiate work; polling must stay lightweight, consistent, and read only state updated by workers.

## 12. Spring lifecycle, shutdown, and rolling deployments

Restarts can be graceful or abrupt. For a graceful shutdown, the application should stop accepting new jobs, give active workers a window to complete a safe phase, and release leases. If unable to finish within the grace period, workers stop at a saved checkpoint and let the operation be recovered.

Never mark FAILED simply because the JVM received SIGTERM or a container was replaced. Process termination does not prove the provider business operation failed.

A shutdown procedure:

1. Transition workers to stop accepting new messages.
2. Stop claiming new operations.
3. Finish or checkpoint the currently running phase.
4. Save the provider operation reference if already received.
5. Release leases cleanly or let them expire.
6. Close consumers, connections, and the application context.

During rolling deployments, old and new versions may run concurrently for a period. Therefore:

- Database schemas must stay compatible during the transition window.
- Old checkpoints must be readable by new workers.
- Event schemas need versioning.
- Never change the semantics of states actively used by other workers.
- Only one worker may own an operation at a time via lease/fencing.
- Never delete operations actively being polled by the Platform during deployment.

### Spring Boot startup hooks

You can use ApplicationReadyEvent, ApplicationRunner, or a scheduler to trigger recovery after required dependencies are ready. Pick the hook matching your application architecture; avoid putting all recovery logic inside constructors or static initializers.

Illustrative example:

~~~java
@Component
class OperationRecoveryListener {

    private final OperationRecoveryService recoveryService;

    OperationRecoveryListener(OperationRecoveryService recoveryService) {
        this.recoveryService = recoveryService;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void onReady() {
        recoveryService.scheduleRecoveryScan();
    }
}
~~~

scheduleRecoveryScan should schedule bounded work rather than running an unbounded scan directly on the event-publishing thread. With multiple replicas, all replicas can safely trigger scans if the repository claims operations with leases and fencing tokens.

## 13. Cloud Foundry and Kubernetes

### Cloud Foundry

When running the broker on Cloud Foundry, the application may be restaged or restarted during operations. The new process must read operations from a shared database and resume processing. Never store operations on the container's local filesystem because the filesystem can be replaced.

If the broker uses a managed database or queue service, ensure the broker's own binding credentials remain valid across restarts. When a provider API has asynchronous tasks, persist the provider task ID so the new process can continue polling.

### Kubernetes

When running the broker in Kubernetes, a Deployment may spin up new pods during rolling updates or restart pods after node failures. Workers should handle termination signals, stop claiming new jobs, and checkpoint before exiting. Leases/fencing let new pods take over operations when old pods disappear.

Never rely on a Kubernetes Pod name as a durable operation identifier. A Pod name only identifies an ephemeral process; operation IDs must be generated by the broker and stored in the database.

Kubernetes Jobs or controllers can be used to execute specific workloads, yet OSB operation status must still live in the broker. Do not treat a Kubernetes Job object reaching Complete as a complete substitute for the broker verifying the resource and updating instance state.

## 14. Securing operation data

Operation records and checkpoints may hold provider resource IDs, tenant IDs, regions, configurations, or secret references. This is operational data requiring access control.

- Only API nodes may read operations within the matching Platform/instance scope.
- Workers should only have access to operations and secrets needed for their job types.
- Never put passwords/tokens into checkpoints, outbox payloads, or error descriptions.
- Use secret references and retrieve secrets from a vault when needed.
- Encrypt sensitive data in the database and queue.
- Operation IDs should be hard to guess and always paired with authorization; never treat an ID as a credential.
- Audit secret reads, operation state changes, and manual recovery actions.
- Restrict provider details exposed in descriptions visible to the Platform.

When operators need to manually retry or resume an operation, that action must be authenticated, authorized, and audited. Do not expose internal admin endpoints that alter operation state without verifying tenant, instance, and fencing token.

## 15. Observing operations after restart

Metrics should reflect both worker health and operation age:

| Metric | Meaning |
|---|---|
| active_operations | Number of non-terminal operations |
| oldest_pending_operation_age | Age of the oldest waiting operation |
| expired_leases | Number of expired leases needing recovery |
| recovery_scan_count | Number of operations scanned/claimed after startup |
| operation_recovered_total | Number of operations successfully taken over |
| provider_reconcile_total | Number of provider state reconciliations |
| operation_retry_total | Number of retries |
| operation_failed_total | Number of terminally failed operations |
| outbox_backlog | Number of unpublished events |
| last_operation_latency | Response latency of the polling endpoint |

Logs should include operation ID, instance ID, operation type, phase, worker ID, fencing token, provider operation reference, and trace/request ID. Do not use very high-cardinality operation IDs or tenant IDs as metric labels if your monitoring system is not suited for it.

Useful alerts:

- Operation is RUNNING yet its lease has been expired for too long.
- Operation stays in RECONCILING beyond allowed duration.
- Outbox backlog grows continuously.
- Workers have no heartbeat or queue consumer lag grows.
- Operations stay in progress past SLA thresholds.
- Provider resource exists without a matching operation/instance record.

## 16. Testing crashes and recovery

Restart testing must simulate crashes across side-effect boundaries, not merely restarting the application while idle.

| Crash point | Expected outcome after restart |
|---|---|
| After saving operation, before publishing outbox | Publisher replays event |
| After publishing, before marking outbox | Event may repeat; worker creates no duplicate side effects |
| After claiming lease | Lease expires, another worker takes over |
| Before provider call | Worker executes the unrun phase |
| After provider call, before saving provider ID | Worker reconciles resource by operation tag/idempotency key |
| While provider operation is running | New worker polls saved provider operation ID |
| After saving checkpoint | Worker resumes from the next phase |
| After provider completes, before marking succeeded | Worker reconciles and verifies target state |
| After marking succeeded, before Platform polls | last_operation returns succeeded from database |
| During rolling deployment | New worker reads checkpoints and events from old version |

### Integration test suite

1. Send a provision request with accepts_incomplete=true and receive 202.
2. Verify the operation and outbox event committed.
3. Let the worker run to an observable checkpoint.
4. Stop the process or simulate the worker losing its lease.
5. Start a new worker.
6. Verify the new worker takes over the same operation ID.
7. Verify the provider has only one resource corresponding to the operation.
8. Call last_operation from a different API node.
9. Verify status is in progress while running and succeeded after completion.
10. Resend the original request and verify the broker returns an idempotent result without creating a new operation.

Include fault injection for timeouts, duplicate queue deliveries, database failovers, provider 429/5xx, lost responses after side effects, and shutdowns while waiting on providers. Verify the key invariant: an OSB instance never has two incompatible operations simultaneously holding state-modification rights.

## 17. Common design mistakes

### Storing operations in RAM

After a restart, the broker cannot find the operation even though the Platform keeps polling. Persist operations and instance state in a durable database.

### Relying solely on the queue to know work still exists

Messages can be ACKed, redelivered, or hit retention limits. The operation database is the authoritative source of state; the outbox ensures unpublished work is replayed.

### Restarting means running from scratch

Repeating provider create/update can create duplicate resources or corrupt migrations. Workers must read checkpoints and reconcile the provider before repeating side effects.

### Holding transactions open while calling the provider

Provider calls can take a long time, causing long locks and exhausting connection pools. Use short transactions to claim/save state; perform I/O outside transactions; then save results with fencing tokens.

### Using leases without fencing

An old worker can wake up after lease expiration and overwrite a new worker's state. Use fencing tokens or generations in update predicates.

### Marking FAILED on process termination

A restart does not mean the business operation failed. Keep the operation in a recoverable state, let the lease expire, and let another worker reconcile.

### Deleting operations immediately upon completion

The Platform may still be polling or retrying an old request. Retain terminal results for a sufficient retention window, then clean up per policy.

## 18. Implementation checklist

- [ ] Operation is durably persisted before the broker returns 202.
- [ ] Operation ID is saved and looked up within the right Platform/instance scope.
- [ ] Operation state, instance state, and outbox event commit consistently.
- [ ] Queue only distributes work; database is the authoritative state source.
- [ ] Workers handle duplicate messages idempotently.
- [ ] Leases, heartbeats, and fencing tokens enable safe takeover.
- [ ] Checkpoints are written after verifiable phases complete.
- [ ] Provider operation ID/resource ID are saved for polling and reconciliation.
- [ ] Recovery scan finds ACCEPTED, expired leases, and due retries.
- [ ] Recovery runs in bounded batches/concurrency without blocking startup indefinitely.
- [ ] Last_operation only reads durable state and maps OSB states properly.
- [ ] Shutdown stops claiming new jobs and checkpoints running operations.
- [ ] Rolling deployments maintain compatibility across schemas, events, and checkpoints.
- [ ] Terminal operations are retained long enough for Platform polling.
- [ ] Crash-injection tests cover database/provider/queue boundaries.
- [ ] Secrets never appear in operation payloads, checkpoints, logs, or metrics.

## Conclusion

For the Platform to continue tracking a task after a broker restart, operations must be durably persisted and transferable to another worker. A transactional outbox guarantees work is not lost between the database and queue; leases and fencing tokens prevent stale workers from overwriting newer state; checkpoints and provider reconciliation let execution resume from real state rather than blindly restarting. The last_operation API reads from the same state store and therefore continues responding consistently while workers recover. Combining these mechanisms with idempotency, bounded retries, and crash testing lets a Spring Cloud service broker preserve provision, update, and deprovision lifecycles across restarts, rolling deployments, and infrastructure failures.
