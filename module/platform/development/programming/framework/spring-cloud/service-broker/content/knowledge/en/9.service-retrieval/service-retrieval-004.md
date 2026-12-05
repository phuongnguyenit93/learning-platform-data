# Distinguishing Instance State from `last_operation` State

## Two Different Questions in the Service Broker Lifecycle

When a platform interacts with a service broker, two types of state are easily confused:

- **Service instance state:** what condition the service resource is currently in within its lifecycle, such as creating, ready, updating, deprovisioning, or deprovisioned.
- **`last_operation` operation state:** how far the latest asynchronous operation accepted by the broker has progressed, such as in progress, succeeded, or failed.

The two states are related but not synonymous. An instance may still be usable even if its latest update failed; conversely, a provision operation may have been accepted while the instance is not yet ready for applications. Merging both concepts into a single status column easily causes the broker to give wrong answers to the platform, retry the wrong operation, or allow binding to an unready resource.

In the `SPRING_CLOUD_SERVICE_BROKER` module, Spring Cloud Open Service Broker provides the Open Service Broker API (OSB API) integration layer. The broker application must persist resource state and per-operation state separately, then map the appropriate state to the retrieve or `last_operation` endpoint.

## What Is Service Instance State?

A service instance represents a service resource provisioned under a service and plan, such as a PostgreSQL database, Redis deployment, queue, or bucket. Instance state describes the lifecycle and usability of that resource.

A broker might define an internal state machine as follows:

| Internal State | Meaning | Typical Business Behavior |
|---|---|---|
| `REQUESTED` | Provision request has been recorded. | Validate input and schedule resource creation. |
| `PROVISIONING` | Resource is being created. | Do not issue consumer bindings while the service is unready. |
| `READY` | Resource has been created and meets readiness criteria. | Allow retrieve, bind, and supported operations. |
| `UPDATING` | Broker is changing plan or configuration. | Apply transition usage policies. |
| `UPDATE_FAILED` | Update attempt failed. | Reconcile actual configuration and determine whether the instance remains usable. |
| `DEPROVISIONING` | Resource is being reclaimed. | Block new bindings and orchestrate cleanup. |
| `DEPROVISIONED` | Resource has been released. | No longer used as an active instance. |
| `ERROR` | Unknown state or requires intervention. | Reconciliation or operational handling. |

These names are examples for a broker's internal model, not a standard set of `state` values required by the OSB API in a retrieve response. A broker can use different names or split additional states depending on provider characteristics.

Instance state should reflect what the broker knows about the actual resource. For example, do not set `READY` merely because a database creation command was sent successfully; define readiness criteria such as database existence, reachable endpoint, and configured permissions.

## What Is `last_operation` State?

`last_operation` is used by the platform to track an asynchronous operation accepted by the broker. The endpoint answers the question: *has that operation finished, and what was the outcome?*

For a service instance, the platform polls:

```http
GET /v2/service_instances/{instance_id}/last_operation
```

For a binding operation, the endpoint includes `binding_id`:

```http
GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}/last_operation
```

The service instance `last_operation` response uses three `state` values per the OSB API:

| `state` | Meaning |
|---|---|
| `in progress` | Operation is still being processed. |
| `succeeded` | Operation completed successfully. |
| `failed` | Operation failed. |

