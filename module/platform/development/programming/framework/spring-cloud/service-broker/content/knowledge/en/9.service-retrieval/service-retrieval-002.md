# Implementing getServiceInstance() and Building GetServiceInstanceResponse

In the Open Service Broker API (OSB API), a platform can request that a broker retrieve information about a previously provisioned service instance. With Spring Cloud Open Service Broker, this operation is implemented via the `getServiceInstance(GetServiceInstanceRequest request)` method of `ServiceInstanceService`. The result is a `Mono<GetServiceInstanceResponse>` containing the instance information managed by the broker.

For example, after PostgreSQL instance `pg-orders-01` has been provisioned successfully, the platform can call the fetch endpoint to refresh its view of the instance, detect out-of-band changes made outside the platform's management flow, or retrieve the dashboard URL again. The broker must look up the persisted state, identify the exact instance, and return a response conforming to the OSB contract.

## 1. When Does the Platform Call getServiceInstance()?

A broker advertises the ability to retrieve instances using the `instances_retrievable: true` field in the service definition of its catalog. When this capability is enabled, the broker must support the fetch endpoint for all plans belonging to that service offering. The platform can use the endpoint to update its view of a successfully provisioned instance and detect out-of-band changes, such as parameters or dashboard URL.

Standard endpoint:

```http
GET /v2/service_instances/{instance_id}
X-Broker-API-Version: 2.16
```

`instance_id` is the ID of the previously provisioned instance. The platform may also send `service_id` and `plan_id` as query parameters to provide hints to the broker:

```http
GET /v2/service_instances/pg-orders-01?service_id=postgresql&plan_id=standard
```

These two query parameters are optional in a fetch request. If present, they must be non-empty strings. The broker should use the instance's persisted data as the source of truth; query parameters only assist with verification or routing and do not substitute for the instance record.

### 1.1. Prerequisites to Enable the Capability

When the catalog advertises `instances_retrievable: true`:

- The broker must implement `getServiceInstance()`.
- The fetch endpoint must work for every plan belonging to that service offering.
- The endpoint must be ready immediately after the last operation polling endpoint returns `state: succeeded` for provisioning.
- The broker must maintain sufficient instance state to serve retrieval, even after the broker process restarts.

If a service does not advertise `instances_retrievable: true`, the platform should not call this endpoint. In Spring Cloud Open Service Broker, `getServiceInstance()` has a default implementation; however, once the retrieval capability is enabled, the application must override the method to return actual data.

## 2. Processing Flow in Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides a controller for the `/v2/service_instances/{instanceId}` endpoint. The controller receives the path variable, query parameters, and certain headers, constructs `GetServiceInstanceRequest`, invokes `ServiceInstanceService.getServiceInstance()`, and converts `GetServiceInstanceResponse` into an HTTP response.

```mermaid
sequenceDiagram
    autonumber
    participant Platform as Cloud platform
    participant Controller as ServiceInstanceController
    participant Service as ServiceInstanceService
    participant Repo as InstanceRepository
    participant Provider as Resource provider

    Platform->>Controller: GET /v2/service_instances/pg-orders-01
    Controller->>Service: getServiceInstance(request)
    Service->>Repo: Find instance by platform ID and instance ID
    Repo-->>Service: Stored instance record
    opt Need to verify provider state
        Service->>Provider: Read state or dashboard URL
        Provider-->>Service: Current information
    end
    Service->>Service: Map data to GetServiceInstanceResponse
    Service-->>Controller: Mono<GetServiceInstanceResponse>
    Controller-->>Platform: 200 OK + JSON response
```

The controller and request mapping are provided by the library. The application focuses on querying the repository, validating state, and building the response. Data can be read from an internal repository or combined with the provider if the latest information needs to be synchronized. Avoid unnecessarily calling the provider on every fetch if the broker's data is already sufficient and consistent.

## 3. What Information Does GetServiceInstanceRequest Contain?

The framework constructs `GetServiceInstanceRequest` from the HTTP request path, query parameters, and metadata. Commonly used fields:

| Getter | Source | Meaning |
|---|---|---|
| `getServiceInstanceId()` | Path `instance_id` | ID of the instance to retrieve; assigned by the platform |
| `getServiceDefinitionId()` | Query `service_id` | Service offering ID, if sent by the platform |
| `getPlanId()` | Query `plan_id` | Plan ID, if sent by the platform |
| `getPlatformInstanceId()` | Configurable path prefix | ID of the platform instance calling the broker |
| `getApiInfoLocation()` | Platform header | API info address of the platform, if present |
| `getOriginatingIdentity()` | Identity header | Identity of the user initiating the request, if sent by the platform |
| `getRequestIdentity()` | Request identity header | Request identifier for tracing |

A fetch request has no business JSON body. Therefore, do not look for parameters in this request; parameters to be returned must be read from the instance state persisted by the broker or an authoritative data source.

Example creating a request in a unit test using the builder:

```java
GetServiceInstanceRequest request = GetServiceInstanceRequest.builder()
        .serviceInstanceId("pg-orders-01")
        .serviceDefinitionId("postgresql")
        .planId("standard")
        .platformInstanceId("cf-east")
        .build();
```

`platformInstanceId` may go unused in a broker serving only a single platform. If the same broker serves multiple platforms, include this ID in the query scope to avoid accidentally reading another platform's resources.

## 4. What Does GetServiceInstanceResponse Represent?

`GetServiceInstanceResponse` is the response model created by the application after a successful lookup. In Spring Cloud Open Service Broker 4.4.1, the model has the following main properties:

| Builder method | OSB JSON field | Meaning |
|---|---|---|
| `serviceDefinitionId(String)` | `service_id` | Service offering ID of the instance |
| `planId(String)` | `plan_id` | Plan ID currently used by the instance |
| `dashboardUrl(String)` | `dashboard_url` | URL of the instance management UI, if available |
| `parameters(Map<String, Object>)` | `parameters` | Instance configuration parameters that can be provided back to the platform |

Both `parameters(String key, Object value)` and `parameters(Map<String, Object>)` methods are available to add one or multiple parameters. If there are no parameters or the broker does not support retrieving parameters, the value may be `null`.

Example JSON response:

```json
{
  "service_id": "postgresql",
  "plan_id": "standard",
  "dashboard_url": "https://console.example.com/databases/pg-orders-01",
  "parameters": {
    "storage_gb": 100,
    "region": "ap-southeast-1",
    "high_availability": true
  }
}
```

There is no `instance_id` in the response body because the platform already knows that ID from the request path. The response carries only descriptive information for the retrieved instance.

### 4.1. service_id and plan_id

These two fields indicate which service offering and plan the instance belongs to. Retrieve them from the stored instance record rather than copying the request query parameters directly. Query parameters may be absent, stale, or mismatched with the current state after an instance has changed plans.

If the request includes `service_id` or `plan_id`, the broker can compare them against stored data to detect inconsistent requests. Never use query hints to overwrite the instance's original metadata.

### 4.2. dashboard_url

`dashboard_url` is the URL to the management web UI for that specific instance. The URL should contain enough information for the dashboard to identify the exact resource, such as a database ID. If the broker wants to return a dashboard URL in the fetch response, OSB requires that the URL must also have been returned in the initial provision response, even when provisioning runs asynchronously.

If the service has no dashboard, omit it or leave it as `null`. Do not fabricate a fake URL or return a generic admin path that cannot identify the target instance.

### 4.3. parameters

`parameters` holds the instance's configuration settings. The broker can return values the platform needs to refresh state, such as storage capacity, region, or high availability mode.

A broker is permitted to omit some or all parameters during fetch, for instance when parameters contain sensitive data. Separate publicly disclosable configuration from secrets such as passwords, tokens, private keys, or connection credentials. Those secrets should be managed in a secret store and excluded from the fetch response unless necessary.

### 4.4. Model Scope by Library Version

The Java examples in this article are based on `GetServiceInstanceResponse` in Spring Cloud Open Service Broker 4.4.1. This model provides `serviceDefinitionId`, `planId`, `dashboardUrl`, and `parameters`. Newer OSB API versions may add response fields such as metadata; when upgrading the library, verify the actual model and protocol version instead of attempting to add fields unsupported by the active model.

## 5. Implementing getServiceInstance()

An implementation typically consists of four steps:

1. Extract `serviceInstanceId` from the request.
2. Look up the instance record in the repository, scoping by platform/tenant if the broker serves multiple platforms.
3. Check state: the instance must exist, have been provisioned successfully, and not be in an operation that makes fetching unsafe.
4. Map the service ID, plan ID, dashboard URL, and disclosable parameters into `GetServiceInstanceResponse`.

The example below uses a hypothetical reactive repository:

```java
import reactor.core.publisher.Mono;

import org.springframework.cloud.servicebroker.exception.ServiceBrokerConcurrencyException;
import org.springframework.cloud.servicebroker.exception.ServiceBrokerOperationInProgressException;
import org.springframework.cloud.servicebroker.exception.ServiceInstanceDoesNotExistException;
import org.springframework.cloud.servicebroker.model.instance.GetServiceInstanceRequest;
import org.springframework.cloud.servicebroker.model.instance.GetServiceInstanceResponse;
import org.springframework.cloud.servicebroker.service.ServiceInstanceService;
import org.springframework.stereotype.Service;

@Service
public class PostgreSqlServiceInstanceService implements ServiceInstanceService {

    private final InstanceRepository instances;

    public PostgreSqlServiceInstanceService(InstanceRepository instances) {
        this.instances = instances;
    }

    @Override
    public Mono<GetServiceInstanceResponse> getServiceInstance(
            GetServiceInstanceRequest request) {

        return instances.findByPlatformInstanceIdAndServiceInstanceId(
                        request.getPlatformInstanceId(),
                        request.getServiceInstanceId())
                .flatMap(instance -> {
                    if (instance.isProvisioning()) {
                        return Mono.error(
                                new ServiceBrokerOperationInProgressException("provision"));
                    }

                    if (instance.isUpdating()) {
                        return Mono.error(new ServiceBrokerConcurrencyException(
                                "Service instance is being updated"));
                    }

                    // Policy example: this broker only exposes ACTIVE instances.
                    if (!instance.isActive()) {
                        return Mono.error(new ServiceInstanceDoesNotExistException(
                                request.getServiceInstanceId()));
                    }

                    GetServiceInstanceResponse response = GetServiceInstanceResponse.builder()
                            .serviceDefinitionId(instance.getServiceDefinitionId())
                            .planId(instance.getPlanId())
                            .dashboardUrl(instance.getDashboardUrl())
                            .parameters(instance.getPublicParameters())
                            .build();

                    return Mono.just(response);
                })
                .switchIfEmpty(Mono.error(
                        new ServiceInstanceDoesNotExistException(
                                request.getServiceInstanceId())));
    }
}
```

`InstanceRepository`, `StoredServiceInstance`, and the methods `isProvisioning()`, `isUpdating()`, `isActive()`, and `getPublicParameters()` are application-defined abstractions/entities. The example focuses on the fetch branch; a complete implementation class must still provide the other required methods of `ServiceInstanceService` for the library version in use.

The repository example above is intended for a multi-platform broker using a URL prefix to receive `platformInstanceId`. For a single-platform broker, you can look up by `serviceInstanceId` and add tenant validation according to the application's data model. The rule determining which states are fetchable is also a broker policy; mandatory OSB mappings should be preserved for ongoing provisions and in-progress updates.

### 5.1. Why Read from a Repository?

A service instance may represent a database, cluster, account, or resource in an external system. When provisioning succeeds, the broker needs to persist the mapping between the platform-assigned ID and the provider resource ID. Without persisting this relationship, the broker can struggle to retrieve the right resource after a restart or when the provider is unavailable.

An instance record typically needs at minimum:

| Attribute | Purpose |
|---|---|
| `platform_instance_id` | Partitions data by platform if the broker serves multiple platforms |
| `service_instance_id` | Path ID assigned by the platform |
| `service_definition_id` | Catalog service ID |
| `plan_id` | Current plan of the instance |
| `provider_resource_id` | Database/cluster/account ID at the provider |
| `dashboard_url` | Instance management URL, if applicable |
| `parameters` | Configuration needed to reconstruct the response, with non-public secrets removed |
| `state` | Provision/update/deprovision state |
| `updated_at` | Timestamp when the state was last updated |

It is not mandatory to store every field as a separate column. Parameters can be stored as JSON or separate metadata, provided retrieval is safe and schema migrations are supported.

### 5.2. Do Not Treat Query Hints as Authoritative Data

