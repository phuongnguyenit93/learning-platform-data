# The in progress, succeeded, and failed State Model

A resource provisioning or update operation can take longer than an HTTP request's timeout. When the platform permits asynchronous processing, the service broker accepts the request, returns `202 Accepted`, and provides an `operation` identifier for the platform to track. In subsequent calls, the platform queries the `last_operation` endpoint to learn whether the work is still running, succeeded, or failed.

The Open Service Broker API (OSB API) standardizes three operation states that platforms must understand: `in progress`, `succeeded`, and `failed`. These represent the state of a single operation execution. A broker typically needs a more detailed internal state machine to manage queues, workers, retries, indeterminate errors, and reconciliation, and then maps internal states to the three standard protocol values.

In the `SPRING_CLOUD_SERVICE_BROKER` module, designing the right state model enables Spring Cloud Open Service Broker to respond consistently to Cloud Foundry or any OSB API-compatible platform, even when the broker has multiple replicas, workers restart, or backing services respond slowly. This lesson focuses on state semantics, operation lifecycle, persistent state storage, polling, and safe state transition handling.

## Learning objectives

After this lesson, you will be able to:

- Explain the meaning of `in progress`, `succeeded`, and `failed` according to the OSB API.
- Describe an internal state machine for an asynchronous operation.
- Distinguish operation state from service instance state.
- Design stable operation IDs and persist state durably.
- Handle polling, `Retry-After`, retries, and worker termination cases.
- Prevent out-of-order state transitions or duplicate operation execution across multiple replicas.
- Map internal states consistently to the `last_operation` response.

## 1. Why is an operation state model needed?

Suppose the platform requests provisioning a PostgreSQL instance. The broker must call the provider's API to create the database, provision accounts, configure permissions, and record connection information. These steps can take several minutes. If the broker keeps the HTTP request open until completion, the connection may time out even though provider-side work continues.

The OSB API lets the platform announce that it accepts asynchronous processing via the `accepts_incomplete=true` query parameter. When the broker accepts the work, it returns `202 Accepted` and may include `operation` in the response body. The platform keeps this code and calls `last_operation` to query progress.

Example request:

```http
PUT /v2/service_instances/instance-123?accepts_incomplete=true HTTP/1.1
X-Broker-API-Version: 2.17
Content-Type: application/json

{
  "service_id": "postgres-service",
  "plan_id": "standard-plan",
  "parameters": {
    "database_name": "orders"
  }
}
```

Response when the broker accepts:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Retry-After: 5

{
  "operation": "provision-2026-000123"
}
```

`202 Accepted` means the broker has taken responsibility for processing the request; it does not mean the database is ready. `operation` is a tracking code issued by the broker. If the broker returns an operation ID, the platform sends that code back when querying status. This code should be treated as opaque: the platform does not interpret its structure or invent substitute values.

A state model helps the broker answer: has the job been saved, which worker is executing it, which steps are complete, can it be retried, and what is the final result? Without systematic state persistence, the broker may lose track of work on process restart or return inconsistent answers across replicas.

## 2. The three standard OSB API states

When the platform calls the `last_operation` endpoint, the broker returns `200 OK` with a JSON body containing `state`. The three standard values are understood as follows:

| `state` | Meaning | What should the platform do? |
|---|---|---|
| `in progress` | The operation is still being processed or the broker has not confirmed a final outcome. | Keep waiting and polling according to policy or `Retry-After`. |
| `succeeded` | The operation completed successfully per the broker's commitment. | Stop polling and continue the service lifecycle workflow. |
| `failed` | The operation ended and could not complete successfully. | Stop polling; display or handle the error based on the final result. |

Example in-progress response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Retry-After: 5

{
  "state": "in progress",
  "description": "Creating database and configuring access permissions"
}
```

Example success response:

```json
{
  "state": "succeeded",
  "description": "Database is ready"
}
```

Example failure response:

```json
{
  "state": "failed",
  "description": "Unable to provision resource with the requested configuration"
}
```

`description` is optional descriptive information useful for operators or the platform UI. Do not put passwords, tokens, stack traces, internal infrastructure details, or raw exception messages into this field.

Important point: `last_operation` normally returns HTTP `200 OK` when querying status succeeds, even if `state` is `failed`. The HTTP status here describes reading the status; the `state` field describes the business outcome of the executed operation.

## 3. Internal state machine

The three OSB API values form a simple interface for the platform. Inside the broker, the state machine usually needs more states to describe processing.

A reference internal model:

| Internal state | Meaning | OSB API mapping |
|---|---|---|
| `QUEUED` | Operation is saved and waiting for a worker to pick it up. | `in progress` |
| `RUNNING` | Worker is executing the steps. | `in progress` |
| `RETRY_WAIT` | Waiting until the retry time for a transient error. | `in progress` |
| `RECONCILING` | Verifying provider state after a timeout or unknown outcome. | `in progress` |
| `SUCCEEDED` | All completion criteria have been verified. | `succeeded` |
| `FAILED` | Operation ended in failure with no further automatic retries. | `failed` |
| `CANCELLED` | Operation was cancelled per internal policy before completion. | Usually mapped to `failed` unless the contract defines a separate cancelled state. |

The names above are internal states defined by the broker, not arbitrary `state` values allowed to be returned to the platform. For example, do not return `QUEUED`, `RETRY_WAIT`, or `RECONCILING` in an OSB API response; these states are mapped to `in progress`.

### 3.1. State transition diagram

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: Worker claims job
    RUNNING --> SUCCEEDED: Verify completion
    RUNNING --> FAILED: Non-retryable error
    RUNNING --> RETRY_WAIT: Transient error
    RETRY_WAIT --> RUNNING: Retry time reached
    RUNNING --> RECONCILING: Provider outcome unknown
    RECONCILING --> SUCCEEDED: Provider confirms completion
    RECONCILING --> RETRY_WAIT: Confirmed not executed yet
    RECONCILING --> FAILED: Unrecoverable
    SUCCEEDED --> [*]
    FAILED --> [*]
