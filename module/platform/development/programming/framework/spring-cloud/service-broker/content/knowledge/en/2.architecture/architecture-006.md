# Separating Infrastructure Adapters from the Open Service Broker Contract

A service broker sits between the application deployment platform and the system that actually creates the service. The platform sends requests according to the **Open Service Broker API (OSB API)** to inspect the catalog, provision service instances, create bindings, update, or reclaim resources. The broker accepts that contract, orchestrates business logic, and calls infrastructure systems such as Kubernetes, databases, storage systems, or cloud services.

These two sides change at different cadences. The OSB contract must remain stable so Cloud Foundry, Kubernetes, or a compatible platform can communicate with the broker. The downstream infrastructure, on the other hand, can change across providers, deployment models, access permissions, and operational tools. If an OSB controller calls the Kubernetes Java Client or a cloud provider's SDK directly, infrastructure details leak into the protocol, business state, and even how testing works.

Therefore, the architecture should keep the OSB contract at the communication boundary and place a business port in the middle. Infrastructure adapters implement that port, taking responsibility for translating business requests into concrete operations on each system. When swapping backends, the broker only needs to replace or add an adapter; the platform calling the broker continues using the same contract.

## 1. Two Contracts That Must Be Separated

### The Open Service Broker Contract

The OSB API specifies how a platform talks to a service broker. This contract includes HTTP paths and methods, request/response structures, status codes, service, plan, instance, and binding identifiers, and rules for synchronous or asynchronous operations.

Commonly encountered operation groups include:

| Operation group | Meaning at the OSB boundary | Outcome the broker must represent |
|---|---|---|
| Catalog | Publish available services and plans | List of services, plans, metadata, and supported capabilities |
| Provision | Create a service instance | Created instance or a running operation |
| Last operation | Poll progress of an asynchronous operation | In progress, succeeded, or failed status |
| Update | Change an instance's configuration or plan | New state or an update operation |
| Deprovision | Reclaim an instance | Reclamation confirmation or a running operation |
| Bind | Supply details for an application to use an instance | Binding ID and connection details/credentials |
| Unbind | Revoke a binding's usage permissions | Confirmation that the binding has been revoked |

This is the outward-facing contract toward the platform. It should not contain Kubernetes class names, AWS SDK request structures, internal table names, or details of how a provider stores secrets.

### The Infrastructure Contract

The infrastructure contract is the interface that broker business logic uses to request a capability, such as provisioning a database, creating an account, granting access, storing a secret, or deleting a resource. This interface is expressed in the broker's business language, not in OSB DTOs and not in any provider's proprietary API.

For example, business logic may request `provisionDatabase` with capacity, version, and deployment region. A Kubernetes adapter translates that request into manifests or Kubernetes API calls; an adapter for a managed database service translates it into the corresponding provider request. Both adapters return results in a model understood by the broker, such as a resource ID, internal endpoint, secret reference, and operation status.

This boundary creates three clear responsibilities:

1. **OSB adapter** understands the protocol and translates OSB requests/responses into application commands or outcomes.
2. **Application service** enforces business rules, validates state, manages idempotency, and orchestrates steps in the service lifecycle.
3. **Infrastructure adapter** communicates with external systems, translates the business model into concrete APIs or resources, and normalizes returned errors.

## 2. Overall Architecture

```mermaid
flowchart LR
    P[Cloud Foundry / Kubernetes / Platform] -->|HTTP per OSB API| C[Spring Cloud OSB Controller]
    C --> H[OSB Service Handler]
    H --> A[Application Service]
    A --> S[(Broker State Store)]
    A --> Q[Infrastructure Ports]
    Q --> K[Kubernetes Adapter]
    Q --> D[Managed Database Adapter]
    Q --> X[Cloud Provider Adapter]
    K --> KI[(Kubernetes API)]
    D --> DB[(Database Service API)]
    X --> XI[(Cloud Provider API)]
    A --> O[Operation Worker / Reconciler]
    O --> Q
    O --> S
    H -->|OSB response| C
    C -->|HTTP response| P
```

