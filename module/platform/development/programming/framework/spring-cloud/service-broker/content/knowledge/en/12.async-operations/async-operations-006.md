# Implementing getLastOperation() for a Service Binding

## 1. Role of last operation at the binding level

A service binding links a service instance to an application or consumer that needs to use the service. When creating a binding, the broker may have to create users, issue credentials, configure permissions, create routes, or update an external system. When deleting a binding, the broker may have to revoke credentials, delete users, and remove access permissions. These operations can sometimes take significant time to finish.

The Open Service Broker API (OSB API) permits the broker to handle both create binding and delete binding asynchronously. The broker returns `202 Accepted` while the operation is running; the platform then calls the last operation endpoint to check status. In Spring Cloud Open Service Broker, the application implements the `getLastOperation()` method of `ServiceInstanceBindingService` to return this status.

This is a dedicated endpoint for the binding lifecycle. It is distinct from `getLastOperation()` on `ServiceInstanceService`, which tracks provisioning, updating, and deprovisioning of a service instance. Both interfaces share the method name but use different requests, responses, and HTTP routes.

```mermaid
flowchart TD
    Platform[Platform]
    Create[PUT service_bindings/{binding_id}]
    Delete[DELETE service_bindings/{binding_id}]
    Broker[Service Broker]
    Operation[(Binding operation store)]
    Poll[GET .../service_bindings/{binding_id}/last_operation]
    Result[OperationState + description]
    Platform --> Create --> Broker
    Platform --> Delete --> Broker
    Broker --> Operation
    Platform --> Poll --> Broker
    Broker --> Operation
    Operation --> Result --> Platform
```

In the `SPRING_CLOUD_SERVICE_BROKER` module, Spring Cloud Open Service Broker supplies the controller, request models, response models, and endpoint mapping mechanism. The application is responsible for persisting the operation, invoking the adapter that provisions or revokes the binding, updating state, and returning consistent results to the platform.

## 2. When must getLastOperation() be implemented?

According to the Spring Cloud Open Service Broker documentation, both create binding and delete binding can execute synchronously or asynchronously. If all operations always finish before the create/delete method returns a response, the platform does not need to poll last operation and the interface's default implementation can be used.

If any create or delete binding operation can return an in-progress status, the broker must provide an implementation of `getLastOperation()`. This requirement applies even if only one plan or one binding type needs background processing.

| Situation | How to handle |
|---|---|
| Create binding is always synchronous | Return response once credentials or binding configuration are ready. No polling needed. |
| Delete binding is always synchronous | Return response once credentials and access rights are revoked. No polling needed. |
| Create binding can be asynchronous | Return `202 Accepted`, save the operation, and implement `getLastOperation()`. |
| Delete binding can be asynchronous | Return `202 Accepted`, save the operation, and implement `getLastOperation()`. |
| Only some plans need background work | `getLastOperation()` must still be implemented for service bindings. |

Asynchronous binding support was introduced in OSB API v2.14. Therefore, the broker and platform must agree on an API version that supports this feature. When integrating with Cloud Foundry or Kubernetes, check which OSB API version the platform component actually sends in the `X-Broker-API-Version` header.

## 3. Service binding polling endpoint

The last operation endpoint for bindings has the route:

```http
GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}/last_operation
```

Example request:

```http
GET /v2/service_instances/inst-1001/service_bindings/bind-app-01/last_operation?service_id=managed-database&plan_id=standard&operation=bind-op-01 HTTP/1.1
Host: broker.example.com
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
Accept: application/json
```

Components:

| Component | Meaning |
|---|---|
| `instance_id` | ID of the provisioned service instance. |
| `binding_id` | ID of the binding the platform requested to create or delete. |
| `service_id` | Catalog service ID; optional query parameter on the polling endpoint. |
| `plan_id` | Instance plan ID; optional query parameter. |
| `operation` | Operation ID returned by the broker in the `202` response, if any. |
| `X-Broker-API-Version` | OSB API version used by the platform. |

`service_id` and `plan_id` are not required in polling requests by the specification, though platforms are recommended to send them. The broker can use these two values to cross-check against the stored binding and service instance.

