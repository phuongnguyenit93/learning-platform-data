# Handling Remaining Bindings and Resource Release Order

## Why must bindings be handled before deprovisioning an instance?

In the Open Service Broker API (OSB API), a service instance can be used by multiple applications or components through service bindings. Each binding typically represents an access grant, a set of credentials, or a dedicated connection configuration. When the platform requests deprovisioning a service instance, the broker must ensure that dependencies relying on the instance have been properly removed before deleting the parent resource.

For example, a PostgreSQL service instance may serve a web application, a background worker, and a reporting job. Each consumer has its own binding, which may correspond to a separate database role or credentials. If the broker drops the database before revoking those roles and credentials, subsequent unbind steps might lack the information or permissions to complete. If the broker deletes a shared role while other consumers are still active, the remaining applications will lose connectivity.

The `SPRING_CLOUD_SERVICE_BROKER` module builds OSB API-compliant brokers using Spring Cloud Open Service Broker. In the reclamation flow, you must clearly distinguish between **unbind** (revoking one consumer's access) and **deprovision** (releasing the service instance and instance-level resources). These two operations have a dependency relationship and must be executed in the proper order.

## Relationship between service instances and bindings

A service instance is a service resource provisioned according to a service and plan. A binding is a child association allowing a consumer to use that instance. The relationship is typically one-to-many:

```mermaid
flowchart TD
    I["Service instance: inst-orders"]
    I --> B1["Binding: app-web"]
    I --> B2["Binding: worker"]
    I --> B3["Binding: reporting"]
    B1 --> C1["Dedicated credentials / role"]
    B2 --> C2["Dedicated credentials / role"]
    B3 --> C3["Dedicated credentials / role"]
```

| Object | Scope | Resource examples | When releasing |
|---|---|---|---|
| Service instance | Shared among the instance's consumers. | Database, cluster, bucket, queue, or volume. | Deprovision after dependent bindings have been removed. |
| Binding | Tied to a single consumer on one instance. | Database role, password, access key, policy, or dedicated route. | Unbind the corresponding consumer; do not delete shared instance resources. |
| Resources shared across multiple instances | Scope broader than a single instance. | Network, subnet, shared cluster, or secret namespace. | Release only when no instances reference them anymore. |

Not every binding creates a separate database user; some brokers may hand out a shared endpoint while creating individual credentials, attaching policies, or simply returning connection info. The design must precisely identify which resources belong to a binding and which belong to the instance.

## Two operations in the OSB API

### Unbinding a consumer

The platform requests removing a binding using the endpoint:

```http
DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}
```

The request identifies both the service instance and the binding. The broker looks up the binding by the ID pair, verifies the binding belongs to the specified instance, and revokes permissions or access info created during binding. For example, the broker may drop the `orders_reader` database role, revoke an access key, or detach a policy dedicated to the `reporting` app.

Unbinding must keep the service instance operational if other consumers are still using it. After one binding is removed, remaining bindings must continue connecting normally.

### Deprovisioning a service instance

The platform requests releasing the instance using the endpoint:

```http
DELETE /v2/service_instances/{instance_id}
```

The request also carries `service_id` and `plan_id` in the query string per the OSB API contract. The broker looks up the instance, validates state, and releases instance-level resources such as databases, clusters, buckets, or queues.

In the normal lifecycle, the platform removes the instance's bindings before sending deprovision. The broker should still check its own binding state to detect active bindings, leftover records, or out-of-order requests. How to respond when bindings remain must follow the OSB API version and broker policy; never silently delete the parent resource while child access permissions remain valid.

## Resource release order

The general principle is to remove consumer-level dependencies first, and only then release instance-level resources. If there are multiple dependency layers, release them in reverse creation order (reverse dependency order).

Example with a PostgreSQL broker:

1. Stop accepting new bindings for the instance being deprovisioned.
2. List active bindings and confirm the platform has sent corresponding unbind requests.
3. For each binding, revoke the consumer's dedicated credentials, roles, grants, and policies.
4. Delete or invalidate secrets containing the binding's connection details.
5. Confirm there are no active bindings or valid access permissions remaining.
6. Reclaim instance-level resources: database, storage, endpoints, or dedicated cluster if owned by the instance.
7. Release shared resources only when no instances reference them.
8. Record the final state and save an audit trail.

Dependency diagram:

```mermaid
flowchart TD
    APP["Consumer / application"] --> BIND["Binding and credentials"]
    BIND --> ROLE["Role / grant / policy"]
    ROLE --> DB["Database or service instance"]
    DB --> VOL["Dedicated volume / storage"]
    DB --> NET["Shared network / endpoint"]
    BIND -. "remove first" .-> ROLE
    ROLE -. "remove first" .-> DB
    DB -. "remove first" .-> VOL
```

This diagram illustrates only one deployment style. With some providers, roles must be revoked before secrets; in other systems, secrets may be invalidated first before deleting roles. Determine the provider's actual dependency graph and release in an order that guarantees no unintended access remains.

## Handling deprovision when bindings still exist

Cases can arise where the platform sends deprovision while the broker still records active bindings. Common causes include:

- The platform has not completed the unbind loop for every consumer.
- An unbind request failed or is running asynchronously.
- The broker revoked credentials at the provider but has not updated the binding record.
- Stale binding records remained after an incident or manual out-of-band action outside the broker.
- A new bind request ran concurrently with deprovision.

The broker should perform these validation steps:

1. Transition the instance to a state blocking new operations such as `DEPROVISION_REQUESTED` or `DEPROVISIONING`.
2. Prevent new bind requests from being created for the instance being deprovisioned.
3. Read the binding list and distinguish active bindings, unbinding in progress, already revoked, and records no longer present at the provider.
4. If valid bindings remain, keep the instance and require completing unbinds per protocol rules.
5. If binding records are merely leftovers in the broker while permissions have already been revoked, reconcile with the provider and mark cleanup complete.
6. Proceed with releasing the instance only after dependencies have been safely handled.

Do not automatically delete all bindings inside a single deprovision command without an explicit policy. Platforms typically manage binding lifecycles and send separate unbinds; if the broker unilaterally revokes bindings out-of-band, the platform may still believe applications hold valid credentials. If orphaned binding cleanup is required, there must be a reconciliation workflow, outcome recording, and state synchronization back with the platform.

## State model for bindings and instances

The broker should manage binding state independently of instance state. Example:

| Binding state | Meaning |
|---|---|
| `BOUND` | Credentials and access permissions are active. |
| `UNBINDING` | Broker received the revocation request and is processing at the provider. |
| `UNBOUND` | Binding access permissions have been revoked. |
| `UNBIND_FAILED` | Partial cleanup failed or outcome is indeterminate. |

| Instance state | Meaning |
|---|---|
| `READY` | Instance is ready to serve consumers. |
| `DEPROVISION_REQUESTED` | Broker received the deprovision request. |
| `DEPROVISIONING` | Releasing instance-level resources. |
| `DEPROVISIONED` | Instance-level resources have been released. |
| `DEPROVISION_FAILED` | Cleanup failed or requires reconciliation. |

Overall state flow:

```mermaid
stateDiagram-v2
    state "Service instance" as I {
        [*] --> READY
        READY --> DEPROVISION_REQUESTED
        DEPROVISION_REQUESTED --> DEPROVISIONING: No active bindings remain
        DEPROVISIONING --> DEPROVISIONED
        DEPROVISIONING --> DEPROVISION_FAILED
        DEPROVISION_FAILED --> DEPROVISIONING: Retry / reconciliation
    }
    state "Each binding" as B {
        [*] --> BOUND
        BOUND --> UNBINDING
        UNBINDING --> UNBOUND
        UNBINDING --> UNBIND_FAILED
        UNBIND_FAILED --> UNBINDING: Retry / reconciliation
    }
```

These state names are an internal model. When returning responses or `last_operation`, the broker must map to values and rules mandated by the supported OSB API version.

## Stored data example

A data model can split instances and bindings into two record groups:

```text
service_instance
----------------
instance_id
service_id
plan_id
provider_resource_id
state
deprovision_operation_id
revision
created_at
updated_at

service_binding
---------------
instance_id
binding_id
consumer_id
provider_credential_id
state
unbind_operation_id
created_at
updated_at
```

The binding key should include `(instance_id, binding_id)` or have an equivalent unique constraint. Binding records should reference a credential ID in a secret store rather than storing plaintext passwords or tokens in a regular table.

When starting deprovision, the broker can query the count of active bindings. However, checking the count once and deleting resources is insufficient if bind requests can run concurrently. You need an instance-level lock, optimistic locking, or a state flag causing the bind handler to reject new requests while the instance is `DEPROVISION_REQUESTED`.

## Preventing bind and deprovision races

A race condition can occur as follows: a deprovision request reads zero remaining bindings, but immediately afterward a new bind request is processed before the instance resource is deleted. The broker could drop the database right after issuing new credentials.

To prevent this scenario, transitioning instance state and checking permission to create bindings must be synchronized:

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Broker
    participant DB as State store
    participant H as Provider
    P->>B: DELETE service instance
    B->>DB: Mark DEPROVISION_REQUESTED
    DB-->>B: Commit state
    P->>B: PUT service binding (arriving late)
    B->>DB: Check instance state
    DB-->>B: DEPROVISION_REQUESTED
    B-->>P: Reject new bind per policy
    B->>DB: Check existing bindings
    B->>H: Reclaim instance resources
    H-->>B: Cleanup complete
    B->>DB: Mark DEPROVISIONED
```

In practice, the platform may have already finished unbinding before sending deprovision, yet the broker still needs protection against late requests, retries, and concurrent replicas. You can use a transaction to transition state and check bindings, lock by `instance_id`, or compare-and-set on `revision`. Do not hold a database transaction open while waiting on a long-running provider API; persist state/operations first, call the provider outside the transaction, and update the result in a controlled step.

## Unbinding may require multiple steps

An unbind operation does not necessarily mean deleting a single database row. For example, a PostgreSQL binding may include:

1. Blocking new connections using the current credentials if supported by the provider.
2. Terminating existing sessions according to service policy.
3. Revoking roles or privileges created specifically for the binding.
4. Deleting the secret containing the username/password or marking the secret expired.
5. Removing consumer-specific network rules, policies, or mappings if any.
6. Marking the binding as `UNBOUND` after confirming cleanup.

If one step fails, the broker must persist progress so retries know which parts finished. Do not create new credentials or delete unrelated resources just because the handler is invoked again. For providers supporting idempotency keys, use a stable key derived from the instance and binding. Otherwise, check whether roles/secrets exist before creating or deleting them.

## Synchronous and asynchronous deprovision

If resource release finishes quickly, the broker can process synchronously and return a success response after provider confirmation. For large databases, clusters, or volumes with long deletion times, the broker can use asynchronous processing when the platform sends `accepts_incomplete=true` and the OSB API version / broker capabilities allow it.

General asynchronous flow:

1. Receive `DELETE` and validate `instance_id`, `service_id`, `plan_id`.
2. Mark the instance as deprovisioning to block new binds.
3. Verify no active bindings remain; unremoved bindings must be handled per contract.
4. Durably persist the operation and job.
5. Return `202 Accepted` once the broker has accepted the job.
6. Worker releases resources in dependency order.
7. Update operation and instance state.
8. Platform polls `last_operation` until the operation finishes.

```http
DELETE /v2/service_instances/inst-orders-001?service_id=svc-postgresql&plan_id=plan-ha&accepts_incomplete=true HTTP/1.1
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
```

```json
{
  "operation": "deprovision-op-009"
}
```

The job and operation must be durably persisted before returning `202`. If the worker restarts, it must be able to resume or reconcile with the provider to determine whether resources have been deleted. Do not mark `DEPROVISIONED` merely because a delete command was sent; confirm the final state according to provider capabilities.

## Shared resources and reference counting

A service instance may share infrastructure with other instances. For example, multiple databases residing in one PostgreSQL cluster, multiple queues in one Kafka cluster, or multiple instances sharing a network.

In such cases, deprovisioning one instance must delete only the resources belonging to that instance. The shared cluster or network may only be released when no instance references it anymore. The broker can use a reference table, foreign keys, reference counts, or a shared resource management service.

Example:

| Resource | Referencing instances | Action when deleting one instance |
|---|---|---|
| Database `orders` | `inst-orders-001` | Drop database if no consumers/bindings remain and policy permits. |
| PostgreSQL cluster `pg-prod-a` | Multiple instances | Keep cluster while other instances still use it. |
| Role `orders_reader` | One binding | Revoke when unbinding the corresponding binding. |
| Network `net-prod` | Multiple instances | Release only when all references have been removed. |

Reference counts must be updated atomically to prevent two concurrent deprovision operations from both concluding that a shared resource has no remaining users. Whenever possible, prefer explicit relationship constraints in the state store and retryable cleanup workflows.

## Error recovery and cleaning up orphaned resources

There is no distributed two-phase transaction across the broker state database and provider APIs in most implementations. Consequently, certain situations are unavoidable:

- The provider successfully deletes the resource, but the broker times out before persisting state.
- The broker marks the binding unbound, yet the provider still retains the role or credentials.
- Part of the instance resources are deleted while the rest fail.
- The worker stops between two cleanup steps.

The broker should use a checkpointed workflow or operation log to know the last completed step. On retry, every step must be safe to re-run. A reconciliation job can periodically compare broker records against actual provider resources, detect orphans, and schedule controlled cleanup work.

Do not automatically delete a resource simply because no matching broker record is found. The resource might be managed by another broker or an external system. Require ownership markers, tags, or trusted mappings to confirm the resource belongs to the broker's scope before deleting.

## Integration in a Spring Cloud Open Service Broker application

Spring Cloud Open Service Broker provides abstractions for implementing deprovision and unbind operations. Exact interface names, request models, and async capabilities depend on the library version. Domain logic can be organized into separate components:

- `ServiceBindingService` or corresponding handler: receives unbind requests.
- `ServiceInstanceService` or corresponding handler: receives deprovision requests.
- `BindingCleanupService`: revokes binding-scoped credentials, roles, policies, and secrets.
- `DeprovisionCoordinator`: checks bindings and orchestrates the release order of instance resources.
- `InfrastructureAdapter`: calls database/cloud/Kubernetes APIs to perform cleanup.
- `OperationRepository`: persists asynchronous progress and outcomes.
- `ReconciliationService`: reconciles broker records with the provider after timeouts or errors.

Pseudocode for the coordinator:

```java
public Mono<DeprovisionResult> deprovision(String instanceId) {
    return instanceRepository.markDeprovisionRequested(instanceId)
            .then(bindingRepository.findActiveByInstanceId(instanceId))
            .flatMap(bindings -> {
                if (!bindings.isEmpty()) {
                    return Mono.error(new ActiveBindingsRemainException());
                }

                return operationRepository.create(instanceId, "DEPROVISION")
                        .flatMap(operation ->
                                infrastructure.releaseInstanceResources(instanceId)
                                        .then(instanceRepository.markDeprovisioned(instanceId))
                                        .thenReturn(DeprovisionResult.completed(operation)));
            });
}
```

This is pseudocode illustrating processing order, not complete production code. In practice, transactions/locking are required when changing state, saving operations, and blocking new binds; do not keep transactions open while calling the provider. For asynchronous operations, enqueue a durable job and return accepted per the framework contract. Error handling must preserve a recoverable state instead of marking complete when a cleanup step remains unconfirmed.

## Cleanup order verification checklist

1. An instance with multiple bindings is uniquely identified by `(instance_id, binding_id)`.
2. Unbinding a binding revokes only that consumer's permissions without deleting shared instance resources.
3. Deprovision checks for active bindings before releasing the instance.
4. An instance being deprovisioned rejects new bindings.
5. Dependencies are released in reverse creation order.
6. Binding-specific credentials, roles, grants, secrets, and policies are revoked.
7. Shared resources are deleted only when no instance references them.
8. Duplicate unbind/deprovision requests do not cause accidental deletions or new side effects.
9. Timeouts and worker restarts can recover from saved operations/checkpoints.
10. Broker state is reconciled with provider state before concluding cleanup succeeded.
11. Orphaned bindings and orphaned resources are detected through controlled reconciliation.
12. Logs and operation records do not contain plaintext credentials or secrets.

## Conclusion

Bindings are dependencies of a service instance. The broker must revoke each binding's dedicated permissions and resources before releasing databases, clusters, or instance-level resources. By checking for remaining bindings, blocking new binds during reclamation, releasing in reverse dependency order, and durably persisting state and operations, the broker avoids accidentally deleting active resources and recovers safely from failures. Spring Cloud Open Service Broker provides the OSB API integration layer; the concrete cleanup sequence must still be designed around your provider's dependencies and capabilities.
