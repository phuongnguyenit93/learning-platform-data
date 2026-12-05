# DELETE /v2/service_instances/{instance_id} and the Deprovisioning Contract

## 1. Role of deprovisioning

Deprovisioning is the operation that asks the service broker to reclaim a previously provisioned service instance. The platform calls the `DELETE /v2/service_instances/{instance_id}` endpoint when a user deletes a service, an application no longer needs the resource, or an administrative workflow requests releasing the instance.

In the `SPRING_CLOUD_SERVICE_BROKER` module, Spring Cloud Open Service Broker provides the components to implement the Open Service Broker API (OSB API) contract. The HTTP endpoint receives the deprovisioning request; the broker's business layer must identify the right instance, check lifecycle preconditions, reclaim resources in the target system, and record the result so the platform can continue managing state.

Deprovisioning means more than deleting a row from the broker database. An instance may own a database, schema, bucket, queue, namespace, credentials, network addresses, snapshots, or dedicated cloud resources. The broker must properly clean up the components belonging to that instance, preserve shared resources, and comply with the published data policy.

The OSB API contract standardizes how the platform requests deprovisioning and how the broker responds. How physical or logical resources are deleted remains the responsibility of the broker and the provider adapter.

## 2. Endpoint format and query parameters

Standard endpoint:

```http
DELETE /v2/service_instances/{instance_id}?service_id={service_id}&plan_id={plan_id} HTTP/1.1
Host: broker.example.com
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
Accept: application/json
```

Where:

| Component | Meaning |
|---|---|
| `DELETE` | Requests the broker to deprovision the service instance. |
| `{instance_id}` | The instance identifier provided by the platform during provisioning and used throughout the lifecycle. |
| `service_id` | The ID of the service definition from which the instance was created. |
| `plan_id` | The ID of the plan selected when creating the instance or the current plan according to the state managed by the broker. |
| `accepts_incomplete` | Optional query parameter indicating whether the client accepts asynchronous processing. |
| `operation` | Not a parameter of the DELETE request; the broker can return an operation identifier in the asynchronous response to be used when polling last operation. |

`service_id` and `plan_id` are passed via the query string because the broker needs to know the service/plan context of the operation. The broker should cross-check them against the stored instance record rather than using them to replace internal data. If the request provides mismatching IDs, the broker must treat it as a conflict or invalid request according to the API error model.

`accepts_incomplete` defaults to `false` if omitted by the client. When the value is `true`, the platform accepts asynchronous deprovisioning by the broker. When asynchronous processing is not accepted, the broker must complete within the request or return an appropriate error if the operation can only run in the background.

Example request accepting asynchronous processing:

```http
DELETE /v2/service_instances/inst-1001?service_id=managed-database&plan_id=standard&accepts_incomplete=true HTTP/1.1
Host: broker.example.com
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
Accept: application/json
```

The broker must authenticate the client, validate the API version, and enforce access policies before acting on any resources. Do not log `Authorization`, passwords, tokens, or sensitive content.

## 3. DELETE response contract

The response indicates whether the broker finished deprovisioning, accepted an asynchronous operation, or could not fulfill the request.

| HTTP status | Meaning | When to use |
|---|---|---|
| `200 OK` | Deprovisioning completed synchronously. | Resources have been deprovisioned or the broker has completed the requested deprovisioning policy. |
| `202 Accepted` | Broker accepted the operation and will complete asynchronously. | The provider or cleanup workflow needs more time, and the client sent `accepts_incomplete=true`. |
| `401 Unauthorized` | Request is not authenticated. | Missing or invalid broker client credentials. |
| `404 Not Found` | Endpoint or route does not exist. | The path does not belong to the API exposed by the broker. |
| `410 Gone` | Instance no longer exists or has already been deprovisioned. | The broker no longer has the corresponding instance; this is typically an acceptable outcome when the client retries a completed delete operation. |
| `422 Unprocessable Entity` | Broker cannot perform deprovisioning given the current state or conditions. | For example, the instance still has bindings, the request is invalid per business rules, or async is required but not accepted by the client. |
| `500 Internal Server Error` | Unexpected error inside the broker. | Internal error not mapped to a specific business error. |
| `502` / `503` / `504` | Dependency or gateway error. | Provider unavailable, gateway error, or infrastructure request timed out. |

