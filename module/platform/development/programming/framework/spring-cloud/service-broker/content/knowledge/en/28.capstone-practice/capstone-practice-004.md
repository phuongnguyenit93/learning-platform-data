# Moving Provisioning to Asynchronous Execution and Persisting State Durably

## 1. Capstone Objectives

In this hands-on exercise, you will upgrade a Spring Cloud Service Broker to provision service instances using the asynchronous model of the Open Service Broker API (OSB API). Instead of holding an HTTP request open for the entire duration of resource creation, the broker accepts the request, persists the operation durably, returns `202 Accepted`, and then a worker executes the job while the platform polls status via `last_operation`.

The capstone simulates a broker offering managed PostgreSQL. When the platform requests provisioning an instance, the broker must:

1. Authenticate and validate the OSB request.
2. Check whether the platform accepts asynchronous processing.
3. Create the instance record, operation record, and outbox event in a single transaction.
4. Return `202 Accepted` along with the operation ID after the transaction commits.
5. Dispatch the work to a worker via a durable queue/outbox publisher.
6. Have the worker claim the operation, call the provider adapter, and persist progress.
7. Serve the `last_operation` endpoint by reading state from a shared database.
8. Recover operations after a restart without creating duplicate databases.

This is a comprehensive exercise for the `SPRING_CLOUD_SERVICE_BROKER` module: combining the OSB API, Spring Cloud Open Service Broker, a reactive service layer, database persistence, asynchronous processing, idempotency, security, and multi-replica operations.

<badge color="success">Target Outcome</badge>

A provision request can return `202` quickly, continue processing in the background, be polled until `succeeded` or `failed`, and still recover accurately when the broker or worker restarts.

## 2. Context and Problem Scope

Suppose the platform sends a request to create a PostgreSQL database with service ID `managed-postgresql` and plan ID `standard`. The provider may take anywhere from several seconds to several minutes to create the database and configure users.

The broker should not hold the HTTP connection open for that entire period. It needs to separate two concepts:

- **Request accepted:** the broker has validated, persisted the operation, and committed to tracking the work.
- **Provisioning completed:** the provider has created the resource, the broker has saved the mapping, and the instance is ready for use.

`202 Accepted` only indicates that the request has been accepted for asynchronous processing. It does not mean the database is ready yet.

### 2.1. Overall Flow

```mermaid
sequenceDiagram
    participant P as OSB Platform
    participant API as Broker API
    participant DB as Shared Database
    participant O as Outbox Publisher
    participant Q as Durable Queue
    participant W as Provision Worker
    participant R as PostgreSQL Provider
    P->>API: PUT /v2/service_instances/{id}?accepts_incomplete=true
    API->>DB: Insert instance + operation + outbox
    DB-->>API: Commit
    API-->>P: 202 Accepted + operation ID
    O->>DB: Read pending outbox
    O->>Q: Publish operation event
    Q->>W: Deliver event
    W->>DB: Claim operation
    W->>R: Create database (idempotency key)
    R-->>W: Provider task/resource ID
    W->>DB: Persist provider task/checkpoint
    W->>R: Poll provider task
    R-->>W: Resource ready
    W->>DB: Mark instance ACTIVE, operation SUCCEEDED
    P->>API: GET .../last_operation?operation=...
    API->>DB: Read operation
    DB-->>API: SUCCEEDED
    API-->>P: 200 state=succeeded
```

### 2.2. Deliverables

- OSB provisioning endpoint supports async according to `accepts_incomplete`.
- Operation store uses a database, never an in-process `Map` as the source of state.
- Transactional outbox ensures the operation and dispatch request are written in the same transaction.
- Workers have claim/lease and protection against overwrites from stale workers.
- Provider adapter uses an idempotency key or resource lookup mechanism to prevent duplicate creation.
- `last_operation` can read the operation from any replica.
- A recovery job handles operations stuck after a restart.
- Integration tests cover success, failure, retry, restart, and concurrency.

## 3. OSB API Contract to Implement

### 3.1. Provision Request

