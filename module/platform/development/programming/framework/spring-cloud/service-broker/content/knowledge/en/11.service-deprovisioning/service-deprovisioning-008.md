# Cleaning Up Orphaned Resources via Orphan Mitigation

In the Open Service Broker API (OSB API), the platform is the source of truth for managed service instances and service bindings. The service broker must ensure resources recorded by the platform are provisioned properly, while not leaving behind resources that the platform no longer knows about or cannot confirm succeeded. When a provision or binding request has an uncertain outcome, provider-side resources may have already been created even though the platform considers the request failed. Such resources are called **orphaned resources**.

OSB calls the process of handling this situation **orphan mitigation**. The platform sends compensating delete requests so the broker reclaims a service instance or binding that may have been partially created. The broker must handle delete requests safely when requests are retried, when resources have already vanished, or while creation operations are still running.

Example: the platform sends `PUT /v2/service_instances/pg-orders-01`. The broker creates the PostgreSQL database, but the response is lost due to a timeout. The platform does not know the database exists and marks provisioning failed. Without orphan mitigation, the database could continue consuming capacity and incurring costs even though the platform cannot manage it. The platform will send `DELETE` for the same instance ID so the broker cleans up that database.

## 1. How do orphaned resources form?

An orphan is not necessarily a resource missing from the broker's database. It is a resource that the platform cannot confirm succeeded or can no longer manage consistently. The root cause usually stems from two systems being unable to complete a single distributed transaction together.

OSB describes several primary scenarios:

1. The broker fails to return a response before the platform request times out (typically around 60 seconds). The broker may continue creating the resource successfully after the platform already considered the request failed.
2. A synchronous provision request fails after the broker already created part or all of the resources at the provider.
3. Asynchronous provisioning ends with `state: failed` when the platform polls `last_operation`.
4. A synchronous binding creation request fails after the broker may have already created credentials or access permissions.
5. Asynchronous binding ends with `state: failed` when the platform polls operation status.
6. The platform encounters an internal error while creating an instance or binding—for example, the broker provisioned successfully, yet the platform failed to write the corresponding record to its database.

```mermaid
sequenceDiagram
    autonumber
    participant P as Platform
    participant B as Service broker
    participant DB as Broker state store
    participant R as Resource provider

    P->>B: PUT /v2/service_instances/pg-orders-01
    B->>DB: Save PROVISIONING
    B->>R: Create database
    R-->>B: Database created
    B->>DB: Save provider_resource_id, ACTIVE
    Note over B,P: Response lost or platform timeout
    P->>P: Mark provision failed
    P->>B: DELETE /v2/service_instances/pg-orders-01
    B->>DB: Look up and mark DELETING
    B->>R: Delete database
    R-->>B: Confirm resource gone
    B->>DB: Save DELETED
    B-->>P: 200 OK or 202 Accepted
```

The crucial point is that the broker may have completed side effects while the platform never received the response. Hence, merely logging an HTTP error or noting a request timeout is insufficient to conclude no resource was created. The broker must persist operation state and support reclaiming resources by the ID supplied by the platform.

## 2. Who is responsible for orphan mitigation?

OSB designates the platform as the source of truth for service instances and service bindings. The platform knows which resources are registered in its marketplace. Therefore, the platform **SHOULD** issue delete requests for resources it cannot confirm were successfully created, and **SHOULD** keep retrying deletion until the broker returns a successful result.

The service broker **MAY** also automatically delete resources it has sufficient grounds to identify as orphans. This is a complementary broker-side mechanism—for example, cleaning up partially created resources after an operation terminates in failure. Automatic cleanup must rely on operation state and resource ownership evidence; never delete simply because an instance has had no requests for a long time.

| Component | Responsibility |
|---|---|
| Platform | Decides which resources need orphan mitigation; sends unbind or deprovision; keeps tracking until the broker confirms success |
| Service broker | Executes deletion on the right resources; supports duplicate requests; returns accurate synchronous or asynchronous status |
| Resource provider | Deletes databases, users, clusters, volumes, namespaces, or actual resources created by the broker |
| Broker state store | Stores ID mappings, states, and operations so cleanup can resume after timeouts or restarts |

Platforms may allow users to decide when to run orphan mitigation so they can investigate causes before resources are reclaimed. When designing such a feature, clearly indicate that the resource is in an indeterminate state and may still incur costs.

