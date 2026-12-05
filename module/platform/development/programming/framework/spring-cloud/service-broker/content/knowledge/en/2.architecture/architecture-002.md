# Separating Lifecycle Management Flow from Service Consumption Flow

In the **SPRING_CLOUD_SERVICE_BROKER** module, a service broker is built according to the Open Service Broker API (OSB API) using Spring Cloud to publish a catalog, service plans, and execute resource provisioning, updating, reclaiming, and binding operations. An important architectural decision is separating the service lifecycle management flow from the application service consumption flow.

These two flows have different goals, workloads, and security requirements. The platform calls the broker to request creating or modifying resources; the application receives connection details and then communicates directly with the provisioned service. The broker orchestrates the lifecycle and access permissions, while the actual service handles business traffic.

## 1. Why Separate the Two Flows?

Consider an application that needs a PostgreSQL database. During deployment, the platform asks the broker to provision a service instance, then creates a binding to supply connection details to the application. The broker may call an infrastructure provider's API, create a database, create a user, and return the endpoint along with authentication details. When the application runs, it sends SQL queries directly to PostgreSQL.

If all SQL queries had to pass through the broker, the broker would unintentionally become a data proxy. An application's read/write traffic can be far larger than the number of times a service is created, updated, or deleted. The broker would then have to bear additional requirements for latency, throughput, long-lived connections, routing, load balancing, and protocol handling specific to each service type. An outage in the broker could also disrupt applications already using successfully provisioned services.

The OSB API solves a different problem: providing a standard interface for the platform to ask the broker to manage services. This API is a lifecycle control interface, not a business data access protocol. Therefore, the architecture should keep the broker on the control path and let applications connect directly to the service's endpoint.

Separating the two flows brings several benefits:

- **Independent scaling:** the broker scales with the volume of management requests and background tasks; the data service scales with application access load.
- **Reduced latency:** application queries and messages do not pass through an extra intermediary layer.
- **Fault isolation:** a temporary broker outage may cause new provisioning operations to fail, but does not necessarily break connections of already running applications.
- **Clear permission separation:** the broker holds resource administration privileges; the application receives only credentials with the necessary usage permissions.
- **Easy provider replacement:** the broker can swap provisioning adapters without forcing applications to change how they connect, as long as the endpoint and binding contract remain stable.

## 2. Two Architectural Planes

The system can be modeled as two planes: the control plane managing lifecycle and the data plane serving service consumption traffic.

| Aspect | Control plane — lifecycle management | Data plane — service consumption |
|---|---|---|
| Caller | Cloud Foundry, Kubernetes controller, or OSB API-compatible platform | Applications and business components |
| Protocol | HTTP API per OSB API | Service protocols such as SQL, Redis, AMQP, or HTTPS |
| Responsibilities | Catalog, provision, update, bind, unbind, deprovision, and operation tracking | Reading/writing data, sending/receiving messages, calling business APIs |
| Key components | Broker API, lifecycle coordinator, worker, operation store, provider adapter | Applications, service endpoints, data network, and authentication mechanism |
| Load pattern | Usually fewer requests, though operations may be long-running | Can be very high volume, continuous, and latency-sensitive |
| Sensitive data | Provider admin credentials, resource metadata, credentials during binding creation | Credentials issued to applications and business data |
| Availability needs | Must be available when the platform performs management operations | Must be available throughout the time applications use the service |

### 2.1. Resource Management Control Plane

The control plane receives requests from the platform, checks permissions, validates the service offering and plan, and then orchestrates operations to the corresponding resource management system. It stores service instance, binding, and operation state so it can handle retries, status polling, and recovery after the broker process restarts.

A service instance represents a provisioned service resource, such as a database, a cache cluster, or a queue namespace. A service plan describes the configuration or service tier chosen by the user, such as storage capacity, connection limits, deployment region, or enabled features.

A binding represents the relationship between a service instance and an application or consumer. When creating a binding, the broker typically issues dedicated credentials and returns the information required for the consumer to connect. Separating bindings from instances enables multiple applications to share a single instance while retaining distinct identities and access permissions.

### 2.2. Application-Serving Data Plane