`request.getServiceDefinitionId()` and `request.getPlanId()` can return `null` because query parameters are optional in fetch requests. Always use the persisted instance values as the source of truth. If hints are sent, compare them to detect whether the platform holds stale metadata; never change the stored plan merely because the query sent a different value.

## 6. Error Handling and Non-Retrievable States

OSB defines key outcomes when fetching:

| Scenario | HTTP status per OSB | Typical Spring exception |
|---|---:|---|
| Instance does not exist | `404 Not Found` | `ServiceInstanceDoesNotExistException` |
| Provision is still in progress | `404 Not Found` | `ServiceBrokerOperationInProgressException` |
| Instance is being updated and cannot be fetched | `422 Unprocessable Entity`, error `ConcurrencyError` | `ServiceBrokerConcurrencyException` |
| Fetch succeeds | `200 OK` | Return `Mono.just(GetServiceInstanceResponse)` |

`ServiceInstanceDoesNotExistException` has endpoint-dependent HTTP mapping: during instance fetch, it translates to `404`; during instance delete, it has a different mapping. Do not manually map this exception to a single status code across all operations.

If asynchronous provisioning has not completed, the platform must poll the `last_operation` endpoint. Once last operation returns `succeeded`, instance fetch must work immediately. Fetch does not replace polling and must never pretend an instance is ready while provisioning is still running.

When an instance is updating, return a concurrency error so the platform knows to wait for the modification operation to complete before retrying the fetch. Avoid returning partial snapshots or inconsistent states while an update is writing multiple parts of the instance.

Do not use `Mono.empty()` to represent a nonexistent instance. With a reactive controller, an empty `Mono` does not clearly express the OSB error that must be returned. Emit the appropriate exception via `Mono.error(...)` so the framework maps it to the proper HTTP response.

## 7. Distinguishing Instance Fetch from getLastOperation

Both endpoints use GET, yet they answer two different questions:

| Endpoint | Purpose | When to call |
|---|---|---|
| `GET /v2/service_instances/{instance_id}/last_operation` | Status of asynchronous provision/update/deprovision | When the broker returned `202 Accepted` for an operation |
| `GET /v2/service_instances/{instance_id}` | Current information of a provisioned instance | When `instances_retrievable=true` and the instance is ready |

Example asynchronous provisioning flow:

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Broker
    participant DB as Operation store

    P->>B: PUT /v2/service_instances/pg-orders-01
    B-->>P: 202 Accepted + operation ID
    loop Polling
        P->>B: GET /v2/service_instances/pg-orders-01/last_operation
        B->>DB: Read operation state
        DB-->>B: IN_PROGRESS or SUCCEEDED
        B-->>P: state
    end
    P->>B: GET /v2/service_instances/pg-orders-01
    B-->>P: 200 OK + GetServiceInstanceResponse
```

Do not call fetch to replace polling. If fetch is called while provisioning is still running, the broker must return `404 Not Found` per the contract. After polling reports success, the broker must return the latest instance information.

## 8. Securing Data in the Response

Fetching an instance can return parameters and a dashboard URL, so the broker must control what is disclosed:

1. Allow only authenticated platforms to access broker endpoints; enforce TLS and the agreed-upon authentication mechanism.
2. Look up the instance within the proper platform/tenant scope. If using a platform prefix, include `platformInstanceId` in the query key or authorization check.
3. Do not return passwords, tokens, private keys, or connection secrets inside `parameters`.
4. Use a filtered set of `publicParameters` instead of serializing the entire entity or internal configuration.
5. Do not write sensitive parameters or dashboard URLs containing tokens to logs, traces, or error messages.
6. If a dashboard URL includes an access token, use short-lived tokens bound to the specific instance/user; avoid long-lived tokens in URLs that could be logged.

The fact that a platform is authenticated does not mean every field in the repository is permitted to be returned. Responses must adhere to permissions and the level of data the platform is allowed to receive.

## 9. Testing getServiceInstance()

At minimum, test the following cases:

| Case | Expected Result |
|---|---|
| ACTIVE instance exists | Response contains service ID, plan ID, dashboard URL, and public parameters |
| ID does not exist | `ServiceInstanceDoesNotExistException` and HTTP 404 |
| Provision in progress | `ServiceBrokerOperationInProgressException` and HTTP 404 |
| Update in progress | `ServiceBrokerConcurrencyException` and HTTP 422 with `ConcurrencyError` |
| No dashboard URL | Response omits URL or has `null` value |
| Parameters contain secret | Secret does not appear in response |
| Query hints absent | Still fetches based on persisted instance ID |
| Query hints mismatch | Broker detects inconsistency; does not overwrite stored service/plan |
| Same instance ID across two platforms | Each platform receives only the record within its own scope |

Example unit test with Reactor Test:

```java
import java.util.Map;