### 3.1. Synchronous deprovisioning

If the broker finishes deprovisioning within the request handling time, it returns `200 OK`. A successful response does not need to contain information about the deleted instance. The platform can treat the operation as complete and continue updating state on its side.

```http
HTTP/1.1 200 OK
Content-Length: 0
```

The broker should only return success after completing all mandatory deprovisioning steps under the service contract. For example, if deprovisioning includes revoking a database and credentials, it must not return `200` merely after deleting an internal record while credentials remain valid.

### 3.2. Asynchronous deprovisioning

If the operation takes time and the request accepts asynchronous execution, the broker returns `202 Accepted`. The response may contain `operation` to identify the running operation.

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operation": "deprovision-inst-1001"
}
```

After this response, the broker is responsible for continuing to deprovision the resources. The platform will poll the `last_operation` endpoint to learn whether the operation is in progress, succeeded, or failed. The broker must not treat `202` as a sign that the resources are already deleted; it is only an acknowledgment that the work was accepted.

### 3.3. When async is required but the client does not accept it

If the provider only supports long-running deletion or the broker must run a background cleanup workflow, yet the request lacks `accepts_incomplete=true`, the broker must not arbitrarily return `202`. The broker must return `422 Unprocessable Entity` with the `AsyncRequired` error code per the OSB API contract.

Example:

```http
HTTP/1.1 422 Unprocessable Entity
Content-Type: application/json

{
  "error": "AsyncRequired",
  "description": "Deprovisioning requires asynchronous processing"
}
```

The error message should be concise and must not contain stack traces, provider credentials, or sensitive infrastructure details.

## 4. Precondition before deprovisioning: bindings must be handled

A service instance may currently be used by multiple applications or consumers via service bindings. A binding typically contains dedicated credentials, endpoints, or access permissions. Per the OSB API lifecycle, the platform must delete bindings before deprovisioning the instance. The broker also needs to enforce this condition server-side to protect data when requests arrive out of order.

Typical lifecycle flow:

```mermaid
flowchart TD
    Active[Service instance ACTIVE]
    Bindings{Are there active bindings?}
    Unbind[DELETE service_bindings/{binding_id}]
    Revoke[Revoke credentials and access permissions]
    Deprovision[DELETE service_instances/{instance_id}]
    Cleanup[Deprovision instance resources]
    Deleted[Instance deprovisioned]
    Active --> Bindings
    Bindings -->|Yes| Unbind
    Unbind --> Revoke
    Revoke --> Bindings
    Bindings -->|No| Deprovision
    Deprovision --> Cleanup --> Deleted
```

If bindings still exist, the broker should reject deprovisioning with an appropriate error, typically `422 Unprocessable Entity`, describing that the instance still has bindings that must be removed. It should not delete the instance and leave binding credentials continuing to access orphaned resources.

When unbinding, the broker must revoke credentials or access permissions in the target system, update the binding state, and only then allow deprovisioning to proceed. If unbinding is also asynchronous, the platform must wait for the unbind operation to finish before sending DELETE for the instance.

## 5. Deprovisioning workflow in the broker

A DELETE request should be processed through ordered business steps. The workflow can be organized as follows:

1. **Validate request:** check the broker client, OSB API version, `instance_id`, and query parameters.
2. **Load instance:** look up the record by `instance_id`; if already deprovisioned or non-existent, handle with `410 Gone` semantics.
3. **Cross-check service and plan:** verify that `service_id` and `plan_id` match the instance record.
4. **Check bindings:** ensure all bindings have been unbound and corresponding credentials have been revoked.
5. **Check state:** determine whether the instance is currently provisioning, updating, deprovisioning, or in a failed state requiring recovery.
6. **Record operation:** create or reuse a deprovision operation with a stable identifier and persist the state before calling the provider.
7. **Deprovision resources:** call the appropriate adapter to remove shared allocations or dedicated resources.
8. **Clean up related data:** revoke secrets, IAM, network rules, metadata, reservations, and dependencies belonging to the instance according to policy.
9. **Update state:** mark the instance as deprovisioned and the operation as succeeded; retain necessary records for auditing or polling.
10. **Return response:** `200 OK` if completed synchronously, `202 Accepted` if background processing continues, or an appropriate error if it cannot be executed.

```mermaid
sequenceDiagram
    participant P as Platform
    participant C as OSB Controller
    participant S as Deprovision Service
    participant DB as Broker Database
    participant A as Resource Adapter
    participant I as Infrastructure Provider
    P->>C: DELETE /v2/service_instances/{id}
    C->>S: Deprovision request
    S->>DB: Load instance and bindings
    DB-->>S: Instance + binding state
    S->>S: Validate IDs, state and preconditions
    S->>DB: Persist operation DEPROVISIONING
    S->>A: Deprovision allocation
    A->>I: Revoke/delete resource
    I-->>A: Provider result
    A-->>S: Cleanup result
    S->>DB: Mark instance deprovisioned and operation succeeded
    S-->>C: Completed response
    C-->>P: 200 OK
