# Synchronous Updates, Asynchronous Updates, and Controlling In-Flight Operations

After a service instance is provisioned, the platform can request configuration changes for that instance. For example, a user increases database storage, changes backup parameters, or switches plans from `standard` to `high-availability`. With Spring Cloud Service Broker, this operation passes through the Update Service Instance endpoint of the Open Service Broker API (OSB API). The broker must determine whether the change is valid, whether it can finish immediately or needs background processing, and must protect the instance from competing updates.

An update request may change only parameters, change the plan, or combine both. Some changes merely update internal metadata and complete quickly; others must resize volumes, migrate data, create replicas, or alter topology on Cloud Foundry/Kubernetes. Therefore, update design must bring together the OSB API contract, service instance state, an operation store, idempotency, and concurrency coordination mechanisms.

## 1. Update Request Endpoint and Payload

The OSB API uses the `PATCH` method for Update Service Instance:

```http
PATCH /v2/service_instances/{instance_id}?accepts_incomplete=true HTTP/1.1
Content-Type: application/json
X-Broker-API-Version: 2.17
Authorization: Basic <broker-credentials>

{
  "service_id": "postgresql-service-v1",
  "plan_id": "postgresql-high-availability-v1",
  "parameters": {
    "storage_gb": 200,
    "backup_retention_days": 30
  },
  "previous_values": {
    "service_id": "postgresql-service-v1",
    "plan_id": "postgresql-standard-v1",
    "organization_guid": "org-42",
    "space_guid": "space-17"
  }
}
```

Key components:

- `instance_id` in the URL identifies the service instance the platform wants to update.
- `service_id` identifies the instance's service definition. The broker must verify this value matches the stored instance.
- `plan_id` may be sent when the platform wants to pick a target plan. If there is no plan change, the platform may omit this field.
- `parameters` contains new configuration parameters per the service's schema and conventions.
- `previous_values` can provide some pre-update values, helping the broker remain compatible with platforms that send this info. This is request context data; the authoritative instance state must still be read by the broker from its own datastore.
- `accepts_incomplete` indicates whether the platform accepts asynchronous update processing by the broker.

Not every update request needs to change `plan_id`. The broker must clearly distinguish parameter updates within the same plan from transitioning to a different plan. Both must be validated against the real capabilities advertised and implemented by the broker.

## 2. Checking Update Feasibility Before Execution

Before altering resources, the broker must determine whether the request is valid and can be applied to the current state. A common check sequence:

1. Authenticate the caller and identify the platform instance/tenant scope.
2. Look up the service instance by scope key, such as `(platform_instance_id, service_instance_id)`.
3. Verify the instance exists, belongs to the right platform, and is not already deprovisioned.
4. Match `service_id` in the request against the stored service ID.
5. If the request includes `plan_id`, verify the service supports plan updates and the target plan is still permitted.
6. Validate `parameters` against the target plan's schema and policies.
7. Verify the instance has no conflicting operation currently running.
8. Determine whether the update can finish synchronously or needs asynchronous processing.

`plan_updateable` in the service definition indicates whether the broker supports changing the plan of a provisioned instance. If the broker advertises `true`, it must properly implement the plan-change flow per the OSB API. If it only supports changing certain parameters within the same plan, do not infer that the broker supports plan changes. Parameter update capability and plan update capability should be modeled separately in internal policy.

Validation examples:

| Scenario | Broker action |
|---|---|
| Instance does not exist in platform scope | Return instance not found error |
| `service_id` mismatches stored instance | Reject request |
| Target plan does not exist or is retired | Reject request before changing infrastructure |
| Plan change requested but service does not support plan updates | Reject per OSB API contract |
| Parameters violate schema or exceed quota | Return validation error; leave instance unchanged |
| Instance has an unfinished update/deprovision | Apply concurrency rules; do not run two conflicting operations |
| Valid and fast change | Can process synchronously |
| Valid change requiring infrastructure wait | Process asynchronously if platform accepts |

## 3. Synchronous Updates

Synchronous updates fit when the broker can apply changes quickly with dependencies responding reliably. Examples include modifying a configuration parameter on a running database, updating internal quotas, or recording configuration without migrating data.

