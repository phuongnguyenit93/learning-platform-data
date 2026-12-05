# Conflicts Between In-Progress Operations and New Update or Delete Requests

In the Open Service Broker API (OSB API), provision, update, and deprovision can take a long time. When the platform permits asynchronous processing with `accepts_incomplete=true`, the broker accepts the request, returns `202 Accepted`, and continues working via a worker. During that window, the platform or an operator may send another mutating request for the same service instance, such as a new PATCH update or a DELETE deprovision.

If two resource-modifying operations run concurrently, they can overwrite configuration, delete resources that the prior operation is actively using, or make the broker database diverge from infrastructure. Therefore, Spring Cloud Service Broker needs coordination rules per service instance: define which operations may run concurrently, reject conflicts per the OSB API contract, keep the running operation queryable, and ensure stale workers cannot commit results after losing execution ownership.

## 1. Why do in-progress operations cause conflicts?

Suppose service instance `db-prod-17` is migrating from plan `standard` to `high-availability`. The worker is scaling up replicas and syncing data. Meanwhile, the platform sends another PATCH request to resize storage or a DELETE to deprovision the database.

Several consequences can happen if the broker runs both operations:

- The second update reads old configuration and overwrites part of the first update's changes.
- Deprovision deletes the database while the update worker is still creating replicas or migrating data.
- The update worker writes `READY` after the deprovision worker already marked the instance `DEPROVISIONED`.
- Two workers call the provider concurrently and create duplicate resources or conflicting migrations.
- `last_operation` returns one operation's status while the platform is tracking a different operation.
- The broker records the new plan while the provider remains on the old configuration, or vice versa.

Conflicts do not happen only when two requests arrive at the exact same millisecond. An asynchronous operation can run for minutes; every new request during that window must be checked against the current instance and operation state.

## 2. Which operations can conflict?

The broker should distinguish read operations from state-mutating operations. `GET last_operation` only reads progress and can normally execute while an operation is running. Provision, update, deprovision, and some bind/unbind requests may touch the same resource and must be coordinated.

| Running operation | Incoming request | Primary risk | Typical appropriate policy |
|---|---|---|---|
| `PROVISION` | `UPDATE` | Instance is not ready for changes yet | Reject with conflict or require waiting for provision to finish |
| `PROVISION` | `DEPROVISION` | Deleting a resource currently being created | Reject with conflict; if cancelling provision is supported, use a dedicated cancel/compensation workflow |
| `UPDATE` | Another `UPDATE` | Two competing target configurations | Reject the new update while the old operation is still running |
| `UPDATE` | `DEPROVISION` | Deleting resource during migration/resize | Reject with conflict; allow deprovision only after update finishes or via a dedicated coordination workflow |
| `DEPROVISION` | `UPDATE` | Updating a resource being deprovisioned | Reject the update |
| `DEPROVISION` | Repeated `DEPROVISION` | May be a retry of the same deletion intent | Recognize identical intent and handle idempotently; conflicting requests must conflict |
| `UPDATE` | `GET last_operation` | Does not modify resources | Allow read if caller is authorized |
| `UPDATE` | `BIND` or `UNBIND` | May alter endpoints, credentials, or principals | Allow if independent; serialize if the change affects bindings |

This is a suggested coordination policy. The broker must clearly identify which operations affect the same provider resources. Avoid mechanically blocking every read or every binding if they do not conflict with the running update.

## 3. OSB API rules when an incomplete operation exists

### 3.1. `accepts_incomplete` only authorizes the current operation to run async

The platform can send `accepts_incomplete=true` on provision, update, or deprovision requests to allow the broker to accept an asynchronous operation. This query parameter is not permission for the broker to run multiple concurrent mutations on the same instance.

Example update request:

```http
PATCH /v2/service_instances/db-prod-17?accepts_incomplete=true HTTP/1.1
Content-Type: application/json
X-Broker-API-Version: 2.17

{
  "service_id": "postgresql-service-v1",
  "plan_id": "postgresql-high-availability-v1",
  "parameters": {
    "storage_gb": 200
  }
}
```

If the broker accepts background processing, it returns `202 Accepted` and may provide `operation` for the platform to poll. While the operation remains `in progress`, a new PATCH or DELETE must be checked against the broker's concurrency policy before acceptance.