This is the state of a single execution, not the overall state of the resource. The platform continues polling when it receives `in progress` and stops when it receives `succeeded` or `failed`.

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
```

```json
{
  "state": "in progress",
  "description": "Creating database and configuring access permissions."
}
```

When completed:

```json
{
  "state": "succeeded",
  "description": "Database created and connectivity verified successfully."
}
```

Do not put internal states such as `PROVISIONING`, `READY`, or `UPDATE_FAILED` into the `state` field of a `last_operation` response. Map them to the three protocol-defined values.

## What Does the Retrieve Service Instance Endpoint Answer?

The OSB API provides an optional capability for the platform to query information about an existing service instance. When the broker advertises `instances_retrievable: true` in its catalog, the platform can call:

```http
GET /v2/service_instances/{instance_id}?service_id={service_id}&plan_id={plan_id}
```

Example:

```http
GET /v2/service_instances/instance-42?service_id=postgres-service&plan_id=standard HTTP/1.1
X-Broker-API-Version: 2.17
```

The response may contain instance details the broker is permitted to disclose, such as `dashboard_url`:

```http
HTTP/1.1 200 OK
Content-Type: application/json
```

```json
{
  "dashboard_url": "https://console.example.internal/services/instance-42"
}
```

Retrieve service instance helps the platform confirm or re-fetch information about an existing instance. It is not an operation polling endpoint and does not imply the broker must return a generic state machine value like `READY` or `PROVISIONING` in the response. Retrievability is optional; the broker must advertise the corresponding capability and conform to the supported OSB API version contract.

Therefore, distinguish clearly:

| Endpoint | Question Answered | Core Data |
|---|---|---|
| `GET /v2/service_instances/{instance_id}` | Does the instance exist, and what information can the broker return about it? | Instance info per the retrieve contract, such as dashboard URL. |
| `GET /v2/service_instances/{instance_id}/last_operation` | Is the latest asynchronous operation still running or finished? | `state`, `description`, and supported result attributes. |

If the platform needs to know whether a just-started provision operation has finished, it must use `last_operation` after receiving `202 Accepted`. A retrieve request does not replace that polling cycle.

## Relationship Between Instance State and Operation State

An operation transitions instance state, yet the two records must be managed separately. For example:

```mermaid
flowchart TD
    A["Instance: REQUESTED"] --> B["Operation provision: in progress"]
    B --> C["Provider creates resource"]
    C --> D["Operation provision: succeeded"]
    D --> E["Instance: READY"]
    E --> F["Operation update: in progress"]
    F --> G["Provider updates configuration"]
    G --> H["Operation update: failed"]
    H --> I["Instance: READY or ERROR\ndepending on actual outcome"]