The platform calls:

```http
PUT /v2/service_instances/inst-1001?accepts_incomplete=true HTTP/1.1
Host: broker.example.com
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
Content-Type: application/json

{
  "service_id": "managed-postgresql",
  "plan_id": "standard",
  "organization_guid": "org-01",
  "space_guid": "space-01",
  "parameters": {
    "database_name": "orders",
    "storage_gb": 50,
    "backup_enabled": true
  }
}
```

`accepts_incomplete=true` indicates that the platform accepts asynchronous processing. The broker must verify service/plan, parameters, caller permissions, and idempotency before creating an operation.

### 3.2. Response When Accepted Successfully

The broker returns `202 Accepted`:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operation": "op-provision-inst-1001-01"
}
```

The operation ID is a stable identifier for the platform to poll that specific execution. The broker must persist the operation before returning the response. Returning `202` without a durable operation record could leave the platform unable to ever look up the outcome after a process restart.

### 3.3. When the Platform Does Not Accept Async

If the request does not send `accepts_incomplete=true` and the broker cannot complete synchronously, the broker must return `422 Unprocessable Entity` with error `AsyncRequired` per the OSB contract. Never silently enqueue a background operation and return `202` when the client has not accepted async.

### 3.4. Poll Last Operation

The platform calls:

```http
GET /v2/service_instances/inst-1001/last_operation?service_id=managed-postgresql&plan_id=standard&operation=op-provision-inst-1001-01 HTTP/1.1
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
Accept: application/json
```

While running:

```json
{
  "state": "in progress",
  "description": "Creating PostgreSQL database"
}
```

When completed:

```json
{
  "state": "succeeded",
  "description": "PostgreSQL database is ready"
}
```

When failed:

```json
{
  "state": "failed",
  "description": "Provider could not create database with requested configuration"
}
```

The OSB states to return are `in progress`, `succeeded`, and `failed`. Internal states can be more granular, but they must map consistently to this contract.

## 4. Proposed Application Architecture

Split responsibilities across the following components:

| Component | Responsibility |
|---|---|
| OSB Controller / Spring Cloud endpoint | Receives HTTP, authenticates, translates request model to application command. |
| `ProvisioningApplicationService` | Validates business rules, checks idempotency, creates instance/operation/outbox. |
| `OperationRepository` | Reads/writes operations and handles claim/lease/state transitions. |
| `OutboxRepository` | Stores events to dispatch within the same transaction as the operation. |
| `OutboxPublisher` | Publishes unsent events and marks them published upon acknowledgement. |
| `ProvisionWorker` | Claims operations, orchestrates provision steps, and updates checkpoints. |
| `PostgresProviderAdapter` | Calls provider APIs, creates databases, and queries provider tasks. |
| `LastOperationService` | Reads durable operations and maps them to OSB responses. |
| `OperationRecoveryJob` | Finds stuck operations, expired leases, or undispatched outbox events. |

```mermaid
flowchart TB
    OSB[Spring Cloud OSB endpoint]
    App[ProvisioningApplicationService]
    Tx[(Database transaction)]
    Inst[(service_instance)]
    Op[(broker_operation)]
    Outbox[(outbox_event)]
    Publisher[OutboxPublisher]
    Queue[(Durable Queue)]
    Worker[ProvisionWorker]
    Provider[PostgresProviderAdapter]
    Last[LastOperationService]
    OSB --> App --> Tx
    Tx --> Inst
    Tx --> Op
    Tx --> Outbox
    Outbox --> Publisher --> Queue --> Worker --> Provider
    Worker --> Op
    Provider --> Worker
    OSB --> Last --> Op