If the broker returned an `operation` field in the initial async response, the platform must send that exact URL-encoded value back in the `operation` query parameter. The broker must use this value to locate the exact operation rather than treating it as an arbitrary ID to ignore.

If the broker omits `operation`, the OSB API allows at most one asynchronous operation at a time per binding. Therefore, when a binding can go through multiple creates/deletes or retries, issuing a distinct operation ID makes each run clearly distinguishable.

## 4. Request model in Spring Cloud

Spring Cloud Open Service Broker converts path variables, query parameters, and HTTP headers into `GetLastServiceBindingOperationRequest`. The implementation does not need to manually parse URLs or read query strings from a servlet request.

Key properties of the request model:

| Getter | Data |
|---|---|
| `getServiceInstanceId()` | `instance_id` from the path. |
| `getBindingId()` | `binding_id` from the path. |
| `getServiceDefinitionId()` | `service_id` from the query parameter. |
| `getPlanId()` | `plan_id` from the query parameter. |
| `getOperation()` | The `operation` value sent back by the platform. |
| `getPlatformInstanceId()` | Platform instance identifier if the broker serves multiple platforms from one endpoint. |
| `getOriginatingIdentity()` | Identity of the user initiating the request, if sent by the platform. |
| `getRequestIdentity()` | Request identifier, if sent by the platform. |

Platform-supplied IDs must be used to look up the right binding. If the broker serves multiple platforms, the lookup scope should include `platformInstanceId` alongside `instance_id` and `binding_id` to prevent confusing resources across platforms.

## 5. Response model and state meanings

`getLastOperation()` returns `Mono<GetLastServiceBindingOperationResponse>`. Spring's response model includes these primary fields:

- `operationState`: current state of the operation.
- `description`: progress or outcome description suitable for display to users.
- `deleteOperation`: indicates whether the queried operation is a binding deletion.

Spring provides the `OperationState` enum with three values:

| Enum | JSON value | Platform behavior |
|---|---|---|
| `OperationState.IN_PROGRESS` | `in progress` | Continue polling. |
| `OperationState.SUCCEEDED` | `succeeded` | Stop polling because the operation succeeded. |
| `OperationState.FAILED` | `failed` | Stop polling because the operation failed. |

Example response while binding creation is still running:

```json
{
  "state": "in progress",
  "description": "Creating credentials for the application"
}
```

Example when binding creation finishes:

```json
{
  "state": "succeeded",
  "description": "Binding is ready"
}
```

Example when binding revocation fails:

```json
{
  "state": "failed",
  "description": "Provider could not revoke credentials yet"
}
```

`state` accepts only the three standard values. Do not return internal states such as `CREATING_USER`, `WAITING_FOR_IAM`, or `REVOKE_RETRY` directly in the `state` field; map them to `in progress`, `succeeded`, or `failed`. The `description` field can explain details further, but should not contain credentials, tokens, or sensitive infrastructure information.

## 6. Special detail: deleteOperation and HTTP 410 Gone

The response model has a `deleteOperation` property so the framework can distinguish polling for create binding from delete binding. This is a critical detail during implementation.

In Spring Cloud Open Service Broker 4.4.1:

- When state is `SUCCEEDED` and `deleteOperation(false)`, the framework returns `200 OK`.
- When state is `SUCCEEDED` and `deleteOperation(true)`, the framework returns `410 Gone`.
- When state is `IN_PROGRESS` or `FAILED`, the framework returns `200 OK` with the state in the response body.

The OSB API specifies `410 Gone` as the proper response when an asynchronous unbind operation finishes. The platform considers the binding deleted and removes it from its database. Do not return `410 Gone` when polling create binding; for a successful create, return `200 OK` with `state: succeeded`.

| Operation type | State | `deleteOperation` | HTTP status | Result |
|---|---|---:|---|---|
| Create binding | `IN_PROGRESS` | `false` | `200` | Platform continues polling. |
| Create binding | `SUCCEEDED` | `false` | `200` | Binding is ready. |
| Create binding | `FAILED` | `false` | `200` | Platform stops polling and handles error/orphan mitigation. |
| Delete binding | `IN_PROGRESS` | `true` | `200` | Platform continues polling. |
| Delete binding | `SUCCEEDED` | `true` | `410` | Binding has been deleted. |
| Delete binding | `FAILED` | `true` | `200` | Platform stops polling and handles error. |