```

The diagram shows that an update can fail while the instance retains its prior configuration and continues operating. Another case is when the provider applied partial changes; the instance may then need to transition to `ERROR` or another internal state until reconciliation determines the actual condition.

Typical scenarios:

| Operation | Operation State | Possible Instance State | Explanation |
|---|---|---|---|
| Provision | `in progress` | `PROVISIONING` | Resource is not yet ready. |
| Provision | `succeeded` | `READY` | Resource has met readiness criteria. |
| Provision | `failed` | `ERROR` or no complete instance | Partial resources may have been created requiring cleanup. |
| Update | `in progress` | `UPDATING` | Applying target configuration. |
| Update | `failed` | `READY` or `ERROR` | Depends on whether the old instance still works and how far the provider progressed. |
| Deprovision | `in progress` | `DEPROVISIONING` | Resource is being reclaimed. |
| Deprovision | `succeeded` | `DEPROVISIONED` | Resource has been released. |
| Deprovision | `failed` | `READY`, `ERROR`, or partial cleanup state | Must reconcile before accepting subsequent requests. |

This table illustrates business mappings usable inside a broker; it is not a mandatory OSB API mapping table. The broker must determine instance state based on provider results and service policies.

## What Do `instance_usable` and `update_repeatable` Add?

In a service instance polling response, the OSB API includes optional attributes that help the platform understand the consequences when an operation fails:

- `instance_usable`: indicates whether the service instance is still usable after a failure, when applicable.
- `update_repeatable`: indicates whether the platform can repeat the update request after a failure, when applicable.

Example of a failed update where the broker confirms the instance remains usable:

```json
{
  "state": "failed",
  "description": "Unable to expand storage; previous configuration remains active.",
  "instance_usable": true,
  "update_repeatable": true
}
```

These two attributes are not replacement states for `state` and should not be treated as a new state machine. `state: failed` still means the operation failed; `instance_usable` describes the resource's usability after failure, while `update_repeatable` guides the platform on retrying the update.

A broker should only return these optional attributes when backed by reliable evidence. If a provider times out and the broker cannot determine the actual configuration, do not guess `instance_usable: true`. Keep the state marked for reconciliation and return information consistent with what the broker has verified.

## Storing Instance and Operation as Two Data Models

A common design separates the service instance table from the operation table.

### Instance Record

```text
service_instance
----------------
instance_id
service_id
plan_id
provider_resource_id
instance_state
current_configuration
revision
created_at
updated_at
```

### Operation Record

```text
service_operation
-----------------
operation_id
instance_id
operation_type
operation_state
description
started_at
updated_at
completed_at
instance_usable
update_repeatable
provider_job_id
error_code
```

`instance_state` describes the resource; `operation_state` describes the execution attempt. An instance can have multiple sequential operations over time, so operation records need their own IDs and links to `instance_id`. Do not overwrite all operation history with a single `last_operation_state` column if the system requires auditing, retries, or incident investigation.

At any time, the broker can track a current operation per instance for the `last_operation` endpoint while retaining history of prior operations. Clearly define which operation counts as the latest and prevent two incompatible operations from mutating the same instance simultaneously.

## Updating Both State Types Consistently

An asynchronous workflow should update operation and instance state in recoverable steps:

1. Validate the request and read the current instance.
2. Check whether the instance permits the new operation type.
3. Create an operation record with `operation_state = IN_PROGRESS`.
4. Transition the instance to the corresponding internal state, e.g., `PROVISIONING` or `UPDATING`.
5. Persist the operation, instance revision, and job to durable storage before returning `202 Accepted`.
6. Worker calls the provider and updates progress.
7. When the provider confirms the result, update the operation to `SUCCEEDED` or `FAILED`.
8. Update instance state based on the actual resource and operation outcome.
9. The `last_operation` endpoint reads operation state; other workflows read instance state.

Do not hold a database transaction open while waiting on cloud APIs or database providers. Use a short transaction to record the operation and initial state, an outbox or durable queue to dispatch the job, and another transaction to save the outcome. If a worker crashes, the persisted job and state must suffice for restart or reconciliation.

## Handling Retries and Concurrent Requests

The platform may poll the same operation multiple times. Those polling requests must read the same operation record without creating a new operation or restarting provider work.

For new lifecycle requests, the broker must check the current instance and operation state:

| Situation | Handling |
|---|---|
| Provision in progress, platform retries same request | Return a response consistent with the current operation; do not create a second resource. |
| Update in progress, another update arrives | Serialize or reject conflict per policy; do not let two workers overwrite configuration. |
| Deprovision started, new bind arrives | Reject new bind based on instance state. |
| Operation reached terminal state, platform polls again | Return the persisted final state. |
| Provider timeout, outcome unknown | Reconcile before retrying actions that may cause side effects. |

Use optimistic locking or lock by `instance_id` to prevent multiple workers from mutating an instance concurrently. Operation IDs distinguish execution attempts; idempotency keys or request fingerprints help identify retries of the same request.

## Integration in Spring Cloud Open Service Broker

In Spring Cloud Open Service Broker, service instance handling is typically implemented via service handlers corresponding to create, retrieve, update, delete, and last operation. Method names, request models, and response models depend on the library version in use, so consult your dependency's Javadoc before implementing.

Separate responsibilities into distinct components:

- `ServiceInstanceRepository`: reads and updates resource state.
- `OperationRepository`: stores operation state and history.
- `ProvisioningCoordinator`: orchestrates create/update/delete.
- `LastOperationService`: returns operation status by `instance_id` and operation ID.
- `InstanceRetrievalService`: returns instance details when the broker advertises retrieval capability.
- `ProviderAdapter`: invokes the actual backend system and checks resource usability.
- `ReconciliationService`: reconciles broker state with the provider after timeouts or unknown errors.

Pseudocode example for both read flows:

```java
public Mono<InstanceDetails> retrieveInstance(String instanceId) {
    return instanceRepository.findById(instanceId)
            .switchIfEmpty(Mono.error(new InstanceNotFoundException()))
            .map(instance -> new InstanceDetails(
                    instance.dashboardUrl()));
}

