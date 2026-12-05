# Synchronous or Asynchronous Deprovisioning and Confirming Final Outcomes

In the Open Service Broker API (OSB API), deprovision is the operation asking the broker to reclaim a provisioned service instance. The platform sends `DELETE /v2/service_instances/{instance_id}`; the broker verifies identities, runs cleanup on the provider, and responds when the outcome is known. If deletion finishes quickly, the broker can return a synchronous result. If multiple steps or infrastructure wait times are required, the broker returns `202 Accepted` with an operation ID so the platform can track progress via the `last_operation` endpoint.

With `SPRING_CLOUD_SERVICE_BROKER`, deprovision is more than deleting a database row. A PostgreSQL instance may include a database, users, backups, network rules, secrets, replicas, DNS records, and monitoring resources. The broker must coordinate reclaiming these components, persist state durably, handle retries safely, and confirm completion only when the terminal state under the service policy has been reached.

## 1. Where does deprovision sit in the OSB API lifecycle?

A typical lifecycle starts when the platform reads the catalog, the user picks a service/plan, the platform sends provision, and bindings are then created for applications. When an application no longer uses the service, the platform requests unbinding each binding before deprovisioning the instance.

| Operation | Purpose | Affected object |
|---|---|---|
| Unbind | Revoke a single consumer's access | One service binding and its corresponding credentials |
| Deprovision | Reclaim the instance's underlying resources | Service instance and child resources belonging to the instance |

Deprovision has a broader scope than unbind. Unbinding one application must not delete a database that other applications still use. Conversely, deprovision deletes or reclaims underlying resources, so the platform typically finishes unbinding before sending DELETE for the instance.

The broker should check active bindings against its data model. If bindings remain, the broker can reject the operation per policy and return a conflict error compliant with the OSB API contract. Do not automatically delete another consumer's credentials without an explicit revocation workflow.

## 2. Deprovision request per OSB API

The endpoint has the form:

```http
DELETE /v2/service_instances/{instance_id}?service_id={service_id}&plan_id={plan_id}&accepts_incomplete=true HTTP/1.1
Host: broker.example.internal
X-Broker-API-Version: 2.14
Authorization: Basic <broker-credentials>
```

Key components:

- `instance_id`: service instance ID provided by the platform in the initial provision request.
- `service_id`: ID of the service the instance belongs to.
- `plan_id`: ID of the plan used for the instance per the platform's data.
- `accepts_incomplete`: indicates whether the platform accepts asynchronous processing.
- `X-Broker-API-Version`: OSB API version used by the platform.

The broker must authenticate the platform, verify the API version, and cross-check `instance_id`, `service_id`, and `plan_id` against stored records. Do not treat query parameters as authentication proof; they are identifiers for verifying request consistency.

Concrete request example:

```http
DELETE /v2/service_instances/instance-123?service_id=postgres-service&plan_id=postgres-small&accepts_incomplete=true HTTP/1.1
Host: broker.example.internal
X-Broker-API-Version: 2.14
Authorization: Basic <broker-credentials>
```

The broker needs to look up the instance and identify the corresponding external resource, such as database ID `db-9a82`. Do not infer the resource name from the `instance_id` string and delete directly without verifying the record and owning tenant.

## 3. Synchronous deprovisioning

Synchronous deprovisioning fits when all work can complete within a reasonable HTTP request timeout and the broker can determine the final result within the current call.

The processing flow typically includes:

1. Authenticate the platform and validate IDs in the request.
2. Locate the instance, verifying service/plan and current state.
3. Check deprovision preconditions, such as no active bindings remaining per policy.
4. Mark the instance as being deprovisioned to block conflicting new operations.
5. Call the provider to reclaim resources and credentials belonging to the instance.
6. Verify cleanup outcomes according to provider capabilities.
7. Persist the final state and retain required tombstone/audit records.
8. Return a synchronous success response.

On synchronous success, the broker returns `200 OK`. Per the OSB API contract, a synchronous deprovision response requires no body:

```http
HTTP/1.1 200 OK
```

Do not return `200 OK` immediately after merely pushing a delete command onto a queue. If resources have not been reclaimed and the broker does not yet know the final outcome, use the asynchronous flow when allowed by the platform.

Synchronous deprovisioning may suit a simple resource such as deleting a small queue or revoking a credential. It is generally unsuitable for large databases, object storage with many objects, backup retention, or workflows waiting on multiple provider APIs.

## 4. Asynchronous deprovisioning

Deprovision typically requires asynchronous execution when one or more of these apply:

- The provider needs several minutes to delete a database, volume, or cluster.
- Multiple child resources must be reclaimed sequentially.
- The provider API returns a job ID and completes only after a background task finishes.
- Deletion may require retries due to rate limits, timeouts, or transient infrastructure errors.
- The broker needs to await confirmation that the resource is gone or disabled.

If the platform sends `accepts_incomplete=true`, the broker can record an operation, enqueue the work to a worker, and return `202 Accepted` with an operation identifier:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operation": "deprovision-2026-000123"
}
```

The operation identifier must be stable and linked to the instance. The broker must persist the operation before acknowledging receipt so workers can resume after a process restart.

If deprovisioning must run asynchronously but the request does not permit async, the broker must not pretend completion. Per the OSB API, the broker returns `422 Unprocessable Entity` with error code `AsyncRequired`:

```http
HTTP/1.1 422 Unprocessable Entity
Content-Type: application/json

{
  "error": "AsyncRequired",
  "description": "The deprovision operation requires asynchronous processing."
}
```

The message should only state the required condition so the platform can understand and handle it. Do not include provider details, internal URLs, or sensitive data in `description`.

## 5. Confirming outcomes via last_operation

After receiving `202 Accepted`, the platform uses `instance_id` and related identifiers to poll operation status:

```http
GET /v2/service_instances/instance-123/last_operation?service_id=postgres-service&plan_id=postgres-small&operation=deprovision-2026-000123 HTTP/1.1
Host: broker.example.internal
X-Broker-API-Version: 2.14
Authorization: Basic <broker-credentials>
```

The broker reads the persisted state and returns one of the OSB API states:

```json
{
  "state": "in progress",
  "description": "Deprovisioning database and related resources."
}
```

When cleanup completes:

```json
{
  "state": "succeeded",
  "description": "Service instance has been deprovisioned."
}
```

If cleanup fails and cannot continue automatically:

```json
{
  "state": "failed",
  "description": "Unable to complete deprovision operation. Reference ID: op-123."
}
```

`last_operation` must reflect the actual persisted outcome rather than re-running the entire cleanup on every platform poll. The broker can return a `Retry-After` header suggesting how long the platform should wait before the next poll. The state description should be helpful to the platform without exposing internal infrastructure details.

When the state is `succeeded`, the platform can finish the operation and consider the instance deprovisioned under the contract. When the state is `failed`, the platform knows the operation did not reach the desired outcome; the broker must retain error details and remaining state so it can retry, reconcile, or escalate to operations.

## 6. State machine for deprovision

The broker should explicitly model instance state and operation state. Example internal state machine:

```mermaid
stateDiagram-v2
    [*] --> AVAILABLE
    AVAILABLE --> DEPROVISIONING: valid DELETE received
    DEPROVISIONING --> DEPROVISIONED: cleanup confirmed successful
    DEPROVISIONING --> DEPROVISION_RETRY: transient error
    DEPROVISION_RETRY --> DEPROVISIONING: worker retry
    DEPROVISIONING --> DEPROVISION_FAILED: error requiring intervention
    DEPROVISION_FAILED --> DEPROVISIONING: controlled retry/reconcile
    DEPROVISIONED --> [*]