### 3.2. Returning conflict errors for incompatible mutation requests

If an operation is currently mutating the service instance and the new request cannot run safely alongside it, the broker can reject it with `409 Conflict` and error code `ConcurrencyError` per OSB API error conventions:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "error": "ConcurrencyError",
  "description": "A service instance operation is already in progress. Retry after it completes."
}
```

The response must not alter the currently running operation. The broker retains the existing operation and lets the platform continue querying `last_operation`. The error description should be concise and never reveal infrastructure details or sensitive data.

`409 Conflict` differs from `422 AsyncRequired`:

- `409 Conflict` indicates the instance's current state does not permit the new request right now—for instance, another operation is running.
- `422 Unprocessable Entity` with `AsyncRequired` indicates the broker needs to process the current request asynchronously, but the platform did not allow it via `accepts_incomplete=true`.

Do not use `AsyncRequired` to represent every case where an instance is busy. Nor should you return `202` just to avoid conflict if the broker lacks a mechanism to serialize and durably persist the new operation.

### 3.3. Operation ID and request identity play different roles

`operation` in an async response identifies the business job the platform needs to track. `X-Broker-API-Request-Identity` identifies a single HTTP call for log correlation if the platform supports that header. A conflicting new request may have its own request identity while the existing operation keeps its original operation ID.

Never overwrite an active operation ID with the incoming request's request identity. Nor should request identity be used as a concurrency or idempotency key, because each retry may carry a different request identity.

## 4. State model and state transition rules

The broker should maintain instance state separately from operation state. Instance state describes what operations the resource currently permits; operation state describes the progress of a specific request.

Example internal instance states:

| Instance state | Meaning | Permitted mutations |
|---|---|---|
| `PROVISIONING` | Creating resources | Block competing update/deprovision |
| `READY` | Resource is ready | Can accept update or deprovision if no other operation is active |
| `UPDATING` | Changing configuration/plan | Block new update or deprovision |
| `DEPROVISIONING` | Releasing resources | Block updates, new bindings, and incompatible mutations |
| `RECONCILIATION_REQUIRED` | Infrastructure outcome unclear or recovery needed | Block mutations until state is resolved |
| `DEPROVISIONED` | Resources have been released | Reject update/bind; handle repeated DELETE per idempotency policy |

These states belong to an internal model, not the state values returned by OSB `last_operation`. Operations can use states like `ACCEPTED`, `QUEUED`, `RUNNING`, `RETRY_WAIT`, `SUCCEEDED`, `FAILED`, and `CANCELLED` if the broker supports cancellation.

Typical state transition flow:

```mermaid
stateDiagram-v2
    [*] --> READY
    READY --> UPDATING: valid PATCH received
    UPDATING --> READY: update succeeded
    UPDATING --> READY: rollback completed
    UPDATING --> RECONCILIATION_REQUIRED: indeterminate outcome
    RECONCILIATION_REQUIRED --> READY: reconciliation confirms state
    READY --> DEPROVISIONING: valid DELETE received
    DEPROVISIONING --> DEPROVISIONED: provider confirms deletion
    DEPROVISIONING --> RECONCILIATION_REQUIRED: timeout / provider outage
    RECONCILIATION_REQUIRED --> DEPROVISIONING: resume deprovisioning
```

Never transition the instance back to `READY` simply because a worker finished or an exception was caught. Transition state only once the provider and broker data are consistent or rollback has completed.

## 5. Checking and claiming instance mutation rights atomically

A check such as `if (instance.getState() == READY)` followed by creating an operation is insufficient when requests can run across multiple threads or broker replicas. Two requests can both read `READY`, both pass the check, and both start work.

Checking state and claiming mutation ownership must be an atomic operation at the storage layer. A request may create an operation only if all of the following hold simultaneously:

- The instance exists in the right platform scope.
- The instance state permits the new operation.
- No other mutating operation is active on the instance.
- The instance version has not changed during evaluation.
- The request aligns with the current service, plan, and policies.

### 5.1. Optimistic locking with version

You can use a `version` column on the service instance. When a request begins, the broker reads the current version. Transitioning `READY` to `UPDATING` succeeds only if the version still matches the read value:

```sql
UPDATE service_instance
SET state = 'UPDATING',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE platform_instance_id = :platform_instance_id
  AND service_instance_id = :service_instance_id
  AND state = 'READY'
  AND version = :expected_version;
