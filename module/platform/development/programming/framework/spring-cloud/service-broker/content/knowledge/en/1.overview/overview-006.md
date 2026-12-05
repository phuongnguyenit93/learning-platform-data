# Scope of Framework Responsibilities vs. Business Logic Owned by the Broker Author

When building a service broker conforming to the Open Service Broker API (OSB API), it is important to clearly distinguish what the Spring Cloud Open Service Broker framework handles from what the broker application handles. The framework provides the Spring integration layer and helps fulfill the HTTP contract of the OSB API. The broker developer defines the services offered, the business rules, and how real resources are created, managed, bound, or released.

This boundary determines how the source code is organized. If resource provisioning logic is placed into the HTTP handling layer, the application becomes difficult to test and change. If the framework is expected to manage resources, state, or credentials on its own, the broker will lack the core parts that only the service provider understands.

## 1. The Framework's Position in Broker Architecture

A broker typically sits between the service-consuming platform and the executing infrastructure system. Cloud Foundry, Kubernetes, or an OSB API–compatible platform sends requests to the broker. The broker validates the request, applies the service's policies, and then calls the API of a database, storage system, network service, or other infrastructure provider.

```mermaid
flowchart LR
    P[Cloud Foundry / Kubernetes / OSB platform] -->|HTTP per OSB API| F[Spring Cloud Open Service Broker]
    F -->|Extension point calls| A[Broker application]
    A --> D[Service domain logic]
    D <--> R[(Broker state database)]
    D --> W[Worker / task queue]
    W --> X[Provider adapter]
    X --> I[(Infrastructure resources)]
    A --> C[Catalog and service configuration]
```

The architecture can be divided into three zones:

- **Platform** is the service consumer side. The platform displays the catalog to users, stores information about service instances and bindings in its own implementation, and calls the broker when users request to create, update, bind, or delete services.
- **Framework** is the OSB API communication layer inside the Spring application. It receives protocol requests, dispatches them to the broker's extension points, and formats responses according to the API contract.
- **Broker application** is the concrete service implementation. It decides what a plan means, where resources are created, how state is persisted, how credentials are issued, and how errors from infrastructure systems are handled.

The framework does not replace the platform, nor does it replace the broker's business logic. It helps the broker adhere consistently to the protocol so the team can focus on the service it provides.

## 2. What the Spring Cloud Open Service Broker Framework Supports

The framework's main scope is the protocol layer and Spring integration points. Exact API details and extension point names may vary across library versions, but responsibilities generally fall into the following groups.

### 2.1 Receiving and Executing the OSB API HTTP Contract

The framework provides the mechanism to expose OSB API endpoints, such as reading the catalog, managing service instances, managing service bindings, and querying asynchronous operation status. It handles common HTTP concerns like path mapping, reading headers, deserializing JSON into request objects, and serializing results into responses.

For example, when the platform sends a request to create a service instance, the framework handles the protocol layer and passes the request data to the instance-creation handler registered by the broker. Developers do not need to rewrite the full set of REST controllers and JSON converters for each operation.

### 2.2 Providing Data Models and Extension Points

The framework defines data types representing the catalog, services, plans, requests, responses, and operation results. Extension points are typically organized by responsibility, such as providing the catalog, handling the service instance lifecycle, handling bindings, and providing `last_operation` status. In Spring Cloud Open Service Broker versions, you may encounter abstractions named `CatalogService`, `ServiceInstanceService`, and `ServiceInstanceBindingService`; always verify against the exact library version in use before implementing method signatures.

These abstractions form the boundary between protocol and business logic. The framework calls the corresponding extension point; the broker application code returns a result based on the service's policies and actual state.

### 2.3 Supporting Protocol Response and Error Conventions

The OSB API specifies response structures for operations, including information about service instances, bindings, in-progress operations, and errors. The framework assists in converting extension point results into protocol responses, while providing mechanisms to express errors in a form the platform can understand.

The framework can help standardize how responses are formatted, but it cannot determine the business meaning of every error on its own. The broker still must distinguish, for example, an unsupported plan, a nonexistent instance, an invalid request, an operation in a disallowed state, or a temporarily unreachable infrastructure provider. The application must translate these situations into appropriate error types so the framework can map them to OSB API responses.

