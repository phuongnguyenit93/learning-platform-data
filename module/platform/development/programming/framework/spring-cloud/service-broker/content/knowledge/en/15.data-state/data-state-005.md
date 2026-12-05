# Transaction Boundaries Between the Broker Database and Infrastructure APIs

A service broker frequently has to update its internal database and call an infrastructure provider API within the same business action. For example, when the platform requests provisioning PostgreSQL, the broker needs to record the service instance and operation, call the provider to create the database, and then persist the external resource ID along with the new state. These two systems do not participate in a single database transaction, so you cannot assume that a `@Transactional` annotation will make both the SQL operations and the HTTP request to the provider commit or roll back together.

In `SPRING_CLOUD_SERVICE_BROKER`, this boundary determines whether the broker can recover from timeouts, process restarts, retries, and partial failures. Proper design requires separating local database transactions from external side effects, durably recording work intent, calling the provider with an idempotency key whenever possible, and reconciling state whenever it is uncertain whether the provider executed the operation.

## 1. Why is there no single shared transaction?

Suppose a broker processes a provision request in a naive way:

```java
@Transactional
public void provision(String instanceId, ProvisionRequest request) {
    instanceRepository.save(new ServiceInstance(instanceId, "PROVISIONING"));
    ProviderResource resource = providerClient.create(request);
    instanceRepository.save(new ServiceInstance(
            instanceId, "AVAILABLE", resource.id()));
}
```

`@Transactional` typically manages the transaction of a resource manager configured for Spring, such as a JDBC database. The HTTP client calling the provider is an independent system. When the provider creates the database successfully but the final SQL statement fails, the database transaction may roll back while the external database still exists. Conversely, if the database transaction commits but the provider request fails, the broker may hold an instance record with no underlying resource.

You cannot solve this problem by holding the SQL transaction open for the duration of the HTTP call. That still does not create an atomic commit across the two systems, while holding connections and locks open for a long time increases contention, timeouts, and the risk of exhausting the connection pool.

### Two systems, two commit outcomes

| System | Control scope | What the broker can guarantee |
|---|---|---|
| Broker database | SQL transaction managed by the broker | Changes within the same local transaction commit or roll back together. |
| Provider API | External system with its own network and state | The broker only knows the result returned by the provider or state that can be queried/reconciled. |

If the provider does not participate in the same distributed transaction coordinator and does not support a shared commit protocol, the broker has no mechanism to automatically roll back provider side effects when SQL rolls back. For most HTTP integrations, you must design around eventual consistency, durable operations, and compensation/reconciliation.

## 2. Failure windows between the database and the provider

An operation can fail at several different points. You must distinguish a request that never reached the provider, a provider that has not executed the side effect, a provider that executed it but whose response was lost, and a provider that returned success before the broker saved the result.

| When failure occurs | Possible remaining state | Recovery approach |
|---|---|---|
| Before local transaction commits | No durable operation yet | Platform retries; broker accepts the new request under the same identifier. |
| After recording operation but before dispatching job | Operation remains in DB, no side effect yet | Outbox dispatcher continues dispatching the job. |
| Request did not reach provider or was rejected | Operation pending or failed | Retry according to error classification and policy. |
| Provider created resource but response timed out | Resource may exist, broker lacks external ID | Look up by idempotency key, correlation ID, or ownership tag; do not recreate blindly. |
| Provider returned success but broker failed to commit result | Resource exists, DB remains in prior state | Worker retries/reconciles and records the existing resource. |
| DB saved result but message was not acked | Operation completed, message may be redelivered | Consumer deduplicates by operation ID and state/version. |

The hardest part is that a timeout does not prove the provider did not perform the operation. An HTTP timeout only indicates that the broker did not receive a response in time. If the broker immediately calls `create` again, it could create two databases or two sets of credentials.

## 3. Separating local transactions from external side effects

A durable flow is typically divided into three phases:

1. **Record intent:** in a short database transaction, create or update the service instance, create the operation, and write an outbox event.
2. **Execute side effect:** after the transaction commits, the worker picks up the event, calls the provider, and uses a stable idempotency key/correlation ID.
3. **Record outcome:** in another local transaction, save the external resource ID, operation state, next step, and normalized error description.

For long-running actions, the broker can return `202 Accepted` after the first transaction commits and the operation has been durably persisted. The platform polling `last_operation` reads state from the database. Never return `202` just because a job was placed into in-process memory.