```

This state machine describes a single operation. Once transitioned to `SUCCEEDED` or `FAILED`, the operation is considered terminal. Do not transition a terminal operation back to `RUNNING`. If the user submits a new request after fixing the root cause of a failure, the broker creates a new operation with a new ID and links it to the instance and prior history.

### 3.2. Transition conditions

Each transition must have clear conditions:

- `QUEUED -> RUNNING`: a worker successfully claimed the operation and holds an appropriate lease or lock.
- `RUNNING -> SUCCEEDED`: all required steps completed, provider state is confirmed, and broker data is committed.
- `RUNNING -> RETRY_WAIT`: the error is classified as transient, the operation can be safely retried, and retry budget remains.
- `RUNNING -> RECONCILING`: the provider request timed out or its outcome is unclear; neither success nor failure can be concluded yet.
- `RECONCILING -> SUCCEEDED`: lookup confirms the provider reached the desired state and the broker persisted the result.
- `RECONCILING -> RETRY_WAIT`: confirmed the previous attempt caused no side effects and can be safely retried.
- `RUNNING/RECONCILING -> FAILED`: recovery policy is exhausted or the error cannot continue.

Do not transition to `SUCCEEDED` merely because a worker received HTTP 2xx from an intermediate step. You must verify that the entire operation achieved its goal and that broker state is durably persisted.

## 4. Operation state vs. instance state

A service instance has its own lifecycle separate from the operation acting on it. The two states are related but not identical.

For example, a provision operation may be `FAILED` while the instance record still needs to remain in `PROVISION_FAILED` or `CLEANUP_REQUIRED` so the broker can clean up partially created resources. For an update, a `FAILED` operation may leave the instance `ACTIVE` if the previous configuration is verified intact, or `DEGRADED` if the provider applied partial changes.

| Operation | Instance | Interpretation |
|---|---|---|
| `in progress` | `PROVISIONING` | Creating the instance. |
| `succeeded` | `ACTIVE` | Provisioning completed and the instance is ready. |
| `failed` | `PROVISION_FAILED` | Provisioning failed; cleanup may be needed. |
| `in progress` | `UPDATING` | Updating an existing instance. |
| `failed` | `ACTIVE` | Update failed, but the old configuration is verified usable. |
| `failed` | `DEGRADED` | Update failed and the resource is in a partial state. |
| `succeeded` | `DEPROVISIONED` | Deprovisioning completed. |

The instance states in the table are internal examples. Do not use `last_operation` to replace an instance-fetch API or to expose every resource health detail. The platform queries the operation to know the outcome of a single execution; the broker uses the instance record to manage lifecycle and authorize subsequent actions.

## 5. Operation ID and data structure to store

An operation ID links the `202` response, workers, provider requests, and polling calls. A minimal operation record may contain:

| Field | Purpose |
|---|---|
| `operation_id` | Unique, stable ID that is opaque to the platform. |
| `instance_id` | The instance affected by the operation. |
| `type` | `provision`, `update`, or `deprovision`. |
| `state` | Current internal state. |
| `attempt` | Number of worker executions or retries. |
| `created_at`, `updated_at` | Creation and update timestamps. |
| `next_attempt_at` | Timestamp when retry is allowed if waiting. |
| `provider_operation_id` | Provider-side tracking ID, if available. |
| `last_error_code` | Normalized error code, containing no secrets. |
| `description` | Safe description that can be returned to the platform. |
| `version` | Record version for optimistic locking. |

Example internal JSON:

```json
{
  "operation_id": "provision-2026-000123",
  "instance_id": "instance-123",
  "type": "provision",
  "state": "RUNNING",
  "attempt": 1,
  "provider_operation_id": "provider-task-9081",
  "created_at": "2026-11-27T09:30:00Z",
  "updated_at": "2026-11-27T09:30:08Z",
  "version": 4
}
```

This is an illustrative structure in the broker's data store, not the `last_operation` response sent to the platform. Protocol responses expose only the fields defined by the OSB API, such as `state` and `description`.

### 5.1. Persisting operations durably

Do not keep operations only in a `Map` or in-memory JVM variables. If the process restarts, the broker loses state and cannot answer polling calls. Persist operations in a database or durable store and link each operation to its instance.

When receiving an async request, the basic sequence should be:

1. Validate the request and check idempotency.
2. Write the instance/operation in its initial state inside a transaction.
3. Write the event to dispatch to the worker via a transactional outbox or equivalent durable mechanism.
4. Commit the transaction.
5. Dispatch the work to the worker and return `202 Accepted` with the operation ID.

If the broker returns `202` before saving the operation succeeds, the platform may poll a nonexistent ID. If it saves the operation but loses the queue event, the job may hang; an outbox or a mechanism that scans `QUEUED` operations helps recover from that scenario.

### 5.2. One active operation per instance

For operations that can conflict, the broker should serialize operations per instance. For example, do not run a plan update and a deprovision concurrently on the same instance without explicit coordination rules.

You can use a unique constraint or logical lock for non-terminal operations, combined with transactions and versions. When a worker claims an operation, it must record a lease/owner and lease expiration. If the worker dies, the lease expires so another worker can take over after checking provider state.

## 6. The `last_operation` endpoint and polling

After receiving `202 Accepted`, the platform calls:

```http
GET /v2/service_instances/instance-123/last_operation?service_id=postgres-service&plan_id=standard-plan&operation=provision-2026-000123 HTTP/1.1
X-Broker-API-Version: 2.17
Authorization: Basic <credentials>
```

The broker must locate the right operation using the instance ID and query parameters per contract. `service_id` and `plan_id` must be validated against the stored instance/operation; `operation` must point to the matching operation if the broker returned that ID.

If the operation is running, the response may include:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Retry-After: 5

{
  "state": "in progress",
  "description": "Waiting for provider to finish provisioning"
}
```