### 2.4 Integrating with the Spring Environment

The framework leverages Spring's configuration and dependency injection mechanisms to register handlers, load configuration, and integrate with a Spring Boot application. As a result, the broker can separate logic into independent services, repositories, adapters, and workers.

The application still must configure components suited to its deployment environment, such as database connections, queues, HTTP clients, secret management, and security mechanisms. Using Spring does not mean these components appear automatically or come securely configured.

### 2.5 Supporting Synchronous and Asynchronous Models

Some operations can complete immediately within HTTP request handling time; others require considerable time to create database clusters, provision volumes, or configure networking. The framework supports representing synchronous or asynchronous results per the OSB API, along with the mechanism for the platform to poll operation status.

The framework provides the status exchange contract. The broker must execute the background work, persist state durably, and report status based on actual progress. Merely returning an asynchronous flag in the response without a worker and persistent state store will leave the platform unable to know whether the operation has finished.

## 3. What the Broker Author Must Implement

The framework does not know whether an organization's service is PostgreSQL, Redis, object storage, or an internal service. Therefore, every decision tied to resources and service policies belongs to the broker application.

### 3.1 Defining the Catalog, Services, and Plans

The broker must publish a catalog that accurately reflects the services it can provide. Each service and plan needs a stable identifier for the platform to reference in lifecycle requests. The broker must also define attributes such as display name, description, bindability, supported features, and parameters users are allowed to pass.

Plans must map to concrete resource configurations. For example, a `small` plan might correspond to a database configuration with CPU and storage limits; a `large` plan might have higher limits. The framework may supply the catalog data model, but the broker is responsible for ensuring advertised plans can actually be provisioned and have clear policies.

When updating the catalog, the broker must preserve compatibility with already-created service instances. Removing or changing the ID of a plan currently in use can prevent the platform from managing existing instances. Changes to defaults, parameters, and plan updateability should also be treated as service contract changes.

### 3.2 Executing Provisioning and Managing Service Instances

Upon receiving an instance creation request, the broker must perform the necessary business steps:

1. Verify that the requested service and plan exist, are still allowed to be provisioned, and are valid for the tenant.
2. Validate parameters, context, and policies such as quotas, deployment regions, resource limits, or caller permissions.
3. Create an instance management record and determine an internal identifier linking broker state with the external resource.
4. Call the infrastructure provider or dispatch a background job to create the resource.
5. Record the result, endpoint, operational details, and final state.

For update operations, the broker decides which fields may change, which plans can be transitioned between, and how resources should be adjusted. For deprovision operations, the broker must delete or release resources according to policy, update state, and handle cases where the resource was already deleted manually outside the broker.

The framework routes the request to the right extension point. It does not know how to create databases, allocate volumes, create users, or delete resources on a specific provider.

### 3.3 Creating and Revoking Service Bindings

A binding typically supplies information for an application or workload to connect to a service instance. For a database service, the broker may need to create a database user, set access permissions, generate a password, determine the host and port, and return credentials to the platform.

The broker is responsible for ensuring credentials have only the necessary permissions, are tied to the proper instance and binding, are stored securely if retrieval is needed, and are revoked when the binding is deleted. The unbind operation must revoke actual access permissions on the target system; merely deleting the binding record in the broker's database is not enough.

Not every service supports binding. The catalog must declare this capability accurately to match real behavior. If a service supports binding, the broker must clearly define whether multiple bindings can be created, whether credentials are shared, and how credential rotation is performed.

### 3.4 Managing State and Asynchronous Operations

The broker needs a state model that can recover after an application process restarts. For service instances, common states might be `provisioning`, `available`, `updating`, `deleting`, and `failed`. Bindings also have their own lifecycle if creating or revoking a binding requires background processing.

When an operation is long-running, the broker must store at least the instance identifier, operation type, operation identifier, current state, last updated timestamp, and diagnostic error information. A worker executes the background task and updates the state. When the platform calls `last_operation`, the broker returns the persisted state rather than guessing from whether the prior HTTP request ended.

State must reflect the outcome of the external resource. For example, if a worker sent a database creation request but has not yet confirmed the database is ready, the broker should not report the operation as succeeded. If a worker process terminates midway, the broker needs a way to resume, reconcile, or mark a retryable failure.