```mermaid
sequenceDiagram
    autonumber
    participant Platform
    participant Broker
    participant DB as Broker Database
    participant Outbox as Outbox Dispatcher
    participant Worker
    participant Provider

    Platform->>Broker: PUT service instance
    Broker->>DB: BEGIN
    Broker->>DB: Save instance + operation + outbox event
    Broker->>DB: COMMIT
    Broker-->>Platform: 202 Accepted + operation ID
    Outbox->>DB: Read pending outbox event
    Outbox->>Worker: Deliver operation ID
    Worker->>Provider: Create resource + idempotency key
    Provider-->>Worker: External resource ID
    Worker->>DB: BEGIN
    Worker->>DB: Save external ID + AVAILABLE + operation succeeded
    Worker->>DB: COMMIT
    Platform->>Broker: GET last_operation
    Broker->>DB: Read operation state
    DB-->>Broker: succeeded
    Broker-->>Platform: state=succeeded
```

## 4. Transactional Outbox

The Transactional Outbox solves the problem of writing to the database and publishing a message for a worker. Instead of committing the instance record and then calling a queue separately, the broker writes the operation and the outbox event in the same local transaction.

Example minimal tables:

| Table | Representative fields | Role |
|---|---|---|
| `service_instance` | `instance_id`, `service_id`, `plan_id`, `state`, `version` | Instance lifecycle state. |
| `operation` | `operation_id`, `instance_id`, `type`, `state`, `attempt_count` | Track OSB API work. |
| `outbox_event` | `event_id`, `aggregate_id`, `event_type`, `payload`, `created_at`, `published_at` | Record work to be dispatched. |

Example transaction creating an operation:

```java
@Service
public class ProvisionCommandService {
    private final ServiceInstanceRepository instances;
    private final OperationRepository operations;
    private final OutboxRepository outbox;

    @Transactional
    public String startProvision(ProvisionCommand command) {
        ServiceInstance instance = ServiceInstance.provisioning(command);
        instances.insert(instance);

        Operation operation = Operation.provisioning(
                command.operationId(), command.instanceId());
        operations.insert(operation);

        outbox.insert(OutboxEvent.provisionRequested(
                command.operationId(), command.instanceId()));

        return operation.id();
    }
}
```

Here, the three records commit or roll back together. If the process stops right after commit, the outbox event remains in the database and the dispatcher can republish it after startup. If the transaction rolls back, no operation is confirmed and no orphaned event exists.

### Dispatcher and at-least-once delivery

The dispatcher reads unpublished events, sends them to the message broker or hands them off to workers, and then marks them published. A case can occur where the message is sent but the process stops before updating `published_at`; upon restart, the dispatcher sends the event again. Therefore, the Outbox typically provides **at-least-once** semantics and does not automatically guarantee exactly-once side effects.

Consumers/workers must deduplicate by `event_id` or `operation_id`. Marking an event as processed and updating operation state require appropriate transactions/unique constraints. Even if a message is delivered twice, only one valid business execution is allowed to produce a new side effect.

## 5. Idempotency when calling the provider

Idempotency allows an action to be sent multiple times while producing only a single business outcome. The broker should generate a stable idempotency key for the operation and send it to the provider if the API supports it.

Example:

```http
POST /v1/databases HTTP/1.1
Host: provider.example.internal
Idempotency-Key: provision-instance-123-op-456
Content-Type: application/json

{
  "name": "broker-instance-123",
  "engine": "postgresql",
  "size": "small",
  "labels": {
    "managed-by": "spring-cloud-service-broker",
    "broker-instance-id": "instance-123"
  }
}
```

If the provider receives the same idempotency key again, it should return the previous execution's result or the same resource instead of creating a new one. Check the actual semantics: key retention duration, uniqueness scope, handling of differing request bodies, and result lookup capabilities.

If the provider does not support idempotency keys:

- Use a deterministic resource name or external correlation ID if the provider allows it.
- Attach an ownership tag/label containing the broker instance ID so the resource can be located later.
- Before retrying creation, query the provider by the stored key or tag.
- Save the external resource ID as soon as possible and use it for subsequent updates/deletes.
- Use internal unique constraints/locks to prevent two workers from processing the same instance simultaneously.
- If you cannot determine whether the provider executed the action, transition the operation to `UNKNOWN`/`RECONCILIATION_REQUIRED` and reconcile instead of creating another resource.