## 3. When should the platform perform orphan mitigation?

Not every error response means a resource might have been created. OSB v2.17 provides a decision matrix based on request type and broker response. The following table summarizes the behavior recommended by the specification.

| Request / outcome | How does the platform interpret the response? | Clean up service instance? | Clean up service binding? |
|---|---|---:|---:|
| Any request returning a valid `200 OK` | Synchronous success | No | No |
| `200 OK` with malformed response body | Failure | No | No |
| Provision/deprovision `last_operation` poll returning `state: failed` | Instance operation failed | Yes | No |
| Bind/unbind `last_operation` poll returning `state: failed` | Binding operation failed | No | Yes |
| Any request returning a valid `201 Created` | Success | No | No |
| Provision returning `201` with malformed response | Failure | Yes | No |
| Binding returning `201` with malformed response | Failure | No | Yes |
| Any request returning a valid `202 Accepted` | Asynchronous operation accepted | Not immediately | Not immediately |
| Provision returning `202` with malformed response | Failure | Yes | No |
| Binding returning `202` with malformed response | Failure | No | Yes |
| Provision/deprovision returning another defined `2xx` code | Failure | Yes | No |
| Binding/unbinding returning another defined `2xx` code | Failure | No | Yes |
| Update instance returning another defined `2xx` code | Failure | No | No |
| Any request returning `408 Request Timeout` | Server reports request was not received | No | No |
| Any request returning another `4xx` | Request rejected | No | No |
| Provision/deprovision returning `5xx` | Broker error; outcome may be uncertain | Yes | No |
| Binding/unbinding returning `5xx` | Broker error; outcome may be uncertain | No | Yes |
| Update instance returning `5xx` | Update error | No | No |
| Platform timeout waiting for provision response | Unknown whether broker created resource | Yes | No |
| Platform timeout waiting for binding response | Unknown whether broker created binding | No | Yes |
| Platform timeout on other requests | Outside provision/binding cleanup cases | No | No |

Key distinctions:

- A valid `202 Accepted` only indicates the broker accepted the operation. The platform must poll `last_operation`; if the operation terminates with `failed`, only then does it perform corresponding cleanup.
- `408 Request Timeout` in the table is a server response indicating the request was not received at the server. It differs from a client-side timeout where no response is received. On a client-side timeout during provision or binding, the platform cannot tell how far the broker progressed, so orphan mitigation is required.
- Other `4xx` errors generally indicate the broker rejected the request. The platform should not infer that a new resource was created from a rejected request.
- The `ConcurrencyError` error is a special case explicitly called out by OSB: when the broker rejects because another operation is modifying the same resource, the platform **MUST NOT** perform orphan mitigation based on that response.
- `200 OK` with a malformed response is treated differently by the OSB matrix from malformed `201` or `202` responses. Follow the matrix rather than collapsing all malformed responses into a single rule.

This matrix governs platform decisions. The broker should design its delete endpoints to safely receive and handle the compensating requests sent by the platform.

## 4. Two endpoints used to clean up resources

Orphan mitigation uses the existing delete operations in the OSB API. There is no separate `/orphan_mitigation` endpoint.

### 4.1. Deleting a binding: unbind

If a binding creation request failed or the platform is unsure whether the binding was created, the platform sends:

```http
DELETE /v2/service_instances/pg-orders-01/service_bindings/bind-orders-api?service_id=postgresql&plan_id=standard&accepts_incomplete=true
X-Broker-API-Version: 2.17
```

Query parameters `service_id` and `plan_id` are required for the unbind endpoint. `accepts_incomplete=true` allows the broker to execute asynchronously if supported by the platform. The request requires no JSON body.

The broker must revoke resources created for the binding, such as database users, tokens, ACLs, or access permissions. If credentials were issued, once unbinding completes, those credentials must no longer authenticate successfully.

Important responses:

| HTTP status | Meaning |
|---|---|
| `200 OK` | Binding deleted synchronously |
| `202 Accepted` | Unbind in progress; platform polls binding `last_operation` |
| `410 Gone` | Binding no longer exists; platform can treat deletion goal as achieved |
| `422 Unprocessable Entity` + `AsyncRequired` | Broker only supports async, but request disallows async |
| `422 Unprocessable Entity` + `ConcurrencyError` | Binding is currently being processed by another operation |