```

With asynchronous processing, the controller returns `202` after the operation has been durably persisted and the worker proceeds with the adapter call steps. Persisting the operation before responding ensures the broker does not lose track of the work if the process restarts.

## 6. Instance state management during deprovisioning

The broker should maintain an internal state machine to prevent conflicting operations and support recovery on failure. An illustrative set of states:

| State | Meaning |
|---|---|
| `ACTIVE` | The instance is provisioned and usable. |
| `DEPROVISIONING` | The broker has accepted the deprovisioning request and is cleaning up resources. |
| `DEPROVISION_FAILED` | One or more cleanup steps failed and require retry or intervention. |
| `DEPROVISIONED` | Resources belonging to the instance have been deprovisioned according to policy. |
| `CLEANUP_REQUIRED` | Secondary resources remain or state cannot yet be reconciled after a partial failure. |

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> DEPROVISIONING: DELETE accepted
    DEPROVISIONING --> DEPROVISIONED: Cleanup complete
    DEPROVISIONING --> DEPROVISION_FAILED: Retryable/permanent error
    DEPROVISION_FAILED --> DEPROVISIONING: Retry or reconciliation
    DEPROVISIONING --> CLEANUP_REQUIRED: Partial cleanup
    CLEANUP_REQUIRED --> DEPROVISIONING: Resume cleanup
    DEPROVISIONED --> [*]
```

These internal states do not necessarily need to be returned through the API. The last operation endpoint must map states to OSB API values such as `in progress`, `succeeded`, or `failed`. For example, `DEPROVISIONING` maps to `in progress`; `DEPROVISIONED` maps to `succeeded`; `DEPROVISION_FAILED` maps to `failed` if the operation has ended in a failed state.

The instance should not transition to `DEPROVISIONED` before knowing which resources have been deprovisioned. If instance metadata is deleted too early, the broker may lose the provider resource ID needed to continue cleanup.

## 7. Asynchronous processing and the last_operation endpoint

Deprovisioning operations can take a long time because the provider must delete databases, release volumes, wait for snapshots to complete, tear down clusters, or update networking. The OSB API supports the asynchronous model via `accepts_incomplete=true` and the endpoint:

```http
GET /v2/service_instances/{instance_id}/last_operation?service_id={service_id}&plan_id={plan_id}&operation={operation} HTTP/1.1
```

The platform uses the `operation` returned by the broker in the `202` response to query the exact operation. The last operation response contains the `state` field:

```json
{
  "state": "in progress",
  "description": "Deprovisioning database instance"
}
```

When complete:

```json
{
  "state": "succeeded",
  "description": "Resources have been deprovisioned"
}
```

If failed:

```json
{
  "state": "failed",
  "description": "Provider rejected delete operation; retry required"
}
```

