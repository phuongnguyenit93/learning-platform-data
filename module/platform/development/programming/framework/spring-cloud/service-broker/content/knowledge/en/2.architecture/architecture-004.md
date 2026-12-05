# Roles and Relationships of CatalogService, ServiceInstanceService, and ServiceInstanceBindingService

In a service broker conforming to the Open Service Broker API (OSB API), the platform needs to know which services the broker offers, how to ask the broker to create resources, and how applications will receive access to those resources. Spring Cloud Open Service Broker separates these three groups of responsibilities into three interfaces: `CatalogService`, `ServiceInstanceService`, and `ServiceInstanceBindingService`.

These three interfaces are not three independent HTTP layers. They are business extension points invoked by the library's controllers and auto-configured components when receiving OSB requests. Each interface handles a distinct resource type and a different part of the service lifecycle:

| Interface | Question the interface answers | Managed objects |
|---|---|---|
| `CatalogService` | Which services and plans can the broker provide? | Catalog, service definitions, plans |
| `ServiceInstanceService` | How are provisioned services created, updated, queried, or deleted? | Service instances and instance operations |
| `ServiceInstanceBindingService` | How is a consumer granted permission to use an instance? | Bindings, credentials, and access permissions |

The running example throughout this article is a broker providing PostgreSQL. The catalog publishes the PostgreSQL service and plans; the service instance service creates a database according to the chosen plan; the binding service creates a dedicated account for the application and returns connection details. When the application stops using it, the broker revokes the binding first, and only then reclaims the database if the platform requests deleting the instance.

## 1. Position of the Three Interfaces in Broker Architecture

At the HTTP level, the platform calls standard OSB API endpoints. Spring Cloud Open Service Broker receives requests, converts the payload into Java request models, invokes the corresponding interface, and converts response models into HTTP responses.

```mermaid
flowchart LR
    P[Cloud platform\nCloud Foundry or Kubernetes]
    CC[CatalogController]
    IC[ServiceInstanceController]
    BC[ServiceInstanceBindingController]
    CS[CatalogService]
    IS[ServiceInstanceService]
    BS[ServiceInstanceBindingService]
    CAT[Catalog and Plan]
    PROV[Provisioning use case\nResource adapter]
    BIND[Binding use case\nCredential and permission adapter]
    DB[(State repository)]

    P -->|GET /v2/catalog| CC
    CC --> CS --> CAT
    P -->|PUT, DELETE /v2/service_instances/{id}| IC
    IC --> IS --> PROV
    P -->|PUT, DELETE /v2/service_instances/{instanceId}/service_bindings/{bindingId}| BC
    BC --> BS --> BIND
    PROV <--> DB
    BIND <--> DB
```

Controllers are responsible for receiving the protocol and routing requests. The three service interfaces are responsible for handling business logic. Downstream use cases or adapters execute operations against database management systems, resource provisioning systems, secret stores, or target platform APIs. This layering allows the same business logic to be invoked from the OSB API without forcing provisioning logic to depend directly on HTTP controllers.

Commonly used endpoints include:

| Endpoint | Interface invoked | Purpose |
|---|---|---|
| `GET /v2/catalog` | `CatalogService` | Fetch the list of services and plans |
| `PUT /v2/service_instances/{instanceId}` | `ServiceInstanceService` | Create or update an instance according to request contents |
| `GET /v2/service_instances/{instanceId}` | `ServiceInstanceService` | Retrieve an instance when `instancesRetrievable` is enabled |
| `DELETE /v2/service_instances/{instanceId}` | `ServiceInstanceService` | Reclaim an instance |
| `GET /v2/service_instances/{instanceId}/last_operation` | `ServiceInstanceService` | Query the status of an instance's asynchronous operation |
| `PUT /v2/service_instances/{instanceId}/service_bindings/{bindingId}` | `ServiceInstanceBindingService` | Create a binding |
| `GET /v2/service_instances/{instanceId}/service_bindings/{bindingId}` | `ServiceInstanceBindingService` | Retrieve a binding when `bindingsRetrievable` is enabled |
| `DELETE /v2/service_instances/{instanceId}/service_bindings/{bindingId}` | `ServiceInstanceBindingService` | Delete a binding |