When a binding does not exist, the broker must return `410 Gone`. This response confirms the desired state is achieved: no binding remains to revoke. Do not return `404 Not Found` in this case, because `404` is for fetching a non-existent binding, whereas deleting a non-existent binding uses `410`.

### 4.2. Deleting a service instance: deprovision

After associated bindings have been deleted, the platform can clean up the instance:

```http
DELETE /v2/service_instances/pg-orders-01?service_id=postgresql&plan_id=standard&accepts_incomplete=true
X-Broker-API-Version: 2.17
```

`service_id` and `plan_id` are required query parameters. `instance_id` is in the path. The request has no JSON body.

The broker must delete resources created during provisioning, such as databases, clusters, volumes, namespaces, or SaaS accounts. If the broker receives deprovision while provisioning is running and accepts the request, the final outcome must halt creation and delete any resources already created for the instance.

Important responses:

| HTTP status | Meaning |
|---|---|
| `200 OK` | Instance deleted synchronously |
| `202 Accepted` | Deprovision in progress; platform polls instance `last_operation` |
| `410 Gone` | Instance no longer exists; platform can treat deletion goal as achieved |
| `422 Unprocessable Entity` + `AsyncRequired` | Broker only supports async, but request disallows async |
| `422 Unprocessable Entity` + `ConcurrencyError` | Instance is currently being processed by another operation |

If the broker no longer recognizes that instance ID, it must return `410 Gone`. Upon receiving this response, the platform can delete the corresponding resource record from its managed state.

### 4.3. Order of deleting bindings and instances

The platform **MUST** delete all service bindings of an instance before deprovisioning the instance. This ordering prevents a database or cluster from being deleted while applications still hold credentials or access rights.

```mermaid
flowchart TD
    START[Platform decides to clean up]
    BINDINGS{Any bindings remain on instance?}
    UNBIND[DELETE each binding]
    POLLB[Poll binding last_operation if 202]
    INSTANCE[DELETE service instance]
    POLLI[Poll instance last_operation if 202]
    DONE[Broker confirms deletion success or 410 Gone]
    RETRY[Keep state and retry based on outcome]

    START --> BINDINGS
    BINDINGS -->|Yes| UNBIND
    UNBIND -->|202| POLLB
    POLLB -->|Succeeded| BINDINGS
    UNBIND -->|200 or 410| BINDINGS
    UNBIND -->|Error needing handling| RETRY
    BINDINGS -->|No| INSTANCE
    INSTANCE -->|202| POLLI
    POLLI -->|Succeeded / 410 Gone| DONE
    INSTANCE -->|200 or 410| DONE
    INSTANCE -->|Error needing handling| RETRY
```

If only a binding was orphaned while the instance was recorded normally by the platform, the platform only needs to unbind that binding. Never deprovision an instance still used by other consumers.

## 5. Handling asynchronous delete operations

Large resources or providers with eventually consistent APIs may need time to reclaim resources. When the request includes `accepts_incomplete=true`, the broker can return `202 Accepted` and an operation ID.

Platform polling:

- Instance: `GET /v2/service_instances/{instance_id}/last_operation`.
- Binding: `GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}/last_operation`.

Polling responses use the states `in progress`, `succeeded`, or `failed`. When asynchronous deletion succeeds, OSB allows the last operation endpoint to return `410 Gone`; the platform must treat this as success and remove the resource from its database. `410 Gone` during polling is appropriate only for asynchronous delete operations.

In Spring Cloud Open Service Broker 4.4.1, response builders include the `deleteOperation(true)` flag. When the operation state is `SUCCEEDED` and this flag is `true`, the framework maps the polling response to HTTP `410 Gone`.

Example for instance last operation:

```java
return Mono.just(GetLastServiceOperationResponse.builder()
        .operationState(OperationState.SUCCEEDED)
        .description("All service instance resources have been reclaimed")
        .deleteOperation(true)
        .build());
```

Example for binding last operation:

```java
return Mono.just(GetLastServiceBindingOperationResponse.builder()
        .operationState(OperationState.SUCCEEDED)
        .description("Binding credentials have been revoked")
        .deleteOperation(true)
        .build());
```

If the operation is still running, return `OperationState.IN_PROGRESS` and `deleteOperation(true)`; the framework still returns `200 OK` with body state `in progress`. Only when the operation has succeeded does the response become `410 Gone`.