If the operation has finished, the broker returns `succeeded` or `failed`. Repeated polls after a terminal state should receive the same final result for that operation. Do not return the result of the latest operation if the platform is asking about an older operation ID.

### 6.1. Retry-After and polling frequency

`Retry-After` suggests how long the platform should wait before the next poll. The broker can tune the value based on operation type, system load, or expected completion time. The platform may still apply its own polling policy; the broker should return realistic values and avoid encouraging tight polling loops.

Polling too aggressively adds load to the broker and database without making the provider finish any faster. Clients can use bounded exponential backoff with jitter. On the broker side, the `last_operation` endpoint should read status data quickly without calling the provider synchronously on every poll when workers are already responsible for updating state.

### 6.2. Optional operation ID and single-operation constraint

The OSB API allows async responses to omit `operation` in some implementations. If the broker does not return an operation ID, it must ensure it can uniquely identify the operation to track for the instance per contract, typically by allowing only one active operation at a time. If an ID is returned, use it for exact lookup, especially when an instance's history contains multiple operations.

Do not use `operation` as a secret in place of authentication. The `last_operation` endpoint must still be protected by broker authentication and proper authorization checks.

## 7. Retries, timeouts, and indeterminate outcomes

A network error does not necessarily mean the operation failed. For example, the provider created the database, but the response was lost. If the broker marks `FAILED` immediately on timeout, the platform may believe the resource does not exist when it actually does.

### 7.1. Error classification

| Error type | Example | State action |
|---|---|---|
| Permanent error | Unsupported plan, invalid parameters, permission denied | Transition to `FAILED` after confirming no side effects need handling. |
| Retryable transient error | Provider returns 429/503, connection refused before sending request | Transition to `RETRY_WAIT`, then return to `RUNNING` when eligible. |
| Indeterminate outcome | Timeout after sending command, lost response | Transition to `RECONCILING`; query provider before retrying. |
| Partial error | Database creation succeeded, but user creation failed | Resume retryable step, compensate, or finish as `FAILED` after cleanup/reconciliation. |

### 7.2. Backoff and retry limits

For transient errors, the broker can use exponential backoff—for example 1, 2, 4, 8 seconds—with jitter and a maximum attempt count. Respect the provider's `Retry-After` header if present. Every retry must use an idempotency key or an operation that checks state before executing.

When the retry budget is exhausted, the broker must not leave the operation `in progress` indefinitely. It needs to determine a final outcome, record the error, and transition to `FAILED`, or remain in `RECONCILING` if the state still cannot be confirmed and there is a clear operational procedure. An operation cannot stay in an intermediate state forever without a timeout, alert, or handling mechanism.

### 7.3. Terminal states must not be resurrected

Once an operation transitions to `SUCCEEDED` or `FAILED`, do not mutate that same operation back to `RUNNING` for a new attempt. Create a new operation for a new attempt, keeping a link to the prior operation for auditing and to avoid altering history already observed by the platform.

## 8. Synchronizing state across workers and multiple replicas

In real deployments, a broker may run multiple replicas and workers. Two workers might receive the same message due to queue redelivery, or a stale worker might keep running after a new worker has taken over the lease.

Common techniques:

- **Atomic claim:** conditionally update `QUEUED -> RUNNING` in a transaction so only one worker claims successfully.
- **Lease:** store owner and expiration time; the worker renews the lease while executing.
- **Optimistic locking:** increment `version` on every update and reject writes if the version changed.
- **Unique constraint:** prevent creating multiple conflicting active operations for the same instance.
- **Fencing token:** issue a monotonically increasing version number when a worker claims a job; the provider adapter or data store can reject actions from older workers when supported.
- **Idempotent step:** each provider step uses a stable key so queue redelivery does not create duplicate side effects.