Processing flow:

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service Broker
    participant DB as Instance Store
    participant I as Infrastructure

    P->>B: PATCH service instance
    B->>DB: Read instance and version
    B->>B: Validate service, plan, and parameters
    B->>I: Apply fast change
    I-->>B: Success
    B->>DB: Save new configuration and current plan
    B-->>P: 200 OK
```

Upon successful completion, the broker returns `200 OK` per the Update Service Instance contract. The broker updates the current record only after the infrastructure operation succeeds or after an equivalent consistency-preserving transaction/strategy. If the infrastructure update fails, the broker must preserve the old state or explicitly record a recovery-needed state; never report success when the new change has not been applied.

A success response can contain an empty JSON object if no extra information needs to be returned:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{}
```

Do not hold synchronous requests open waiting indefinitely on an unbounded dependency. Timeouts should be set lower than intermediate layer timeouts, alongside an async option whenever operations can take longer.

## 4. Asynchronous Updates and `accepts_incomplete`

When an update requires resizing volumes, migrating data, creating replicas, changing cluster topology, or waiting on a Kubernetes rollout, the broker may need background processing. The OSB API allows the platform to send `accepts_incomplete=true` to accept that capability.

Processing rules:

- If the update finishes synchronously, the broker returns `200 OK`, even when the request includes `accepts_incomplete=true`.
- If the broker cannot complete synchronously and the platform does not accept async, the broker returns `422 Unprocessable Entity` with error code `AsyncRequired`.
- If the broker accepts an async update, it returns `202 Accepted` and may include `operation` for the platform to poll status.
- The platform uses the `last_operation` endpoint to track the operation until `succeeded` or `failed`.

Example response when accepting async:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Retry-After: 5

{
  "operation": "update-2026-000145"
}
```

General flow:

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service Broker
    participant DB as Operation Store
    participant Q as Queue
    participant W as Worker
    participant I as Infrastructure

    P->>B: PATCH instance?accepts_incomplete=true
    B->>B: Validate and claim update lock
    B->>DB: Save operation + target configuration
    B->>Q: Emit UpdateRequested
    B-->>P: 202 Accepted + operation
    Q->>W: Deliver operation
    W->>DB: Claim operation
    W->>I: Resize/migrate/rollout
    I-->>W: Result
    W->>DB: Commit state and result
    P->>B: GET last_operation
    B->>DB: Read state
    B-->>P: in progress / succeeded / failed
```

The operation must be durably written before returning `202`. If the broker responds before persisting the operation, the platform may poll an ID that does not exist. If the broker writes to the database and publishes to a queue as two separate actions, use a Transactional Outbox or equivalent mechanism to avoid stuck operations caused by lost messages.

## 5. Tracking Updates via `last_operation`

When an async response contains an operation ID, the platform polls the service instance's `last_operation` endpoint for progress. The request may look like:

```http
GET /v2/service_instances/db-prod-17/last_operation?service_id=postgresql-service-v1&plan_id=postgresql-high-availability-v1&operation=update-2026-000145 HTTP/1.1
X-Broker-API-Version: 2.17
```

The broker returns `200 OK` with one of three OSB states:

| `state` | Meaning | Example description |
|---|---|---|
| `in progress` | Update is still running or awaiting retry | `Creating replica and synchronizing data` |
| `succeeded` | Changes applied and instance state committed | `Transitioned to high-availability plan` |
| `failed` | Update terminated in failure | `Cannot reduce capacity because data exceeds target plan limit` |

Example response:

```json
{
  "state": "in progress",
  "description": "Rolling out new configuration on Kubernetes cluster"
}
```

`Retry-After` can be used to hint how long the platform should wait before polling again. The broker should choose an interval suited to expected execution time and operation store load. Do not feed synthetic progress into `last_operation` merely to make the platform see changing text; status must reflect real progress.

If the broker supports multiple operation types, the record must identify this one as `UPDATE` while preserving old plan, target plan, and target parameters. When the platform polls, the broker verifies the operation belongs to the right platform and service instance in the URL. Operation IDs are not credentials and do not replace authorization checks.