If the operation fails, return `OperationState.FAILED` with a clear status description. For a failed deprovision, the broker should supply `instance_usable` appropriately if it can determine whether the instance remains usable. If the instance is no longer usable, the platform **SHOULD NOT** create new bindings for that instance.

## 6. What does the broker need to do to handle orphans safely?

The broker cannot rely on a request arriving only once. The platform may resend the same DELETE after a timeout, after a worker finishes processing while the response is lost, or when an operator re-runs cleanup. Therefore, deprovision and unbind must have idempotent effects.

### 6.1. Recording state and resource identifiers

When provisioning or binding, the broker should store the relationship between OSB IDs and provider resources:

| Record | Data to persist |
|---|---|
| Service instance | `platform_instance_id`, `service_instance_id`, `service_id`, `plan_id`, provider resource ID, state, operation ID |
| Service binding | `platform_instance_id`, `service_instance_id`, `binding_id`, consumer, provider credential/user ID or secret reference, state, operation ID |
| Operation | Operation ID, operation type, instance/binding ID, state, start/end timestamps, and last error |

If the broker serves multiple platforms, identifier key scoping must include `platform_instance_id` or an equivalent tenant identifier. Never let a DELETE from one platform accidentally delete resources belonging to another platform.

Persist both the provider resource ID and internal state. If the broker saves only the instance ID without storing the database/cluster/user ID created by the provider, reclaiming after a restart or timeout will make identifying the exact resource difficult.

### 6.2. Designing idempotent DELETEs

A deprovision flow can proceed as follows:

1. Authenticate the platform, API version, `service_id`, `plan_id`, and instance ID.
2. Look up the record by platform scope and instance ID.
3. If the instance does not exist, throw `ServiceInstanceDoesNotExistException`; Spring Cloud Open Service Broker maps this exception to `410 Gone` when handling instance deletion.
4. If the instance is currently being deleted, return `202 Accepted` with the same operation ID until the operation finishes.
5. If provisioning is still running, stop or cancel remaining creation steps and delete any resources already created. If the broker cannot process concurrent requests, throw `ServiceBrokerConcurrencyException` with error code `ConcurrencyError` per the contract.
6. Delete provider resources in dependency order, durably update state, and return success only once no resources remain.

Similarly, when a binding does not exist, `ServiceInstanceBindingDoesNotExistException` is mapped by Spring to `410 Gone` during binding deletion. If the binding is being deleted asynchronously, duplicate requests must receive `202 Accepted` and the corresponding operation ID until completion.

Do not delete the operation record immediately when the provider returns success. Keeping a tombstone or operation details for an appropriate period helps the broker recognize duplicate requests, return consistent outcomes, and aid investigations.

### 6.3. Handling races between provision and deprovision

A difficult scenario is when the platform times out while the provider is still creating the resource. Afterward, the platform sends DELETE, while the create command already reached the provider and may complete late.

The broker should durably record delete intent and use a synchronization mechanism keyed by instance ID. If the create worker receives a provider result after the instance transitioned to `DELETING`, the worker must not mark the instance `ACTIVE`; it must route the newly created resource into the cleanup branch. Otherwise, a resource could materialize after deprovisioning already returned success.

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Broker
    participant W as Provision worker
    participant R as Provider
    participant DB as State store

    P->>B: PUT provision
    B->>DB: state=PROVISIONING
    B->>W: Start create
    W->>R: Create resource (pending)
    Note over P,B: Platform timeout
    P->>B: DELETE same instance ID
    B->>DB: Record delete intent, state=DELETING
    B-->>P: 202 Accepted + delete operation
    R-->>W: Resource just created
    W->>DB: Check delete intent
    W->>R: Delete newly created resource
    R-->>W: Confirm deleted
    W->>DB: state=DELETED
    P->>B: GET last_operation
    B-->>P: 410 Gone (delete succeeded)