Endpoints for querying instances or bindings are only used when the broker advertises the corresponding capability in the catalog and implements the required handling.

## 2. CatalogService: Publishing Services and Plans

`CatalogService` is the metadata source enabling the platform to discover what services the broker can provide. This interface does not create databases, containers, accounts, or any actual resources. It describes the options that the platform can display to users and send back in provisioning requests.

In Spring Cloud Open Service Broker's reactive API, the two core methods are:

```java
Mono<Catalog> getCatalog();

Mono<ServiceDefinition> getServiceDefinition(String serviceId);
```

`getCatalog()` returns the entire catalog. `getServiceDefinition(serviceId)` looks up a service definition by ID, typically used when the library needs to resolve metadata for the service referenced in a request. If the catalog is static, the application can also provide a `Catalog` bean; the library includes a `BeanCatalogService` implementation to serve that catalog. When metadata must be retrieved from dynamic configuration or external data sources, a custom `CatalogService` can be implemented.

### 2.1. Catalog, ServiceDefinition, and Plan

A catalog is a collection of service definitions. One service definition describes one type of service, such as `postgresql`. Each service definition can have multiple plans, such as `dev`, `standard`, and `production`.

- **ServiceDefinition** identifies the service with a stable ID, display name, description, and service capabilities.
- **Plan** identifies a specific provisioning configuration, such as storage capacity, maximum connections, backup tier, or performance class.
- **Schemas and metadata** can describe the parameters the platform allows users to pass when creating or updating an instance.

Some important capabilities declared on a service definition:

| Capability | Meaning for the broker |
|---|---|
| `bindable` | Allows the platform to create bindings so consumers can use the instance |
| `planUpdateable` | Allows the platform to request changing an instance's plan |
| `instancesRetrievable` | Allows the platform to retrieve instance details |
| `bindingsRetrievable` | Allows the platform to retrieve binding details |

Advertise a capability only when the broker truly supports the corresponding behavior. For example, if `planUpdateable(true)` is set, the `ServiceInstanceService` implementation must handle plan update requests. If `bindingsRetrievable(true)` is set, the broker must maintain enough data to answer binding retrieval queries.

### 2.2. Example CatalogService Implementation

The example below publishes a PostgreSQL service with one standard plan:

```java
@Service
public class ExampleCatalogService implements CatalogService {

    @Override
    public Mono<Catalog> getCatalog() {
        Plan standardPlan = Plan.builder()
                .id("postgresql-standard")
                .name("standard")
                .description("PostgreSQL instance for standard workloads")
                .free(false)
                .build();

        ServiceDefinition postgres = ServiceDefinition.builder()
                .id("postgresql")
                .name("PostgreSQL")
                .description("Managed PostgreSQL database")
                .bindable(true)
                .planUpdateable(true)
                .instancesRetrievable(true)
                .bindingsRetrievable(true)
                .plans(standardPlan)
                .build();

        return Mono.just(Catalog.builder()
                .serviceDefinitions(postgres)
                .build());
    }

    @Override
    public Mono<ServiceDefinition> getServiceDefinition(String serviceId) {
        if (!"postgresql".equals(serviceId)) {
            return Mono.empty();
        }

        return getCatalog()
                .map(catalog -> catalog.getServiceDefinitions().get(0));
    }
}
```

This is an illustrative example for a small catalog with one service and one plan. In a real system, do not rely on the first element's index when the catalog contains multiple services. Metadata can be stored in configuration or a repository and looked up by ID. Service and plan IDs must remain stable because the platform uses these IDs to reference existing instances. Changing display names typically has far less impact than changing IDs.

The catalog is also a behavioral commitment. If the broker discontinues support for a plan, a compatibility policy is needed for instances already created from that plan; do not arbitrarily delete metadata such that existing instances can no longer be recognized.

## 3. ServiceInstanceService: Managing Resource Lifecycles