An important point is that the instance may have already been removed from the active business table while the platform is still polling last operation. Therefore, you should not rely solely on the instance record to return operation state. Store the operation independently or keep a tombstone with sufficient information until polling and the policy retention period are complete.

The operation record should contain the operation ID, instance ID, operation type, state, start/end timestamps, retry count, and sanitized error description. This record must be shared across replicas so that polling requests hitting any replica receive the same state.

## 8. Idempotency when the platform retries DELETE

The platform may resend DELETE if the response is lost, the client times out, or the connection drops. The provider may also have finished deleting the resource before the broker received the response. Therefore, deprovisioning must be idempotent.

Key principles:

- The same `instance_id` must not create multiple independent delete operations that cause side effects.
- If the instance is `DEPROVISIONING`, duplicate requests should reference or return a result consistent with the current operation.
- If the instance is already `DEPROVISIONED`, the broker handles it with resource-gone semantics; do not call the provider to delete a new resource merely because the ID was retried.
- If the provider returns "resource not found" for a resource already identified by the broker as belonging to the instance and that status means already deleted, the deletion step can be treated as complete.
- If the `instance_id` matches but `service_id` or `plan_id` conflicts, do not skip validation or delete resources based on untrusted IDs.
- Durably persist the operation and deprovisioning intent before calling the provider.
- Use an idempotency key or provider resource tags to look up the outcome of a previous call before retrying.

`410 Gone` is useful during retries: it tells the client that the instance no longer exists. The client can treat the deletion goal as achieved, yet the broker must still ensure no leftover resources or credentials remain from an incomplete cleanup. If the broker still has pending cleanup, that state must be tracked internally and not dropped from operations simply because the API already responded gone.

## 9. Deprovisioning resources in shared and dedicated models

Deprovisioning must be based on the allocation type stored by the broker during provisioning. Do not guess the strategy from the instance name or DELETE parameters.

### 9.1. Shared resource

With a shared resource, each instance typically owns a logical allocation within a shared pool. When deprovisioning, the broker reclaims that allocation:

- Delete the instance's dedicated database/schema, role, bucket, queue, topic, or namespace.
- Revoke credentials, ACLs, policies, and network rules attached to the allocation.
- Release the instance's quota or reservation.
- Update the allocation to `RELEASED` and record an audit trail.
- Keep the shared pool intact if other instances are still using it.

For example, if three service instances share a PostgreSQL cluster while each instance has its own database and role, deprovisioning instance A only drops database A and role A. It must not delete the cluster or revoke administrative roles on which other instances depend.

### 9.2. Dedicated resource

With a dedicated resource, the broker reclaims the dedicated resource mapped to the instance:

- Look up the provider resource ID from the allocation record.
- Verify tags or ownership relationships to be certain the resource belongs to the instance being deleted.
- Revoke endpoints, credentials, IAM, network attachments, and auxiliary resources.
- Call the provider delete API and monitor state until the resource is genuinely released.
- Handle snapshots, backups, or retention according to the committed policy.

If the provider times out, the broker must re-query the resource state before issuing another delete command. A timeout does not prove the provider failed to execute the operation; uncontrolled retries could accidentally delete a resource created later or cause operation conflicts.

## 10. Data, backup, and retention policies

Deprovisioning a service instance can result in user data loss. The broker needs to define and clearly publish the data policy for each service/plan, including:

- Whether primary data is deleted immediately upon deprovisioning or kept during a grace period.
- Whether snapshots and backups are retained or deleted along with the instance.
- Whether data export is supported prior to deletion.
- Retention period, final deletion procedure, and recovery conditions.
- Who is authorized to request data retention or execute emergency deletion.

The OSB API does not itself define per-service backup/retention policies. This is a product commitment that the broker must enforce consistently with service descriptions, plans, operational terms, and compliance requirements.

If data is retained after an instance is deprovisioned, the broker must manage the snapshot or archive as a resource with its own lifecycle. Backups should not be left without an owner, expiration, or final deletion mechanism. If policy requires complete erasure, replicas, snapshots, backups, caches, encryption keys, and provider-managed copies within the broker's control must all be handled.

## 11. Handling partial failures and reconciliation

