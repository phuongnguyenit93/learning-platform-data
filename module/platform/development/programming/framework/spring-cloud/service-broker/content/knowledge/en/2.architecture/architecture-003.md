# OSB Controllers, Data Model, and Spring Boot Auto-Configuration

## 1. Architectural Picture

A service broker sits between the application deployment platform and resource provisioning systems. The platform sends requests according to a unified HTTP contract; the broker translates those requests into concrete operations on databases, Kubernetes clusters, account provisioning systems, secret management services, or other infrastructure. The broker is also responsible for publishing the services and service plans that the platform can offer to users.

The Open Service Broker API (OSB API) defines this exchange contract. Spring Cloud Open Service Broker provides Spring components for building a broker compliant with the OSB API contract without manually writing all HTTP routing, JSON conversion, and request/response structures. The application still needs to implement business logic: checking plan usage permissions, persisting state, creating real resources, generating connection details, and reclaiming resources when needed.

The main layers can be visualized as follows:

```mermaid
flowchart TB
    Platform[Cloud Foundry or OSB-compatible platform]
    HTTP[OSB HTTP API]
    Controllers[Spring Cloud Open Service Broker controllers]
    Services[CatalogService, ServiceInstanceService, ServiceInstanceBindingService]
    Domain[Business model and lifecycle rules]
    Persistence[(Broker database)]
    Infra[Resource provisioning infrastructure]
    Secrets[(Secret store)]

    Platform --> HTTP --> Controllers --> Services --> Domain
    Domain <--> Persistence
    Domain --> Infra
    Domain --> Secrets
```

The platform only needs to understand the OSB API contract. The broker can change how it stores data or how it creates resources behind the scenes without forcing the platform to know those implementation details, as long as the API behavior still conforms to the contract.

## 2. OSB API and Endpoint Groups

Standard endpoints reside under the `/v2` prefix. The most important endpoints belong to three groups: catalog, service instance, and service instance binding.

| Group | Typical endpoint | Meaning |
|---|---|---|
| Catalog | `GET /v2/catalog` | Publish the list of services and plans supported by the broker. |
| Provisioning | `PUT /v2/service_instances/{instance_id}` | Create a service instance according to the chosen service and plan. |
| Update | `PATCH /v2/service_instances/{instance_id}` | Change an instance's plan or configuration when the broker supports updates. |
| Deprovisioning | `DELETE /v2/service_instances/{instance_id}` | Reclaim the instance and associated resources. |
| Last operation | `GET /v2/service_instances/{instance_id}/last_operation` | Return the status of an asynchronous operation so the platform can keep tracking it. |
| Binding | `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Create a binding between an instance and an application or consumer. |
| Unbinding | `DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Delete the binding and revoke access details issued for that binding. |

`GET /v2/catalog` is usually called when the platform registers the broker or refreshes the catalog. The response describes service definitions and plans, not a list of existing instances. The remaining operations work with resources requested for creation or consumption by a consumer.

In a provisioning request, the platform sends identifying information such as `service_id`, `plan_id`, `organization_guid`, `space_guid`, along with `parameters` and `context` if present. The path contains `instance_id`, which is the identifier the platform uses throughout the instance lifecycle. The broker needs to store these identifiers to validate subsequent calls and associate requests with the right resource.

For binding, the path contains both `instance_id` and `binding_id`. The request body may contain `app_guid`, `bind_resource`, `parameters`, and `context`. A binding represents a specific consumer's permission to use an instance; it usually has a lifecycle independent of the instance. Therefore, deleting a binding does not mean deleting the service instance.

OSB API requests may carry an API version header, request identifier information, or originating identity information. The broker should preserve the request ID in logs and traces for traceability; only trust identity headers when they come from an authenticated platform or proxy. The `context` and `parameters` values are input data that must be validated according to business rules and should not be treated as trusted configuration.

### 2.1. Semantics of Lifecycle Operations

Provisioning creates an instance for a service and plan pair. Before creating the resource, the broker checks whether the service/plan exists, whether the plan is still offered, whether parameters are valid, and whether the consumer is authorized to request it. If the same `instance_id` is sent again due to a platform retry, the broker must recognize this as a duplicate call for the same operation. A second resource must not be created just because the request was resent.

Update modifies the configuration or plan of an existing instance. The broker must determine which fields are allowed to change, verify transition eligibility between the old and new plan, and retain pre- and post-update data when rollback is needed. Not every service or plan supports updates; the catalog must accurately advertise this capability.

Deprovisioning reclaims resources managed by the broker. This operation also needs to be idempotent: if the instance has already been reclaimed or the request is resent, the broker must return a consistent result instead of accidentally deleting another resource. Before deletion, the broker must check relationships with active bindings according to the service's policy.