```

Internal states can be more granular than the three values returned by the OSB API for `last_operation`. For example, `DEPROVISION_RETRY` still maps to `in progress` while the broker is actively retrying; it transitions to `failed` only once the operation has been concluded as failed per policy.

State transition rules:

- Start deprovisioning only when the instance is in a state permitting reclamation.
- Record the operation and transition to `DEPROVISIONING` atomically or via a reliable outbox mechanism.
- Disallow new provision/update/bind requests that conflict with an instance currently deprovisioning.
- Transition to `DEPROVISIONED` only after mandatory steps finish or the provider confirms the resource no longer exists.
- Keep a minimal tombstone record to recognize retries, support auditing, and prevent accidental resource recreation.

## 7. Resource cleanup sequence

A service instance can consist of multiple components. The broker must determine dependencies to reclaim them in a safe order. Using PostgreSQL as an example:

1. Mark the instance as deprovisioning to block new requests.
2. Verify bindings have been unbound; if needed, revoke credentials per permitted policy.
3. Prevent other workers or jobs from creating new resources for the instance.
4. Revoke temporary secrets, users, roles, or access permissions belonging to the instance.
5. Reclaim replicas, endpoints, network rules, or child resources according to dependencies.
6. Delete the primary database or cluster via the provider API.
7. Handle backups, snapshots, DNS, monitoring, and auxiliary resources per retention policy.
8. Verify the final outcome via the provider or job status.
9. Record `DEPROVISIONED`, completion timestamp, and audit event; remove secret references no longer needed.

The actual sequence depends on the service. For example, some providers require deleting replicas before the primary; other providers automatically reclaim replicas and networking when deleting a cluster. The broker must model the adapter's dependencies instead of using one fixed sequence for every service type.

### Do not delete data outside instance scope

A provider may share a cluster, subnet, storage account, or project across multiple service instances. Deprovisioning one instance must delete only resources owned by that instance. For shared resources, maintain reference counts, ownership tags, or a separate lifecycle management mechanism. Never delete a cluster or subnet just because one instance was deprovisioned.

Backups and snapshots also require explicit policies. They may be deleted immediately, kept during a retention window, or moved to a separate archive per product/legal requirements. If data is retained, the broker must distinguish a deprovisioned resource from copies kept under retention; never claim complete erasure if policy still keeps copies.

## 8. Designing durable operations and background workers

When accepting an async request, the broker must persist at minimum:

| Data | Purpose |
|---|---|
| `operation_id` | Identifier for platform polling and worker reference. |
| `instance_id` | Links the operation to the service instance. |
| `service_id`, `plan_id` | Validates requests and provides resource context. |
| `operation_type` | Distinguishes `PROVISION`, `UPDATE`, `DEPROVISION`. |
| `state` | Current state of the operation. |
| `step` | Current cleanup step. |
| `external_resource_id` | Resource identifier on the provider. |
| `attempt_count`, `next_retry_at` | Schedules bounded retries. |
| `started_at`, `updated_at`, `finished_at` | Tracks processing duration. |
| `safe_description`, `error_code` | Data usable for `last_operation` and operations. |

Do not store passwords, tokens, or raw provider responses in the operation record. If a worker needs secrets to call the provider, store them in a secret manager and persist only a properly scoped reference with an appropriate TTL.

An async flow can use a transactional outbox:

```mermaid
sequenceDiagram
    autonumber
    participant Platform
    participant Broker
    participant DB as State Store + Outbox
    participant Worker
    participant Provider

    Platform->>Broker: DELETE service instance
    Broker->>DB: Save DEPROVISIONING + operation + outbox
    DB-->>Broker: Commit
    Broker-->>Platform: 202 Accepted + operation ID
    Worker->>DB: Claim pending operation
    Worker->>Provider: Delete child resources
    Provider-->>Worker: Cleanup result
    Worker->>DB: Save step result and next step
    Worker->>Provider: Delete primary resource
    Provider-->>Worker: Confirm deletion
    Worker->>DB: Mark DEPROVISIONED + operation succeeded
    Platform->>Broker: GET last_operation
    Broker->>DB: Read operation state
    DB-->>Broker: succeeded
    Broker-->>Platform: state=succeeded