`ServiceInstanceService` handles requests related to provisioning, updating, and reclaiming service instances. A service instance is a specific service resource that the platform has asked the broker to create, such as a dedicated PostgreSQL database for a team or application.

The main methods of the interface include:

```java
Mono<CreateServiceInstanceResponse> createServiceInstance(
        CreateServiceInstanceRequest request);

Mono<UpdateServiceInstanceResponse> updateServiceInstance(
        UpdateServiceInstanceRequest request);

Mono<DeleteServiceInstanceResponse> deleteServiceInstance(
        DeleteServiceInstanceRequest request);

Mono<GetServiceInstanceResponse> getServiceInstance(
        GetServiceInstanceRequest request);

Mono<GetLastServiceOperationResponse> getLastOperation(
        GetLastServiceOperationRequest request);
```

In API 4.4.1, creating and deleting instances are the core operations; several methods such as updating, retrieving instances, and polling operations have default implementations. The broker must override the corresponding methods when it advertises capabilities or supports asynchronous processing.

### 3.1. Creating an Instance

When the platform requests creating an instance, the request contains fields such as `serviceInstanceId`, `serviceDefinitionId`, `planId`, `parameters`, `context`, and whether the platform accepts asynchronous processing. `serviceInstanceId` is assigned by the platform and used as the key for the broker to link the instance to the actual resource.

An instance creation flow typically consists of the following steps:

1. Verify that the service ID and plan ID exist in the catalog.
2. Validate parameters against the schema and plan business rules.
3. Check whether the instance ID already exists or has another operation currently running.
4. Record the request and initial state in the repository.
5. Call the adapter to create the resource in the target system.
6. Save the provider's resource ID, necessary configuration, and final state.
7. Return a response appropriate for synchronous or asynchronous results.

Do not rely solely on the instance ID to call the provider while ignoring internal state. The broker needs to store the relationship between the platform-supplied ID and the resource ID returned by the provider. That relationship enables updating, querying, and deleting the right resource later.

### 3.2. Updating an Instance

`updateServiceInstance()` is used when the platform requests changing an instance's configuration or plan. The request may contain the new plan, new parameters, and `previousValues` describing the state before the update.

The broker needs to compare the current state with the new request, determine which changes are supported, and apply the update according to the provider's policies. Not all changes can be applied directly. For example, increasing capacity may be supported in place, while changing a resource type may require creating a replacement resource and migrating data.

Advertise `planUpdateable(true)` only when the broker can handle the committed update cases. When an update fails, the broker must clearly indicate in the operation status response whether the instance remains usable and whether retrying is safe.

### 3.3. Deleting an Instance

`deleteServiceInstance()` reclaims the resource created during provisioning. The broker looks up the instance record, identifies the corresponding provider resource, invokes the deprovision operation, and updates the state. Sufficient data must be retained to handle retries if the provider is temporarily unresponsive.

An instance can have multiple bindings. Because bindings usually represent consumer accounts or access permissions, the broker should revoke any remaining bindings before deleting the underlying resource. If bindings still exist, deleting the instance can disconnect running applications or leave unmanaged accounts behind.

### 3.4. Retrieving Instances and Operation Status

`getServiceInstance()` returns instance details when the service definition advertises `instancesRetrievable(true)`. Returned data is built from the broker's stored state and should not depend entirely on calling back to the provider, since the provider might be experiencing an outage.

`getLastOperation()` serves asynchronous instance operations. When the broker returns a response indicating an operation is in progress, the platform may call the last operation endpoint multiple times. The broker must read the persisted operation state and return `IN_PROGRESS`, `SUCCEEDED`, or `FAILED` matching actual progress.

### 3.5. Business Implementation Structure

The implementation should orchestrate use cases and adapters instead of cramming all provider logic into the service class:

```java
@Service
public class ExampleServiceInstanceService implements ServiceInstanceService {

    private final InstanceProvisioningUseCase provisioning;
    public ExampleServiceInstanceService(
            InstanceProvisioningUseCase provisioning) {
        this.provisioning = provisioning;
    }

    @Override
    public Mono<CreateServiceInstanceResponse> createServiceInstance(
            CreateServiceInstanceRequest request) {
        // Validate plan, idempotency key, and current state.
        // Use case executes provisioning and returns the corresponding OSB response.
        return provisioning.create(request);
    }

    @Override
    public Mono<DeleteServiceInstanceResponse> deleteServiceInstance(
            DeleteServiceInstanceRequest request) {
        // Verify instance, handle any remaining bindings,
        // deprovision resource and update state.
        return provisioning.delete(request);
    }
}
```

Types like `InstanceProvisioningUseCase` and repositories in the example are application-defined business components. They are not built-in interfaces of Spring Cloud Open Service Broker. The goal is to keep the service interface focused on translating OSB requests into use cases and translating use case outcomes into OSB responses.

## 4. ServiceInstanceBindingService: Granting Access to Consumers

A service instance represents a provisioned resource. However, an application consuming the resource usually needs dedicated connection details or access permissions. A binding represents the relationship between a consumer and a service instance.

For example, the PostgreSQL database already exists, but the `orders-api` application still needs a username and password to connect. `ServiceInstanceBindingService` creates the appropriate account or access permissions, stores the binding state, and returns credentials to the platform.

Key methods include:

```java
Mono<CreateServiceInstanceBindingResponse> createServiceInstanceBinding(
        CreateServiceInstanceBindingRequest request);

Mono<DeleteServiceInstanceBindingResponse> deleteServiceInstanceBinding(
        DeleteServiceInstanceBindingRequest request);

Mono<GetServiceInstanceBindingResponse> getServiceInstanceBinding(
        GetServiceInstanceBindingRequest request);

Mono<GetLastServiceBindingOperationResponse> getLastOperation(
        GetLastServiceBindingOperationRequest request);
```

Methods in this interface have default implementations. The broker implements binding creation and deletion when advertising a service as bindable. If `bindingsRetrievable(true)` is enabled, the broker must implement binding retrieval. If binding operations can run asynchronously, the broker must provide a dedicated last operation status for bindings.

### 4.1. Creating a Binding

A binding creation request specifies at least the service instance and binding ID; depending on the binding type, the request also contains consumer information such as application GUID or additional parameters. A binding creation flow should:

1. Confirm that the service instance exists and is in a state that allows binding.
2. Check the binding ID and determine whether the request is a retry of a previous creation attempt.
3. Create an account, token, ACL, or access permissions with an appropriate scope for the consumer.
4. Save the binding, associate it with the instance, and store a reference to a secure secret.
5. Return the credentials or connection details needed by the consumer.

OSB supports app bindings and route bindings. App bindings typically provide credentials, log drains, or volume services to applications. Route bindings provide route information for the platform to route requests. The response type must match the binding type supported by the broker.

For example, an app binding response may contain a URI, username, and password:

```java
CreateServiceInstanceAppBindingResponse.builder()
        .credentials("uri", databaseUri)
        .credentials("username", username)
        .credentials("password", password)
        .bindingExisted(false)
        .build();
```

Credentials are sensitive data. Do not write passwords or tokens to logs, do not include them in exception messages, and do not store them in plaintext in business tables. Secrets can be stored in a secret manager with only a secret reference saved in the binding record. The response should return only the information the consumer is permitted to receive.

### 4.2. Deleting a Binding

`deleteServiceInstanceBinding()` revokes the exact access permissions created by that binding. For instance, the broker deletes the application-specific PostgreSQL user, revokes a token, or removes an ACL. This operation does not delete the underlying database because the database belongs to the service instance's lifecycle.

If the provider has already revoked access permissions but the broker has not updated its state due to a network error, the next retry must recognize the previous outcome. Designing the revoke operation to be idempotent prevents errors when deleting a binding that was already revoked.

### 4.3. Retrieving Bindings and Operation Status

`getServiceInstanceBinding()` returns binding details when the catalog advertises `bindingsRetrievable(true)`. The broker needs to persist data to identify the consumer, binding type, and returnable connection details. If previously generated credentials must be returned, the broker must have a secure storage or regeneration mechanism.