A deprovision operation can involve multiple steps: revoking bindings, deleting a database, deleting credentials, removing network rules, and releasing quota. If one step fails, the broker must accurately persist which steps succeeded and which remain.

Example:

| Step | Result | How to proceed |
|---|---|---|
| Revoke credentials | Succeeded | Mark credentials revoked. |
| Delete database | Succeeded | Persist provider resource state. |
| Delete network rule | Failed due to timeout | Look up rule before retrying. |
| Release quota | Not yet run | Execute only after confirming the allocation has been reclaimed. |

Do not roll back by recreating already-deleted resources just because a secondary cleanup step failed. For deprovisioning, the appropriate strategy is usually to continue cleanup step-by-step in a retryable manner while keeping the state `CLEANUP_REQUIRED` or `DEPROVISION_FAILED`.

A periodic reconciliation process can:

1. Find `IN_PROGRESS` operations that have exceeded their deadline.
2. Query resource state at the provider using resource IDs or tags.
3. Compare provider state against the allocation record.
4. Resume missing cleanup steps or mark the operation complete if the provider confirms the resource is gone.
5. Emit alerts and keep audit records if manual intervention is required.

Reconciliation is especially important when the broker restarts, a worker stops, network connectivity drops, or the provider returns an indeterminate result.

## 12. Organizing deprovisioning in Spring Cloud

In Spring Cloud Open Service Broker, the framework provides the HTTP endpoints and routes requests to the business service interface. For service instances, the application implements `ServiceInstanceService` and handles the corresponding deprovision method. Exact request/response type names and signatures must match the version of the library used by the application.

A suitable structure:

```mermaid
flowchart TB
    Controller[OSB Service Instance Controller]
    Handler[ServiceInstanceService implementation]
    Domain[DeprovisioningService]
    Repository[Instance / Operation repositories]
    Strategy[Resource cleanup strategy]
    Shared[Shared allocation adapter]
    Dedicated[Dedicated resource adapter]
    Provider[Infrastructure provider]
    Controller --> Handler --> Domain
    Domain <--> Repository
    Domain --> Strategy
    Strategy --> Shared
    Strategy --> Dedicated
    Shared --> Provider
    Dedicated --> Provider
```

The service interface should stay focused on receiving the OSB request and delegating to the domain/application service. `DeprovisioningService` checks state, bindings, and operations, and selects the adapter based on the stored allocation. The shared adapter only deletes the logical allocation; the dedicated adapter calls the API to deprovision the dedicated resource.

Illustrative application-layer code example:

```java
public Mono<DeprovisionResult> deprovision(
        DeprovisionCommand command) {
    return instanceRepository.findById(command.instanceId())
            .switchIfEmpty(Mono.error(new InstanceGoneException()))
            .flatMap(instance -> validateDeleteRequest(instance, command)
                    .then(bindingRepository.existsActiveByInstanceId(
                            instance.id()))
                    .flatMap(hasBindings -> {
                        if (hasBindings) {
                            return Mono.error(
                                    new ActiveBindingsException());
                        }
                        return operationService.startOrResumeDeprovision(
                                instance);
                    }));
}
```

This is a domain service example with hypothetical `DeprovisionCommand`, `DeprovisionResult`, and repository types defined by the application. It illustrates the order of checks rather than the direct OSB API signature. The actual implementation must map `InstanceGoneException`, `ActiveBindingsException`, and the operation result to the corresponding OSB response.

Do not call provider APIs or execute multiple delete statements directly inside the controller. Separating adapters enables testing shared/dedicated logic independently and allows swapping providers without changing the HTTP contract.

## 13. Security and auditing

Deprovisioning is a destructive resource operation, so the broker must authenticate the caller and verify ownership/instance relationships before executing. Key principles:

- Only authenticated platforms or broker clients may call the endpoint.
- Cross-check `instance_id`, `service_id`, and `plan_id` against records managed by the broker.
- Never use client-supplied parameters to construct arbitrary delete commands or identify provider resource IDs without verifying ownership.
- Use least-privilege provider credentials scoped to resources managed by the broker.
- Delete or disable binding credentials in a safe order.
- Record audit events containing actor/request identity, instance ID, operation ID, timestamp, outcome, and error code; do not log secrets.
- Protect logs and audit records since they may contain tenant identifiers or sensitive operational details.