```

Do not rely solely on an in-memory flag inside one replica. When running multiple broker instances, delete intent and operation state must reside in a shared store or durable coordination mechanism.

## 7. Implementing in Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides OSB controllers and maps HTTP requests to service interfaces. Business logic to implement resides in:

| Operation | Interface method | Request/response model |
|---|---|---|
| Deprovision instance | `ServiceInstanceService.deleteServiceInstance()` | `DeleteServiceInstanceRequest`, `DeleteServiceInstanceResponse` |
| Poll deprovision | `ServiceInstanceService.getLastOperation()` | `GetLastServiceOperationRequest`, `GetLastServiceOperationResponse` |
| Unbind | `ServiceInstanceBindingService.deleteServiceInstanceBinding()` | `DeleteServiceInstanceBindingRequest`, `DeleteServiceInstanceBindingResponse` |
| Poll unbind | `ServiceInstanceBindingService.getLastOperation()` | `GetLastServiceBindingOperationRequest`, `GetLastServiceBindingOperationResponse` |

Skeleton example for deprovision:

```java
@Service
public class ExampleServiceInstanceService implements ServiceInstanceService {

    private final InstanceCleanupUseCase cleanup;

    public ExampleServiceInstanceService(InstanceCleanupUseCase cleanup) {
        this.cleanup = cleanup;
    }

    @Override
    public Mono<DeleteServiceInstanceResponse> deleteServiceInstance(
            DeleteServiceInstanceRequest request) {

        return cleanup.delete(
                        request.getPlatformInstanceId(),
                        request.getServiceInstanceId(),
                        request.getServiceDefinitionId(),
                        request.getPlanId())
                .map(result -> {
                    if (result.inProgress()) {
                        return DeleteServiceInstanceResponse.builder()
                                .async(true)
                                .operation(result.operationId())
                                .build();
                    }

                    return DeleteServiceInstanceResponse.builder().build();
                })
                .switchIfEmpty(Mono.error(
                        new ServiceInstanceDoesNotExistException(
                                request.getServiceInstanceId())));
    }
}
```

`InstanceCleanupUseCase` and `CleanupResult` are application-defined abstractions. In this example, an empty result means the broker could not find the instance and the framework maps the exception to `410 Gone`; synchronous success returns `200 OK`; in-progress returns `202 Accepted` with an operation ID.

Skeleton example for unbind:

```java
@Service
public class ExampleServiceInstanceBindingService
        implements ServiceInstanceBindingService {

    private final BindingCleanupUseCase cleanup;

    public ExampleServiceInstanceBindingService(BindingCleanupUseCase cleanup) {
        this.cleanup = cleanup;
    }

    @Override
    public Mono<DeleteServiceInstanceBindingResponse> deleteServiceInstanceBinding(
            DeleteServiceInstanceBindingRequest request) {

        return cleanup.delete(
                        request.getPlatformInstanceId(),
                        request.getServiceInstanceId(),
                        request.getBindingId())
                .map(result -> {
                    if (result.inProgress()) {
                        return DeleteServiceInstanceBindingResponse.builder()
                                .async(true)
                                .operation(result.operationId())
                                .build();
                    }

                    return DeleteServiceInstanceBindingResponse.builder().build();
                })
                .switchIfEmpty(Mono.error(
                        new ServiceInstanceBindingDoesNotExistException(
                                request.getBindingId())));
    }
}
```

These two examples are skeletons focused on the deletion flow; real implementation classes must also implement the remaining required interface methods. If the repository holds a record yet the provider reports the resource does not exist, the use case should treat the target state as achieved, update broker state, and return synchronous success. If the broker has no record or cannot identify the corresponding resource, throw the exception matching the endpoint semantics.

### 7.1. Distinguishing 410 Gone from 404 Not Found

In Spring Cloud Open Service Broker 4.4.1, the same exception can map to different statuses depending on the endpoint:

| Exception | Fetch | Delete |
|---|---:|---:|
| `ServiceInstanceDoesNotExistException` | `404 Not Found` when fetching instance | `410 Gone` when deprovisioning instance |
| `ServiceInstanceBindingDoesNotExistException` | `404 Not Found` when fetching binding | `410 Gone` when unbinding |

This allows the same exception to express the exact semantics of the request. For GET, a non-existent resource is not found. For DELETE, an already-absent resource represents a successful outcome for the reclamation request.

### 7.2. Tracking delete operation status

If deprovision or unbind is asynchronous, the broker must implement the corresponding last operation endpoint. Store the operation ID, operation type, state, and final outcome in the repository. When the platform resends DELETE while the operation is running, return the same operation ID and `202 Accepted` status.

When the operation finishes:

```java
GetLastServiceOperationResponse response = GetLastServiceOperationResponse.builder()
        .operationState(OperationState.SUCCEEDED)
        .deleteOperation(true)
        .description("Service instance has been deprovisioned")
        .build();