`getLastOperation()` on `ServiceInstanceBindingService` tracks only binding creation or deletion operations. This is a different method from `ServiceInstanceService.getLastOperation()`, even though both share the same name. They accept different request models, return different response models, and reflect two distinct resource types.

## 5. Data Relationship Between Instances and Bindings

The common relationship is that one service instance can have zero, one, or many bindings:

```mermaid
erDiagram
    SERVICE_INSTANCE ||--o{ SERVICE_INSTANCE_BINDING : owns
    SERVICE_INSTANCE ||--o{ INSTANCE_OPERATION : tracks
    SERVICE_INSTANCE_BINDING ||--o{ BINDING_OPERATION : tracks

    SERVICE_INSTANCE {
        string service_instance_id PK
        string service_definition_id
        string plan_id
        string provider_resource_id
        string state
    }
    SERVICE_INSTANCE_BINDING {
        string binding_id PK
        string service_instance_id FK
        string consumer_id
        string binding_type
        string secret_reference
        string state
    }
    INSTANCE_OPERATION {
        string operation_id PK
        string service_instance_id FK
        string operation_type
        string state
    }
    BINDING_OPERATION {
        string operation_id PK
        string binding_id FK
        string operation_type
        string state
    }
```

The model above is a suggestion for the broker's repositories, not a mandatory schema generated by the library. At a minimum, the broker needs to store the platform-supplied ID, the provider-side resource ID, the selected service/plan, and operation status. Bindings must reference the instance to ensure no binding is created for a non-existent resource.

The three interfaces may share repositories or use cases, but data ownership should never be blurred:

| Data | Primary responsible business component |
|---|---|
| List of services, plans, and capabilities | Catalog provider / `CatalogService` |
| Instance ID, active plan, provider resource ID, and instance state | Instance repository / `ServiceInstanceService` |
| Consumer, binding ID, binding type, secret reference, and binding state | Binding repository / `ServiceInstanceBindingService` |
| Provision, update, deprovision status | Instance operation repository |
| Binding creation and revocation status | Binding operation repository |

`CatalogService` typically reads metadata from configuration or a catalog repository. The other two services work with data that changes over time and must be persisted durably. Keeping instances and bindings solely in one process's memory causes state loss on broker restarts and is unsuitable for multi-replica deployments.

## 6. Coordination Flow from Catalog to Resource Reclamation

```mermaid
sequenceDiagram
    autonumber
    participant Platform as Cloud platform
    participant Catalog as CatalogService
    participant Instance as ServiceInstanceService
    participant Binding as ServiceInstanceBindingService
    participant Provider as Resource provider
    participant Store as Broker repository

    Platform->>Catalog: GET /v2/catalog
    Catalog-->>Platform: ServiceDefinition and Plan
    Platform->>Instance: Create service instance
    Instance->>Store: Validate ID and write PROVISIONING
    Instance->>Provider: Provision resource
    Provider-->>Instance: Provider resource ID
    Instance->>Store: Save resource ID, transition to ACTIVE
    Instance-->>Platform: Create response
    Platform->>Binding: Create binding
    Binding->>Store: Confirm instance is ACTIVE
    Binding->>Provider: Create user or access permissions
    Provider-->>Binding: Credentials or secret reference
    Binding->>Store: Save binding ACTIVE
    Binding-->>Platform: Binding response and credentials
    Platform->>Binding: Delete binding
    Binding->>Provider: Revoke access permissions
    Binding->>Store: Transition binding to DELETED
    Binding-->>Platform: Delete binding response
    Platform->>Instance: Delete service instance
    Instance->>Provider: Deprovision resource
    Instance->>Store: Transition instance to DELETED
    Instance-->>Platform: Delete instance response
```

The sequence shows that bindings depend on instances. The catalog does not participate directly in provisioning or generating credentials once the platform has selected a service and plan. Conversely, the service instance service relies on catalog metadata to validate the request's service ID, plan ID, and capabilities.

## 7. State Handling, Asynchrony, and Idempotency