public Mono<LastOperationDetails> retrieveLastOperation(
        String instanceId, String operationId) {
    return operationRepository.find(instanceId, operationId)
            .switchIfEmpty(Mono.error(new OperationNotFoundException()))
            .map(operation -> new LastOperationDetails(
                    operation.operationState(), operation.description(),
                    operation.instanceUsable(), operation.updateRepeatable()));
}
```

This is domain-layer pseudocode, not a fixed interface signature of Spring Cloud Open Service Broker. `InstanceDetails`, `LastOperationDetails`, repositories, and exceptions are illustrative internal types. The framework adapter must map both results to the corresponding response models: retrieve instance response and last-operation response. Internal state continues to drive business decisions, but must not be added arbitrarily to the retrieve response or returned in `last_operation`'s `state` field.

## Complete Example: Asynchronous Provisioning

Suppose the platform requests creation of PostgreSQL instance `instance-42`:

```http
PUT /v2/service_instances/instance-42?accepts_incomplete=true HTTP/1.1
Content-Type: application/json
```

```json
{
  "service_id": "postgres-service",
  "plan_id": "standard",
  "parameters": {
    "storage_gb": 50
  }
}
```

The broker persists the instance in internal state `PROVISIONING` and operation `provision-42` in `IN_PROGRESS`, then returns:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
```

```json
{
  "operation": "provision-42"
}
```

When the platform polls:

```http
GET /v2/service_instances/instance-42/last_operation?service_id=postgres-service&plan_id=standard&operation=provision-42 HTTP/1.1
```

If the provider is still creating the database, the broker returns `state: in progress`. Once the database is ready, the broker updates the operation to `SUCCEEDED`, the instance to `READY`, and returns:

```json
{
  "state": "succeeded",
  "description": "PostgreSQL instance is ready."
}
```

Afterward, if the broker advertises `instances_retrievable: true`, the platform can call the retrieve endpoint to fetch instance information:

```http
GET /v2/service_instances/instance-42?service_id=postgres-service&plan_id=standard HTTP/1.1
```

The retrieve response provides details per the retrieve contract. It is not a new poll and does not replace the completed operation state.

## Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Using `PROVISIONING` as the `last_operation.state` value | Response violates OSB API allowed values. | Map to `in progress`. |
| Treating `succeeded` as guaranteeing the resource stays healthy | Misses runtime failures occurring after the operation. | Monitor health separately from operation lifecycle. |
| Treating `failed` as meaning the instance is definitely unusable | May take down an instance still running on its old config. | Verify actual usability; return `instance_usable` when appropriate. |
| Using the retrieve endpoint for polling | Fails to deliver operation status per contract. | Poll `last_operation` after `202 Accepted`. |
| Storing instance state and operation state in the same field | Loses ability to distinguish resource from execution attempt. | Separate the two data models. |
| Polling creates a new operation | Every status query triggers provider work again. | Polling only reads persisted operations. |
| Allowing update and deprovision concurrently | State and provider resources can become corrupted. | Lock or enforce revision checks per instance. |
| Deleting operations immediately upon terminal state | Platform polling retries may miss the final result. | Retain terminal operations per retention policy. |
| Marking instance `READY` before provider confirmation | Platform may bind to an unready resource. | Transition state only after readiness checks pass. |

## Verification Checklist

1. Instance state and operation state models are persisted separately.
2. Internal states are not accidentally returned in `last_operation.state`.
3. `last_operation.state` uses only `in progress`, `succeeded`, or `failed`.
4. Operations have IDs and link accurately to `instance_id`.
5. Polling requests never restart provider work.
6. Terminal operations are retained long enough to handle polling retries.
7. Instance transitions to `READY` only when the resource genuinely meets readiness criteria.
8. When an update fails, the broker determines whether the instance remains usable.
9. `instance_usable` and `update_repeatable` are returned only when backed by verified facts.
10. Retrieve service instance is used only when the broker advertises the corresponding capability.
11. Retrieve responses are not confused with `last_operation` responses.
12. Conflicting operations on the same instance are serialized or detected.
13. Timeouts and worker restarts are recoverable via operation records and reconciliation.

## Conclusion

Instance state describes the condition of the resource managed by the broker; `last_operation` state describes the outcome of a specific asynchronous operation. The retrieve endpoint supplies instance information when the broker supports that capability, while `last_operation` serves polling after `202 Accepted`. Separating both state types across persistence, orchestration, and responses enables the platform to understand resources accurately, retry operations safely, and avoid issuing bindings or reclaiming resources based on an outdated or mismatched state.