Do not confuse `410` from last operation with `410` from the initial DELETE binding request. The initial DELETE may return `410` if the binding does not exist; last operation returns `410` when the asynchronous deletion completes successfully.

## 7. Implementing ServiceInstanceBindingService

In Spring Cloud Open Service Broker, the application implements `ServiceInstanceBindingService`. If create/delete binding can be asynchronous, override `getLastOperation()` to read the stored operation and map internal state to the response model.

The example below illustrates implementation with a reactive repository:

```java
import org.springframework.cloud.servicebroker.exception.ServiceInstanceBindingDoesNotExistException;
import org.springframework.cloud.servicebroker.model.binding.GetLastServiceBindingOperationRequest;
import org.springframework.cloud.servicebroker.model.binding.GetLastServiceBindingOperationResponse;
import org.springframework.cloud.servicebroker.model.instance.OperationState;
import org.springframework.cloud.servicebroker.service.ServiceInstanceBindingService;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class BrokerBindingService implements ServiceInstanceBindingService {

    private final BindingOperationRepository operationRepository;

    public BrokerBindingService(BindingOperationRepository operationRepository) {
        this.operationRepository = operationRepository;
    }

    @Override
    public Mono<GetLastServiceBindingOperationResponse> getLastOperation(
            GetLastServiceBindingOperationRequest request) {

        return operationRepository.findLatest(
                        request.getPlatformInstanceId(),
                        request.getServiceInstanceId(),
                        request.getBindingId(),
                        request.getOperation())
                .switchIfEmpty(Mono.error(
                        new ServiceInstanceBindingDoesNotExistException(
                                request.getBindingId())))
                .map(operation -> GetLastServiceBindingOperationResponse.builder()
                        .operationState(toOperationState(operation.getState()))
                        .description(operation.getDescription())
                        .deleteOperation(operation.isDeleteOperation())
                        .build());
    }

    private OperationState toOperationState(BindingOperationState state) {
        return switch (state) {
            case PENDING, RUNNING -> OperationState.IN_PROGRESS;
            case SUCCEEDED -> OperationState.SUCCEEDED;
            case FAILED -> OperationState.FAILED;
        };
    }
}
```

The types `BindingOperationRepository`, `BindingOperationState`, and `BindingOperation` are illustrative internal models, not Spring Cloud classes. In this example, the repository only returns `Mono.empty()` when both the binding and operation record do not exist; cases where the binding exists but the operation is missing should be treated as data consistency errors and handled separately. `ServiceInstanceBindingDoesNotExistException` helps the framework map a missing binding to the appropriate response. In a real application, retain a tombstone for the binding and operation after unbind completes so late polling requests still receive the right result. If the service instance does not exist, use the corresponding Spring Cloud exception. An invalid binding ID must never be turned into a `succeeded` response.

Key points of the method above:

1. Use the instance ID and binding ID from the request to find the right operation.
2. Use `operation` if the platform sent back the operation code.
3. Read state from shared storage rather than relying on a controller's in-memory variable.
4. Map the internal state to the `OperationState` enum.
5. Set `deleteOperation` according to the operation type so the framework returns `200` or `410` on success.

This method only reads status. It must not re-trigger credential creation or revocation each time the platform polls.

## 8. Linking getLastOperation with create and delete binding

`getLastOperation()` does not create operations on its own. The create/delete methods must persist the operation and return the corresponding async response. A simple flow:

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as BindingService
    participant DB as Operation Store
    participant W as Background Worker
    participant I as Identity/Resource Provider
    P->>B: PUT service_bindings/{binding_id}?accepts_incomplete=true
    B->>DB: Save CREATE_BINDING / IN_PROGRESS
    B-->>P: 202 Accepted + operation ID
    W->>I: Create credential and grant access
    P->>B: GET .../last_operation?operation=...
    B->>DB: Read operation state
    DB-->>B: IN_PROGRESS
    B-->>P: state = in progress
    I-->>W: Credential ready
    W->>DB: Mark operation SUCCEEDED
    P->>B: GET .../last_operation?operation=...
    B->>DB: Read operation state
    DB-->>B: SUCCEEDED
    B-->>P: state = succeeded