Binding typically creates credentials or connection details with a narrow privilege scope for a consumer. Upon unbind, the broker revokes the corresponding credentials or access permissions. If the broker cannot revoke credentials immediately, the binding state must reflect that so the system can retry or reconcile.

## 3. What Are OSB Controllers Responsible For?

Controllers form the HTTP boundary layer of the broker. They accept the HTTP method, path, query parameters, headers, and JSON body; convert the data into request objects understood by the service layer; invoke the appropriate business logic; and convert outcomes or errors into OSB API responses.

Architecturally, controllers are typically split by responsibility:

- **Catalog controller** handles catalog read requests and returns the list of service definitions and plans.
- **Service instance controller** orchestrates create, update, delete, and last operation queries for instances.
- **Service instance binding controller** orchestrates creating and deleting bindings.

Specific class names may vary by library version, but the responsibility boundaries remain as above. When using Spring Cloud Open Service Broker, the application typically provides implementations of the service interfaces required by the framework; the framework wires them to the corresponding HTTP endpoints.

A typical request processing flow is as follows:

1. Spring Web receives the request and routes it to the appropriate controller.
2. The security layer authenticates the broker client and enforces access policies.
3. The framework converts JSON, path variables, query parameters, and headers into a request object; basic structure and constraints are validated.
4. The controller invokes the corresponding service interface.
5. The business layer checks rules, reads or writes state, and calls the resource provisioning system if necessary.
6. The result is converted into an OSB API response; business errors are mapped to appropriate error codes and HTTP status codes.

Controllers should not contain SQL statements, database creation logic, Kubernetes API calls, or plan authorization rules directly. If those parts live inside controllers, testing and changing infrastructure become difficult, and endpoint behavior becomes inconsistent. Let controllers handle protocol communication and keep business logic in the service/domain layer.

### 3.1. Distinguishing Protocol Errors from Business Errors

A malformed JSON request, missing required field, or invalid data type is an error at the API boundary. A non-existent service ID, a plan not belonging to the service, an instance already existing with a different configuration, or a consumer not authorized to use a plan is a business error. These two categories of errors must be distinguished so the platform receives meaningful responses and operators can pinpoint the root cause.

Do not return stack traces, SQL statements, tokens, or internal infrastructure details in responses. Internal logs may contain detailed error codes and request IDs, but credentials and secret data must still be stripped out.

## 4. Broker Data Model

The OSB API defines data structures exchanged with the platform. The broker application typically also needs its own persistence model to track state and link to actual resources. The two model groups are related, though they do not need to be the same classes or the same tables.

### 4.1. Catalog, Service Definition, and Plan

The catalog is the collection of service definitions published by the broker. Each service definition describes a type of service, typically including:

- `id`: stable identifier of the service within the broker.
- `name` and `description`: name and description displayed on the platform.
- `bindable`: indicates whether instances of the service support binding.
- `plans`: selectable plans for the service.
- `tags`, `metadata`, and other capability flags: provide categorization, display details, and capabilities supported by the broker.

A plan describes a specific configuration or service tier, such as capacity, connection count, performance tier, or storage policy. A plan usually has `id`, `name`, `description`, `free` information, and metadata. `service_id` and `plan_id` are identifiers used across lifecycle operations; therefore, they should not be changed arbitrarily after instances have been created using those identifiers.

The catalog should accurately reflect actual capabilities. If a service cannot be bound, do not advertise it as a bindable service. If the broker does not support update or retrieval, the corresponding capability flags must be set accurately. Advertising a feature that the implementation cannot fulfill will cause the platform to send requests the broker cannot satisfy.

### 4.2. Service Instance and Provisioning Request

An instance creation request is data arriving from the platform. Common fields include:

| Field | Role |
|---|---|
| `serviceInstanceId` | Instance identifier within the broker's scope. |
| `serviceDefinitionId` | Service selected by the consumer. |
| `planId` | Plan selected for the instance. |
| `organizationGuid`, `spaceGuid` | Platform organization/space context, if sent by the platform. |
| `parameters` | Service- or plan-specific parameters. |
| `context` | Context information provided by the platform. |

When persisting data, the broker usually needs an instance record with additional internal fields such as state, created/updated timestamps, active operation ID, downstream infrastructure resource identifier, configuration version, and sanitized error details. These internal fields serve operations and reconciliation; they do not necessarily get returned verbatim in OSB API responses.

A simple model might include:

```text
service_instance
  id                    -- instance_id from platform
  service_definition_id -- service_id
  plan_id
  organization_guid
  space_guid
  parameters            -- normalized configuration, stripping secrets if needed
  context
  state                 -- PROVISIONING, ACTIVE, UPDATING, DEPROVISIONING...
  platform_resource_id  -- resource identifier in target infrastructure
  created_at
  updated_at

broker_operation
  id
  instance_id
  operation_key
  operation_type        -- CREATE, UPDATE, DELETE
  state                 -- IN_PROGRESS, SUCCEEDED, FAILED
  description
  started_at
  completed_at

service_binding
  id                    -- binding_id from platform
  instance_id
  app_guid
  state
  credential_reference  -- reference to secret store
  created_at
  revoked_at
```

This is an illustrative model, not a mandatory OSB API schema. In a real implementation, add foreign keys, unique constraints, indexes, and appropriate retention policies. In particular, `instance_id` and `binding_id` must be protected by unique constraints within the scope managed by the broker.

### 4.3. Binding and Credentials

A binding links a service instance to a consumer. A bind response can return `credentials` along with specific fields such as route service details, syslog drain, or volume mounts depending on the service type and capabilities supported by the broker. For a database service, credentials may include hostname, port, database name, username, and password. For other services, it may be a URL, token, or connection configuration details.

Credentials should be generated separately per binding so that revoking one consumer does not disrupt other consumers. The broker should store secrets in a secret manager or dedicated encrypted store, while the business database stores only a reference. On unbind, the broker revokes the credentials in the target system and updates the binding state. Never log passwords, tokens, or full responses containing credentials.

### 4.4. Separating Request/Response from Storage Models

Requests/responses form the contract with the platform; entities or aggregates form the broker's internal model. Separating these two groups enables the broker to change its storage schema without accidentally altering the protocol. It also allows storing internal state, error codes, retry details, and resource references without exposing these fields via the API.

For example, a provisioning request might contain an input password inside `parameters`. The domain layer should normalize and validate that value, then store the secret according to security policy. When saving a request snapshot to support idempotency or audit, sensitive fields must be stripped or encrypted. Saving raw request JSON into logs or history tables can create an uncontrolled copy of credentials.

## 5. Spring Boot Auto-Configuration Connects the Components

Spring Boot auto-configuration provides baseline configuration automatically when the right dependencies are present on the classpath. With Spring Cloud Open Service Broker, the starter brings the necessary libraries into the application and Spring's configuration mechanism registers the framework components. The application focuses on providing the corresponding business beans instead of manually writing controllers for every OSB endpoint.

An application typically starts from `@SpringBootApplication`. This annotation enables Spring Boot component scanning and auto-configuration. When the Service Broker starter is added as a dependency, the library's auto-configurations can create the web components and wire them to the service beans provided by the application.

The initialization process can be described in the following steps:

1. Spring Boot builds the `ApplicationContext` and reads application configuration.
2. Auto-configurations of dependencies are evaluated based on classpath, properties, and bean conditions.
3. Matching framework components are registered, including the OSB API request-handling infrastructure.
4. Component scanning discovers business classes annotated with `@Service`, `@Component`, or configured via `@Bean`.
5. Dependency injection wires controllers/framework components to the service beans provided by the application.
6. The application is ready to accept requests once required dependencies and configurations are initialized successfully.

### 5.1. Service Interfaces at the Business Boundary

The primary interfaces represent the capabilities a broker must provide:

- `CatalogService`: returns the catalog containing service definitions and plans.
- `ServiceInstanceService`: handles the service instance lifecycle, including create, update, delete, and last operation queries per API capabilities.
- `ServiceInstanceBindingService`: handles creating and deleting bindings; binding retrieval capabilities can be implemented when advertised by the broker.

The framework receives these implementations via Spring dependency injection. A common organization is having one implementation annotated with `@Service` for each service interface, while repository layers and infrastructure adapters remain separate. This organization clarifies which parts belong to the OSB contract, which parts are business logic, and which parts communicate with external systems.

A condensed catalog example:

```java
@Service
public class BrokerCatalogService implements CatalogService {

    @Override
    public Mono<Catalog> getCatalog() {
        Plan basicPlan = Plan.builder()
                .id("basic")
                .name("Basic")
                .description("Basic plan")
                .free(false)
                .build();

        ServiceDefinition database = ServiceDefinition.builder()
                .id("managed-database")
                .name("Managed Database")
                .description("Managed database")
                .bindable(true)
                .plans(List.of(basicPlan))
                .build();

        return Mono.just(Catalog.builder()
                .serviceDefinitions(List.of(database))
                .build());
    }
}
```

