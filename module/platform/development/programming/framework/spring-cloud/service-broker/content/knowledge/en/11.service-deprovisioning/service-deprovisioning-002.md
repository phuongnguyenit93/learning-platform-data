# Implementing deleteServiceInstance() and the Request/Response Model

In the Open Service Broker API (OSB API), the **deprovision** operation requests the broker to reclaim a provisioned service instance. The platform sends an HTTP **DELETE** request to the **/v2/service_instances/{instance_id}** endpoint; Spring Cloud Service Broker translates this request into a call to **deleteServiceInstance()** on the lifecycle service. The method must verify the right instance, validate the referenced service and plan, execute or start the resource reclamation workflow, persist state, and return a response matching synchronous or asynchronous deletion.

In the **SPRING_CLOUD_SERVICE_BROKER** module, deprovision is an operation that directly affects data and infrastructure. A proper implementation needs to handle duplicate requests, timeouts, instances with other ongoing operations, existing bindings, and backend errors. The HTTP response is only the communication outcome with the platform; durable instance and operation state must be stored in the broker so it can be queried and recovered after a process restart.

## 1. Deprovision and the role of deleteServiceInstance()

The OSB API separates the resource lifecycle into distinct operations:

- **Provision:** create a service instance from the selected service and plan.
- **Bind:** grant permissions or connection details to a consumer.
- **Unbind:** revoke permissions for a specific binding.
- **Deprovision:** reclaim the service instance and the resources it represents.

**deleteServiceInstance()** is the broker's integration point for handling deprovision requests. It does not simply delete a row from a database. The method must orchestrate reclaiming the actual resources, updating state, recording results, and complying with the OSB API request/response contract.

For example, a PostgreSQL instance may represent a database along with storage, backup policies, network rules, and related objects. During deprovision, the broker must accurately identify the resources belonging to that instance and execute the reclamation workflow according to policy. If the instance is deployed via a Kubernetes operator, the broker may delete the custom resource managed by the operator and wait for the operator to reclaim dependent components. If using a managed database, the broker calls the provider's API to delete the database or cluster.

Deprovision should not be confused with unbind. Unbind revokes permissions for a single consumer; deprovision reclaims the instance itself. The platform typically orchestrates unbinding bindings before deprovisioning an instance. The broker needs a clear policy if bindings still exist, such as rejecting the operation per system rules or performing controlled cleanup when the integration contract permits.

## 2. HTTP request per OSB API

The deprovision endpoint has the form:

~~~http
DELETE /v2/service_instances/{instance_id}?service_id={service_id}&plan_id={plan_id}&accepts_incomplete={boolean}
~~~

Example:

~~~http
DELETE /v2/service_instances/orders-db-prod?service_id=svc-postgresql&plan_id=plan-postgresql-production&accepts_incomplete=true
X-Broker-API-Version: 2.17
Authorization: Bearer <broker-platform-token>
~~~

A deprovision request generally does not require a JSON body. Key details are passed via path and query:

| Component | Meaning | Usage |
|---|---|---|
| instance_id | Service instance identifier managed by the platform | Look up the exact instance in the state store |
| service_id | Service definition ID selected during provision | Cross-check against the stored service |
| plan_id | Plan ID selected during provision | Cross-check against the stored plan |
| accepts_incomplete | Indicates whether the platform accepts asynchronous processing | Determines whether an accepted response with an operation can be returned |
| X-Broker-API-Version | OSB API version used by the platform | Adapter applies the corresponding contract |

**service_id** and **plan_id** help the broker verify that the request references the original selection. Do not use these values to overwrite stored data. If the request sends a plan different from the instance's plan, the broker must detect the mismatch and return an error per the contract, rather than deleting resources based on conflicting data.

Authentication headers are verified at the security layer before the service runs. **instance_id** is not a secret and is not proof that the caller has permission to delete the instance.

## 3. Request model in Spring Cloud Service Broker

Spring Cloud Service Broker provides a request model for deleting a service instance, typically **DeleteServiceInstanceRequest**. The framework maps data from the HTTP path/query into an object so the business layer does not need to parse URLs manually.

A business-level request model can be represented as:

~~~java
public record DeprovisionCommand(
    String instanceId,
    String serviceDefinitionId,
    String planId,
    boolean acceptsIncomplete
) {}
~~~

Corresponding values:

- **instanceId:** obtained from path variable {instance_id}.
- **serviceDefinitionId:** obtained from query parameter service_id.
- **planId:** obtained from query parameter plan_id.
- **acceptsIncomplete:** obtained from query parameter accepts_incomplete.

Getter names and boolean representations in **DeleteServiceInstanceRequest** may vary by library version. When implementing, use the exact request type from the declared dependency and translate it into an internal command. Do not couple the domain service to HTTP details or framework versions.

This request should not be treated as the sole source of ownership. The broker must load the stored instance and verify platform/tenant scope from the authenticated principal. The instance's original context, tenant mapping, and backend resource reference saved at provision time are the data used to determine which resources may be reclaimed.

## 4. Synchronous and asynchronous response models

A deprovision outcome has two main forms:

| Form | HTTP response | Meaning |
|---|---|---|
| Synchronous | 200 OK, usually no response body | Resources have been reclaimed successfully |
| Asynchronous | 202 Accepted with an operation token | Broker has accepted the work; platform continues polling status |

### Synchronous deletion

If the backend completes within the request processing window, the broker updates the instance to the deprovisioned state and returns a success response. Do not return an operation token when there is no asynchronous operation to track.

Example response:

~~~http
HTTP/1.1 200 OK
Content-Length: 0
~~~

### Asynchronous deletion

If the operation may take time, the broker may only use the asynchronous flow when the request permits it via **accepts_incomplete=true** and satisfies the active OSB API version conditions. The broker records the operation and initial state before returning an accepted response.

Example:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
~~~

~~~json
{
  "operation": "deprovision-op-8a21"
}
~~~

The platform uses the operation token to call the last operation endpoint:

~~~http
GET /v2/service_instances/orders-db-prod/last_operation?service_id=svc-postgresql&plan_id=plan-postgresql-production&operation=deprovision-op-8a21
~~~

An in-progress response may look like:

~~~json
{
  "state": "in progress",
  "description": "Deprovisioning database resources"
}
~~~

When complete:

~~~json
{
  "state": "succeeded",
  "description": "Service instance has been deprovisioned"
}
~~~

State values and responses must follow the contract of the OSB API version supported by the broker. If the backend requires asynchronous processing but the platform does not accept incomplete operations, the broker must return the appropriate error per the spec instead of arbitrarily returning **202 Accepted**.

## 5. Pre-deletion checks

Before calling the backend, **deleteServiceInstance()** needs to verify:

1. The request passed platform authentication.
2. The Instance ID exists within the caller's platform/tenant scope.
3. The Service ID and plan ID in the request match the stored instance data.
4. The instance is not in a state that makes deprovisioning invalid.
5. No conflicting update/provision operation is currently running.
6. Remaining bindings are handled according to the defined policy.
7. The caller is authorized to deprovision the instance.
8. The backend resource reference is stored, or there is a safe reconciliation mechanism if not yet present.

### Binding checks

An instance may have multiple bindings to consumers. Deleting an instance while bindings remain active can cause applications to lose connectivity abruptly. Platforms typically perform unbind before deprovision; the broker should still check binding state in the database to protect integrity.

If bindings remain, the broker can reject deprovisioning with an appropriate error and require the platform to unbind first. Some systems may support cascade cleanup, but this must be clearly defined: revoke each credential, confirm unbind results, and only then delete the instance. Never delete binding records from the database while leaving active users, tokens, or access permissions behind in the backend.

### Running operation checks

Deprovisioning should not run concurrently with provisioning or updating. If the instance is **PROVISIONING**, the backend might not yet have a stable resource ID. If it is **UPDATING**, concurrent deletion could cause an update worker to recreate or modify resources while deprovision is tearing them down.

The broker must lock the instance or use optimistic versioning/operation leases so only one conflicting lifecycle operation executes at a time. Once deprovisioning has started, new bind/update requests must be rejected or handled according to defined state rules.

## 6. Processing flow of deleteServiceInstance()

A general sequence:

~~~mermaid
flowchart TD
    A["DELETE service_instances/{instance_id}"] --> B["Authenticate platform"]
    B --> C["Load instance by platform scope + instance_id"]
    C --> D["Validate service_id and plan_id"]
    D --> E["Check state, bindings and active operations"]
    E --> F{"Backend delete is immediate?"}
    F -->|Yes| G["Delete backend resource"]
    G --> H["Persist DEPROVISIONED"]
    H --> I["Return 200 OK"]
    F -->|No| J{"accepts_incomplete=true?"}
    J -->|No| K["Return contract-compliant error"]
    J -->|Yes| L["Persist operation + outbox"]
    L --> M["Return 202 + operation token"]
    M --> N["Worker deletes backend resource"]
    N --> O["Persist final state and operation result"]
    O --> P["Platform polls last_operation"]