Do not rely on Java `synchronized` to coordinate across multiple JVMs. In-memory locks only apply within a single process.

### 8.1. Conditional state transition control

Illustrative SQL to claim an operation:

```sql
UPDATE broker_operation
SET state = 'RUNNING',
    worker_id = :workerId,
    lease_until = :leaseUntil,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE operation_id = :operationId
  AND state = 'QUEUED'
  AND version = :expectedVersion;
```

The worker may proceed only when the updated row count is one. If zero rows changed, the operation was already claimed by another worker or its state changed; the current worker must re-read rather than proceed.

When writing results, also check that the operation is not terminal and that the version/lease is still valid. This prevents a stale worker from overwriting a newer worker's result.

## 9. Mapping internal state to OSB responses in Spring

In Spring Cloud Open Service Broker, the corresponding handler or service component supplies results for the `last_operation` endpoint. Model and response declarations depend on the library version; state mapping should be centralized in one component so handlers do not return inconsistent formats.

Example internal model:

```java
public enum OperationStatus {
    QUEUED,
    RUNNING,
    RETRY_WAIT,
    RECONCILING,
    SUCCEEDED,
    FAILED
}

public record OperationRecord(
        String operationId,
        String instanceId,
        OperationStatus status,
        String description,
        int attempt
) {}
```

Conceptual mapping function example:

```java
public String toOsbState(OperationStatus status) {
    return switch (status) {
        case QUEUED, RUNNING, RETRY_WAIT, RECONCILING -> "in progress";
        case SUCCEEDED -> "succeeded";
        case FAILED -> "failed";
    };
}
```

This is a domain mapping example, not the official Spring Cloud Open Service Broker response class. When implementing, use the state enum and builder/constructor provided by your version of the library. Do not scatter mapping logic across repositories, workers, and controllers.

### 9.1. Read state quickly without re-executing work

The `last_operation` handler should read the stored operation and build a response. It must not restart provisioning/updating simply because the platform is polling. Work is performed by workers or coordinators; the polling endpoint only reflects the current state.

If the operation ID is not found or does not belong to the instance/service/plan in the request, the broker must return an error conforming to the endpoint contract. Do not return another operation's state just to avoid a `404` or conflict.

### 9.2. Protecting descriptions and logs

Descriptions should be normalized from error codes or business states. Logs can include correlation ID, operation ID, operation type, attempt, and provider request ID, but must strip credentials, tokens, and secrets from parameters or provider responses.

## 10. Complete example: provision from QUEUED to SUCCEEDED

Suppose the platform requests creating a PostgreSQL instance and permits async:

1. The broker authenticates the request, validates service/plan/parameters, and checks idempotency.
2. The broker writes the instance as `PROVISIONING` and the operation as `QUEUED` into the database within a transaction.
3. The broker writes an outbox event so a worker can pick up the job, commits the transaction, and returns `202 Accepted` with the operation ID.
4. A worker claims the operation via atomic update, transitions state to `RUNNING`, and calls the provider.
5. The provider creates the database. The worker stores the provider resource ID, a secure credentials reference, and updates the instance to `ACTIVE` and the operation to `SUCCEEDED`.
6. The platform calls `last_operation`; the broker returns `200 OK` with `state: succeeded`.

```mermaid
sequenceDiagram
    autonumber
    participant Platform
    participant Broker
    participant DB as Operation store
    participant Worker
    participant Provider

    Platform->>Broker: PUT instance?accepts_incomplete=true
    Broker->>DB: Save instance + operation QUEUED + outbox
    DB-->>Broker: Commit
    Broker-->>Platform: 202 + operation ID
    Worker->>DB: Claim QUEUED -> RUNNING
    DB-->>Worker: Claim succeeded
    Worker->>Provider: Create database
    Provider-->>Worker: Resource ID
    Worker->>DB: Save instance ACTIVE + operation SUCCEEDED
    Platform->>Broker: GET last_operation?operation=...
    Broker->>DB: Read operation
    DB-->>Broker: SUCCEEDED
    Broker-->>Platform: 200 + state=succeeded
```