```

For bindings, use `GetLastServiceBindingOperationResponse.builder()` and likewise set `deleteOperation(true)`. In both cases, `deleteOperation(true)` combined with `OperationState.SUCCEEDED` causes the framework to return `410 Gone` to the platform.

## 8. Broker-side automatic orphan detection and cleanup

OSB allows the broker to automatically clean up resources it believes are orphaned. Signals that can be used include:

- A provision/binding operation finished `FAILED`, yet a provider resource ID was already recorded.
- A cleanup record moved to `CLEANUP_PENDING` because the provider temporarily failed to respond.
- A creation task was canceled, yet the provider returned a late resource creation result.
- A provider resource carries broker-attached tags/labels pointing to an instance or binding ID already marked deleted.

A scheduled reconciliation worker can:

1. Read operations that ended in failure or pending cleanup.
2. Verify the resource belongs to the right platform, tenant, instance, or binding.
3. Check current state to avoid deleting a resource claimed by a newer operation.
4. Send an idempotent delete command to the provider.
5. Record the outcome; on transient provider errors, keep `CLEANUP_PENDING` and retry with backoff.
6. Write a tombstone and audit record after confirming the resource has vanished.

Do not treat an instance as orphaned simply because it has no traffic, no bindings, or has not been accessed in a long time. A database might be provisioned ahead of time and bound later. Resource age does not prove the platform abandoned managing it.

Nor should the broker delete resources simply because it observed a platform timeout. A timeout does not indicate whether the platform persisted the instance. When the platform sends DELETE with explicit identifiers, that is the authoritative cleanup signal; if the broker cleans up automatically beforehand, it needs strong evidence and safeguards against deleting valid resources.

## 9. Operations, retries, and observability

Orphan mitigation is part of the resource lifecycle and can span extended durations during provider incidents. The broker should:

- Persist `DELETING` or `CLEANUP_PENDING` state along with the operation ID so another process can resume after restart.
- Use retries with backoff and rate limiting to avoid overloading the provider.
- Record request identity, platform ID, instance ID, binding ID, and provider resource ID in audit logs.
- Never write credentials, tokens, or secrets to logs; log only secret references if needed.
- Distinguish transient provider errors from terminal errors like non-existent resources.
- Provide dashboards or metrics for pending cleanups, retry counts, oldest cleanup age, and failed operations.
- Retain operation history long enough for the platform to poll again after receiving `succeeded` or `failed`.

Internal states that can be used:

```text
PROVISIONING -> ACTIVE -> DELETING -> DELETED
      |                       |
      v                       v
PROVISION_FAILED       CLEANUP_PENDING
                              |
                              v
                         DELETING

BINDING -> BOUND -> UNBINDING -> UNBOUND
    |                    |
    v                    v