import reactor.test.StepVerifier;

GetServiceInstanceRequest request = GetServiceInstanceRequest.builder()
        .serviceInstanceId("pg-orders-01")
        .serviceDefinitionId("postgresql")
        .planId("standard")
        .platformInstanceId("cf-east")
        .build();

GetServiceInstanceResponse expected = GetServiceInstanceResponse.builder()
        .serviceDefinitionId("postgresql")
        .planId("standard")
        .dashboardUrl("https://console.example.com/databases/pg-orders-01")
        .parameters(Map.of("storage_gb", 100, "region", "ap-southeast-1"))
        .build();

StepVerifier.create(service.getServiceInstance(request))
        .expectNext(expected)
        .verifyComplete();
```

This illustrative test requires application imports and fixtures. Beyond unit tests, run controller integration tests to verify that actual responses return HTTP `200`, JSON fields use proper snake_case names, and exceptions map to the expected statuses.

## 10. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Enabling `instances_retrievable=true` while keeping the default method | Platform calls fetch but receives no real data | Override `getServiceInstance()` |
| Not storing provider resource ID or current plan | Cannot reconstruct a consistent response | Persist required metadata during provision and update |
| Trusting query `plan_id` as current state | May return wrong plan after instance plan change | Read plan from repository |
| Returning parameters containing passwords/tokens | Leaks credentials to platform or via logs | Filter parameters before building response |
| Using `Mono.empty()` for nonexistent ID | Fails to produce a clear OSB error | Return `Mono.error(ServiceInstanceDoesNotExistException)` |
| Fetching during provisioning and returning an incomplete record | Platform mistakenly assumes resource is ready | Return operation-in-progress error so platform keeps polling |
| Fetching while update is writing data | Platform receives an inconsistent snapshot | Return `ConcurrencyError` and instruct retry later |
| Querying only by instance ID when serving multiple platforms | Risk of cross-platform resource access | Partition queries by platform ID or tenant ID |
| Calling `.block()` in WebFlux | Blocks event loop, degrades scalability | Keep the reactive chain intact or properly isolate blocking I/O |

## 11. Implementation Checklist

- [ ] Service definition advertises `instances_retrievable: true` only when the broker supports fetch.
- [ ] `getServiceInstance()` accepts `GetServiceInstanceRequest` and returns `Mono<GetServiceInstanceResponse>`.
- [ ] Lookup uses instance ID and platform/tenant scope when needed.
- [ ] Service ID and plan ID are taken from persisted instance data.
- [ ] Response builder sets `serviceDefinitionId`, `planId`, `dashboardUrl`, and `parameters` accurately.
- [ ] Dashboard URL is returned consistently with the initial provision response.
- [ ] Sensitive parameters are stripped before returning the response.
- [ ] Ongoing provision returns 404; ongoing update returns 422 `ConcurrencyError`.
- [ ] Fetch works immediately after provision's last operation reports `succeeded`.
- [ ] Avoid misusing `Mono.empty()` or `.block()`.
- [ ] Unit tests and controller integration tests cover success, not found, operation in progress, concurrency, and sensitive data.

## 12. References

- [Spring Cloud Open Service Broker 4.4.1 — Reference Guide, Service Instance Retrieval](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/#service-instance-retrieval)
- [ServiceInstanceService API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/service/ServiceInstanceService.html)
- [GetServiceInstanceRequest API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/model/instance/GetServiceInstanceRequest.html)
- [GetServiceInstanceResponse API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/model/instance/GetServiceInstanceResponse.html)
- [Open Service Broker API v2.16 Specification](https://github.com/openservicebrokerapi/servicebroker/blob/v2.16/spec.md)

The Java examples in this article follow the Spring Cloud Open Service Broker 4.4.1 model. When using another version, verify the request/response models and how the framework maps exceptions to HTTP statuses.