Provisioning databases, deploying workloads, or configuring resources on Kubernetes can take considerable time. The broker needs to distinguish completed operations from newly accepted ones.

A simple state machine for an instance might be:

```text
NEW -> PROVISIONING -> ACTIVE
          |              |
          v              v
        FAILED         UPDATING -> ACTIVE
                          |
                          v
                        FAILED

ACTIVE -> DELETING -> DELETED
             |
             v
           FAILED
```

Bindings have their own lifecycle, such as `CREATING -> ACTIVE -> DELETING -> DELETED`. Do not share a single status column between an instance and a binding because the two operations can occur at different times.

### 7.1. Distinguishing Reactive Return Types from Asynchronous OSB Operations

Spring Cloud Open Service Broker methods return `Mono<T>`. `Mono` represents a reactive result that may emit later; returning a `Mono` by itself does not mean the platform received an asynchronous operation.

For an asynchronous OSB operation, the broker must check whether the request permits asynchronous processing, accept the operation, persist state, and return a response indicating work is still in progress. The platform then calls `getLastOperation()` on the corresponding interface to poll progress. When the work finishes, the broker returns a succeeded or failed status.

Therefore, the broker must persist the operation before dispatching background work. Merely sending a message to a queue and losing track of the operation prevents platform polling requests from receiving reliable status.

### 7.2. Idempotency and Duplicate Request Handling

The platform may resend requests upon timeouts or connection drops. The broker must handle repeated requests by ID and content:

- Same instance ID and same request semantics: recognize as a retry and return a result matching the existing resource or running operation.
- Same instance ID but conflicting service, plan, or parameters: reject with an appropriate conflict error rather than creating another resource.
- Same binding ID and same consumer/parameters: return the existing binding result per OSB rules.
- Same binding ID but different request: report a conflict; do not overwrite the previous consumer's credentials or permissions.

Unique constraints can be placed on `service_instance_id` and the `(service_instance_id, binding_id)` pair, alongside storing a request fingerprint, operation ID, and status. If the broker serves multiple platform instances, include `platform_instance_id` in the unique key scope to prevent collisions across platforms. Checking and writing data must be atomic so two concurrent requests do not both create a resource.

### 7.3. Synchronizing State with the Provider

The broker and the provider are two separate systems. A provision command may succeed at the provider, yet the response may be lost before the broker records it. Consequently, operation records, controlled retries, and reconciliation mechanisms are needed. Do not mark an instance `ACTIVE` until there is evidence the resource is ready. When deleting, transition to `DELETED` only after the provider confirms or the broker applies a clear rule for resources that no longer exist.

## 8. Cloud Foundry, Kubernetes Integration, and Security

The three interfaces describe business logic at the OSB level. Communication with specific platforms or providers should live inside adapters.

- For Cloud Foundry, the request context may carry organization, space, and application details. The broker uses that information to identify the tenant, ownership, and binding consumer.
- For Kubernetes, the context may contain cluster, namespace, or workload information. An adapter can create resources, Secrets, ServiceAccounts, or RBAC according to the broker's plans and policies.
- If the broker supports multiple platforms, use cases should receive a normalized context model and invoke the appropriate adapter. Avoid letting business logic depend directly on header names or HTTP structures of a single platform.

Context sent by the platform must still be authenticated and scope-checked. Do not treat fields like namespace, application ID, or tenant ID as proof of access permission merely because they appear in the request. The broker must authenticate the calling platform, verify resource permissions, and scope credentials per consumer.

Some important security principles:

1. Protect broker endpoints with an authentication mechanism supported by the platform; allow only trusted platforms to call management operations.
2. Issue separate credentials per binding when the service model permits, limiting permissions to the consumer's needs.
3. Store secrets in a secret manager or encrypted store; business repositories should store only references when possible.
4. Never write credentials, tokens, or sensitive data in logs, tracing tags, or error messages.
5. Revoke credentials and access permissions when a binding is deleted; revoke bindings before deprovisioning an instance.
6. Validate parameters and context on the broker side, even when the platform has already validated schemas from the catalog.

## 9. End-to-End Example: PostgreSQL Broker