## 6. Controlling In-Flight Operations

A service instance should not receive multiple conflicting infrastructure modifications at once. For instance, if an update is shrinking storage while deprovisioning starts concurrently, workers might be migrating data and deleting the volume simultaneously. Two concurrent update requests could also overwrite each other's configurations.

The broker must define a per-instance concurrency policy. A common approach is permitting only one state-mutating operation per instance at a time. Read operations such as get instance or last operation may continue depending on policy, whereas provision/update/deprovision and resource-changing bindings must be carefully coordinated.

### 6.1. Logical Locking per Service Instance

Upon receiving an update, the broker can claim a lock keyed by `(platform_instance_id, service_instance_id)`. Claiming must execute atomically in the database, such as via optimistic locking, a unique constraint on active operations, or a transaction with a row-level lock.

An operation model can include:

| Field | Purpose |
|---|---|
| `operation_id` | Broker-generated operation identifier |
| `platform_instance_id` | Platform scope |
| `service_instance_id` | Instance being modified |
| `operation_type` | `UPDATE`, `DEPROVISION`, `PROVISION`, etc. |
| `old_plan_id` | Plan before the update |
| `target_plan_id` | Target plan if changing plans |
| `target_parameters` | Normalized target configuration |
| `state` | Operation state |
| `instance_version` | Instance version when the operation was created |
| `created_at`, `updated_at` | Timestamps for auditing and recovery |

An internal constraint can prevent multiple active operations on the same instance. If a new request arrives while an earlier operation is running, the broker returns a conflict error matching the OSB API contract or applies its advertised retry/reject policy. Do not silently queue a new update unless the broker explicitly defines the ordering and semantics of stacked changes.

### 6.2. Optimistic Locking and Overwrite Detection

With optimistic locking, the service instance table has a `version` column. When starting an update, the broker reads the current version and saves the operation with that version. When committing the outcome, the broker updates only if the version has not changed:

```sql
UPDATE service_instance
SET plan_id = :target_plan_id,
    configuration = :new_configuration,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE platform_instance_id = :platform_instance_id
  AND service_instance_id = :service_instance_id
  AND version = :expected_version;
```

If 0 rows are updated, another operation modified the instance or the version is no longer valid. The broker must recheck state and not overwrite newer results with stale data. With JPA, `@Version` can implement optimistic locking; you must still handle `OptimisticLockException` and coordinate with operation state.

### 6.3. Rules When an Operation Is Already Running

The broker should explicitly specify which operations conflict:

| Running operation | New request | Typically appropriate policy |
|---|---|---|
| `UPDATE` | Another `UPDATE` | Reject with conflict or ask to wait for the current operation |
| `UPDATE` | `DEPROVISION` | Block or enter an explicit orchestration flow; never run concurrently |
| `DEPROVISION` | `UPDATE` | Reject because the instance is being deprovisioned |
| `PROVISION` | `UPDATE` | Wait for provisioning to finish before updating |
| `BIND` | `UPDATE` | Evaluate impact on credentials and endpoints; serialize if incompatible changes exist |
| `UPDATE` | `GET last_operation` | Allow status reads if caller is authorized |

Not every operation has to lock the entire instance. For example, an independent binding could be created alongside a metadata-only change that does not affect connectivity. However, if an update changes endpoints or credentials, the broker must ensure old bindings do not return stale details and no new bindings are created against a half-transitioned configuration.

## 7. Idempotency When the Platform Resends Updates

The platform may retry a request on timeout or lost responses. The broker must distinguish a retry of the same intent from a new update request. Request identity, if present, serves only for request correlation and should not automatically be treated as an idempotency key because each retry may carry a new ID.

An idempotency strategy can be built from:

- Service instance key within platform scope.
- Current plan and target plan.
- Normalized parameters.
- Active operation or most recently completed operation.
- Instance version and infrastructure state.

When a duplicate request arrives with identical data while the previous operation is running, the broker can return the corresponding result/operation per OSB API rules and framework handling. If the operation already succeeded and the instance is already in the target state, the broker should return a compatible response instead of re-running the migration. If the new request supplies different parameters, the broker must recognize it as a new change and check concurrency before executing.