```

If the updated row count is `1`, the request claimed the instance. If it is `0`, the instance changed or another request claimed it first; the broker must re-read state and return an appropriate conflict.

With JPA, `@Version` can be used:

```java
@Entity
public class ServiceInstanceEntity {

    @EmbeddedId
    private ServiceInstanceKey id;

    @Enumerated(EnumType.STRING)
    private InstanceState state;

    @Version
    private long version;
}
```

Optimistic locking detects concurrent writes at commit time. Catch `OptimisticLockException` or its equivalent and map it to a concurrency error without leaking stack traces to the platform.

### 5.2. Constraint for a single active mutating operation

Another approach uses the operation table and an appropriate unique constraint allowing only one active operation per service instance. On databases supporting partial/filtered indexes, you can create a unique index on the instance key filtered to active states. If the database does not support it, run a transaction with a row lock on the instance before checking active operations and inserting a new operation.

Example transaction logic:

```text
BEGIN
  SELECT service_instance FOR UPDATE
  IF instance.state != READY: reject conflict
  IF active mutation operation exists: reject conflict
  INSERT operation(state = ACCEPTED, type = UPDATE or DEPROVISION)
  UPDATE service_instance SET state = UPDATING or DEPROVISIONING
  INSERT outbox event
COMMIT
```

The operation, instance state, and outbox must commit together before returning `202 Accepted`. That way, there is no gap where the broker answered the platform without persisting the pending work.

### 5.3. Never rely on in-memory locks as the sole mechanism

`synchronized`, `ReentrantLock`, or `ConcurrentHashMap` only protect a single JVM. When the broker runs multiple replicas, an update request may hit pod A while DELETE hits pod B; in-memory locks share no state between them.

Use database transactions, unique constraints, lease-backed distributed locks, or durable coordination mechanisms. When using a distributed lock, pair it with a fencing token or version so a stale worker cannot write results after its lease expired and a new worker took over.

## 6. Handling incoming requests in each scenario

### 6.1. New update while an old update is running

If the new request differs from the running update, the broker should return `409 Conflict` and preserve the current operation. The platform can keep polling `last_operation` and resend the new request once the active operation completes.

Example:

1. PATCH A requests expanding storage from 50 GB to 100 GB and is accepted asynchronously.
2. The instance transitions to `UPDATING`; operation A is `RUNNING`.
3. PATCH B requests upgrading the plan to `high-availability` while A is running.
4. The broker detects active operation A and returns `409 ConcurrencyError` to B.
5. PATCH A completes; the instance returns to `READY`.
6. The platform resends PATCH B against the updated state and version.

Do not silently merge PATCH B into PATCH A unless the broker has an explicit request-merging mechanism, deterministic ordering, and clear contractual guarantees. Silently altering target parameters of an active operation makes it unclear to the platform which request took effect.

### 6.2. New delete while an update is running

DELETE is more destructive than an update. If an update is executing a migration or resize, the broker should not delete the resource concurrently. Returning `409 Conflict` tells the platform the instance is being modified and must wait for the active operation to complete.

After the update succeeds, the platform can submit a new DELETE. If the update fails, the broker must determine resource state and complete rollback or reconciliation before permitting deprovision. If the provider partially altered resources, deprovisioning must use the actual resource references rather than assuming the old configuration remains intact.

### 6.3. New update while deprovision is running

Once an instance is `DEPROVISIONING`, the broker rejects new PATCH requests. An update cannot be considered valid because the resource is being torn down and may already be partially deleted. The broker must not recreate the database or automatically reverse deprovisioning merely because an update request arrived.

### 6.4. Repeated delete while deprovision is running

Two identical DELETE requests may be a retry of the same teardown intent—for example, if the platform missed the first `202` response. The broker should recognize matching instance, matching service/plan, and matching deprovision intent. If the active operation matches that intent, the broker can apply its idempotency policy to avoid launching competing deletion jobs or issuing unsafe duplicate provider calls.

If a repeated DELETE carries conflicting information, belongs to a different platform, or mismatches resource mappings, the broker must inspect and reject it per contract. Never treat all DELETEs on the same instance as identical solely because the HTTP method matches.

### 6.5. Bindings during update or deprovision

Bindings may be independent of certain updates—for example, updating internal metadata that does not alter endpoints. However, if an update rotates credentials, changes hostnames, migrates databases, or alters route endpoints, new bindings and GET binding calls can return inconsistent data. The broker must define per-operation dependencies:

- Block new bindings while endpoints or credentials are changing.
- Allow read-only GET if binding data remains consistent and unrevoked.
- Block new bindings and credential retrieval once the instance is `DEPROVISIONING`.
- Coordinate unbinding before or during deprovisioning per cleanup policy.

## 7. `last_operation` when conflicting requests occur

When an operation is accepted asynchronously, the platform uses `operation` from the response to query `last_operation`:

```http
GET /v2/service_instances/db-prod-17/last_operation?service_id=postgresql-service-v1&plan_id=postgresql-high-availability-v1&operation=update-2026-000145 HTTP/1.1
X-Broker-API-Version: 2.17
```

The broker returns one of the OSB states:

| State | Meaning |
|---|---|
| `in progress` | Operation is still running, awaiting retry, or waiting on provider completion |
| `succeeded` | Operation completed successfully |
| `failed` | Operation ended in failure |

When a new request hits a conflict:

- Do not alter the running operation ID.
- Do not record the rejected request as an accepted operation.
- Ensure `last_operation` queries for the existing operation still return accurate status.
- Log the conflicted request with its own request identity if present, alongside the ID of the operation holding the instance.
- Error descriptions may advise the platform to poll the current operation and retry afterward, without exposing internal data.

The broker should retain operation history rather than keeping a single mutable status row that can be overwritten. You can mark one operation as active on the instance while keeping completed operations for auditing. When the platform passes a specific `operation`, the broker must return the state of that exact operation within the service instance scope.

## 8. Stale workers, expired leases, and fencing tokens

In a multi-worker system, a worker may freeze or lose connectivity and then resume running after its lease expired. Another worker may have already claimed the operation and started processing. If the stale worker is still allowed to commit, it could overwrite newer results or flip an instance from `DEPROVISIONED` back to `READY`.

To prevent this, each operation claim can increment a `fencing_token` or `generation`:

1. Worker A claims the operation with token `41`.
2. Worker A hangs; its lease expires.
3. Worker B reclaims the operation with token `42`.
4. Worker B finishes and commits results with token `42`.
5. Worker A wakes up, yet every update carrying token `41` is rejected.

Example conditional update:

```sql
UPDATE service_operation
SET state = 'SUCCEEDED', updated_at = CURRENT_TIMESTAMP
WHERE operation_id = :operation_id
  AND fencing_token = :worker_token
  AND state = 'RUNNING';