```

For delete binding, the worker revokes credentials and access permissions. When the operation succeeds, the last operation response must be built with `deleteOperation(true)` so the framework returns `410 Gone`.

### 8.1. Asynchronous response when creating a binding

When create binding needs background execution, `createServiceInstanceBinding()` returns a response with `async(true)` and optionally an operation ID. Illustrative example:

```java
return Mono.just(CreateServiceInstanceAppBindingResponse.builder()
        .async(true)
        .operation(operationId)
        .build());
```

A `202 Accepted` response must not include binding information such as credentials. The platform only retrieves binding details after the operation completes via the supported binding retrieval mechanism. If the broker advertises `bindings_retrievable: true`, the retrieve binding endpoint must work immediately after last operation returns `succeeded` for create binding. Therefore, if an asynchronous create flow requires the platform to fetch credentials after polling, provide `getServiceInstanceBinding()` and advertise the retrieve capability in the catalog.

### 8.2. Asynchronous response when deleting a binding

When unbind needs background execution, `deleteServiceInstanceBinding()` returns a response with `async(true)` and optionally an operation ID:

```java
return Mono.just(DeleteServiceInstanceBindingResponse.builder()
        .async(true)
        .operation(operationId)
        .build());
```

The broker must persist the operation before returning the response. If the platform resends DELETE while unbinding is still running, the broker must return `202 Accepted` with the same operation ID, not `200 OK` as though the binding were already deleted.

## 9. Designing the operation store

The platform may poll multiple times and requests may be routed across multiple replicas. Therefore, operation state must be persisted durably.

An illustrative operation table:

```text
service_binding_operation
  id                    -- internal ID
  platform_instance_id
  service_instance_id
  binding_id
  operation_id          -- value returned to platform
  operation_type        -- CREATE_BINDING or DELETE_BINDING
  state                 -- PENDING, RUNNING, SUCCEEDED, FAILED
  description
  created_at
  updated_at
  completed_at
  retry_count
  error_code
```

Storage principles:

- Lookup keys must accurately identify platform, instance, binding, and operation.
- Define an appropriate unique constraint so the same operation ID is never written twice.
- When not using an operation ID, allow at most one unfinished operation per binding at a time.
- Retain the operation record long enough after completion for the platform to re-poll if a previous response was lost.
- Do not delete the operation immediately upon returning `succeeded` or `failed` for the first time.
- Store sanitized error descriptions; never store passwords or tokens in description.
- If credentials must be retained for retrieve binding, store secrets in a secure vault and keep only a reference in the binding record.

Example logical query:

```sql
SELECT *
FROM service_binding_operation
WHERE platform_instance_id = :platformInstanceId
  AND service_instance_id = :instanceId
  AND binding_id = :bindingId
  AND (:operationId IS NULL OR operation_id = :operationId)
ORDER BY created_at DESC
LIMIT 1;
```

When `operationId` is null, the query must be paired with the rule allowing only one running operation per binding. Never arbitrarily pick the latest operation if multiple unfinished tasks exist and the platform did not send a distinguishing code.

## 10. Handling concurrency and idempotency

A binding may receive create, delete, or retry requests while a prior operation is still running. The broker must define a clear concurrency policy.

- If a create with the same binding ID and identical parameters already exists, return the result per OSB API idempotency rules.
- If the binding ID already exists with different parameters, return `409 Conflict` per the create binding contract.
- If an operation is running and the broker cannot handle a new request, return `422 Unprocessable Entity` with `ConcurrencyError`.
- If create is resent while the binding is still being created, return `202 Accepted` with the current operation ID.
- If delete is resent while unbinding is still running, return `202 Accepted` with the current operation ID.
- If delete completed, a last operation request for delete must return `410 Gone`.

Lock by the `instance_id`/`binding_id` pair or use optimistic locking to prevent two workers from mutating one binding's state simultaneously. Do not lock the entire service instance if the broker allows multiple independent bindings to run concurrently and the provider supports that model.

## 11. Polling, Retry-After, and state retention duration

The platform decides the polling interval and maximum wait time for an operation. The broker can reduce redundant calls with the `Retry-After` header if the OSB API and Spring Cloud versions in use support configuring this header.

Recommendations:

- Return `in progress` while the worker is still executing or waiting on the provider.
- Return `succeeded` as soon as all required binding steps have completed.
- Return `failed` when the operation has ended in an error state and is no longer considered running.
- If using `Retry-After`, prefer a duration value so the platform knows how long to wait before the next poll.
- Retain operations past their final state to handle duplicate or late polling requests.
- Establish a retention policy for operation records and purge only after a safe window.

Never return `succeeded` when credentials were only created in the broker database but have not yet been applied by the provider or become usable. For delete, never return `succeeded` when credentials were removed in the broker while access rights remain active on the target system.

## 12. Event registry for binding last operation

Spring Cloud Open Service Broker provides `AsyncOperationServiceInstanceBindingEventFlowRegistry` to extend the last operation processing flow. Three flow types can be registered:

- `AsyncOperationServiceInstanceBindingInitializationFlow`: runs before processing the status read request.
- `AsyncOperationServiceInstanceBindingCompletionFlow`: runs after the status response has been built.
- `AsyncOperationServiceInstanceBindingErrorFlow`: runs when reading or processing status encounters an error.

Example registry configuration:

```java
@Configuration
public class BindingOperationEventConfiguration {