This snippet illustrates how a catalog bean provides data to the framework. Imports are omitted to focus on structure. Return types and builders must be checked against the version of Spring Cloud Open Service Broker used by the project; do not copy an API signature from another version without verifying the actual dependencies.

For provisioning and binding, implementations typically coordinate repositories with infrastructure adapters. A create-instance flow may perform: validating the request, looking up a record by `instance_id`, determining whether the request is a valid retry, recording an operation, calling an adapter to create the resource, updating the instance, and returning a response. If the operation is long-running, the service returns an asynchronous acceptance result and saves the operation so the last operation endpoint can serve the latest status.

### 5.2. Auto-Configuration Does Not Replace Business Configuration

Auto-configuration supplies integration infrastructure; it does not decide which services or plans the broker offers, which users are authorized to provision, or where resources are created. Those decisions belong to the application.

The application still needs to configure the following parts:

- Catalog bean and services handling the instances/bindings supported by the broker.
- Repositories and datasources to persist instances, bindings, operations, and reconciliation metadata.
- Adapters connecting to target infrastructure, such as the Kubernetes API, database provider, or account management system.
- Security configuration for broker endpoints, platform authentication credentials, and secret management.
- Timeouts, retries, logging, tracing, and health checks appropriate for the runtime environment.

Do not create extra controllers that duplicate endpoints already provided by the framework. If you need to extend HTTP handling, check the extension points supported by the library version and replace beans only intentionally. Two controllers matching the same route can cause mapping conflicts or make behavior depend on initialization order.

### 5.3. Security at the Web Layer and Business Layer

Broker endpoints are typically intended only for platforms that have registered the broker. HTTPS must be used, along with client authentication supported by the platform—usually HTTP Basic Authentication in the OSB API. Credentials must be stored in a secret store or secure configuration system; never put them directly in source code or committed config files.

Framework auto-configuration does not mean the application's entire security policy is already configured. Configure Spring Security or an equivalent protection layer to restrict endpoints, authenticate requests, and enforce access rules. If the broker sits behind an API gateway or reverse proxy, trust only headers set by trusted proxies and prevent external clients from spoofing those headers.

Validate `parameters`, `context`, `service_id`, `plan_id`, `instance_id`, and `binding_id` at the business layer. Apply least privilege to credentials issued in bindings; encrypt sensitive data at rest; restrict access to logs and audits; and maintain credential rotation and revocation processes.

## 6. Asynchronous Processing and State Management

Creating databases, allocating IPs, standing up clusters, or configuring external resources can take longer than an HTTP request timeout. The OSB API supports an asynchronous model: the broker acknowledges acceptance of the operation, provides an operation identifier if needed, and the platform calls the last operation endpoint to track progress.

A typical asynchronous provisioning flow:

```mermaid
sequenceDiagram
    participant P as Platform
    participant C as OSB Controller
    participant S as Broker Service
    participant DB as Broker Database
    participant I as Infrastructure API

    P->>C: PUT /v2/service_instances/{id}
    C->>S: CreateServiceInstanceRequest
    S->>DB: Check idempotency, record instance and operation
    S-->>C: Accept processing + operation reference
    C-->>P: Async response per OSB API
    S->>I: Provision resource
    I-->>S: Result
    S->>DB: Update instance and operation
    loop Platform polling
        P->>C: GET .../last_operation
        C->>S: Read operation status
        S->>DB: Query latest status
        DB-->>S: IN_PROGRESS / SUCCEEDED / FAILED
        S-->>C: Last operation response
        C-->>P: Status per OSB API
    end
```

Internal states should be granular enough for operations, such as `PROVISIONING`, `ACTIVE`, `UPDATING`, `DEPROVISIONING`, `FAILED`, and `DELETE_FAILED`. Statuses returned by the last operation endpoint must be mapped to the values specified by the OSB API, typically `in progress`, `succeeded`, or `failed`. Do not return an arbitrary internal state if the protocol accepts only a standard set of values.

Each operation needs an operation type, related instance, stable identifier, state, start/end timestamps, and sanitized error description. When multiple operations target the same instance, the broker must serialize or lock appropriately to prevent create, update, and delete from running concurrently on one resource.

### 6.1. Idempotency and Retries

The platform may retry on timeouts or dropped connections, even when the broker has already completed the task but the response did not reach the client. Therefore, the broker must be designed for idempotency from the start.

- Use `instance_id` and `binding_id` as identifier keys per the contract; enforce unique constraints in the database.
- If a repeated request has the same identifier and equivalent meaningful content, return a result consistent with the recorded operation.
- If the same identifier has a conflicting service, plan, or parameters, return an appropriate conflict error; do not create a second resource.
- Record the operation before calling external systems so there is a recovery trail if the process stops mid-execution.
- When calling infrastructure APIs, pass an idempotency key if the provider supports it; otherwise, perform a lookup before creation or build a reconciliation mechanism.
- Retry only transient errors; use backoff and attempt limits to prevent cascading load.