```

If zero rows are updated, the worker no longer holds commit authority. If the provider already accepted side effects from the old worker, the broker needs reconciliation and provider-side idempotency to determine true state. Fencing tokens protect the broker database; they do not by themselves stop an external provider API from executing a command already sent.

## 9. Implementing coordination in Spring

A Spring architecture can separate components:

- `ServiceInstanceOperationCoordinator`: coordinates mutations and conflict rules.
- `ServiceInstanceRepository`: stores instance state, version, and platform scope.
- `ServiceOperationRepository`: stores running operations and history.
- `OutboxRepository`: writes events for workers to pick up after commit.
- `OperationWorker`: executes provision/update/deprovision.
- `LastOperationService`: maps operations to OSB responses.

### 9.1. Claiming the instance in a transaction

Illustrative domain code example:

```java
@Service
public class ServiceInstanceOperationCoordinator {

    private final ServiceInstanceRepository instances;
    private final ServiceOperationRepository operations;
    private final OutboxRepository outbox;

    public ServiceInstanceOperationCoordinator(
            ServiceInstanceRepository instances,
            ServiceOperationRepository operations,
            OutboxRepository outbox) {
        this.instances = instances;
        this.operations = operations;
        this.outbox = outbox;
    }

    @Transactional
    public String acceptUpdate(UpdateCommand command) {
        ServiceInstance instance = instances.findForUpdate(
                        command.platformInstanceId(),
                        command.serviceInstanceId())
                .orElseThrow(ServiceInstanceNotFoundException::new);

        if (instance.getState() != InstanceState.READY) {
            throw new ConcurrencyErrorException(
                    "Service instance already has a state-changing operation in progress");
        }

        if (operations.existsActiveMutation(
                command.platformInstanceId(), command.serviceInstanceId())) {
            throw new ConcurrencyErrorException(
                    "Another operation is already running on the service instance");
        }

        String operationId = UUID.randomUUID().toString();
        instance.markUpdating();
        operations.insertAccepted(operationId, command);
        outbox.insertUpdateRequested(operationId);
        return operationId;
    }
}
```

This is architectural pseudocode. `findForUpdate` must use row-level locking or an equivalent mechanism. Checking active operations and transitioning instance state must occur within the same transaction. Add a unique constraint or version check to protect even when two requests enter through different nodes.

### 9.2. Mapping conflicts to OSB responses

The OSB adapter catches `ConcurrencyErrorException` and returns `409 Conflict` with the appropriate error code. Never allow the exception to map to `500 Internal Server Error` when it is an expected conflict scenario.

```java
@RestControllerAdvice
public class BrokerExceptionHandler {