The data plane consists of the application, the service endpoint, and the data transport path. After receiving a binding, the platform supplies connection details to the application via that platform's mechanism. The application reads the endpoint, database name, username, password, certificate, or corresponding properties and connects directly.

In this flow, the broker does not need to receive SQL queries, Redis commands, or AMQP messages. Nor should the broker store business data just to forward traffic. If a product genuinely requires a data gateway or proxy, that component should be designed as an independent data plane service with its own scaling and operational mechanisms; the OSB management API should not be turned into a proxy by default.

## 3. Recommended Component Architecture

An implementation can be divided into the following components:

1. **Platform client:** Cloud Foundry or a controller/operator integrating with the OSB API. This component sends management requests and receives results from the broker.
2. **Broker API:** accepts HTTP requests, authenticates the platform, validates the API version, decodes payloads, and returns responses conforming to the OSB contract.
3. **Catalog service:** provides the list of service offerings, plans, and metadata that the platform uses to display options.
4. **Lifecycle coordinator:** validates business rules, orchestrates provision/update/deprovision, and manages instance state.
5. **Binding coordinator:** creates or revokes credentials, stores binding metadata, and returns connection details to the platform.
6. **Operation store:** stores running operations, status, timestamps, operation types, attempt counts, and sanitized error details.
7. **Queue or outbox with worker:** executes long-running operations without holding HTTP requests open throughout the process.
8. **Provider adapter:** translates business commands into specific operations on the database, cache, message broker, or other infrastructure provider.
9. **Secret store:** protects credentials and administrative secrets. Depending on the deployment model, binding secrets may be returned to the platform so the platform stores them in its own secret store.
10. **Data plane endpoint:** the actual endpoint that applications connect to in order to use the service.

The following diagram illustrates the boundary between the two flows. The path from the application to the service endpoint is the direct data path; the path through the broker is strictly for management and supplying binding information.

~~~mermaid
flowchart LR
    subgraph CP["Control plane — lifecycle management"]
        P["Cloud Foundry / Kubernetes controller"]
        API["Spring Cloud OSB API"]
        CAT["Catalog service"]
        LC["Lifecycle and binding coordinator"]
        DB[("Instance, binding, and operation store")]
        Q[["Queue / outbox"]]
        W["Background worker"]
        AD["Provider adapter"]
        PROVIDER["Resource provider"]
        P --> API
        API --> CAT
        API --> LC
        LC <--> DB
        LC --> Q --> W --> AD --> PROVIDER
        API -->|"Return binding details / status"| P
    end

    subgraph DP["Data plane — service consumption"]
        APP["Application"]
        SECRET["Platform Secret / runtime config"]
        ENDPOINT["Service endpoint"]
        APP -->|"Read connection info"| SECRET
        APP -->|"SQL / Redis / AMQP / HTTPS"| ENDPOINT
    end

    LC -.->|"Issue or revoke credentials"| PROVIDER
    P -.->|"Inject binding into application environment"| SECRET
~~~

In the diagram, the provider adapter hides differences among providers. The lifecycle coordinator works only with business concepts such as provision, update, and deprovision; it does not need to know details of each provider's specific CLI commands or APIs. This boundary makes it possible to expand the catalog without coupling the broker API to a specific product.

## 4. Processing Flow from Catalog to Running Application

### 4.1. Publishing the Catalog

The platform calls the catalog endpoint, typically **GET /v2/catalog**, to fetch the service offerings and plans supported by the broker. The catalog must stably describe attributes such as service ID, display name, plan ID, bindable capability, updateability, and relevant limits.

The catalog is metadata describing service provisioning capabilities. It is not a list of every existing database or credential. Information about individual instances is stored and managed separately in the control plane.

Decoupling the catalog from provisioning adapters allows the broker to publish multiple plans without calling the provider every time the platform fetches the catalog. If metadata is stored or cached, a clear update process is needed to avoid advertising discontinued plans.

### 4.2. Provisioning a Service Instance

When a user selects a plan, the platform sends a provision request to the instance endpoint, for example:

**PUT /v2/service_instances/{instance_id}**

The broker must perform the key steps:

1. Authenticate the caller and verify that the service ID and plan ID exist in the catalog.
2. Inspect the platform context to identify the corresponding tenant, organization, space, or ownership scope.
3. Check whether the instance ID has already been processed to ensure retries do not create duplicate resources.
4. Save the request and operation to the state store.
5. Execute provisioning directly if the operation finishes quickly, or enqueue the work if asynchronous processing is needed.
6. Return the result according to the OSB API contract and provide an operation key when tracking is required.

Some database or service cluster creation operations can take a long time because they invoke multiple infrastructure APIs, wait for resources to initialize, or configure networking. When the platform permits asynchronous processing via the **accepts_incomplete=true** parameter, the broker can accept the request, return an asynchronous response, and let the platform poll status via the last operation endpoint, for example:

**GET /v2/service_instances/{instance_id}/last_operation**

External status must be mapped consistently to values supported by the OSB API such as **in progress**, **succeeded**, or **failed**. Do not return **succeeded** as soon as the job is recorded in the queue; only return success once the resource meets the readiness criteria promised by the broker.

### 4.3. Creating a Binding

Once the instance is ready, the platform requests creating a binding, for example:

**PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}**

The broker checks that the instance exists, belongs to a scope the caller is authorized to manage, and supports binding. The binding coordinator asks the provider to create appropriate credentials or access permissions, then stores metadata linking the binding ID, instance ID, and consumer identity.

The binding response typically contains the connection properties and credentials needed by the application. For a database, the data may include hostname, port, database name, username, and password. For a message broker, the data may include endpoint, virtual host, username, password, or certificate. The exact structure depends on the service type and the published binding contract.

Credentials should follow the principle of least privilege sufficient for the application. If two applications share an instance, consider creating two bindings with two separate identities. When one application is removed, the broker can revoke only that binding's credentials without disrupting the remaining consumer.

### 4.4. Application Accessing the Data Plane

After receiving the binding response, the platform injects connection details into the application's runtime. On Cloud Foundry, service information is typically supplied in environment configuration such as **VCAP_SERVICES**. With Kubernetes integration, a controller/operator may turn binding details into a Kubernetes Secret or equivalent configuration resource.

The application reads the connection details and creates a client to the service endpoint. For example:

~~~java
String jdbcUrl = environment.getRequiredProperty("SERVICE_JDBC_URL");
String username = environment.getRequiredProperty("SERVICE_USERNAME");
String password = environment.getRequiredProperty("SERVICE_PASSWORD");

DataSource dataSource = createDataSource(jdbcUrl, username, password);
~~~

This snippet only illustrates how an application retrieves runtime configuration; in a real system, use the configuration and secret management mechanism appropriate for the running framework. The application does not need to call the broker each time it executes a query. If the endpoint or credentials change, configuration updates must go through a rotation/rebind process or synchronization mechanism agreed upon by the platform and the broker.

### 4.5. Updating, Unbinding, and Reclaiming an Instance

When a plan or configuration parameter changes, the platform sends an update request. The broker checks whether the change is allowed by the plan, compatible with the current resource, and requires a long-running operation. Changes that risk breaking connections require a migration workflow, compatibility checks, and a recovery plan.

When a consumer no longer needs the service, the platform sends an unbind request. The broker revokes the binding's credentials and updates the binding state. When the service instance is no longer used, the platform sends a deprovision request so the broker releases the resource. The broker should check remaining bindings according to policy and API contract, avoiding deleting an instance while valid consumers still exist.

The standard order is to revoke required bindings first, then deprovision the instance. These two operations must be recorded independently so they can be retried and audited. Deleting resources at the provider and updating metadata in the broker do not form a single distributed transaction; error handling and reconciliation must be designed for the window between the two steps.

## 5. State Management and Asynchronous Processing

Decoupling API requests from long-running work helps the broker respond quickly and tolerate lengthy operations. However, this requires operation state to be persisted rather than living only in the memory of a request or thread.

Internal state can be managed along the following transitions:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> IN_PROGRESS
    IN_PROGRESS --> SUCCEEDED
    IN_PROGRESS --> RETRYING
    RETRYING --> IN_PROGRESS
    IN_PROGRESS --> FAILED
    RETRYING --> FAILED
    SUCCEEDED --> [*]
    FAILED --> [*]