### 3.5 Ensuring Idempotency and Handling Concurrency

Platforms may resend requests when connections drop or no response is received. The broker must be designed so that a repeated request does not accidentally create multiple resources or issue unintended sets of credentials.

For each operation, the broker should choose an appropriate identifier key, inspect existing records, and persist results durably enough so repeated calls return consistent status. If the same instance identifier is requested with differing payload details, the broker must detect the conflict rather than silently overwriting configuration.

Idempotency also applies to updates and deprovisioning. Deleting an instance that has already been deprovisioned should produce a stable outcome; updates must not apply twice in a way that doubles quotas or creates extra resources. Under concurrent requests, the broker must use transactions, unique constraints, locks, or suitable coordination mechanisms to prevent two workers from processing the same state transition simultaneously.

### 3.6 Security and Tenant Isolation

The broker is responsible for authenticating the platform calling the API and determining which identity, tenant, or context is authorized to operate on which resources. Reading a tenant field from the request does not by itself prove the caller has authority over that tenant; the broker must rely on trusted sources and configured authentication policies.

Credentials returned by bindings must be protected during generation, storage, transmission, and revocation. Do not write passwords, tokens, or secrets to logs. Credential privileges should be scoped to the instance and intended use. Administrative operations, plan changes, or resource deletions require corresponding authorization checks.

The framework can integrate with Spring Security mechanisms, but the application must configure authentication, authorization, TLS, secret management, access policies, and tenant controls tailored to the actual environment.

### 3.7 Reliability, Observability, and Operations

The broker must handle network errors, timeouts, rate limits, and outages from infrastructure providers. Retries must be bounded with a backoff strategy; never infinitely retry an operation that could create duplicate resources. For operations with indeterminate outcomes due to timeouts, the broker may need to query provider state before retrying.

The application must also provide contextual logs, metrics on instance counts and failed operations, traces across provider calls, alerts for stuck workers, and reconciliation workflows for orphaned resources. These are operational responsibilities of the broker product, not guarantees obtained simply by adding a framework dependency.

## 4. Responsibility Matrix

| Task | Spring Cloud Open Service Broker Framework | Broker Developer |
|---|---|---|
| OSB API endpoints and HTTP structure | Provides protocol layer and routing mechanism | Registers appropriate handlers and configures application |
| Request/response | Provides data models and protocol conversion | Reads business data, constructs service-specific results |
| Catalog | Provides catalog abstractions and models | Defines services, plans, metadata, parameters, and policies |
| Provision/update/deprovision | Routes requests to extension points and serializes responses | Provisions, modifies, releases resources, and persists state |
| Bind/unbind | Provides binding operation contract | Creates credentials, grants permissions, and revokes real access |
| Async and `last_operation` | Supports response contract and status polling | Builds workers, operation IDs, and durable state store |
| Idempotency and concurrency | Does not enforce resource uniqueness on its own | Designs keys, transactions, constraints, and retry handling |
| Security | Integrates with the Spring Security ecosystem | Configures authentication, authorization, tenant isolation, and secrets |
| Infrastructure provider | Unaware of provider-specific APIs | Writes adapters and handles errors, retries, reconciliation |
| Service operations | Provides integration foundation in a Spring app | Sets up observability, alerting, backup, recovery, and ops runbooks |

This table describes typical responsibility boundaries. A project may introduce shared layers or internal libraries, yet it should keep clear ownership of business decisions and resource state.

## 5. Example: Request to Create a Database Instance

Suppose the platform sends an instance creation request with a service ID, plan ID, instance ID, configuration parameters, and platform context.

1. **The framework receives the request.** The protocol layer reads the HTTP request, validates structure against the OSB API, and dispatches the request to the service instance extension point.
2. **The broker checks policies.** Business logic verifies the service ID and plan ID, and checks parameters, quotas, and tenant. If the plan is invalid or the tenant exceeds its quota, the broker returns an appropriate business error.
3. **The broker records the operation.** The application creates an instance record in the provisioning state and generates an operation ID. Recording must be protected against repeated requests or two concurrent requests.
4. **The broker calls the provider.** A worker or adapter sends a request to create the database, configuring storage, networking, and administrative accounts according to the plan.
5. **The broker updates the result.** Once the database is ready, the broker stores the endpoint and available status. If the task is still running, the broker keeps the in-progress status so the platform continues polling.
6. **The framework returns the protocol response.** The result supplied by the broker is converted by the framework into an OSB API response. For asynchronous operations, the platform uses the `last_operation` endpoint to poll progress.