Do not rely on a single process's memory to store operation state. When the application restarts or runs multiple replicas, every replica must be able to read the same state from a shared data store.

### 6.2. Transactions and Resource Reconciliation

A single database transaction cannot automatically span resource creation on an external system. If the database commits successfully but the infrastructure call fails, or the infrastructure creates the resource but the broker crashes before recording the outcome, the two systems can drift out of sync.

Risk can be reduced by saving the operation and desired state in the database first, then having a worker execute the task. When the worker finishes, it updates the result. If a message broker is used, the outbox pattern helps keep operation persistence and event publication consistent. A periodic reconciliation process can compare broker state with actual resources, detect orphaned resources or stuck operations, and route them into remediation workflows.

## 7. Integration with Deployment Platforms

### 7.1. Cloud Foundry

In the Cloud Foundry model, an administrator registers the broker with the platform using its endpoint address and credentials. Cloud Foundry calls the catalog to learn available services/plans, after which administrators can enable plans allowed for provisioning. When an application requests a service, the platform calls provisioning; when the application needs connection details, the platform calls binding. When the service is no longer needed, the platform calls unbind and deprovision according to the corresponding lifecycle.

The broker needs to store the GUIDs and context sent by Cloud Foundry to associate instances with the appropriate organization, space, or application. Do not infer these identifiers from display names because names can change or collide.

### 7.2. Kubernetes and OSB-Compatible Components

A broker can provide services to a Kubernetes environment through a platform component or integration layer that understands the OSB API. That component acts as the broker's client: reading the catalog, requesting instance creation, creating bindings, and delivering connection details to workloads via mechanisms supported by the platform.

Do not assume every Kubernetes installation includes an OSB API controller out of the box. Clearly identify which integration component is used, its version, how credentials are stored, and how bindings are represented in the cluster. For Kubernetes resources, the broker's adapter typically calls the Kubernetes API using a service account with least privilege; the broker must still validate namespace, tenant, and consumer permissions before creating or reclaiming resources.

## 8. Testing and Operations

Testing a broker should span from the HTTP contract down to business logic and infrastructure integration:

1. **Catalog test:** verify service IDs, plan IDs, bindable flags, and metadata are published accurately.
2. **Controller/API test:** send valid and invalid requests, verifying status codes, response bodies, headers, and error mapping.
3. **Idempotency test:** send repeated create, update, delete, and binding requests; verify no duplicate resources are created.
4. **Async test:** simulate in-progress, succeeded, failed, and retried operations; verify last operation reflects the latest status.
5. **Persistence test:** restart the application or run multiple replicas to verify state does not depend on local memory.
6. **Adapter test:** replace infrastructure APIs with mocks or test environments to test timeouts, transient errors, and indeterminate outcomes.
7. **Security test:** verify unauthenticated requests are rejected, secrets never appear in logs, and binding credentials can be revoked.

In production, monitor request counts per endpoint, error rates, processing durations, operations remaining `IN_PROGRESS` for too long, retry counts, infrastructure errors, and unrevoked bindings. Logs should include request IDs, access-controlled instance IDs or binding IDs, operation IDs, and error codes; never log secret contents.

Application health checks should distinguish process liveness from reachability of critical dependencies. A broker might still accept HTTP requests yet be unable to provision if its database or target infrastructure system is failing. Readiness probes and metrics should help operators detect such situations early.

## 9. Design Principles to Maintain

- Controllers handle only OSB API communication; business logic lives in the service/domain layer.
- The catalog is a commitment of broker capabilities, so publish only operations that the implementation actually supports.
- OSB requests/responses are separated from storage entities and internal state.
- Instances, bindings, and operations have stable identifiers, unique constraints, and durably persisted state.
- Create, update, delete, and binding operations must handle retries idempotently.
- Long-running tasks are managed using asynchronous operations and the last operation endpoint.
- External resources are managed via adapters; include retry, reconciliation, and recovery mechanisms when the two systems drift out of sync.
- Spring Boot auto-configuration wires the framework infrastructure; the application still must configure security, persistence, adapters, and business services.
- Credentials are scoped per binding, stored in a secret store, and revoked according to lifecycle rules.

When the relationships among controllers, service interfaces, data models, and auto-configuration are well understood, developers can trace a request from the platform to the actual resource, pinpoint where business rules belong, and design a broker resilient to retried requests or long-running infrastructure operations.