~~~

Detailed steps:

**Step 1 — Normalize request.** Extract the instance ID, service ID, plan ID, and async acceptance flag from the request model. Validate required fields per the contract.

**Step 2 — Load instance and verify ownership.** Query by authenticated platform ID together with instance ID. Do not query instances globally and only compare IDs on the client side.

**Step 3 — Cross-check service and plan.** Compare IDs in the request with the stored service/plan. Do not use the request to alter the service/plan association.

**Step 4 — Check state.** Check whether the instance is provisioning, updating, deprovisioning, or already deprovisioned. Verify bindings and active operations.

**Step 5 — Choose synchronous or asynchronous flow.** If the backend can delete quickly and deterministically, execute synchronously. If it must wait for an operator, cloud provider, or long cleanup task, use async when allowed by the platform.

**Step 6 — Persist state before long-running work.** Mark the instance **DEPROVISIONING**, and create the operation and outbox event in the same transaction.

**Step 7 — Reclaim backend resources.** Call the adapter using the stored backend resource ID and a stable idempotency key.

**Step 8 — Update outcome.** Only mark **DEPROVISIONED** when the broker has evidence that the resource has been deleted or no longer exists per backend semantics.

**Step 9 — Return response or update operation.** Synchronous flow returns 200; async flow updates the operation so the platform can poll until succeeded or failed.

## 7. Implementing deleteServiceInstance() in Spring

In Spring Cloud Service Broker, the lifecycle service typically implements the **ServiceInstanceService** interface. In reactive versions, the method returns **Mono<DeleteServiceInstanceResponse>**. Interface names, request getters, and response builders should be verified against the project's dependency version; the following example focuses on the processing structure.

~~~java
@Service
public class BrokerServiceInstanceService
        implements ServiceInstanceService {

    private final DeprovisioningService deprovisioningService;

    public BrokerServiceInstanceService(
            DeprovisioningService deprovisioningService) {
        this.deprovisioningService = deprovisioningService;
    }

    @Override
    public Mono<DeleteServiceInstanceResponse> deleteServiceInstance(
            DeleteServiceInstanceRequest request) {

        DeprovisionCommand command = new DeprovisionCommand(
            request.getServiceInstanceId(),
            request.getServiceDefinitionId(),
            request.getPlanId(),
            request.isAsyncAccepted()
        );

        return deprovisioningService.deprovision(command)
            .map(result -> {
                if (result.isAcceptedAsynchronously()) {
                    return DeleteServiceInstanceResponse.builder()
                        .async(true)
                        .operation(result.operationId())
                        .build();
                }

                return DeleteServiceInstanceResponse.builder().build();
            });
    }
}
~~~

This is an illustrative example for the reactive API; getter or builder signatures may differ depending on the Spring Cloud Service Broker version. If your version uses an imperative API or different response types, keep the business workflow intact and adapt the wrapper accordingly.

Do not place all backend deletion logic inside the callback method. The method should translate the request into a command, call the domain service, and map the result to the response model. This keeps business logic testable independently of HTTP and the framework.

### Domain service

The domain service orchestrates validation and flow selection:

~~~java
public Mono<DeprovisionResult> deprovision(
        DeprovisionCommand command) {

    return instanceRepository
        .findByPlatformAndInstanceId(
            currentPlatform.id(),
            command.instanceId()
        )
        .switchIfEmpty(Mono.error(new ServiceInstanceNotFoundException()))
        .flatMap(instance -> {
            validateServiceAndPlan(command, instance);
            validateOwnership(instance);
            validateCanDeprovision(instance);

            if (backendCanDeleteSynchronously(instance)) {
                return deleteSynchronously(instance);
            }

            if (!command.acceptsIncomplete()) {
                return Mono.error(
                    new AsyncOperationNotAcceptedException());
            }

            return acceptAsyncDeprovision(instance);
        });
}
~~~

The snippet above is architectural pseudocode. The repositories, exceptions, and policy services are internal application components. With a reactive stack, avoid calling blocking JDBC or SDKs directly on the event loop; use reactive clients or offload blocking I/O to an appropriate scheduler. For imperative applications, apply transactions and executors accordingly.