~~~

These are illustrative internal states. When responding to the platform, the broker maps them to OSB API operation states. For example, **ACCEPTED**, **IN_PROGRESS**, and **RETRYING** can be returned as **in progress**; **SUCCEEDED** as **succeeded**; and **FAILED** as **failed**.

An operation record should contain at minimum:

- operation ID and request identifier key;
- related service instance ID or binding ID;
- operation type: provision, update, deprovision, or binding operation;
- current state, start timestamp, and end timestamp;
- attempt count and next retry timestamp;
- correlation ID to link logs, traces, and platform requests;
- error code along with a sanitized message for diagnostics.

Do not store passwords, tokens, or full sensitive payloads in error fields or logs. When an operation fails, information returned to the platform must be sufficient to recognize and handle the error without exposing internal provider secrets.

A worker reads jobs from the queue, calls the provider adapter, and then updates the operation store. If the broker restarts, another worker can resume remaining jobs. Therefore, message consumption needs acknowledgment, retry, and duplicate-processing prevention mechanisms. A message may be redelivered after a timeout; the system must assume that will happen.

Not every operation needs to be asynchronous. Fetching the catalog or creating a fast-completing binding can be handled synchronously. Provisioning or deprovisioning may need a worker if waiting on infrastructure. Decisions should be based on actual duration, platform limits, and provider adapter capabilities; do not turn every request into a background job if doing so adds complexity without benefit.

## 6. Idempotency and Consistency

The platform may resend requests upon timeout, connection loss, or failure to receive a response even after the broker has finished processing. If the broker treats every incoming request as a brand-new operation, retries can create two databases, two credentials, or two billable resources.

The OSB API provides identifiers such as service instance ID and binding ID. The broker should use them as stable business keys combined with request content verification:

- With the same instance ID and the same service/plan, repeated provision requests must return the existing result or operation according to the broker's idempotency rules.
- If the instance ID is already associated with a different service or plan, the broker must detect a conflict rather than silently altering the resource.
- With the same binding ID, the broker must not generate new credentials on every retry.
- Update must check the current version or state so two concurrent requests do not overwrite each other.
- Repeated deprovision must handle the already-deleted state per the OSB contract and broker policy.

One implementation approach is storing the idempotency key, operation type, resource identifier, and a hash of meaningful parameters. A unique constraint in the database prevents two concurrent requests from creating duplicate records. When the request arrives again, the broker looks up the previous record and returns the appropriate status.

Idempotency at the broker layer is not enough if the provider adapter creates resources via a non-idempotent API. The adapter needs to pass an idempotency key or a deterministic resource name to the provider whenever possible. If the provider does not support this, the adapter needs a lookup step before creation and a reconciliation mechanism to detect resources that were created before the broker recorded them.

Do not hold a database transaction open for the entire duration of calling an infrastructure API. Instead, the broker can use a short transaction to save the operation together with an outbox event; the worker reads the event and calls the provider. The provider result is written in another transaction. This reduces lock duration and avoids rolling back the database while the external operation has already succeeded.

Some operations consist of multiple steps, such as creating a database, configuring a user, attaching a firewall rule, and recording an endpoint. This is a saga-style workflow: each step has a state and may have a compensating action. If a later step fails, the broker decides whether to retry, run compensation, or flag the resource for manual intervention. One cannot assume a single ACID transaction spans both the broker's database and the provider's API.

Beyond the main processing flow, a periodic reconciliation job should compare broker state with actual resource state. This job helps detect orphaned resources, stuck operations, unrevoked credentials, or inconsistent update states. Reconciliation needs rate limits and safety rules so it never arbitrarily deletes valid resources.

## 7. Security at the Boundary Between the Two Flows

A broker typically holds higher administrative privileges than applications. If the provider's administrative credentials are leaked, an attacker could impact many instances. Therefore, the control plane boundary must be tightly secured:

- **Platform authentication:** allow only registered platform clients to call the OSB API; use TLS and a consistently implemented authentication mechanism, such as HTTP Basic Auth over TLS or an additional environment-specific authentication mechanism.
- **Context-based authorization:** verify organization, space, namespace, tenant, or ownership scope before reading, updating, or deleting instances and bindings.
- **Credential separation:** the broker's administrative credentials must never be returned to applications. Each binding receives only credentials with the required permissions and scope.
- **Secret protection:** encrypt at rest, restrict read access, and avoid writing secrets to logs, traces, exceptions, or metric labels.
- **Controlled revocation:** unbind must revoke the exact credentials of that binding; rotation needs a transition window and runtime update procedure to avoid abruptly disconnecting applications.
- **Network restriction:** expose the broker API only to the platform or required management networks. Data endpoints are protected by each service's own security mechanisms.
- **Audit:** log who requested which operation, on which instance/binding, the outcome, and the correlation ID; do not log secret values.

The data plane also needs independent security. Applications should connect over private networks or appropriate encrypted channels, verify certificates when required, and use credentials under the principle of least privilege. The fact that the broker successfully authenticated a provision request does not mean an application should be allowed to access all data inside the instance.

## 8. Applying the Architecture in Spring Cloud Service Broker

Spring Cloud Open Service Broker provides an integration layer between the OSB API and Spring applications. The library's services should be treated as an adapter layer at the system boundary: they receive requests per the OSB contract, convert them into business commands, and return corresponding responses. Actual provisioning logic should reside in independent application services so they can be tested and providers swapped without changing the API interface.

Responsibilities can be divided into the following groups:

| Implementation group | Responsibility |
|---|---|
| Catalog service | Read catalog offerings/plans from configuration or metadata store and return them to the platform |
| Service instance service | Handle provision, update, deprovision, instance retrieval, and last operation |
| Service instance binding service | Handle bind/unbind, create and revoke credentials |
| Lifecycle coordinator | Enforce business rules, state transitions, and idempotency |
| Operation repository | Persist operation state durably |
| Outbox publisher / worker | Enqueue jobs and execute background tasks |
| Provider adapter | Call the provider's resource management API |
| Secret adapter | Store or retrieve secrets according to security policy |

Commonly used integration services from the library include **CatalogService**, **ServiceInstanceService**, and **ServiceInstanceBindingService**. Exact method names and signatures must follow the version of Spring Cloud Open Service Broker used by the project. What matters architecturally is avoiding cramming all infrastructure operations into the HTTP handling layer; the integration layer should simply delegate to the corresponding use cases.

For example, provider adapters can be defined using an internal contract such as:

~~~java
public interface ServiceResourceProvisioner {
    ProvisionedResource provision(ProvisionSpec spec);

    ProvisionedResource update(ResourceId resourceId, UpdateSpec spec);

    void deprovision(ResourceId resourceId);
}

public interface BindingCredentialService {
    BindingDetails createBinding(BindingSpec spec);

    void revokeBinding(BindingId bindingId);
}
~~~

This is an illustrative contract for the business layer, not an OSB API interface. Each provider can have its own implementation. The lifecycle coordinator works against this contract so it does not depend directly on a specific provider's SDK or HTTP client.

For long-running operations, the coordinator should record the operation before the worker performs external work. The example below illustrates the idea of a short transaction between the operation and the outbox:

~~~java
@Transactional
public Operation acceptProvision(ProvisionCommand command) {
    Operation operation = operationRepository
        .findByIdempotencyKey(command.idempotencyKey())
        .orElseGet(() -> operationRepository.createPending(command));

    outboxRepository.appendIfAbsent(
        operation.getId(),
        new ProvisionRequested(operation.getId(), command.instanceId())
    );

    return operation;
}
~~~

The worker reads the **ProvisionRequested** event, invokes **ServiceResourceProvisioner**, and then updates the operation status. In a real implementation, ensure operation and outbox creation have appropriate unique constraints; the worker must handle redelivered messages; and errors must be classified into retryable or terminal errors. Do not let a request thread hold an HTTP connection while waiting on a long-running infrastructure operation.