    public BindingOperationEventConfiguration(
            AsyncOperationServiceInstanceBindingEventFlowRegistry registry) {

        registry.addInitializationFlow(request -> {
            // Record metrics or trace when the platform starts polling.
            return Mono.empty();
        });

        registry.addCompletionFlow((request, response) -> {
            // Record metrics by state and binding ID.
            return Mono.empty();
        });

        registry.addErrorFlow((request, error) -> {
            // Record operation lookup errors.
            return Mono.empty();
        });
    }
}
```

This is an illustrative example following the event registry API of Spring Cloud Open Service Broker 4.4.1. In production code, verify the exact flow signatures for your dependency version. Event flows are suitable for metrics, tracing, auditing, or extending workflows. Logic for determining state should remain in the service/repository so it can be tested independently.

## 13. Error handling and not-found cases

The last operation endpoint is a status-reading endpoint, so it must not recreate bindings or delete credentials. Errors must be clearly distinguished:

| Situation | Handling |
|---|---|
| Request missing path ID or malformed | Return `400 Bad Request`. |
| Instance does not exist | Throw the corresponding exception so the framework returns the right error, typically `404 Not Found`. |
| Binding does not exist when polling | Return `404 Not Found`. |
| Operation ID does not match the binding | Do not return another operation's state; return the appropriate error or operation-not-found per broker policy. |
| Create binding is running | Return `state: in progress`, HTTP `200 OK`. |
| Create binding completed | Return `state: succeeded`, `deleteOperation(false)`, HTTP `200 OK`. |
| Delete binding completed | Return `state: succeeded`, `deleteOperation(true)`, HTTP `410 Gone`. |
| Operation failed | Return `state: failed`, HTTP `200 OK`; error description contains no secrets. |
| Operation store database temporarily unavailable | Return an appropriate server error; the platform can continue polling per API rules. |

The OSB API specifies `410 Gone` only when polling a completed asynchronous delete operation. If the platform is polling a create and receives `410`, that response is treated as invalid and the platform may keep polling up to its timeout limit.

## 14. Testing getLastOperation()

Tests must verify the Java method, response model, and HTTP route registered by the framework.

| Case | Expected outcome |
|---|---|
| Create binding running | `IN_PROGRESS`, `deleteOperation(false)`, HTTP `200`. |
| Create binding succeeded | `SUCCEEDED`, `deleteOperation(false)`, HTTP `200`. |
| Create binding failed | `FAILED`, `deleteOperation(false)`, HTTP `200`. |
| Delete binding running | `IN_PROGRESS`, `deleteOperation(true)`, HTTP `200`. |
| Delete binding succeeded | `SUCCEEDED`, `deleteOperation(true)`, HTTP `410`. |
| Delete binding failed | `FAILED`, `deleteOperation(true)`, HTTP `200`. |
| Operation ID provided | Request query with `operation` returns the matching operation. |
| No operation ID provided | Broker has at most one running async operation on the binding. |
| Binding does not exist | Framework returns `404 Not Found`. |
| Instance does not exist | Framework returns resource-not-found error. |
| Repeated polling requests | State and operation ID remain consistent without re-running work. |
| Broker restart | Operation is still read from persistence and polling continues. |
| Multiple replicas | Any replica returns the same persisted state. |
| Credentials | No credentials appear in the last operation response or description. |

Example unit test for response mapping:

```java
@Test
void completedUnbindReturnsGoneSemantics() {
    GetLastServiceBindingOperationResponse response =
            GetLastServiceBindingOperationResponse.builder()
                    .operationState(OperationState.SUCCEEDED)
                    .description("Binding has been revoked")
                    .deleteOperation(true)
                    .build();

    assertEquals(OperationState.SUCCEEDED, response.getState());
    assertTrue(response.isDeleteOperation());
}
```

This unit test checks response model data. Add HTTP integration tests through the endpoint to verify that the framework actually maps `deleteOperation(true)` together with `SUCCEEDED` to `410 Gone`.

## 15. Implementation checklist

1. Identify which create binding or delete binding workflows may return `202 Accepted`.
2. If any binding operation can be asynchronous, override `ServiceInstanceBindingService.getLastOperation()`.
3. Use the exact route `/v2/service_instances/{instance_id}/service_bindings/{binding_id}/last_operation`.
4. Read `instance_id`, `binding_id`, `service_id`, `plan_id`, and `operation` from `GetLastServiceBindingOperationRequest`.
5. Persist the operation durably before returning `202`.
6. Return one of the three `OperationState` values: `IN_PROGRESS`, `SUCCEEDED`, `FAILED`.
7. Set `deleteOperation(true)` for unbind operations; on success, the framework returns `410 Gone`.
8. Never return credentials in `202` responses or last operation responses.
9. Handle idempotency, concurrency, and repeated polling requests.
10. Retain operations long enough after completion for the platform to re-poll.
11. Test both create and delete, especially HTTP `410` on successful asynchronous unbind.
12. Monitor active operation counts, completion times, polling counts, provider errors, and overdue operations.

## 16. Key principles to remember

- Binding `getLastOperation()` belongs to `ServiceInstanceBindingService`, not the service instance tracking method.
- The polling endpoint includes both `instance_id` and `binding_id` in the path.
- If create or delete binding can be asynchronous, the broker must implement this method.
- `GetLastServiceBindingOperationRequest` holds the instance ID, binding ID, service ID, plan ID, and operation ID.
- `GetLastServiceBindingOperationResponse` uses `OperationState`, `description`, and `deleteOperation`.
- `IN_PROGRESS` keeps the platform polling; `SUCCEEDED` and `FAILED` stop polling.
- `deleteOperation(true)` combined with `SUCCEEDED` produces a `410 Gone` response for completed unbinds.
- Operation state must be persisted durably and never discarded immediately after the first terminal response.
- The polling method only reads status; separate workers execute binding provisioning or revocation.

## References

- [Spring Cloud Open Service Broker 4.4.1 – Service Binding Operation Status Retrieval](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/#service-binding-operation-status-retrieval): requirement to implement `getLastOperation()` and event registry for bindings.
- [Spring Cloud Open Service Broker 4.4.1 – ServiceInstanceBindingService](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/service/ServiceInstanceBindingService.html): method signatures and related exceptions.
- [Spring Cloud Open Service Broker 4.4.1 – GetLastServiceBindingOperationRequest](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/model/binding/GetLastServiceBindingOperationRequest.html): request fields and getters.
- [Spring Cloud Open Service Broker 4.4.1 – GetLastServiceBindingOperationResponse](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/model/binding/GetLastServiceBindingOperationResponse.html): response state, description, and deleteOperation.
- [Open Service Broker API – Polling Last Operation for Service Bindings](https://github.com/openservicebrokerapi/servicebroker/blob/v2.17/spec.md#polling-last-operation-for-service-bindings): route, query parameters, response state, and HTTP 410 on completed unbind.
- [Open Service Broker API – Platform Compatibility](https://github.com/openservicebrokerapi/servicebroker/blob/v2.17/compatibility.md): notes that Async Bindings were introduced in OSB API v2.14.