## 8. Request and response models at the business layer

Do not use framework request/response models directly as persistence entities. Separate the models:

| Model | Role |
|---|---|
| DeleteServiceInstanceRequest | Request adapter created by Spring Cloud Service Broker |
| DeprovisionCommand | Normalized business command |
| ServiceInstance | Aggregate storing ownership, plan, backend resource, and state |
| DeprovisionOperation | Record tracking a single deprovision attempt |
| DeprovisionResult | Domain result: completed synchronously or accepted async |
| DeleteServiceInstanceResponse | Response adapter mapped to the OSB API contract |

Example internal result:

~~~java
public record DeprovisionResult(
    boolean acceptedAsynchronously,
    String operationId
) {
    public static DeprovisionResult completed() {
        return new DeprovisionResult(false, null);
    }

    public static DeprovisionResult accepted(String operationId) {
        return new DeprovisionResult(true, operationId);
    }
}
~~~

In a synchronous response, no operation ID is needed. In an asynchronous response, the operation ID must be durably persisted before sending the response to the platform. If the response is lost, a retried request can locate the current operation and return the same token.

## 9. Asynchronous processing using operations and outbox

Deleting a database or cluster can take a long time. Do not keep the HTTP connection open until every dependent resource has been reclaimed. Instead, the broker can persist an operation and let a worker process it.

An initial transaction should:

1. Lock the instance or check its version.
2. Transition lifecycle state to **DEPROVISIONING**.
3. Generate a unique operation ID.
4. Persist the operation in **PENDING** state.
5. Write an outbox event containing the internal instance ID and operation ID.
6. Commit the transaction.
7. Return **202 Accepted** with the operation token.

The worker receives the event and executes:

1. Claim the operation with a lock/lease to prevent parallel processing.
2. Load the instance and verify the operation is still the active one.
3. Call backend delete with a stable idempotency key.
4. Reconcile the outcome if the backend times out.
5. Update backend resource state, instance state, and operation state in a transaction.
6. Emit sanitized metrics/audit events.

If the broker crashes after commit but before sending the message, the outbox publisher will resend the event. If the worker crashes after the backend deletes the resource but before updating the database, the next run must issue an idempotent delete or verify the backend resource is gone before concluding.

## 10. Idempotency when receiving duplicate DELETEs

The platform may resend DELETE if it does not receive a response. Deprovision must be designed to handle duplicate requests safely.

| Instance state | Subsequent DELETE request | Expected behavior |
|---|---|---|
| **ACTIVE** | First attempt | Start deprovisioning |
| **DEPROVISIONING** | Same instance/service/plan | Return the running operation or matching state; do not spawn a duplicate worker |
| **DEPROVISIONED** | Repeat of the same request | Return contract-compliant result; do not delete other resources |
| Instance not found | ID does not exist in caller scope | Return the OSB API status code defined for non-existent instances |
| ID exists but service/plan mismatch | Request references a different selection | Reject; do not modify metadata and do not delete resources |

The idempotency key for the backend should be stable across platform, instance, and lifecycle generation:

~~~text
deprovision_key =
    hash(platform_id, instance_id, provision_generation, "DEPROVISION")
~~~

Do not generate a new UUID on every retry. If the backend supports idempotency tokens, send the same key for the same logical operation. Otherwise, use resource tags or backend lookups to determine whether the resource has already been deleted.

Distinguish between duplicate requests for the same generation and a new lifecycle allowed to reuse an ID. If policy permits instance ID reuse, only create a new generation after the previous deprovision has completed and the backend has been reconciled.

## 11. State machine for deprovision

A simple state machine:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> DEPROVISIONING: DELETE accepted
    DEPROVISIONING --> DEPROVISIONED: Backend confirms deletion
    DEPROVISIONING --> DEPROVISION_FAILED: Permanent failure
    DEPROVISIONING --> DEPROVISIONING: Retry transient failure
    DEPROVISION_FAILED --> DEPROVISIONING: Authorized retry
~~~

**DEPROVISIONING** indicates the deprovisioning request has been accepted, though resources may still exist. The broker must not treat the instance as deleted merely because it sent a DELETE command to the backend.