Do not generate a new idempotency key for every retry. The key must represent the same logical business action, such as a specific provision operation. A new update or deprovision gets its own operation ID.

## 6. Sagas and compensation

A workflow with multiple side effects cannot be rolled back by a single SQL transaction. A Saga splits the workflow into stateful steps and, where possible, compensating actions.

Example of provisioning a PostgreSQL service:

| Step | Side effect | Possible compensation |
|---|---|---|
| 1 | Create network endpoint | Delete endpoint if no consumers exist yet. |
| 2 | Create database | Delete database if no data needs to be retained. |
| 3 | Create monitoring configuration | Remove monitoring configuration. |
| 4 | Record AVAILABLE state | Transition to error/cleanup state if prior steps did not complete. |

Not every side effect has a safe compensation. For instance, deleting a database may be irreversible if no backup exists. Deprovisioning is also generally a destructive action, so once a resource has been deleted, an SQL rollback cannot be treated as restoring the resource. The broker should be designed for forward recovery: continuing the remaining cleanup steps, or requesting intervention when self-recovery is impossible.

A saga record can store `saga_id`, `operation_id`, `current_step`, `completed_steps`, `compensation_state`, and `last_error_code`. Do not store raw provider responses or secrets in the saga record.

## 7. Desired state and observed state

For reconciliation, the broker should distinguish:

- **Desired state:** the state the broker is trying to achieve, e.g., `AVAILABLE` after provision or `DEPROVISIONED` after delete.
- **Observed state:** the state the broker has confirmed from the provider or a verified operation result.

For example, after the platform requests provision, desired state is `AVAILABLE`, while observed state may be `CREATING`. When the provider returns an external ID, the broker persists it and queries the provider to confirm `READY`. If a worker stops midway, a reconcile job compares desired/observed state to continue processing.

Do not record `AVAILABLE` merely because the create command was sent. Likewise, do not record `DEPROVISIONED` just because an HTTP DELETE was dispatched. Final state must rest on provider confirmation or sufficiently reliable evidence per the provider contract.

A data model may include:

```text
service_instance
  instance_id
  service_id
  plan_id
  desired_state
  observed_state
  external_resource_id
  version
  updated_at

operation
  operation_id
  instance_id
  operation_type
  state
  current_step
  attempt_count
  next_retry_at
  last_error_code
  started_at
  finished_at

outbox_event
  event_id
  operation_id
  event_type
  payload
  published_at
```

These fields are a suggested model; the actual schema must reflect the provider type, audit requirements, retention, and system load.

## 8. Transaction boundaries per OSB API operation

### Provision

In the first transaction, the broker validates the request, creates the instance in `PROVISIONING`, creates the operation, and writes the outbox event. After commit, the worker calls the provider. When the provider succeeds, the worker opens a new transaction to save the external resource ID and transition observed state and operation to `succeeded`.

If the provider fails before creating the resource, the worker saves the normalized error and decides on retry. If the provider created the resource but the broker lost the response, the worker locates the resource by idempotency key or ownership tag.

### Update

The broker saves the target plan/configuration and the update operation in a local transaction. The worker applies the change to the provider and then records the new observed state. If the update involves multiple steps, record step-by-step progress along with compensation or forward recovery. Do not mark the current plan updated successfully before the provider reaches the target configuration per policy.

### Bind

The broker creates a binding record in `CREATING` and an outbox event. The worker creates dedicated credentials/access permissions for the binding. After confirming that the credentials have been created and stored securely, the broker transitions the binding to `ACTIVE`. If the provider creates the user but the DB commit fails, the worker must look it up by binding ID/idempotency key or revoke the newly created credentials in a controlled compensating step.

### Unbind and deprovision

The broker records revocation intent and the operation before calling the provider. The worker revokes credentials or deletes resources using the stored external ID. DELETE generally needs to be idempotent: if the provider confirms the resource no longer exists, the delete step can be considered complete after verifying the exact resource. Tombstone records help detect duplicate requests and support auditing.

## 9. Transactions in Spring: scope and usage

`@Transactional` should surround local changes that need to be atomic, such as saving the instance, operation, and outbox event. HTTP communication with the provider should happen after that transaction commits.

Command service example:

```java
@Service
public class InstanceCommandService {
    private final InstanceRepository instances;
    private final OperationRepository operations;
    private final OutboxRepository outbox;

    @Transactional
    public Operation startProvision(ProvisionCommand command) {
        ServiceInstance instance = instances.insertProvisioning(command);
        Operation operation = operations.insertProvisionOperation(command);
        outbox.insert(OutboxEvent.provisionRequested(operation.id(), instance.id()));
        return operation;
    }
}
```

The worker calls the provider outside the local transaction:

```java
@Component
public class ProvisionWorker {
    private final ProviderClient provider;
    private final ProvisionResultRecorder recorder;

    public void process(ProvisionJob job) {
        ProviderResult result = provider.create(
                job.request(), job.idempotencyKey());
        recorder.recordSuccess(job.operationId(), result);
    }
}
```

The result recorder uses a new transaction or short local transaction to save the outcome:

```java
@Service
public class ProvisionResultRecorder {
    private final InstanceRepository instances;
    private final OperationRepository operations;

    @Transactional
    public void recordSuccess(String operationId, ProviderResult result) {
        Operation operation = operations.lockById(operationId);
        instances.markAvailable(
                operation.instanceId(), result.externalResourceId());
        operations.markSucceeded(operationId);
    }
}
```

This is an illustrative structure. You must check the operation state/version before writing so an older worker cannot overwrite a newer operation's result or write `AVAILABLE` after the instance has already moved to `DEPROVISIONING`.

### Avoiding self-invocation and understanding propagation

Spring proxies typically apply `@Transactional` when a method is invoked through the proxy. Calling another transactional method via `this.someMethod()` inside the same bean can bypass the proxy and fail to open a transaction as expected. Separate command services, result recorders, and repositories into beans with clear boundaries, or use a transaction template when explicit control is needed.

`REQUIRES_NEW` can be useful for certain independent error/result-recording transactions, but it does not make provider calls atomic. Do not use propagation to mask external side effects. Transactions should be short, have timeouts, and hold locks only when updating local data.

### Reactive and R2DBC

In a WebFlux/reactive stack, Spring provides reactive transaction management for R2DBC. `@Transactional` on a reactive method binds the transaction to the Reactor context when configured with the proper transaction manager. Do not mix blocking JDBC transactions with a reactive chain and assume transaction context automatically propagates across threads.

Do not call `.block()` on the event loop just to keep a transaction open while calling the provider. Keep reactive transactions short around DB operations, completing before calling infrastructure APIs. If the provider client is blocking, isolate it on an appropriate scheduler or use a non-blocking client.

## 10. Concurrency and optimistic locking

Two workers may simultaneously receive events for the same instance. The platform may also send an update and a deprovision nearly simultaneously. The broker needs mechanisms to prevent invalid state transitions:

- Unique constraints on `instance_id`, `operation_id`, `event_id`, and binding ID per the data model.
- A version column for optimistic locking.
- Worker claims/leases so only one worker processes an operation at a time.
- Checking current state before every side effect and before committing results.
- Using conditional state transitions, e.g., only moving `PROVISIONING` to `AVAILABLE` if version and operation ID still match.
- Never holding row locks while waiting on provider HTTP calls; claim the operation and release the transaction before making network calls.

Conditional update example:

```sql
UPDATE service_instance
SET observed_state = 'AVAILABLE',
    external_resource_id = :resource_id,
    version = version + 1
WHERE instance_id = :instance_id
  AND desired_state = 'AVAILABLE'
  AND version = :expected_version;
```

If the number of updated rows is 0, the state has changed or the worker is stale. Never ignore this result; the worker must re-read the operation/instance and decide whether to skip, reconcile, or run compensation.

## 11. Partial failures and reconciliation

Reconciliation is the process of comparing the state stored by the broker with the actual state on the provider, and bringing them into alignment according to policy. It is necessary because certain failure windows cannot be resolved merely by retrying the same request.

Examples:

- The database was created, but the external ID was never saved in the broker.
- The broker recorded `DEPROVISIONING`, but the worker never received the message.
- The provider deleted the resource, but the response timed out.
- Credentials were created, but the binding record never transitioned to `ACTIVE`.
- The provider changed state outside the broker or an operator intervened manually.

A reconcile job can search for resources by ownership tag, external correlation ID, or idempotency key, then update `observed_state` and the external ID. If the resource exists while desired state is `DEPROVISIONED`, reconciliation continues cleanup. If desired state is `AVAILABLE` but the provider has no resource, the broker can retry creation or flag an error requiring intervention depending on recoverability.