If the provider returns a transient error, the worker can transition the operation to `RETRY_WAIT` and record `next_attempt_at`. If the provider times out after receiving the command, the worker transitions to `RECONCILING` and queries the resource before retrying. If the error is permanent and no side effects remain to handle, the operation transitions to `FAILED`; the instance is kept in an internal state accurately reflecting the provisioning outcome.

## 11. Common design mistakes

- **Returning `202` before saving the operation:** the platform receives a tracking ID, but the broker has no data to answer polls after a restart.
- **Keeping state only in memory:** other replicas cannot read the state and process restarts lose operations.
- **Exposing internal states on the protocol:** the platform receives `QUEUED` or `RETRY_WAIT` instead of one of the three OSB API values.
- **Marking `succeeded` too early:** an intermediate step succeeded, but the provider or broker has not committed the complete result.
- **Marking `failed` immediately on timeout:** the provider may have finished the operation; reconciliation is required first.
- **Re-running a terminal operation:** platform-observed history changes and side effects may be duplicated.
- **Polling re-triggers the worker:** each time the platform checks status, a new task is created.
- **No per-instance locking:** update and deprovision can run concurrently, leaving state and resources inconsistent.
- **No timeouts or alerts for stuck operations:** the platform polls forever while the broker never finishes the work.
- **Putting secrets in descriptions:** credentials leak via responses or logs.

## 12. State model implementation checklist

- [ ] `202 Accepted` is returned only after the operation is durably persisted.
- [ ] Operation ID is stable, opaque, and properly linked to the instance.
- [ ] Internal states have clear transitions and transition conditions.
- [ ] Only `in progress`, `succeeded`, and `failed` are returned in the OSB API `state` field.
- [ ] Terminal states are never resurrected; new retries use new operations.
- [ ] `last_operation` reads state without re-executing work.
- [ ] `Retry-After` and polling policy match processing duration.
- [ ] Workers claim operations atomically with leases/locking across multiple replicas.
- [ ] Operation and instance states are persisted in a durable store.
- [ ] Timeouts are not equated with certain failure; reconciliation is implemented.
- [ ] Retries have bounds, backoff, jitter, and idempotency.
- [ ] Instance state is managed separately from operation state.
- [ ] Descriptions and logs contain no secrets or sensitive data.
- [ ] Tests cover worker restarts, queue redelivery, duplicate requests, and race conditions.

## 13. Practice exercises

### Exercise 1: State mapping

An internal operation is in `RETRY_WAIT` because the provider returned `503`. The platform calls `last_operation`. Determine which `state` value should be returned and explain why `failed` should not be returned immediately.

### Exercise 2: Timeout with unknown outcome

A worker calls the provider to create a database, and then times out. Describe the state transitions and how the broker verifies the provider before retrying.

### Exercise 3: Two workers claiming simultaneously

A queue delivers the same message to two workers. Explain why atomic claims or optimistic locking are necessary, and what condition allows one worker to proceed.

### Exercise 4: Terminal operation

An operation reached `FAILED` due to insufficient quota. The user increases the quota and requests provisioning again. Why should the broker create a new operation ID instead of changing the old operation back to `RUNNING`?

## Conclusion

`in progress`, `succeeded`, and `failed` are the three standard states enabling a platform to understand the outcome of an asynchronous operation. The broker needs a more detailed internal state machine, durable operation persistence, worker control, and consistent state mapping via `last_operation`. Separating operation state from instance state, handling timeouts through reconciliation, keeping terminal states immutable, and designing idempotent retries allow Spring Cloud Service Broker to operate reliably with multiple replicas, slow providers, or interrupted workers.