    @ExceptionHandler(ConcurrencyErrorException.class)
    public ResponseEntity<OsbErrorResponse> handleConcurrency(
            ConcurrencyErrorException exception) {

        return ResponseEntity.status(HttpStatus.CONFLICT)
                .body(new OsbErrorResponse(
                        "ConcurrencyError",
                        exception.getSafeDescription()));
    }
}
```

This snippet only illustrates error mapping. When using Spring Cloud Open Service Broker's built-in controllers and exception mapper, use the framework's error mechanism so responses match the schema without creating duplicate handlers.

### 9.3. Workers commit only while holding valid ownership

Workers must claim the operation, acquire a fencing token/version, call the provider outside the transaction, and commit results conditioned on the token. If the lease expired or the operation was superseded, the worker must not arbitrarily write `READY` or `DEPROVISIONED`. Record the external outcome and let reconciliation update state after checking the current operation.

Never hold a database transaction open across a long provider API call. Long transactions hold row locks, cause deadlocks, or stall incoming requests. Use short transactions to claim, a separate transaction to commit results, and time-bounded leases for workers.

## 10. Idempotency and detecting repeated requests

Concurrency control prevents two distinct mutations from running simultaneously. Idempotency handles the same intent being resent due to timeouts or lost responses. The two mechanisms are related but do not replace each other.

The broker should store a fingerprint of the normalized business request, covering fields that affect the outcome such as operation type, service ID, plan ID, and parameters. When a repeated request arrives:

- If the fingerprint matches the running operation, the broker can recognize it as a retry of the same intent and handle it per its defined idempotency policy.
- If the fingerprint differs from the running operation on the same instance, return `409 Conflict`.
- If the operation already completed and the instance is in the target state, do not unnecessarily call the provider again.
- If a repeated request carries conflicting data, never return the old result as though the new request had executed.

For repeated DELETEs, you can associate the same deletion intent with the current operation. For differing PATCH requests, never assume they are the same operation merely because the service instance matches. Never use the request identity header as a fingerprint because it identifies the transport request, not necessarily the business intent.

## 11. Retrying after an operation completes or fails

When the platform receives `409 ConcurrencyError`, it can poll the running operation using `last_operation`. Once the prior operation finishes, the platform resends the new request. The broker must check the latest instance state and re-validate the entire request; never reuse validation results from before the conflict.

If the prior operation `succeeded`, the new request may now be valid against the new configuration. If the prior operation `failed`, the broker must determine whether the instance rolled back cleanly or requires reconciliation. When state is uncertain, keep `RECONCILIATION_REQUIRED` and continue rejecting new mutations until the provider and database match.

If the prior operation is being automatically retried, new requests must still conflict while the operation remains active. Never spawn a second operation simply because the worker is waiting for `next_retry_at`; the `RETRY_WAIT` state still holds mutation ownership over the instance.

## 12. Observing and auditing conflicts

Logs and metrics should show operators which operation holds an instance, which requests were rejected, and which worker is executing. Useful fields:

- `platform_instance_id`, `service_instance_id`.
- `active_operation_id`, `active_operation_type`.
- `incoming_operation_type` and request identity, if available.
- Instance version, worker fencing token, and lease expiry.
- Operation start time, last update time, and `next_retry_at`.
- `ConcurrencyError` error code and count of conflicted requests.

Do not log credentials, sensitive parameters, or full payloads. For metrics, avoid using service instance ID or operation ID as high-cardinality labels; use logs/traces for detailed identifiers and aggregate metrics by operation type, platform type, outcome, and error category.

An operational dashboard can display instances currently `UPDATING` or `DEPROVISIONING`, current operation ID, elapsed runtime, next retry time, and links to logs. Operators should force-cancel or release locks only after checking provider state and following an audited procedure.

## 13. Testing conflicts between operations and incoming requests

Integration tests must simulate concurrent requests, multi-replica workers, and mid-step failures:

1. First PATCH is accepted asynchronously; a second PATCH with different parameters arriving while the first runs must receive `409 ConcurrencyError`.
2. DELETE arriving while an update is running must conflict and must not invoke provider deprovision.
3. PATCH arriving while deprovision is running must be rejected.
4. GET `last_operation` still returns the accepted operation's status after a new request hits a conflict.
5. Repeated requests with the same intent are handled idempotently without creating duplicate operations or provider side effects.
6. New requests with a different fingerprint conflict even on the same service instance.
7. Two simultaneous requests hitting two broker replicas result in at most one claiming the instance.
8. Optimistic locking detects stale versions and prevents overwriting newer state.
9. Operations in `RETRY_WAIT` still hold mutation ownership; new requests do not run in parallel.
10. Worker A loses its lease, worker B takes over; worker A cannot commit with its stale fencing token.
11. Worker stops after the provider performs side effects; retry/reconciliation determines true state before permitting subsequent mutations.
12. Failed update with completed rollback returns instance to `READY`; failed rollback transitions instance to `RECONCILIATION_REQUIRED`.
13. Repeated DELETE during deprovisioning recognizes identical deletion intent without launching two competing teardown flows.
14. Conflict responses do not alter the prior operation and disclose no sensitive information.
15. Once the operation completes, a new request is re-validated and can be accepted against the new state.

## 14. Common mistakes and fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking state only in Java before inserting operation | Two replicas can both pass the check | Claim the instance and create the operation atomically in the database |
| Letting PATCH and DELETE run concurrently | Resource is modified and deleted simultaneously | One active mutation per instance or explicit dependency locking |
| Returning `202` for every new request | Multiple competing operations with unclear outcomes | Accept an operation only when the instance is successfully claimed |
| Treating `accepts_incomplete` as permission for parallel execution | Misunderstands async semantics | Use it solely to determine whether the platform accepts incomplete operations |
| Returning `500` for expected conflicts | Platform does not know to wait and retry | Return `409 Conflict`/`ConcurrencyError` per contract |
| Overwriting old operation ID with new operation | Platform loses track of the initial work | Keep operation history and active operation separate |
| Using JVM locks in a multi-replica deployment | Requests on other nodes do not see the lock | Use database or distributed coordination with fencing |
| Stale worker commits after lease expires | Instance state gets overwritten | Use fencing tokens/versions and conditional commits |
| Treating `RETRY_WAIT` as no active operation | New request runs while worker is about to retry | Retain mutation ownership until the operation is terminal |
| Unlocking when provider outcome is unknown | New operation acts on an indeterminate resource | Reconcile before permitting new mutations |

## 15. Conclusion

When a service instance has an active asynchronous provision, update, or deprovision operation, the broker must gate every new mutating request against the current operation state. A safe policy allows only one conflicting active mutation per instance, rejects new requests with `409 Conflict`/`ConcurrencyError`, preserves the existing operation for `last_operation`, and asks the platform to retry once state stabilizes. In Spring Cloud Service Broker, perform atomic claims via transactions, versions, or unique constraints; persist operations and outboxes durably; enforce worker leases and fencing tokens; and keep concurrency control distinct from idempotency. That way, updates and deprovisions never overwrite or destroy active work, even across multiple broker replicas or worker crash recoveries.