Suppose a platform requests creating a PostgreSQL database on the `postgresql-standard` plan for the `orders-api` application.

1. The platform calls `CatalogService` and receives the `postgresql` service, the `postgresql-standard` plan, and the `bindable=true` capability.
2. The platform sends an instance creation request with a `serviceInstanceId`. `ServiceInstanceService` validates the plan, parameters, and ID, then calls the adapter to create the database.
3. The broker saves the provider resource ID, plan, state, and required instance metadata.
4. The platform requests a binding for `orders-api`. `ServiceInstanceBindingService` confirms the instance is `ACTIVE`, creates a dedicated database user, and stores a secret reference.
5. The broker returns the URI, username, and password to the platform to supply to the application.
6. When the application no longer needs the database, the platform requests deleting the binding. The broker revokes the database user and updates the binding to `DELETED`.
7. When the platform requests deleting the instance, `ServiceInstanceService` deprovisions the database and updates the instance state.

If the database creation step takes a long time, `ServiceInstanceService` returns an asynchronous response and provides status via `ServiceInstanceService.getLastOperation()`. If creating the user for a binding also takes a long time, that status is tracked separately via `ServiceInstanceBindingService.getLastOperation()`. The two operation flows must not share repositories or IDs carelessly without clear categorization.

## 10. Common Design Pitfalls

| Improper approach | Consequence | How to handle it |
|---|---|---|
| Creating resources inside `getCatalog()` | Every time the platform reads the catalog, side effects can occur | Catalog only returns metadata; provisioning belongs in `ServiceInstanceService` |
| Embedding credentials into the instance record | Cannot manage separate permissions per consumer | Store bindings independently and link by instance ID |
| Deleting the database when one binding is deleted | Other applications using the instance are disrupted | The binding service revokes only that binding's permissions |
| Allowing plan updates without implementing update | Platform sends requests the broker cannot handle | Advertise only supported capabilities |
| Returning asynchronous without persisting operation | Platform polling cannot get accurate progress | Persist operations durably and implement last operation |
| Treating `Mono` as proof an operation is asynchronous | Protocol and state mismatch with the platform | Distinguish reactive pipelines from OSB `async` responses |
| Not handling duplicate requests | Can create duplicate resources or credentials | Use IDs, request fingerprints, unique constraints, and operation state |
| Storing passwords directly in logs or plain tables | Leaks access credentials | Use a secret manager, encryption, and log filtering |

## 11. Implementation Checklist

- [ ] Catalog has stable service IDs and plan IDs, accurately describing actual capabilities.
- [ ] Capabilities `bindable`, `planUpdateable`, `instancesRetrievable`, and `bindingsRetrievable` accurately reflect the implementation.
- [ ] `ServiceInstanceService` persists the relationship between the platform's instance ID and the provider's resource ID.
- [ ] Create, update, and delete handle duplicate requests, provider errors, and in-progress operations.
- [ ] Instance `getLastOperation()` returns status from a persistent operation store when asynchronous operations exist.
- [ ] `ServiceInstanceBindingService` manages bindings separately, grants permissions per consumer, and revokes the right permissions on unbind.
- [ ] Binding retrieval and binding last operation are implemented if required by the catalog or asynchronous handling.
- [ ] Credentials are not logged and are stored securely.
- [ ] Deprovision checks and handles remaining bindings.
- [ ] Cloud Foundry, Kubernetes, or other provider adapters are decoupled from core business logic.

## 12. References

- [Spring Cloud Open Service Broker 4.4.1 — Reference Guide](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/)
- [CatalogService — API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/service/CatalogService.html)
- [ServiceInstanceService — API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/service/ServiceInstanceService.html)
- [ServiceInstanceBindingService — API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/service/ServiceInstanceBindingService.html)
- [Open Service Broker API specification](https://github.com/openservicebrokerapi/servicebroker/blob/v2.16/spec.md)

The Java signatures and reactive examples in this article reference the Spring Cloud Open Service Broker 4.4.1 API. When implementing, use a library version compatible with your project's Spring Boot and Spring Cloud BOM.