The flow from left to right illustrates the communication boundary: the platform knows only the OSB API; the application service knows only the business ports; only the adapters know how to invoke concrete systems. For long-running operations, the application service persists state and creates an operation for a worker to process. The worker uses the same infrastructure ports, ensuring synchronous and asynchronous flows do not have to implement two separate sets of provisioning logic.

The diagram is a model of responsibilities; each box does not have to be a separate process or microservice. In a small broker, the controller, application service, and adapters may live inside the same Spring Boot application while still remaining separated by packages, interfaces, and one-way dependencies.

## 3. Roles of Components in Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides protocol integration and extension points for applications to implement broker behavior. Interfaces such as `CatalogService`, `ServiceInstanceService`, and `ServiceInstanceBindingService` are key connection points between the framework and application logic.

| Component | Responsibility it should take on | What it should avoid |
|---|---|---|
| Framework-provided OSB controller | Accept OSB requests, handle protocol routing, and return framework responses | Calling infrastructure SDKs directly |
| `CatalogService` | Publish the catalog and plans the broker actually supports | Creating resources or querying backends per catalog request unnecessarily |
| `ServiceInstanceService` | Forward create, read, update, delete instance and operation status queries to application services | Containing Kubernetes-specific or cloud-provider logic |
| `ServiceInstanceBindingService` | Forward create, read, delete binding requests to application services | Creating secrets directly via a specific backend's SDK |
| Application service | Enforce rules, orchestrate lifecycle, persist state, and apply idempotency | Depending on infrastructure SDK request types |
| Infrastructure adapter | Call infrastructure APIs, map data, and normalize errors | Constructing OSB HTTP responses directly |
| State repository | Store instances, bindings, operations, and resource references | Acting as a substitute for provider APIs |

Framework interface names may vary across library versions; when implementing, verify against the exact version of Spring Cloud Open Service Broker in use. The architectural principle remains unchanged: the OSB handler is an adapter on the protocol side, while the infrastructure adapter sits on the resource side.

## 4. Designing Business Ports and Adapters

A business port should describe what the broker needs to do, not how a backend accomplishes it. Ports can be split by capability group so each adapter has a small scope and is easy to test.

The example below uses Reactor-style code suitable for a Spring Cloud Open Service Broker application with reactive flows. The data types are hypothetical internal models, not standard OSB request/response types.

```java
public interface InstanceProvisioner {
    Mono<ProvisioningReceipt> provision(ProvisioningCommand command);

    Mono<ProvisioningReceipt> update(UpdateCommand command);

    Mono<DeprovisioningReceipt> deprovision(DeprovisioningCommand command);
}

public interface BindingProvisioner {
    Mono<BindingReceipt> bind(BindingCommand command);

    Mono<Void> unbind(UnbindingCommand command);
}

public record ProvisioningCommand(
        String instanceId,
        String serviceId,
        String planId,
        String tenantId,
        Map<String, Object> parameters) {}

public record ProvisioningReceipt(
        String infrastructureResourceId,
        String operationId,
        OperationState state) {}
```

`InstanceProvisioner` is the port that the application service depends on. An adapter implementing this port might use the Kubernetes API, a managed database service, or an internal API. The `ProvisioningReceipt` model holds only the data business logic needs to continue processing; it does not expose `V1PersistentVolumeClaim`, `CreateDatabaseRequest`, or SDK-specific data types.

Example implementation structure:

```text
broker
├── osb
│   ├── catalog
│   ├── instance
│   └── binding
├── application
│   ├── provision
│   ├── update
│   ├── deprovision
│   └── operation
├── domain
│   ├── model
│   └── port
└── infrastructure
    ├── persistence
    ├── kubernetes
    ├── manageddatabase
    └── secrets
```

This package layout is a reference structure. What must be preserved is that dependencies point inward: OSB handlers and infrastructure adapters depend on models and ports owned by the application; application services never import classes from a Kubernetes client or provider SDK.

## 5. Mapping OSB Requests Through the Business Model

OSB requests are data arriving from the platform. Before forwarding to an infrastructure adapter, the broker must validate and normalize that data into an internal command.

For example, a provision request may contain `service_id`, `plan_id`, `organization_guid`, `space_guid`, `parameters`, and `context`. The OSB handler should not pass the raw framework request straight to a Kubernetes adapter. Instead, the application service performs these steps:

1. Verify that the service and plan exist in the catalog, and confirm the plan is permitted in the current environment.
2. Check caller permissions and tenant constraints; do not treat identifier fields in the request as proof of authentication.
3. Normalize platform context into an internal value object, retaining details needed for resource partitioning or auditing.
4. Validate `parameters` against a schema and allowlist, applying defaults and resource limits.
5. Construct an internal command and invoke the infrastructure port.

The adapter receives the validated command and translates it into backend-specific operations. Once a result arrives, the application service persists state and produces a business outcome. The OSB handler maps that outcome into a contract-compliant response.

The return path must also be separated. The adapter may return a resource ID, endpoint, and secret reference. The application service decides which data is stored and which data is allowed to be exposed. The OSB handler emits only fields permitted by the contract, such as binding details needed for the application to connect. Never return internal objects, operational metadata, or unrelated credentials.

## 6. Maintaining State Consistency and Asynchronous Processing

OSB can require an operation to be processed asynchronously when provisioning or reclamation takes a long time. Two concepts must be distinguished:

- `Mono` represents an asynchronous result in the reactive programming model; it does not automatically mean an OSB operation is an asynchronous operation.
- An OSB asynchronous operation is a business workflow that can continue after the initial HTTP request ends. The broker returns an accepted response and the platform polls progress via the last operation endpoint according to the contract.

An asynchronous provisioning flow may unfold as follows:

```mermaid
sequenceDiagram
    participant Platform as Platform
    participant OSB as OSB Handler
    participant App as Application Service
    participant DB as State Store
    participant Worker as Operation Worker
    participant Adapter as Infrastructure Adapter

    Platform->>OSB: POST /v2/service_instances/{id}
    OSB->>App: Provision command
    App->>DB: Save instance=PROVISIONING and operation
    App-->>OSB: Operation accepted
    OSB-->>Platform: 202 Accepted + operation key
    Worker->>DB: Claim pending operation
    Worker->>Adapter: Provision resource
    Adapter-->>Worker: Resource ID / outcome
    Worker->>DB: Update instance=ACTIVE, operation=SUCCEEDED
    Platform->>OSB: GET last_operation
    OSB->>App: Read operation status
    App->>DB: Query status
    DB-->>App: SUCCEEDED
    App-->>OSB: Operation status
    OSB-->>Platform: Completion status
```

States such as `PROVISIONING`, `ACTIVE`, `UPDATING`, `DEPROVISIONING`, `DELETED`, and `FAILED` help the broker represent the instance lifecycle. Bindings can have their own lifecycle such as `BINDING`, `BOUND`, `UNBINDING`, and `UNBOUND`. Valid state transitions must be defined—for example, disallowing deprovision while bindings still exist if broker policy requires unbinding first.

To avoid losing operations between database writes and job dispatch, use a transactional outbox: write the state change and outbox record in the same transaction; a worker reads the outbox and executes the infrastructure operation. Workers must be able to retry and update outcomes safely. If the backend already created the resource before the worker crashed prior to recording the outcome, the next run must look up by stable identifier or business key to recognize the existing resource.

Specific HTTP responses must conform to the OSB version the broker advertises and the operation's processing mode. For an accepted asynchronous operation, the broker returns operation metadata for platform polling; if the platform does not accept asynchronous processing, the broker must apply the corresponding error rule of the API version rather than silently switching to background execution.

## 7. Idempotency and Retries at Both Boundaries

The platform may resend requests on timeouts or missing responses. Workers may also retry an operation after a transient error. Therefore, every state-mutating operation must be designed to repeat safely.

Several implementation principles:

- Use stable identifiers for instances, bindings, and operations as lookup keys; place unique constraints in the database for combinations that must prevent duplicate creation.
- Record received request fingerprints and processing state before calling the backend. When receiving the same request again, return the known result or continue the active operation per OSB rules.
- Pass an idempotency key or correlation ID down to adapters if the infrastructure API supports it. If not supported, adapters must query existing resources by stable labels/metadata before creating new ones.
- Distinguish transient retryable errors from unrecoverable business errors. Apply bounded retries with backoff and jitter; never retry indefinitely on authentication failures or invalid parameters.
- Handle concurrent requests acting on the same instance using optimistic locking, unique constraints, or appropriate locking mechanisms.