Do not automatically delete any resource not found in the DB. The provider may host shared resources or resources managed by other systems. Act only on resources with verifiable ownership within the broker's scope.

## 12. Timeouts, retries, and provider error classification

Not every error should be retried:

| Error | Handling direction |
|---|---|
| Connect timeout before sending request | Can retry with the same idempotency key. |
| Read timeout after provider may have executed side effect | Query state before retrying. |
| HTTP 429 / rate limit | Honor `Retry-After`, backoff, and jitter. |
| Transient HTTP 5xx | Limited retries if operation is idempotent or has a lookup mechanism. |
| HTTP 4xx due to invalid request | Do not retry blindly; mark as business error. |
| Authentication/authorization failure | Fail fast without retrying; alert on provider credential configuration. |
| Resource conflict | Re-read resource by external ID/tag and reconcile. |

Each operation should have an overall timeout, per-step timeouts, maximum attempt count, and `next_retry_at`. Retries must survive restarts; do not rely solely on a loop inside an HTTP request. Logs should contain only normalized error codes, operation IDs, and correlation IDs—no secrets or raw requests/responses.

## 13. Deprovision and compensation do not equal rollback

During deprovision, the provider may successfully delete a database while the broker fails to record the final state. Retrying DELETE needs to recognize that the resource is already gone and proceed to record `DEPROVISIONED`. If the provider returns not found, treat it as success only after external ID and ownership are verified.

If cleanup involves multiple steps and one step fails, the broker should not try to "roll back" by recreating every deleted resource. Recreating could lose data or produce a different resource. For destructive operations, forward recovery is usually more appropriate: continue deleting the remaining components, keep a `DEPROVISION_FAILED` state if needed, and route to an operations queue.

A minimal tombstone can keep the instance ID, service/plan ID, processed external ID, operation ID, final state, and completion timestamp. Do not keep credentials or sensitive parameters merely to serve retries.

## 14. Testing transaction boundaries

Tests should simulate failures at every window between the DB and the provider, not just the happy path.

| Scenario | What to verify |
|---|---|
| DB transaction rolls back before commit | No outbox event is published and the provider is not called. |
| Process stops after commit before dispatch | Outbox event remains and is dispatched after restart. |
| Dispatcher sends duplicate event | Worker deduplicates and does not create duplicate resources. |
| Provider creates resource but response times out | Reconcile/lookup finds the resource and does not create a second one. |
| Provider succeeds, DB result write fails | Retry records the same external resource ID. |
| Worker restarts between saga steps | Resumes from saved step or runs controlled compensation. |
| Update races with deprovision | Version/state check prevents older worker from overwriting newer state. |
| Provider returns 429/5xx | Retries according to backoff and limits. |
| Provider returns permanent 4xx | Does not retry indefinitely; operation transitions to failed. |
| Deprovision retried after resource deleted | Does not delete a different resource; final state recorded properly. |

Use a controllable fake provider that can inject side-effect timing and timeouts to reproduce "provider created resource but response was lost". For outbox, verify messages can be delivered multiple times while producing only one business outcome. For the database, verify unique constraints, optimistic locks, and actual rollbacks work.

## 15. Design checklist

- SQL transactions wrap only local changes requiring atomicity.
- Do not hold transactions/DB connections while waiting on provider HTTP calls.
- Operation and outbox event are written in the same transaction before returning `202`.
- Outbox dispatcher and workers can resume after restarts.
- Messages are treated as at-least-once; workers deduplicate by operation/event ID.
- Provider calls use idempotency keys or ownership/external ID lookup mechanisms.
- Timeouts after side effects trigger lookup/reconciliation, not blind create retries.
- Desired state and observed state are kept distinct.
- Provider results are persisted via short local transactions with version/state checks.
- Sagas store each step; compensation is used only when genuinely safe.
- Deprovisioning favors forward recovery and retains required tombstones.
- Retries include error classification, backoff, jitter, limits, and alerts.
- Logs/errors contain no secrets or raw provider responses.
- Tests cover every failure window and concurrent request handling.

Clear transaction boundaries keep a service broker from mistaking an HTTP call for part of a database transaction. Commit intent and operations first, perform side effects through idempotent workers, and record outcomes in another local transaction. When the provider times out or a process stops mid-flight, outbox, sagas, and reconciliation let the broker resume from saved state, avoid creating duplicate resources, and never report success before infrastructure reaches the desired state.