Workers must also be idempotent. For instance, before creating a replica, the worker checks if one was already created for this operation; before resizing a volume, the worker queries actual capacity; before writing `succeeded`, the worker confirms infrastructure reached the desired state. These checks let workers resume safely after crashes or duplicate queue deliveries.

## 8. Implementing the Update Flow in Spring Cloud

Spring Cloud Open Service Broker supplies request/response models and extension points for service instance updates. The application implements business logic inside the update service invoked by the framework from the OSB endpoint. Depending on library version and application style, you may use synchronous or reactive/asynchronous APIs; inspect your actual dependency to choose the exact interfaces and return types.

Responsibilities should be separated:

- **Update request adapter:** receives the OSB request, extracts instance ID, service ID, plan ID, parameters, previous values, and `accepts_incomplete`.
- **Update validator:** validates authorization, schemas, plans, quotas, and current state.
- **Update coordinator:** decides sync vs. async, claims the instance, and creates the operation.
- **Infrastructure updater:** executes resizing, migrations, configuration changes, or rollouts.
- **Operation service:** persists states, retries, outcomes, and serves `last_operation`.

Illustrative domain service example:

```java
public record UpdateCommand(
        String platformInstanceId,
        String serviceInstanceId,
        String serviceId,
        String targetPlanId,
        Map<String, Object> parameters,
        long expectedVersion
) {}

public sealed interface UpdateOutcome {
    record Completed(long newVersion) implements UpdateOutcome {}
    record Accepted(String operationId) implements UpdateOutcome {}
}
```

Coordination can be structured along these lines:

```java
@Service
public class ServiceInstanceUpdateCoordinator {

    private final UpdateValidator validator;
    private final InfrastructureUpdater updater;
    private final OperationService operations;

    public ServiceInstanceUpdateCoordinator(
            UpdateValidator validator,
            InfrastructureUpdater updater,
            OperationService operations) {
        this.validator = validator;
        this.updater = updater;
        this.operations = operations;
    }

    public UpdateOutcome update(UpdateCommand command, boolean acceptsIncomplete) {
        UpdatePlan plan = validator.validateAndPlan(command);

        if (plan.canCompleteSynchronously()) {
            return new UpdateOutcome.Completed(
                    updater.applySynchronously(plan));
        }

        if (!acceptsIncomplete) {
            throw new AsyncRequiredException();
        }

        String operationId = operations.acceptUpdate(plan);
        return new UpdateOutcome.Accepted(operationId);
    }
}
```

This is an illustrative domain model, not fixed interface signatures of Spring Cloud Open Service Broker. During integration, the adapter must map `Completed` to a synchronous update response, `Accepted` to `202` with operation ID, and `AsyncRequiredException` to the OSB `422 AsyncRequired` error. Claiming the instance and writing the operation must sit inside a transaction or equivalent consistency mechanism so two requests cannot both pass the validator and run in parallel.

### 8.1. Writing Operation and Outbox in the Same Transaction

For asynchronous updates, the broker should write the operation, instance state (such as `UPDATING`), and an outbox event in the same transaction. A publisher dispatches the event to the queue after commit. The worker claims the operation, invokes the infrastructure updater, and commits the new `plan_id`, parameters, or revision only when the change succeeds.

If the worker fails, the operation can be retried on transient errors or transitioned to `failed` on unrecoverable errors. If partial changes were applied, the broker needs compensation or must record a state requiring intervention; never simply mark the instance as still completely in its old state if infrastructure partially changed.

### 8.2. Keeping Instance State Consistent

Internal states like `READY`, `UPDATING`, `UPDATE_FAILED`, `DEPROVISIONING`, or `DEPROVISIONED` can be used. These are broker-private states, not the `state` values returned by OSB `last_operation`. When mapping to OSB, a running operation returns `in progress`, completion returns `succeeded`, and failure returns `failed`.