Idempotency is not just checking an ID in memory. State must be persisted durably so multiple broker and worker replicas share the same view. When the backend returns an error after partially creating a resource, the adapter or application service needs a reconciliation step to determine the actual resource state before deciding whether to retry, compensate, or mark as failed.

## 8. Error Normalization and Securing the Boundary

The infrastructure adapter is the layer that understands backend-specific errors. It should translate them into meaningful internal error categories, such as `RESOURCE_ALREADY_EXISTS`, `QUOTA_EXCEEDED`, `DEPENDENCY_UNAVAILABLE`, `INVALID_CONFIGURATION`, or `ACCESS_DENIED`. The application service decides how to update state and whether to retry; the OSB handler maps business errors into contract-compliant responses.

Do not include raw SDK errors, stack traces, tokens, or sensitive configuration details in OSB responses. Logs should include correlation IDs, instance IDs, and operation IDs for traceability while masking credentials and secret data.

This boundary is also where least privilege is enforced:

- OSB endpoints must authenticate callers per the deployment mechanism and check permissions on the corresponding tenant/instance.
- Adapters should use credentials with only enough privileges for the permitted resource types and namespaces/projects.
- Request parameters must be validated against schemas, size limits, and allowlists; never allow arbitrary request input to construct manifests, shell commands, or administrative queries.
- Secrets should be stored in a secret manager or dedicated secret store. The broker database keeps only necessary references; binding responses expose only credentials the application is permitted to receive.
- Communication with the platform, broker, and infrastructure APIs must use TLS alongside credential rotation procedures.

Authenticating requests at the OSB boundary and authorizing adapters are two distinct decisions. A caller permitted to request creating a service instance does not mean that caller has direct access to administrative credentials for Kubernetes or a cloud provider.

## 9. Testing Each Boundary

Separating adapters enables testing according to each layer's exact contract:

| Scope | Testing approach | What to verify |
|---|---|---|
| OSB handler | Contract tests over HTTP | Paths, payloads, status codes, headers, and responses match the OSB version |
| Application service | Unit tests with fake ports and fake repositories | Plan rules, state transitions, idempotency, permissions, and error handling |
| Infrastructure adapter | Integration tests with mock or sandbox environments | API mapping, timeouts, retries, cleanup, and error normalization |
| Worker/reconciler | Repeat execution and failure recovery tests | Operations do not duplicate resources and can resume after process restarts |
| End-to-end | End-to-end tests with a platform or compatible OSB client | Complete provision, bind, unbind, update, and deprovision lifecycles |

Application services should be testable without starting Kubernetes or connecting to a real cloud. Conversely, adapter integration tests must verify real behavior at the backend boundary, especially when APIs differ in eventual consistency, quotas, or error reporting. Contract tests ensure that swapping an adapter does not unintentionally alter OSB responses.

## 10. Signs That Two Boundaries Are Mixing

- Controllers or `ServiceInstanceService` implementations directly instantiate Kubernetes clients, call cloud SDKs, or assemble manifests.
- OSB DTOs are passed deep down into repositories or infrastructure adapters.
- Infrastructure adapters decide HTTP status codes, OSB responses, or `last_operation` structures themselves.
- Application services inspect provider-specific class names or exceptions.
- Adding a new backend forces changes to controllers, OSB response schemas, or unchanged lifecycle logic.
- Business unit tests have to mock too many SDK classes because business logic depends directly on infrastructure details.

When encountering these signs, determine which data belongs to the OSB contract, which rules belong to the application service, and which actions truly belong to the backend. Then introduce a small interface at the boundary, move provider-specific API translation into an adapter, and keep OSB mapping in the protocol layer.

## Conclusion

The Open Service Broker contract describes how a platform requests a service; the business port describes what the broker needs to accomplish; the infrastructure adapter describes how a specific system carries it out. Keeping these three responsibilities separate enables the broker to maintain a stable API when switching backends, test components independently, and consistently manage long-running operations such as provision, binding, update, and deprovision. This is the foundation for a Spring Cloud service broker to integrate multiple resource provisioning systems without exposing their internal details in the OSB contract.