```

Never hold a database transaction open while calling the provider over the network. Transactions should only wrap persisting/claiming/checkpointing; provider calls are an external step and must have idempotency/reconciliation.

## 5. Durable Schema Design

The schema below is a starting point for PostgreSQL. Data types, indexes, and naming can be adapted to your project's database management system.

### 5.1. Service Instance Table

```sql
CREATE TABLE service_instance (
    platform_id          VARCHAR(100) NOT NULL,
    instance_id          VARCHAR(100) NOT NULL,
    service_id           VARCHAR(100) NOT NULL,
    plan_id              VARCHAR(100) NOT NULL,
    organization_id      VARCHAR(100),
    space_id             VARCHAR(100),
    state                VARCHAR(30) NOT NULL,
    request_fingerprint  VARCHAR(128) NOT NULL,
    provider_name        VARCHAR(100) NOT NULL,
    provider_resource_id VARCHAR(255),
    created_at           TIMESTAMP NOT NULL,
    updated_at           TIMESTAMP NOT NULL,
    version              BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (platform_id, instance_id)
);
```

The primary key includes `platform_id` to prevent collisions if the broker serves multiple platforms and IDs are unique only within each platform. `request_fingerprint` helps distinguish equivalent retry requests from conflicting requests.

### 5.2. Operation Table

```sql
CREATE TABLE broker_operation (
    operation_id      VARCHAR(120) PRIMARY KEY,
    platform_id       VARCHAR(100) NOT NULL,
    instance_id       VARCHAR(100) NOT NULL,
    operation_type    VARCHAR(40) NOT NULL,
    state             VARCHAR(40) NOT NULL,
    current_step      VARCHAR(80),
    provider_task_id  VARCHAR(255),
    provider_resource_id VARCHAR(255),
    retry_count       INTEGER NOT NULL DEFAULT 0,
    next_attempt_at   TIMESTAMP,
    lease_owner       VARCHAR(120),
    lease_until       TIMESTAMP,
    fencing_token     BIGINT NOT NULL DEFAULT 0,
    version           BIGINT NOT NULL DEFAULT 0,
    error_code        VARCHAR(100),
    error_description VARCHAR(500),
    created_at        TIMESTAMP NOT NULL,
    updated_at        TIMESTAMP NOT NULL,
    completed_at      TIMESTAMP,
    FOREIGN KEY (platform_id, instance_id)
        REFERENCES service_instance(platform_id, instance_id)
);

CREATE INDEX idx_operation_instance_created
    ON broker_operation(platform_id, instance_id, created_at);

CREATE INDEX idx_operation_recovery
    ON broker_operation(state, next_attempt_at, lease_until);