If the update succeeds, the instance returns to `READY` with the target configuration. If the update fails and rollback finishes cleanly, the instance can return to `READY` with the old configuration. If rollback fails or infrastructure state is indeterminate, the instance must remain in an internal state requiring recovery; the broker should block conflicting mutation operations until a clear outcome is reached.

## 9. Security and Auditing for Updates

Updates can modify expensive resources or impact production data. The broker must:

- Authenticate callers and verify authorization on the exact platform instance and service instance.
- Validate plan/parameters against schemas; disallow users from choosing internal fields like resource ID, tenant scope, or operation status.
- Check quotas, capabilities, and transition policies before calling the control plane.
- Never write secrets or passwords from request parameters into logs, event queues, or error responses.
- Audit who requested the change when originating identity is present, along with old plan, target plan, timestamp, and operation ID.
- Never treat `previous_values` as a trusted source for authorization or as a substitute for stored broker state.
- Scope the `last_operation` endpoint by ownership; operation IDs are not authentication secrets.

Audits should answer: who requested the change, which instance was affected, from which configuration to which configuration, which actor/worker executed it, and what the final outcome was. Sensitive fields must be masked or stripped.

## 10. Testing Updates and Concurrency

Integration tests should cover:

1. Parameter update within the same plan completes synchronously and returns `200 OK`.
2. Valid plan update succeeds when the service advertises `plan_updateable=true`.
3. Plan change requests when unsupported are rejected without modifying the instance.
4. Updates requiring migration with `accepts_incomplete=true` return `202` after operation and outbox are saved.
5. Updates requiring async without `accepts_incomplete=true` return `422 AsyncRequired`.
6. Polling `last_operation` accurately reflects `in progress`, `succeeded`, and `failed`.
7. Two concurrent update requests on the same instance cannot both commit or run conflicting migrations.
8. Concurrent update and deprovision obey defined serialization/conflict policies.
9. Optimistic locking detects stale versions and does not overwrite newer configurations.
10. Retrying the same update does not create duplicate replicas, volumes, or migrations.
11. Workers interrupted midway can resume or compensate without corrupting instance state.
12. Requests carrying stale `previous_values` are still checked against real broker state.
13. Callers from another platform cannot update instances or read operations outside their scope.
14. Secrets in parameters never appear in logs, message payloads, or error responses.

## 11. Common Pitfalls and Remedies

| Pitfall | Consequence | Remedy |
|---|---|---|
| Treating every update as a plan change | Falsely rejects parameter updates | Separate parameter updates from plan updates |
| Advertising `plan_updateable=true` without supporting PATCH | Platform sends requests the broker cannot handle | Advertise only implemented capabilities |
| Returning `202` when platform does not accept async | Violates OSB API contract | Return `422 AsyncRequired` when background work is mandatory |
| Returning `202` before saving operation | Platform polling cannot find the operation | Commit operation and outbox before responding |
| Letting two updates run on the same instance | Overwritten changes or inconsistent infrastructure | Use logical locks, optimistic locking, and conflict policies |
| Committing target plan before migration finishes | Broker database drifts from infrastructure | Commit target state only after confirming success |
| Using `previous_values` instead of stored data | Client may send stale or spoofed values | Read authoritative state from instance store |
| Non-idempotent worker retries | Creates duplicate resources or repeats changes | Look up resources, use operation keys, and verify state |
| Not coordinating updates with deprovision | Could resize and delete a resource simultaneously | Serialize conflicting mutating operations |
| Returning detailed technical errors to platform | Exposes topology or internal details | Return normalized errors; keep details in protected logs |

## 12. Conclusion

Update Service Instance allows platforms to modify parameters or plans of provisioned resources. The broker should handle updates synchronously when changes are short and reliable; when migrations or infrastructure waits are needed, accept async only if the platform sends `accepts_incomplete=true`, durably save the operation, and return `202` so the platform can poll `last_operation`. Every instance needs concurrency control, idempotency, and versioning to prevent competing updates or updates racing with deprovisioning. When implementing with Spring Cloud Service Broker, separate validation, coordinator, infrastructure updater, and operation service; commit the target configuration only after infrastructure reaches the desired state, and always preserve recovery capability for in-flight operations.