If the broker runs behind a reverse proxy, trust identity headers only when set by a trusted proxy. Never allow external clients to spoof headers and use them to bypass authorization checks.

## 14. Testing the DELETE contract

Testing should cover the HTTP contract, state transitions, and outcomes at the provider.

| Case | Expected verification |
|---|---|
| Instance exists, no bindings, synchronous delete | Returns `200 OK`; allocation and resources are reclaimed. |
| Instance exists, provider takes time, client accepts async | Returns `202 Accepted` and operation ID; last operation updates to final state. |
| Async required but client does not accept | Returns `422` with `AsyncRequired`; does not pretend deletion succeeded. |
| Instance still has bindings | Rejects deprovisioning; does not delete resources currently used by bindings. |
| Instance already gone | Returns result with `410 Gone` semantics; does not accidentally delete other resources. |
| Mismatched service ID or plan ID | Rejects request; does not call provider. |
| Retried DELETE request | Does not trigger duplicate cleanup causing side effects; consistent outcome. |
| Provider timeout after possible deletion | Queries provider state before retrying. |
| One cleanup step fails | Persists partial cleanup state and can resume. |
| Broker restarts during cleanup | Another worker resumes from the durable operation. |
| Shared allocation | Deletes only the instance's allocation; preserves pool and other tenants. |
| Dedicated resource | Deletes the exact provider resource ID belonging to the instance. |
| Retention policy | Backups/snapshots are retained or deleted according to the published policy. |
| Security | Unauthenticated or unauthorized requests cannot delete resources. |

Integration tests should verify HTTP status codes, query parameters, version headers, response bodies, and error mapping. Adapter tests should simulate the provider returning success, not found, timeout, transient errors, and terminal errors. Idempotency tests should send duplicate requests and verify the provider does not receive out-of-scope creation/deletion operations.

## 15. Production readiness checklist for deprovisioning

1. The endpoint uses `DELETE /v2/service_instances/{instance_id}` properly and validates `service_id` and `plan_id`.
2. `accepts_incomplete` is handled correctly; `202` is only returned when the client allows async processing.
3. Returns `200` after completion; returns `202` after durably persisting the operation; maps errors appropriately.
4. Does not deprovision while unremoved bindings still exist.
5. Idempotency handles duplicate requests and indeterminate provider outcomes.
6. Shared cleanup releases only the allocation; dedicated cleanup reclaims the right dedicated resource.
7. Operations are retained long enough for the platform to poll last operation even after the instance record is cleaned up.
8. Compensation/reconciliation exists for partial cleanup and stuck operations.
9. Backup, retention, and data deletion policies are properly enforced.
10. Credentials, IAM, network rules, and related secrets are securely revoked.
11. Auditing and metrics are sufficient for traceability without exposing secrets.

## 16. Principles to remember

- DELETE is a request to deprovision a service instance by platform-supplied ID; the broker is responsible for cleaning up the actual resources.
- `service_id` and `plan_id` in the query string must be cross-checked against the stored instance.
- `200 OK` means synchronous deprovisioning is complete; `202 Accepted` only acknowledges acceptance of an asynchronous operation.
- If the operation requires async but the client does not accept it, return `422 AsyncRequired`.
- The platform should unbind first; the broker must still verify server-side that no bindings remain.
- Last operation must persist independently long enough for the platform to poll after the instance has been deprovisioned.
- DELETE retries must be idempotent; a provider timeout does not mean the operation did not run.
- Shared resources only release the allocation; dedicated resources must be deprovisioned by provider resource ID.
- Backups, retention, credentials, IAM, and auditing are all part of the deprovisioning policy.

When the DELETE contract is implemented properly, a service broker can safely reclaim resources, respond accurately to the platform, and recover when providers time out or parts of the cleanup workflow fail.