BIND_FAILED        CLEANUP_PENDING
```

This is a suggested application model, not a mandatory OSB state list. The API only requires the broker to report operation state accurately via `last_operation`.

## 10. Testing orphan mitigation

Test synchronous responses, asynchronous responses, and potential race conditions between platform, broker, and provider.

| Test scenario | Expected result |
|---|---|
| Provider created database but platform timed out | DELETE with same instance ID reclaims the database |
| Provision returns `5xx` after creating resource | Platform can send deprovision; broker deletes resource |
| Async provision returns `state: failed` | Platform performs instance cleanup |
| Async binding returns `state: failed` | Platform performs binding cleanup |
| Platform sends DELETE twice after deletion finishes | Second call returns `410 Gone`, no new side effects |
| Duplicate DELETE while cleanup is running | Returns `202 Accepted` with the same operation ID |
| DELETE arrives while provision is running | If accepted, halts creation and cleans up created resources; if concurrency cannot be handled, returns `ConcurrencyError` per contract |
| Provider deleted resource but broker lost response | Retry verifies resource is absent and completes cleanup state |
| Unbind completed while deprovision not yet run | Binding revoked; instance remains until separate DELETE |
| Instance has multiple bindings | Deletes all bindings before deprovisioning instance |
| Request returns `422 ConcurrencyError` | Not treated as an orphan mitigation trigger |
| Client timeout during provision vs. HTTP 408 | Client timeout triggers cleanup; 408 indicating request never reached server does not |
| Broker restarts while delete operation is running | Another worker/replica resumes from durable operation record |

In addition to unit tests for use cases, include controller integration tests to verify:

- `DELETE` uses exact path/query and `X-Broker-API-Version`.
- `200`, `202`, `410`, `422` codes and error bodies match each scenario.
- Polling a delete operation returns `410 Gone` when state is `SUCCEEDED` and `deleteOperation=true`.
- Mock provider receives the right resource ID and delete commands are not repeated in a way causing unsafe side effects.

## 11. Common design mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Treating every HTTP 4xx/5xx as the same error type | May accidentally delete valid resources or miss orphans | Apply the OSB decision matrix by status and operation |
| Cleaning up only orphan instances and forgetting bindings | Credentials or access rights persist | Use DELETE binding for orphan bindings and delete bindings before instances |
| Returning `404` when deleting an already-absent resource | Platform may fail to receive the standard OSB deletion success signal | Return `410 Gone` |
| Returning `200` immediately after sending delete to provider | Platform deletes its record while resources still exist | Return sync only after provider completes; if running, return `202` |
| Generating a new operation ID on every DELETE | Platform polling stops tracking the same operation | Reuse operation ID when duplicate requests arrive while running |
| Not persisting delete intent while provision runs | Worker may create resources after cleanup finished | Save delete intent and check before marking ACTIVE |
| Deleting by resource age | May delete valid low-traffic instances | Rely on operation state and ownership evidence |
| Not storing provider resource IDs | Unable to know what to delete after timeout/restart | Persist ID mappings and resource tags/labels |
| Returning `ConcurrencyError` yet platform treats it as orphan | May trigger cleanup conflicting with running operation | Enforce rule not to run orphan mitigation upon receiving `ConcurrencyError` |

## 12. Implementation checklist

- [ ] Clearly identify provision/binding scenarios that can produce orphans per OSB.
- [ ] Apply the response matrix to decide when to clean up instances or bindings.
- [ ] Support DELETE deprovision and DELETE unbind per exact OSB path/query.
- [ ] Delete all bindings before deprovisioning an instance.
- [ ] Return `410 Gone` if the instance or binding no longer exists.
- [ ] Handle duplicate DELETE requests idempotently.
- [ ] For asynchronous deletes, persist the operation ID and implement status polling.
- [ ] Use `deleteOperation(true)` when returning a successfully deleted last operation.
- [ ] If DELETE arrives while provision runs, halt creation and clean up created resources if the broker accepts processing.
- [ ] Durably persist operation state and provider resource IDs.
- [ ] Scope cleanup strictly by platform/tenant and authenticate requests.
- [ ] Run broker-side orphan sweepers only with reliable evidence.
- [ ] Test timeouts, 5xx, malformed responses, concurrency, retries, and provider errors.

## 13. References

- [Open Service Broker API v2.17 Specification — Orphan Mitigation](https://github.com/cloudfoundry/servicebroker/blob/v2.17/spec.md#orphan-mitigation)
- [Open Service Broker API v2.17 Specification — Unbinding](https://github.com/cloudfoundry/servicebroker/blob/v2.17/spec.md#unbinding)
- [Open Service Broker API v2.17 Specification — Deprovisioning](https://github.com/cloudfoundry/servicebroker/blob/v2.17/spec.md#deprovisioning)
- [Spring Cloud Open Service Broker 4.4.1 — Reference Guide](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/)
- [ServiceInstanceDoesNotExistException API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/exception/ServiceInstanceDoesNotExistException.html)
- [ServiceInstanceBindingDoesNotExistException API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/exception/ServiceInstanceBindingDoesNotExistException.html)
- [GetLastServiceOperationResponse Builder API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/model/instance/GetLastServiceOperationResponse.GetLastServiceOperationResponseBuilder.html)
- [GetLastServiceBindingOperationResponse Builder API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/model/binding/GetLastServiceBindingOperationResponse.GetLastServiceBindingOperationResponseBuilder.html)

The response matrix and MUST/SHOULD/MAY keywords in this article are based on OSB API v2.17. Java examples are based on Spring Cloud Open Service Broker 4.4.1; verify against the framework version your application uses when implementing.