When the backend times out, the outcome may be indeterminate: the resource might have been deleted while the response was lost. The broker must reconcile using resource IDs, tags, or retrieve APIs. Only after obtaining appropriate evidence should it transition to **DEPROVISIONED**.

Individual operation states can be **PENDING**, **IN_PROGRESS**, **SUCCEEDED**, **FAILED**. An instance can retain a history of multiple operations; do not overwrite history down to a single boolean flag.

## 12. Error handling and appropriate responses

Deprovision errors can originate from the request, permissions, instance state, or the backend.

| Scenario | Business handling | Response |
|---|---|---|
| Missing or invalid query parameter | Do not start deletion | HTTP error per OSB contract |
| Instance does not belong to caller | Do not disclose other instance data | Appropriate authentication/authorization error |
| Service/plan mismatch | Do not delete | Request error per spec |
| Bindings prohibited by policy remain | Require unbind first | Contract-compliant conflict/validation error |
| Instance is updating | Do not run two conflicting operations | State error or retry per policy |
| Transient backend error | Retry with backoff if operation is async | Operation stays in progress |
| Permanent backend error | Persist sanitized error, keep state needing attention | Operation failed |
| Backend timeout with unknown outcome | Reconcile before retrying | Operation stays in progress while recoverable |
| Instance already deprovisioned | Handle duplicate request per API semantics | Appropriate response, do not call backend with side effects |

Do not pick HTTP status codes arbitrarily. Cases such as non-existent instances, invalid service/plan, unmet preconditions, and unaccepted async operations have specific rules in each OSB API version. Map internal exceptions to status/error responses at the framework adapter.

Error messages should not expose SQL, stack traces, backend tokens, admin endpoints, or credentials. You can return an error code and a safe description while logging a trace ID for operators to look up.

## 13. Deleting dependent resources and data

An instance may create multiple resources:

- Database or cluster.
- Volumes, snapshots, and backup policies.
- Network rules, security groups, or endpoints.
- Credentials, users, roles, and bindings.
- Secrets, configs, and metadata created by the broker.
- Custom resources in Kubernetes.

The broker must establish ownership of each resource and the reclamation order. For instance, revoke credentials/bindings first, stop workloads if necessary, delete the database or cluster, and then clean up dependent resources. The exact order depends on the backend; do not delete networks or secrets shared with other instances.

### Backups and retention

Deprovision does not necessarily mean deleting every backup immediately. Policies may require retaining backups for a period to support recovery or compliance retention. The broker must distinguish:

- Active running resources that must be deleted.
- Backups retained under a retention policy.
- Snapshots that must be deleted per request or policy.
- Audit metadata that must be kept for a retention period.
- Secrets/credentials that must be revoked as soon as they are no longer needed.

Do not use deprovision to delete shared data or violate retention policies. Clearly document backup behavior after service instance deletion.

## 14. Security in deleteServiceInstance()

Deprovision is a destructive resource operation, so access control must be strict:

- Authenticate the platform over TLS and registered credentials.
- Resolve tenant ownership from the verified instance record.
- Validate service ID/plan ID and caller scope before deletion.
- Do not treat the instance ID as a secret or authorization token.
- Backend credentials must only have permission to delete resources within the broker's managed scope.
- Do not accept arbitrary backend resource IDs from requests for direct deletion.
- Audit who requested deletion, which instance, the operation ID, and the result.
- Restrict retry or force cleanup permissions to administrative operations.
- Do not write secrets into logs or error responses.

If the broker supports force deprovision to clean up stuck resources, it must be a dedicated administrative function with authentication, authorization, and auditing—not the default behavior of platform DELETE requests.

## 15. Backend adapter example

An interface can be defined to decouple OSB logic from the provider:

~~~java
public interface ServiceInstanceDeprovisioner {
    Mono<BackendDeleteResult> delete(
        String backendResourceId,
        String idempotencyKey
    );

    Mono<BackendResourceState> find(
        String backendResourceId
    );
}
~~~

A Kubernetes adapter might delete an operator-managed custom resource:

~~~java
public Mono<BackendDeleteResult> delete(
        String resourceName,
        String idempotencyKey) {

    return kubernetesClient
        .resources(PostgreSQLCluster.class)
        .withName(resourceName)
        .delete()
        .thenReturn(BackendDeleteResult.accepted());
}
~~~

This is pseudocode; specific client APIs and resource types depend on the Kubernetes client/operator. Deleting a custom resource may only initiate finalizer cleanup rather than proving all resources are gone. The worker must poll the resource or watch operator status before marking the instance complete.