You can use Spring transactions for writing internal metadata, Spring scheduling or a message broker for workers, and a dedicated adapter for the secret store. Choosing the queue, database, or secret manager technology depends on the deployment environment. Regardless of the technology chosen, the operation store must exist independently of the broker process lifecycle so state does not vanish when the Spring application restarts.

## 9. Cloud Foundry and Kubernetes Integration

### 9.1. Cloud Foundry

Cloud Foundry uses a registered broker to display service offerings and plans. When a user creates a service instance or binds an instance to an application, the platform calls the OSB API. The broker provisions the resource and returns binding credentials; Cloud Foundry supplies binding details to the application via its runtime environment, typically **VCAP_SERVICES**.

The application uses those details to connect to the service. Business requests go directly to the endpoint, not through the Cloud Foundry broker. The broker is only called again when management operations such as update, unbind, or deprovision are needed.

### 9.2. Kubernetes

In Kubernetes, a controller, operator, or OSB API integration component can watch declarative resources and translate changes into requests to the broker. After receiving a binding, the integration component can store connection details in a Kubernetes Secret and inject a Secret reference into a Pod or workload.

It must be clearly defined which component is responsible for synchronizing state between the Custom Resource, the broker, and the Secret. If the controller restarts mid-operation, it must be able to read the state again and continue reconciling. Do not rely on ephemeral in-memory state in the controller or broker.

Both Cloud Foundry and Kubernetes have their own contexts. Context should be normalized into an internal tenant/consumer model before passing into business logic. Platform adapters are responsible for translating platform-specific structures; the lifecycle coordinator should not depend directly on Cloud Foundry environment variable names or Kubernetes object structures.

## 10. Design Decisions to Keep Consistent

| Decision | Recommended approach | Pitfall to avoid |
|---|---|---|
| Traffic boundary | Broker handles management requests; apps connect to service endpoints | Routing all application traffic through the broker API |
| Business boundary | OSB adapter invokes lifecycle/binding coordinator | Placing provider logic and retry handling in controllers/API handlers |
| Long-running tasks | Persist operation, emit event, and process via worker | Keeping HTTP requests open for long durations |
| State | Durably persist instances, bindings, and operations | Storing state only in memory |
| Retries | Use stable instance IDs, binding IDs, and idempotency keys | Creating new resources or credentials on every retry |
| Consistency | Short transactions, outbox, compensation, and reconciliation | Assuming a database transaction spans the provider |
| Secrets | Separate admin credentials from binding credentials | Sharing admin credentials across all applications |
| Provider extensibility | Use provider adapters via internal contracts | Letting domain services depend on a single provider's SDK |
| Platform integration | Normalize context through platform adapters | Spreading Cloud Foundry/Kubernetes structures across all business layers |

An exception can occur when a product intentionally provides a proxy, gateway, or route service feature. In that case, the proxy is an intentionally designed component of the data plane with its own endpoints, authentication, monitoring, and scaling capacity. It does not change the fundamental role of the OSB broker in the control plane.

## 11. Pre-Deployment Architecture Checklist

Before deploying the broker to production, verify the following questions:

- Can applications continue connecting to the service when the broker is temporarily unavailable?
- Does the broker store instance, binding, and operation state durably enough to recover after restarts?
- Does a repeated provision request with the same instance ID avoid creating extra resources?
- Does a repeated bind request with the same binding ID avoid creating extra credentials?
- Can asynchronous operations be polled to a terminal state via last operation?
- Can workers retry safely when the provider has executed the operation but the broker did not receive the response?
- Does unbind revoke the exact credentials while preserving access for other bindings?
- Does deprovision clearly handle remaining bindings and unreleased resources?
- Are administrative credentials and application credentials separated, encrypted, and access-restricted?
- Can Cloud Foundry or Kubernetes synchronize bindings into runtime/Secrets and recover after a controller restart?
- Do logs, traces, and audits include correlation IDs without containing passwords, tokens, or sensitive data?

When these boundaries are clearly defined, the service broker can take responsibility for provisioning services under a unified API, tracking lifecycles, and integrating with multiple platforms. Applications continue using services via dedicated endpoints with appropriate protocols, while the broker focuses on catalog, provisioning, binding, updating, reclaiming, and operation status.