The framework handles the HTTP communication and data conversion steps. The broker handles everything from validating the plan until the database resource physically exists and is usable.

An illustrative business service might be organized as follows. This is pseudocode showing the boundary between business logic and infrastructure, not fixed API signatures of a specific Spring Cloud Open Service Broker version:

```java
@Service
public class DatabaseProvisioningService {

    private final PlanRegistry plans;
    private final TenantResolver tenants;
    private final InstanceRepository instances;
    private final ProvisioningJobPublisher jobs;

    public ProvisioningResult provision(CreateInstanceCommand command) {
        ServicePlan plan = plans.requireSupported(command.planId());
        Tenant tenant = tenants.resolveTrusted(command.context());

        return instances.findOrCreateIdempotently(
            command.instanceId(),
            command.fingerprint(),
            () -> {
                ServiceInstance instance = ServiceInstance.provisioning(
                    command.instanceId(), tenant.id(), plan.id()
                );
                instances.save(instance);
                jobs.publish(new ProvisionDatabaseJob(instance.id(), plan));
                return ProvisioningResult.accepted(instance.id());
            }
        );
    }
}
```

In this example, `PlanRegistry`, `TenantResolver`, `InstanceRepository`, and `ProvisioningJobPublisher` are application-defined components. The framework does not ship built-in plan policies, tenant resolution logic, instance storage schemas, or database creation adapters. In a production implementation, saving the instance and publishing the job must be designed to avoid committing a transaction while losing the job; the transactional outbox pattern is one option when the system needs that guarantee.

## 6. Organizing Source Code to Keep Boundaries Clear

A maintainable structure typically separates the following responsibilities:

```text
broker
├── catalog
│   ├── CatalogConfiguration
│   └── PlanRegistry
├── application
│   ├── ProvisionInstanceUseCase
│   ├── UpdateInstanceUseCase
│   ├── DeleteInstanceUseCase
│   └── BindInstanceUseCase
├── domain
│   ├── ServiceInstance
│   ├── ServiceBinding
│   └── OperationState
├── persistence
│   ├── InstanceRepository
│   └── OperationRepository
├── provider
│   ├── DatabaseProviderClient
│   └── DatabaseProviderAdapter
├── worker
│   └── ProvisioningWorker
└── security
    └── BrokerSecurityConfiguration
```

The framework's extension points should act as protocol adapters: receiving requests, translating them into application commands, and converting use case results into corresponding responses. Domain logic should not depend directly on HTTP controllers or OSB API JSON formats. Provider adapters should also be isolated so providers can be swapped without rewriting plan, quota, or instance lifecycle rules.

This organization enables independent testing: domain tests to verify state transitions; application service tests with mocked repositories and providers; and integration tests to verify endpoints, headers, responses, and the framework's OSB API behavior.

## 7. Questions to Answer Before Putting a Broker into Production

- Does the catalog accurately advertise the plans the broker can genuinely provision? Are service and plan IDs stable across releases?
- For each operation, has the broker clearly defined input preconditions, starting state, terminal states, and error handling?
- If a request is retried or two requests arrive concurrently, does the broker prevent creating duplicate resources?
- If the broker process stops mid-provisioning, can workers resume or reconcile state with the provider?
- If unbind or deprovision is called multiple times, are resources and access permissions safely revoked?
- Are credentials least-privileged, protected at rest, and absent from logs?
- Is context from the platform authenticated before being used to determine tenant or resource ownership?
- Are transient provider errors distinguished from non-retryable business errors?
- Are there metrics, logs, alerts, and procedures for handling orphaned resources or stuck operations?

By answering these questions, the team can identify which parts are supported by the framework and which parts must be engineered inside the broker product itself. The framework helps implement the OSB API in a Spring application; the quality of the broker still depends on the catalog, lifecycle logic, state management, security, and infrastructure integration implemented by the developers.