For managed databases, the adapter calls the provider API and checks operation/resource state. The adapter should not return success merely because HTTP DELETE was accepted if the provider is still tearing down the cluster.

## 16. Testing deleteServiceInstance()

The test suite should cover the request model, response mapping, state transitions, idempotency, and backend behavior.

| Case | Input/state | Expected result |
|---|---|---|
| Successful synchronous delete | Instance active, backend deletes immediately | 200 response, instance deprovisioned |
| Asynchronous delete | Backend takes time, accepts incomplete true | 202 response with operation token |
| Async not accepted | Backend takes time, accepts incomplete false | Error per OSB API, no fake accepted response |
| Instance does not exist | ID not in scope | Status per contract, backend not called |
| Wrong service ID | Query service ID differs from record | Rejected, instance unchanged |
| Wrong plan ID | Query plan ID differs from record | Rejected, instance unchanged |
| Bindings remain | Active bindings and policy requires unbind first | Instance not deleted |
| Update in progress | Instance state updating | Deprovision does not run concurrently |
| Duplicate DELETE | Instance is deprovisioning | Returns current operation, does not enqueue duplicate |
| DELETE after success | Instance already deprovisioned | Idempotent handling per contract |
| Backend timeout | Deletion outcome unknown | Reconciles before retrying |
| Worker crash | Backend deleted, state not yet updated | Retry/lookup confirms without mis-deleting |
| Permanent backend error | Permission denied or policy block | Operation failed, sanitized error |
| Dependent resources | Volumes, backups, secrets exist | Cleanup follows ownership and retention |
| Wrong tenant caller | Uses another tenant's ID | Cannot access or delete resources |
| Concurrent requests | Two DELETEs for same instance | One active operation, other replays |

Repository/transaction tests should run against a real database or Testcontainers to verify locks and optimistic versioning. For backend adapters, a fake server can simulate a successful DELETE whose response is lost, returning 404 on retry, or holding resources in a terminating state to verify reconciliation.

## 17. Common design mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Deleting database record before backend | Loss of information to retry or reconcile | Keep instance in DEPROVISIONING until confirmed |
| Sending HTTP DELETE and immediately returning success | Backend may still be deleting | Track backend state |
| Skipping service/plan ID checks | Wrong request could delete an instance | Cross-check against stored metadata |
| Deleting instance while bindings are active | Consumers abruptly lose access, credentials may linger | Check and revoke bindings |
| Letting update and deprovision run concurrently | Worker may recreate or modify a resource being deleted | Lock lifecycle and check active operations |
| Creating a new operation on every retry | Multiple workers deleting or duplicate cleanup | Replay operation per instance/generation |
| Treating timeouts as definite failures | Retries can hit indeterminate state | Reconcile before re-executing |
| Deleting backups regardless of retention | Loss of recovery capability or policy violation | Apply separate retention handling |
| Using caller-supplied backend IDs | Could delete out-of-scope resources | Only use stored resource references |
| Marking deleted immediately upon accepted | Platform thinks resources are already gone | Separate DEPROVISIONING and DEPROVISIONED |

## 18. Principles to remember

**deleteServiceInstance()** is the adapter for the deprovision operation in the OSB API. It receives the framework-mapped request, converts it into a domain command, verifies the instance and ownership, checks state and bindings, coordinates the backend, and returns a response matching the synchronous or asynchronous outcome.

When implementing in Spring Cloud Service Broker, keep these principles in mind:

- Extract the instance ID from the path and service/plan IDs from the query; cross-check them against stored data.
- Authenticate the platform and verify tenant ownership before reclaiming.
- Distinguish unbind from deprovision; handle remaining bindings according to policy.
- Never run deprovision concurrently with an active provision/update.
- Persist DEPROVISIONING state, the operation, and the outbox event before long-running work.
- Return 200 when deletion completes; return 202 with an operation token when async is accepted.
- Use idempotency keys and reconciliation to handle duplicate DELETEs or timeouts.
- Mark DEPROVISIONED only after backend confirmation.
- Retain backups/audits per retention rules and revoke credentials in the proper order.
- Map internal errors to HTTP responses matching the exact OSB API version.

With this organization, the broker can safely reclaim resources, respond accurately to the platform, recover after timeouts, and keep the state store consistent with actual infrastructure.