```

The outbox prevents situations where the broker persists `DEPROVISIONING` state but the process stops before publishing the job to the queue. Workers must claim operations using a lease or locking mechanism so multiple replicas do not run the same cleanup step simultaneously.

## 9. Idempotency and safe retries

The platform may resend DELETE due to timeouts or dropped connections. Workers may also rerun after a process restart. Each cleanup step must therefore be idempotent or verifiable prior to execution.

- Use `instance_id` as the lifecycle key and `operation_id` as the persisted job identifier.
- Add unique constraints so duplicate requests do not spawn competing cleanup operations for the same instance.
- Before deleting, look up the stored external resource ID; never locate resources by guessing names.
- If the provider returns "not found" for a resource requested to be deleted, treat it as the achieved target state once resource identity is verified.
- Persist per-step results so retries resume from the incomplete step rather than blindly re-running everything.
- If a request has the same instance ID but mismatched service/plan, treat it as an invalid or conflicting request per contract; do not delete resources.
- Use exponential backoff, jitter, and retry limits to avoid overloading the provider.
- Once retry counts exceed the threshold, move the operation to an intervention-needed state and emit an alert with a correlation ID.

Do not mark complete merely because the worker sent a DELETE command to the provider. A timeout can happen after the provider deleted the resource while the response was lost. The worker must query job status or check resource existence by external ID before concluding. If the outcome cannot be determined, keep an incomplete state and reconcile instead of reporting false success.

## 10. Concurrency with other operations

Deprovision may arrive while an instance is updating, has a binding being created, or has an earlier unfinished operation. The broker needs clear coordination rules:

- If the instance is `PROVISIONING`, do not partially delete resources that the provision worker is still creating. You can reject, require waiting, or transition to a designed cancellation/compensation workflow.
- If the instance is `UPDATING`, use an instance-level lock or versioning mechanism to prevent update and delete from running concurrently.
- Once `DEPROVISIONING`, reject new binds/updates and do not initiate another provision operation for the same instance.
- If a duplicate DELETE arrives while the same operation is running, return the recorded operation details per idempotency rules.
- When the operation is complete and the instance no longer exists, handle duplicate requests per OSB API semantics; do not recreate resources or target a different instance.

Optimistic locking with `version` or row-level database locks can guarantee only one valid state transition commits. Locks should not be held across long-running provider tasks; use operation records, leases, and compare-and-set to coordinate workers.

## 11. Confirming final outcomes

The final outcome must be determined from provider state and broker data, not merely by the fact that an HTTP request was dispatched.

The broker can confirm deprovision success when:

- The provider confirmed deletion of the primary resource or confirmed it no longer exists.
- Mandatory child resources have been reclaimed per policy.
- Credentials, bindings, and related secrets have been handled in order.
- Shared resources were not accidentally deleted.
- The instance record moved to its terminal state and is no longer treated as an active resource.
- The operation is persisted as `succeeded` with completion timestamp and a safe description.

If a backup copy is kept under retention, the final state must accurately reflect that policy. For example, the broker may mark the instance deprovisioned while an audit record indicates the backup is retained until a specific time. Do not include sensitive details in operation descriptions.

### Tombstones and broker data retention

Physically deleting every record right after the provider deletes the resource can strip away the ability to recognize retries. Instead, the broker can keep a minimal tombstone containing instance ID, service/plan ID, final state, operation ID, and deprovision timestamp. Tombstones do not need to retain secrets or full parameters.

Retention durations for tombstones, audit events, and operational data must follow retention policies. When expired, the broker can purge identifying records through a separate workflow. Retaining a tombstone does not mean the instance is still active; endpoints and business logic must clearly distinguish the deprovisioned state.

## 12. Integration with Spring Cloud Open Service Broker

In a Spring Cloud Open Service Broker application, the service instance layer handles deprovision requests mapped by the framework from the OSB API. Exact interface names, request/response models, and builders depend on the library version; the example below illustrates a reactive processing structure.

```java
public Mono<DeleteServiceInstanceResponse> deleteServiceInstance(
        DeleteServiceInstanceRequest request
) {
    return instanceRepository.findById(request.getServiceInstanceId())
            .switchIfEmpty(Mono.error(new ServiceInstanceNotFoundException()))
            .flatMap(instance -> validateDeleteRequest(instance, request))
            .flatMap(instance -> {
                if (deprovisionCanCompleteSynchronously(instance)) {
                    return deprovisionService.deleteNow(instance)
                            .then(instanceRepository.markDeprovisioned(instance.getId()))
                            .thenReturn(DeleteServiceInstanceResponse.builder().build());
                }

                return operationService.startDeprovision(instance)
                        .map(operationId -> DeleteServiceInstanceResponse.builder()
                                .async(true)
                                .operation(operationId)
                                .build());
            });
}
```

This is guiding pseudocode; adjust method names, response types, async representation, and service registration to match your project's Spring Cloud Open Service Broker version. Never use `.block()` on the WebFlux request path. If repositories or provider SDKs are blocking, isolate them on an appropriate scheduler or switch to reactive clients.

A service starting an async operation must persist the operation and outbox durably before returning a response. A separate worker executes cleanup; `last_operation` reads state from the repository. Never let `deleteServiceInstance` return async when the job exists only in process memory.

## 13. Error handling and non-existent resource scenarios

| Scenario | Handling approach |
|---|---|
| Instance does not exist | Return status per OSB API contract; deprovision typically uses `410 Gone` to indicate the instance no longer exists. |
| Service/plan ID mismatch | Reject request; do not execute cleanup. |
| Platform does not accept async but cleanup requires async | Return `422 Unprocessable Entity` with `AsyncRequired`. |
| Provider timeout, unclear whether deleted | Keep inconclusive state, query job/resource, and reconcile. |
| Transient provider error or rate limited | Retry with backoff, jitter, and limits. |
| Resource already deleted outside the broker | Verify the exact external ID; treat as deleted state if appropriate. |
| Active bindings remain | Reject per policy or require completing unbind; do not delete data actively used by consumers. |
| Permanent error or provider permissions revoked | Mark operation failed, persist safe error code, and require intervention. |

Final HTTP status codes and error codes must follow the OSB API version and framework mappings. Never turn an internal database connection error into `410 Gone`, as that could lead the platform to believe the instance vanished. Never expose stack traces or raw provider responses in `description`.

## 14. Security and auditing during deprovisioning

Deprovision is a destructive data operation. The broker must strictly enforce identity and resource scope:

- Only authenticated platforms may request deprovisioning.
- Validate instance, service, plan, and tenant context before calling the provider.
- Use stored external resource IDs and ownership tags to avoid deleting another tenant's resources.
- Provider credentials must have permissions scoped to the exact resource types and instance scope; avoid cluster-wide or system-wide admin privileges when unnecessary.
- Never log passwords, tokens, connection strings, or request bodies.
- Audit events should record actor/platform, instance ID, operation ID, timestamp, outcome, and standardized error codes.
- Protect the `last_operation` endpoint; return only safe descriptions without internal infrastructure info.
- Enforce data retention and deletion policies per product commitments, contracts, and applicable regulations.

Audit records must enable tracing who requested reclamation and which resources were processed without becoming a secret store. If deep investigation is needed, store technical details in a system with dedicated access control and retention.

## 15. Testing synchronous and asynchronous deprovisioning

Testing should cover both HTTP responses and final resource states:

1. Valid instance, provider deletes quickly: broker returns `200 OK` after cleanup completes.
2. Instance requires long cleanup and platform accepts async: broker returns `202` with operation ID.
3. Platform polls `last_operation`: state transitions from `in progress` to `succeeded` once provider confirms deletion.
4. Async required but `accepts_incomplete` not enabled: broker returns `422 AsyncRequired`.
5. Provider times out after deleting resource: worker reconciles and avoids mis-deletion errors or premature unverified success.
6. Retry with same instance ID: does not spawn competing cleanup operations and does not delete other resources.
7. Active bindings remain: broker enforces policy and does not delete a database actively used by consumers.
8. Wrong service ID or plan ID: broker does not call provider.
9. Instance already deprovisioned: duplicate requests follow OSB API semantics and do not recreate resources.
10. Worker restarts between steps: operation resumes from persisted state.
11. One child resource fails: operation state reflects remaining steps and retries do not repeat unsafe side effects.
12. Responses, logs, and audits contain no secrets or raw provider errors.

Integration tests should use a mock provider capable of simulating scenarios: successful deletion, not found, timeouts before/after side effects, rate limits, and permission errors. For async flows, verify persistence across worker or broker restarts to prove operations do not rely on single-process memory.

## 16. Integrating the deprovision flow with Cloud Foundry and Kubernetes

With **Cloud Foundry**, the platform manages service instances and bindings via the registered service broker. When a user deletes a service instance, the platform sends a deprovision request to the broker after handling bindings according to the application lifecycle. The broker must return synchronous or async results per contract so the platform knows when to finish the operation. If the broker returns `202`, the platform uses `last_operation` to poll; the broker should not depend on the user keeping a CLI session open for the entire cleanup duration.

With **Kubernetes**, behavior depends on the OSB API integration component running in the cluster, such as service catalog/controller or a custom controller. The controller translates deleting the corresponding resource into a deprovision request to the broker and continues tracking the asynchronous operation. If the controller runs a loop-based reconciliation, idempotency becomes even more critical for the broker: the exact same delete request may be resent after a controller restart or connection drop.

In both environments, the broker must store operations in a shared data store and workers must recover after restarts. Do not treat deleting a Kubernetes custom resource or a Cloud Foundry application as proof that external resources have been reclaimed; follow outcomes from the broker/provider strictly according to the OSB API lifecycle.

## 17. Production readiness checklist for deprovision

- DELETE request verifies `instance_id`, `service_id`, `plan_id`, and caller.
- Bindings are handled before deprovision according to the service model.
- Broker clearly distinguishes synchronous and asynchronous cleanup.
- If `202` is returned, the operation is durably persisted and workers can recover.
- `last_operation` returns true state without triggering side effects.
- Every cleanup step has defined ordering, timeouts, retries, and idempotency rules.
- Provider "not found" is treated as deleted only after verifying the right resource.
- Shared resources and backup retention are protected by ownership/policy.
- Marked complete only after confirming the final outcome.
- Tombstones and audits are stored minimally without secrets.
- Tests exist for timeouts, retries, worker restarts, remaining bindings, and provider errors.
- Logs, responses, and metrics do not leak credentials or sensitive tenant data.

Reliable deprovisioning requires combining the OSB API contract, a durable state machine, dependency-ordered cleanup, and provider confirmation. When a broker returns success only after reaching a terminal state, uses `202` for long-running work, exposes consistent `last_operation` status, and designs safe retries, the platform can orchestrate service reclamation without leaving orphaned resources or accidentally deleting active data.