```

Never store passwords, access tokens, or private keys directly in the operation record. If a worker needs provider credentials, store a reference to a secret manager or encrypted credential store.

### 5.3. Transactional Outbox Table

```sql
CREATE TABLE outbox_event (
    event_id       VARCHAR(120) PRIMARY KEY,
    aggregate_id   VARCHAR(120) NOT NULL,
    event_type     VARCHAR(80) NOT NULL,
    payload        TEXT NOT NULL,
    created_at     TIMESTAMP NOT NULL,
    published_at   TIMESTAMP,
    publish_attempts INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_event(published_at, created_at);
```

`aggregate_id` in this exercise is the operation ID. The payload should be versioned so workers can read events produced by an earlier broker version. Never place secrets in queue/outbox payloads.

## 6. Defining the State Machine

### 6.1. Operation State

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING
    RUNNING --> WAITING_PROVIDER
    WAITING_PROVIDER --> RUNNING
    RUNNING --> RETRY_WAIT
    RETRY_WAIT --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> RECONCILIATION_REQUIRED
    WAITING_PROVIDER --> RECONCILIATION_REQUIRED
    RECONCILIATION_REQUIRED --> RUNNING
    SUCCEEDED --> [*]
    FAILED --> [*]
```

Meanings:

| Internal State | Meaning | OSB last-operation |
|---|---|---|
| `PENDING` | Committed, waiting for a worker to claim. | `in progress` |
| `RUNNING` | Worker is executing a step. | `in progress` |
| `WAITING_PROVIDER` | Provider returned a task ID; waiting for provider completion. | `in progress` |
| `RETRY_WAIT` | Transient error, waiting for next retry time. | `in progress` |
| `RECONCILIATION_REQUIRED` | Provider outcome undetermined; lookup required before continuing. | `in progress` |
| `SUCCEEDED` | All required steps completed and persisted. | `succeeded` |
| `FAILED` | Operation failed permanently or cleaned up per policy. | `failed` |

Do not transition to `SUCCEEDED` simply because the provider returned HTTP 2xx on the initial call. You must verify that the resource is ready and that the broker has persisted the provider resource ID/mapping.

### 6.2. Instance State

```text
REQUESTED -> PROVISIONING -> ACTIVE
                         -> FAILED
```

Instance state describes the lifecycle of the resource; operation state describes a single execution. Do not merge these two concepts into one column because an instance can undergo multiple operations during its lifetime, such as provision, update, and deprovision.

## 7. Request Handling in the Application Service

The Spring Cloud Open Service Broker controller invokes the corresponding service interface. Business logic should live in the application service so it can be tested independently.

Pseudocode:

```java
public Mono<AcceptedOperation> acceptProvision(ProvisioningCommand command) {
    return transactionOperator.transactional(
        instanceRepository.find(command.platformId(), command.instanceId())
            .flatMap(existing -> handleDuplicateOrConflict(existing, command))
            .switchIfEmpty(Mono.defer(() ->
                instanceRepository.insertProvisioning(command)
                    .then(operationRepository.insertPending(command))
                    .flatMap(operation ->
                        outboxRepository.insertProvisionEvent(operation)
                            .thenReturn(operation))
            ))
    );
}
```

This is an illustrative skeleton; handling of `switchIfEmpty`, the transaction operator, and duplicate races must be adapted to your actual repository implementation. Database unique constraints remain the final safeguard when two concurrent requests both observe "not found".

Mandatory sequence:

1. Canonicalize the request and compute the fingerprint.
2. Validate service ID, plan ID, parameters, and authorization.
3. Look up the instance within platform scope.
4. If it already exists, compare fingerprints and apply OSB idempotency semantics.
5. If it does not exist, insert the instance as `PROVISIONING`.
6. Insert the operation as `PENDING`.
7. Insert the outbox event in the same transaction.
8. Commit before returning the acceptance response.

If inserting the instance hits a unique constraint violation due to a competing request, re-read the winning record and handle it as a duplicate/conflict. Never catch the exception and create another instance with a random ID.

## 8. Connecting to Spring Cloud Open Service Broker

In the framework adapter layer, implement `ServiceInstanceService` to receive provision requests and return responses per the OSB API. Concrete methods typically follow a reactive signature:

```java
@Service
class BrokerServiceInstanceService implements ServiceInstanceService {

    private final ProvisioningApplicationService provisioning;
    private final AsyncAcceptancePolicy asyncPolicy;

    BrokerServiceInstanceService(
            ProvisioningApplicationService provisioning,
            AsyncAcceptancePolicy asyncPolicy) {
        this.provisioning = provisioning;
        this.asyncPolicy = asyncPolicy;
    }

    @Override
    public Mono<CreateServiceInstanceResponse> createServiceInstance(
            CreateServiceInstanceRequest request) {

        ProvisioningCommand command = ProvisioningCommand.from(request);

        return asyncPolicy.acceptsIncomplete(request)
            .flatMap(accepted -> {
                if (!accepted) {
                    return Mono.error(new AsyncRequiredException());
                }
                return provisioning.acceptProvision(command);
            })
            .map(operation -> CreateServiceInstanceResponse.builder()
                .async(true)
                .operation(operation.operationId())
                .build());
    }
}
```

`AsyncAcceptancePolicy` and `AsyncRequiredException` are application-level abstractions in this example. Map them to the exact request accessors and exception/error mappings for your Spring Cloud Open Service Broker version. The framework's response builder must be configured to emit `202 Accepted`, the async flag, and the operation ID per the corresponding API version.

The key point is that the service method only persists and accepts the operation; it does not wait for the provider to finish creating the database. Do not call `.block()` or `.subscribe()` inside the service to trigger background work. Dispatching belongs to the outbox/worker pipeline.

## 9. Transactional Outbox and Worker Dispatch

If the application writes the operation and publishes a message in two separate operations, work can be lost if the process crashes in between. The outbox pattern solves this by writing the operation and the dispatch event in the same database transaction.

Outbox publisher:

1. Read a batch of unpublished events.
2. Publish a message containing `event_id`, `operation_id`, and `payload_version`.
3. Wait for queue acknowledgement.
4. Set `published_at` and increment the attempt count.
5. If the publisher crashes before step 4, the event may be redelivered; workers must handle this idempotently.

Never mark an event as published before the queue acknowledges receipt. Do not delete events immediately after publishing; keep them according to retention for investigation and reconciliation.

Example message:

```json
{
  "event_id": "evt-1001-01",
  "event_type": "PROVISION_SERVICE_INSTANCE",
  "payload_version": 1,
  "operation_id": "op-provision-inst-1001-01",
  "platform_id": "cf-prod",
  "instance_id": "inst-1001"
}
```

The message does not need to carry full parameters if the worker can read the persisted command from the database. This reduces sensitive data on the queue and prevents payload drift from the operation record.

## 10. Safe Worker Operation Claiming

Receiving an event does not mean a worker owns the operation. It must claim the operation in the database. A conditional update can be used:

```sql
UPDATE broker_operation
SET state = 'RUNNING',
    lease_owner = :worker_id,
    lease_until = :lease_until,
    fencing_token = fencing_token + 1,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE operation_id = :operation_id
  AND state IN ('PENDING', 'RETRY_WAIT')
  AND (lease_until IS NULL OR lease_until < CURRENT_TIMESTAMP);
```

Only the worker whose update affects 1 row proceeds to the next step. If 0 rows are affected, the worker should re-read the operation: it may have been claimed by another worker, already completed, or not yet reached its retry time.

Leases have a bounded duration so operations are not locked permanently when a process dies. Workers must heartbeat/renew their lease while working. If a lease expires and another worker reclaims it, the new `fencing_token` must be greater than the old token.

Every operation state update must validate `lease_owner` and `fencing_token`. A stale worker must never overwrite a newer worker's results after losing its lease.

Never hold a database row lock while calling the provider. Claim and checkpoint in short transactions; run provider calls outside transactions.

## 11. Provider Adapter and Idempotency

The provider adapter is responsible for translating business commands into API requests for the PostgreSQL provisioning system.

Example abstraction:

```java
public interface DatabaseProvider {
    Mono<ProviderProvisionResult> createDatabase(
            ProvisioningCommand command,
            String idempotencyKey);

    Mono<ProviderTaskStatus> getTaskStatus(String providerTaskId);
}
```

`idempotencyKey` should be stable per operation, such as the operation ID. If the provider supports idempotency keys, retrying the same operation will not create a new database. If the provider does not support them, the broker must attach an ownership tag/metadata and look up existing resources before resending create.

Provider outcomes generally fall into one of these categories:

- **Completed:** the database is ready and has a resource ID.
- **Accepted:** the provider returns a task ID; the broker saves the task ID and transitions the operation to `WAITING_PROVIDER`.
- **Retryable failure:** timeout, rate limit, or transient error; schedule a retry with backoff.
- **Permanent failure:** invalid quota/policy/parameters; transition to `FAILED` after required cleanup.
- **Unknown outcome:** request timed out and it is unclear whether the provider created the resource; transition to `RECONCILIATION_REQUIRED` and look up before retrying.

Never assume every timeout means "the provider did nothing." That is a common cause of duplicate resources.

## 12. Completing Provisioning and Updating State

When the provider reports the database is ready, the worker must:

1. Verify that the provider task is in a terminal success state.
2. Retrieve the provider resource ID, endpoint, and required metadata.
3. Store the provider resource mapping in the instance record.
4. Update the instance to `ACTIVE`.
5. Update the operation to `SUCCEEDED` with `completed_at`.
6. Release the lease.
7. Record audit/metrics tagged with the operation ID.

Related database updates should be committed in a single transaction to avoid an `ACTIVE` instance paired with a `RUNNING` operation, or vice versa. If provider data must be persisted across multiple steps, commit checkpoints after each verified side effect.

While a provider task is still running, the worker does not need to keep a thread busy continuously. Save `provider_task_id`, set `next_attempt_at`, and end the current execution turn. A scheduler/queue will re-enqueue the operation when the next polling time arrives.

## 13. Implementing last_operation from Shared Store

The polling endpoint must look up the operation by platform ID, instance ID, and operation ID. Never read from a local cache as the source of truth.

Pseudo implementation:

```java
public Mono<LastOperationView> getLastOperation(
        String platformId,
        String instanceId,
        String operationId) {

    return operationRepository
        .findByPlatformAndInstanceAndOperation(
            platformId, instanceId, operationId)
        .switchIfEmpty(Mono.error(new OperationNotFoundException()))
        .map(operation -> new LastOperationView(
            toOsbState(operation.state()),
            safeDescription(operation)));
}
```

This is application-layer pseudocode; the framework adapter maps it to the corresponding last-operation request/response models. Never return another instance's operation if a caller guesses an operation ID. Platform scope and access permissions must be verified.

Mapping:

| Internal state | OSB state |
|---|---|
| `PENDING` | `in progress` |
| `RUNNING` | `in progress` |
| `WAITING_PROVIDER` | `in progress` |
| `RETRY_WAIT` | `in progress` |
| `RECONCILIATION_REQUIRED` | `in progress` |
| `SUCCEEDED` | `succeeded` |
| `FAILED` | `failed` |

Descriptions should be concise, stable, and free of provider secrets, SQL, stack traces, or sensitive internal details.

## 14. Recovery After Restart

After a broker restart, the operation store is the source of data for workers to resume. The recovery job must scan for:

- Unpublished outbox events.
- Unclaimed `PENDING` operations.
- `RUNNING` operations with expired leases.
- `WAITING_PROVIDER` operations whose `next_attempt_at` has arrived.
- `RETRY_WAIT` operations ready for retry.
- `RECONCILIATION_REQUIRED` operations needing provider state verification.

Recovery procedure:

1. Read the operation and its current checkpoint.
2. Claim the operation with a new lease/fencing token.
3. If a provider task ID already exists, poll that task; do not send a new create request.
4. If the provider outcome is unknown, look up the resource by idempotency key/tag.
5. Resume from the remaining steps.
6. Commit the new state and checkpoint.
7. If retry/time limits are exceeded, emit an alert or route to manual review.

Never blindly reset all `RUNNING` operations to `PENDING` on startup. Doing so could re-run side effects that already completed.

## 15. Mandatory Testing

The capstone needs unit tests, integration tests, and fault-injection tests. Prioritize testing end-to-end behavior rather than only verifying method invocations.

| Scenario | Setup | Expected Result |
|---|---|---|
| Async provision succeeds | Provider completes after a delay. | HTTP `202`, operation persisted, polling returns `in progress` then `succeeded`, instance `ACTIVE`. |
| Async not accepted | Request omits `accepts_incomplete=true`, provider needs async. | `422 AsyncRequired`, no background operation enqueued. |
| Provider fails | Provider returns a permanent error. | Operation `FAILED`, last-operation `failed`, instance not `ACTIVE`. |
| Provider timeout with unknown outcome | Provider creates resource but response is lost. | Broker looks up by idempotency key/tag, does not create a second resource. |
| Duplicate PUT | Send identical request multiple times. | Single logical instance/operation, consistent response per OSB contract. |
| Two replicas receive same request | Send concurrent requests through load balancer. | Unique constraint and transaction prevent duplicate instances. |
| Two workers claim same event | Use a barrier to race claims. | Only one claim succeeds; fencing token protects state. |
| Crash after commit before publish | Stop publisher after transaction. | Outbox publisher emits event upon restart. |
| Crash after provider success before DB commit | Provider creates resource then worker dies. | Recovery queries provider and restores mapping without re-creating. |
| Poll from another replica | PUT on A, GET last-operation on B. | B reads the same operation from the shared database. |
| Queue redelivery | Redeliver an already processed event. | Worker recognizes terminal/claimed operation, avoids repeating side effects. |
| Overdue operation | Keep provider task pending past deadline. | Alert/reconciliation triggers; does not hang indefinitely. |

### 15.1. HTTP Integration Tests

Use `WebTestClient` for WebFlux applications or `MockMvc` for Servlet applications. Tests must pass through the real controller and security filter chain.

Example skeleton:

```java
webTestClient.put()
    .uri("/v2/service_instances/inst-1001?accepts_incomplete=true")
    .headers(headers -> headers.setBasicAuth("broker-client", "test-secret"))
    .header("X-Broker-API-Version", "2.17")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(validProvisionRequest())
    .exchange()
    .expectStatus().isAccepted()
    .expectBody()
    .jsonPath("$.operation").isNotEmpty();
```

After the request, the test must query the repository to verify the operation and outbox were committed. Asserting `202` alone is insufficient.

### 15.2. Concurrency Tests

Create a `PENDING` operation, then have two threads or worker instances race to claim it using a barrier. Assert that only one transaction succeeds in claiming it. Stop the winning worker, wait for the lease to expire, and let another worker claim with a new token. Finally, deliberately have the stale worker write state and verify the update is rejected because its fencing token is no longer valid.

### 15.3. Restart Tests

1. Send request and receive `202`.
2. Verify operation/outbox committed.
3. Stop the worker or application context.
4. Start a new worker against the same database/queue.
5. Poll last operation.
6. Verify the operation resumes and finishes properly.

Do not rely solely on fixed `Thread.sleep()` durations. Use a controllable fake provider, `StepVerifier`, Awaitility, or test schedulers with finite deadlines.

## 16. Design Mistakes to Avoid

- **Returning 202 before commit:** the platform believes the broker accepted the request while the operation might vanish.
- **Storing operations only in memory:** restarts or load balancing make `last_operation` inconsistent.
- **Writing to DB and publishing to queue separately:** crashing in between leaves operations never processed by workers.
- **Holding transactions open during provider calls:** causes long locks and degrades throughput.
- **Missing unique constraints:** concurrent requests can create two instance records.
- **Missing provider idempotency:** timeouts after provider success can create duplicate resources on retry.
- **Leases without fencing:** stale workers can overwrite newer workers' results.
- **ACKing messages too early:** messages are lost before the operation persists its checkpoint.
- **Polling from local caches:** other replicas return stale state or not found.
- **Resetting all RUNNING operations on startup:** already completed side effects may execute again.
- **Returning descriptions with raw exceptions:** may leak credentials or internal provider details.
- **No retention policy:** the platform polls older operations whose records were prematurely purged.

## 17. Capstone Implementation Phases

### Phase A — Foundation Setup

- Determine the OSB API version and Spring Cloud Open Service Broker version.
- Create database schemas for instances, operations, and outbox.
- Define platform identity, service ID, plan ID, and request fingerprint.
- Build a fake PostgreSQL provider supporting success, pending, failure, and timeout modes.

**Result:** application boots, migrations run, and repositories have baseline tests.

### Phase B — Accepting Async Requests

- Implement the provision command and validation.
- Check `accepts_incomplete`.
- Persist instance, operation, and outbox in a transaction.
- Return `202` with the operation ID after commit.
- Handle duplicate requests and request conflicts.

**Result:** HTTP integration tests prove the operation exists immediately after the response.

### Phase C — Dispatch and Worker

- Implement the outbox publisher.
- Implement worker claiming via leases.
- Add fencing tokens and state transition guards.
- Call the provider adapter with an idempotency key.
- Persist the provider task ID and checkpoints.

**Result:** operations flow through the queue and workers can retry safely.

### Phase D — Polling and Recovery

- Implement the last-operation endpoint backed by the shared store.
- Map internal states to OSB states.
- Add a recovery job for overdue outbox/operations.
- Test restarts and polling from a different replica.

**Result:** operations remain trackable and resumable across restarts.

### Phase E — Fault Injection and Completion

- Simulate provider success with a lost response.
- Simulate two workers claiming the same operation.
- Simulate queue redelivery and publisher crashes.
- Verify secret redaction, auditing, and metrics.
- Write runbooks for stuck operations or orphaned provider resources.

**Result:** acceptance criteria met with test evidence.

## 18. Acceptance Criteria

The capstone is considered complete when all of the following conditions are demonstrated by tests or test logs:

1. Provision requests with `accepts_incomplete=true` return `202` and an operation ID.
2. Operation and outbox are committed before the response is sent.
3. Requests disallowing async receive `AsyncRequired` if the broker cannot complete synchronously.
4. Workers receive events and claim operations safely.
5. Provider success transitions the instance to `ACTIVE` and the operation to `SUCCEEDED`.
6. Provider failure transitions the operation to `FAILED`, without falsely marking the instance `ACTIVE`.
7. `last_operation` accurately returns `in progress`, `succeeded`, or `failed` from durable state.
8. Polling from another replica returns the same state.
9. Duplicate requests do not create duplicate instances or provider resources.
10. Competing workers cannot both hold valid ownership of one operation.
11. Stale workers cannot overwrite state once the fencing token changes.
12. Outbox publisher recovers after a crash without losing events.
13. Unknown provider timeouts are handled via lookup/reconciliation before recreating.
14. Restarts do not lose operations or provider mappings.
15. Logs/responses contain no passwords, tokens, or provider secrets.
16. Alerts exist for overdue operations, queue backlog, and pending reconciliations.

## 19. Handover and Operations

Upon completion, prepare a technical evidence package:

- Architecture diagram and sequence flow from OSB request to provider completion.
- Migrations/schemas for instance, operation, and outbox.
- Source code for service adapter, application service, repositories, publisher, worker, and provider adapter.
- HTTP examples for provision and last-operation.
- Test reports for success, failure, retry, restart, and concurrency.
- Configuration for timeouts, leases, retry/backoff, retention, and queue delivery.
- Dashboards/alerts for operation age, worker backlog, provider errors, and outbox delay.
- Runbooks for investigating stuck operations, orphaned provider resources, and duplicate allocations.

Runbooks must guide operators to cross-reference `platform_id`, `instance_id`, `operation_id`, provider task/resource IDs, and worker leases. Never instruct operators to manually update database state to `SUCCEEDED` without first verifying the provider resource.

## 20. Key Principles to Remember

- `202 Accepted` is a commitment that the broker persisted the work for continued processing, not a notification that the resource is ready.
- Persist instance, operation, and outbox in the same transaction before returning `202`.
- Use a shared database so all replicas read the exact same state.
- Outboxes and queues typically have at-least-once delivery; workers must be idempotent.
- Claim/lease/fencing tokens coordinate workers and prevent stale workers from overwriting state.
- Provider idempotency keys or tag-based lookups protect against duplicate side effects on timeout.
- Store provider task IDs and checkpoints so work can resume after restarts.
- `last_operation` reads only durable state and must validate platform/instance/operation scope.
- Tests must cover crash windows, retries, duplicate requests, worker concurrency, and unknown provider outcomes.
- Business state must never depend on the lifetime of a Pod, thread, or in-memory object.

## References

- [Open Service Broker API v2.17](https://github.com/openservicebrokerapi/servicebroker/blob/v2.17/spec.md): provisioning, `accepts_incomplete`, asynchronous operations, and the last-operation contract.
- [Spring Cloud Open Service Broker 4.4.1 Reference](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/): service interfaces, request/response models, and asynchronous operation support.
- [Spring Framework – Reactive Transactions](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html): transaction management for reactive applications.
- [PostgreSQL – Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row-level locking and transaction concurrency.
- [Microservices.io – Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html): persisting business state and event dispatch in the same transaction.
- [Kubernetes – Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): termination and graceful shutdown of workers running inside Pods.
