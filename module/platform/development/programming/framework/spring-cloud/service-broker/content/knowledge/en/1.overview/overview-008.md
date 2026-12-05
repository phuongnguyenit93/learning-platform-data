# Applicability Conditions for the OSB API and Limitations of the Broker Model

The Open Service Broker API (OSB API) standardizes how an application platform requests external services to be provisioned and managed. Through a unified HTTP contract, the platform can discover a service catalog, choose a service plan, provision a service instance, create a binding so an application can consume the service, update configuration, and release resources when no longer needed.

The OSB API fits well when an organization wants to bring services such as databases, message queues, storage, or SaaS services into the platform's self-service workflow. However, the API only standardizes communication and lifecycle at the control plane level. It does not implement infrastructure itself, does not dictate that every service must operate identically, and does not guarantee that a service broker will behave identically across every platform.

This lesson explains the prerequisites for adopting the OSB API, how the broker model works with platforms, the limitations to account for, and the role of Spring Cloud Open Service Broker when building a broker with Spring.

## 1. What Problem Does the OSB API Solve?

When an application development team needs a database or an infrastructure service, they often have to submit a request to an operations team. The operations team creates the resource, configures access permissions, issues connection details, and guides the development team on integration. When the application stops using the service, the resource and credentials also need to be revoked.

If each service type has its own workflow, the platform has to know how to call each provider's specific API. This makes integrating, automating, and operating multiple services complex.

The OSB API establishes a common contract between the **platform** and the **service broker**:

- The platform manages applications and sends requests to consume services. Cloud Foundry is an example with built-in OSB API integration. With Kubernetes, an integration component such as a controller, operator, or adapter capable of acting as an OSB client is usually required.
- The service broker is a service exposing an OSB-compliant API. The broker publishes a catalog, defines plans, and orchestrates creating, updating, binding, or deleting resources.
- The backing service is the actual service users need, such as PostgreSQL, Redis, RabbitMQ, or a SaaS service. The broker can create resources directly or call a provider's API to do so.
- The application consumes the backing service via the connection details and access permissions supplied by the binding process.

The broker belongs to the control plane. It receives requests, validates preconditions, stores state, and orchestrates operations. The application's business traffic typically flows directly between the application and the backing service; the broker does not necessarily sit in that data path.

~~~mermaid
flowchart LR
    P[Platform / OSB client] -->|HTTP OSB API| B[Service broker]
    B -->|Provider API or SDK| I[Infrastructure / provider]
    I --> S[Backing service]
    P -->|Supply binding info| A[Application]
    A -->|Direct connection| S
~~~

This separation gives the platform a consistent way to manage services without embedding every provider's specific logic inside the platform.

## 2. When Should You Adopt the OSB API?

The OSB API delivers the clearest value when a service must be provisioned on demand and has an automatable lifecycle. Typical scenarios include:

- The platform needs to let development teams self-provision databases, caches, message brokers, or storage buckets according to administrator-approved service plans.
- Multiple application teams need to share one standardized workflow for creating services, granting access, changing configuration, and releasing resources.
- An organization has multiple providers or multiple backing service types and wants the platform to invoke them over one protocol.
- Operations teams need to govern resources by tenant, organization, workspace, or application, while auditing who requested which operation.
- Provisioning resources can take time and requires a status-reporting mechanism for the platform to track progress.

For example, a platform might publish a PostgreSQL service with two plans: a trial plan with small storage and a production plan with larger capacity, scheduled backups, and high availability. A development team picks a plan from the catalog. The platform sends a request to the broker; the broker creates the corresponding database and user, then returns binding details for the application to connect.

The OSB API does not necessarily fit every service management API. If a resource already exists statically, has no on-demand provisioning requirement, has no concept of instance or binding, and needs no platform-managed lifecycle, direct integration may be simpler. Similarly, an instantaneous per-HTTP-request operation should generally not be modeled as a long-lived service instance.

## 3. Prerequisites Before Implementation

Successfully adopting the OSB API requires the platform, the broker, and the backing systems to satisfy technical and operational prerequisites.

### 3.1. The Platform Must Have an OSB Client or Compatible Integration Layer

The platform must be able to call OSB endpoints, send valid request payloads, manage instance and binding identifiers, and handle both synchronous and asynchronous responses.

Cloud Foundry integrates directly with OSB API–compliant service brokers. With Kubernetes, you must clearly identify which component acts as the OSB client. An integration layer, controller, or operator can be used to translate requests from Kubernetes resources into OSB API calls. Having workloads and controllers in Kubernetes does not mean every Kubernetes cluster automatically supports the OSB API.

Before deploying, confirm that:

- The platform or adapter supports the OSB API version exposed by the broker.
- The platform can register the broker, store credentials, and reach the broker over the network.
- The platform understands how to handle long-running operations and can poll status when needed.
- The platform has a lifecycle management flow for service instances and bindings aligned with the broker's model.

### 3.2. The Broker Must Publish a Stable Catalog and Plans

The catalog describes the services offered by the broker. Each service has a stable identifier, name, description, binding capability, and list of plans. Each plan also has a stable identifier along with descriptive metadata and relevant attributes.

Condensed catalog example:

~~~json
{
  "services": [
    {
      "id": "postgres-service-id",
      "name": "postgresql",
      "description": "PostgreSQL database service",
      "bindable": true,
      "plan_updateable": true,
      "plans": [
        {
          "id": "postgres-small-plan-id",
          "name": "small",
          "description": "Trial plan with limited resources",
          "free": false
        },
        {
          "id": "postgres-production-plan-id",
          "name": "production",
          "description": "Production plan with larger resources",
          "free": false
        }
      ]
    }
  ]
}
~~~

The service and plan identifiers are used by the platform in subsequent requests. Therefore, the broker must keep them stable across deployments. Changing display names usually causes less impact than changing IDs. If a plan must be retired, a migration and compatibility policy is needed for existing instances created under that plan.

The `bindable` attribute indicates whether the service supports creating bindings. The `plan_updateable` attribute indicates whether the service permits changing plans during an update. Capabilities declared in the catalog must accurately reflect the behavior the broker actually supports.

### 3.3. The Backing System Must Be Automatable

A broker can only automate the service lifecycle if the backing service or provider offers a programmatic control mechanism. That mechanism may be a REST API, SDK, Kubernetes API, automatable CLI, or internal system.

At a minimum, clarify how to perform the following tasks:

- Create a new resource for the selected service and plan.
- Configure the resource, capacity limits, and access policies.
- Create, rotate, or revoke credentials.
- Change configuration or plan if supported by the service.
- Delete the resource and handle remaining data according to policy.
- Check actual status after an operation succeeds or fails.

If provider-side operations cannot be automated, the broker becomes merely a request intake layer that still waits on human intervention. That approach severely diminishes the self-service benefit of the OSB API.

### 3.4. The Broker Must Persist State Durably

The broker needs to record the relationship between platform-supplied IDs and actual provider-side resources. At minimum, persisted state typically includes:

- Service instance and binding IDs.
- Service ID, plan ID, and associated tenant or context details.
- Resource ID returned by the provider.
- Current lifecycle state.
- In-flight asynchronous operation details.
- References to secrets or required connection details, protected appropriately.

Do not rely solely on a single application process's memory. When the broker restarts or runs multiple replicas, it must still recognize existing instances, know which operations are running, and avoid creating duplicate resources.

Broker-persisted state must also have a way to reconcile against actual provider state. For example, a database may have been created successfully, yet the broker crashed before recording the result. Without a recovery or reconciliation mechanism, a retry could accidentally create an extra database.

### 3.5. Identity, Security, and Tenant Isolation Must Be Present

Because the broker typically holds privileges to create and delete resources on backing systems, the broker's endpoints form a critical security boundary.

Implement TLS for transport, platform authentication, per-operation authorization, and secure secret management. Backing service credentials must never appear in logs, error messages, or unprotected observability data.

The broker must clearly identify the tenant owning a service instance. Context values sent by the platform can help the broker tell which organization, space, application, or environment initiated the request. The broker must authenticate and verify permissions before allowing read, bind, update, or delete operations on resources.

Never blindly trust client-supplied parameters, including tenant names or context fields. Verify them against the authenticated platform identity and internal policies.

## 4. Lifecycle Operations in the OSB API

The OSB API models services via catalog, service instances, and service bindings. Common operations are outlined below in usage order.

### 4.1. Discovering the Catalog

The platform calls the catalog endpoint to obtain the list of services and plans published by the broker. From this data, the platform learns which services can be selected, whether they support binding, and whether plan changes are allowed.

Endpoint example:

~~~http
GET /v2/catalog
X-Broker-API-Version: <supported-OSB-API-version>
Authorization: <credentials>
~~~

The catalog is not where per-instance state is stored. It describes the service options the broker currently offers.

### 4.2. Provisioning a Service Instance

When a user chooses a service and plan, the platform sends an instance creation request. The request typically contains service ID, plan ID, platform context, organization or workspace details when applicable, and configuration parameters.

Condensed request example:

~~~http
PUT /v2/service_instances/instance-123?accepts_incomplete=true
Content-Type: application/json
X-Broker-API-Version: <supported-OSB-API-version>
~~~

~~~json
{
  "service_id": "postgres-service-id",
  "plan_id": "postgres-small-plan-id",
  "organization_guid": "org-456",
  "space_guid": "space-789",
  "parameters": {
    "database_name": "orders"
  }
}
~~~

Organization and space fields are commonly tied to Cloud Foundry context; other platforms may supply context in their own way. The broker must rely on the contract and API version supported by the platform to handle incoming fields properly.

A provision call may finish immediately or require time. If it finishes synchronously, the broker returns a success result per the OSB contract. If asynchronous processing is needed and the platform allowed it via `accepts_incomplete`, the broker returns a response indicating the operation is being tracked. The broker must persist state so the platform can query progress next.

### 4.3. Tracking Asynchronous Operations

Creating a database, provisioning a cluster, or configuring large resources can take a long time. Holding an HTTP request open for the entire duration is not always appropriate. The OSB API supports an asynchronous model for lifecycle operations such as provision, update, and deprovision.

After receiving a response indicating the operation is running, the platform can call the `last_operation` endpoint to query status:

~~~http
GET /v2/service_instances/instance-123/last_operation?service_id=postgres-service-id&plan_id=postgres-small-plan-id&operation=operation-456
X-Broker-API-Version: <supported-OSB-API-version>
~~~

The broker returns the operation status, typically one of: in progress, succeeded, or failed. If the operation has not finished, the platform can poll again according to its polling policy.

The broker must store the operation identifier and status durably enough for multiple replicas to serve requests. When returning an error, provide a description helpful to operators without leaking secrets, credentials, or sensitive internal details.

If an operation needs to run asynchronously yet the platform did not accept asynchronous processing, the broker must respond according to OSB API rules instead of silently holding the request or pretending completion.

### 4.4. Updating a Service Instance

Update is used when changing the plan or parameters of an existing instance within what the service permits. For example, a development team upgrades a database from the small plan to the production plan.

The broker must determine whether the change is supported, whether downtime is required, and whether backup or data migration is needed. The `plan_updateable` attribute in the catalog must stay consistent with actual capability.

Not every parameter change can be applied in place. Some changes are only accepted when creating a new instance; others require a multi-step migration workflow. The broker must clearly document those constraints in service documentation and handle errors recoverably.

### 4.5. Binding for Application Consumption

Provisioning creates the service instance; binding creates access details for a specific consumer. The platform sends a bind request with the instance ID and binding ID. The broker verifies that the instance exists, the service supports binding, and the consumer is permitted to use the service.

The binding result may contain credentials, connection URIs, endpoints, or information needed for the platform to supply to the application. For example, the broker can create a dedicated database user for the application instead of sharing the database's administrative account.

A binding should have a clear permission scope. If two applications share one database, the broker can issue two distinct credential sets so one application's access can be revoked without disrupting the other application.

### 4.6. Unbind and Deprovision

Unbind revokes the access granted for a binding. For example, the broker drops the application-specific database user or revokes the corresponding credentials.

Deprovision deletes a service instance when the platform or user requests service removal. The broker must validate service ID, plan ID, ownership, and current state before deleting provider-side resources.

The two operations have distinct meanings: unbind revokes one service consumption link; deprovision releases the instance itself. Data deletion, backup retention, and retention-period policies must be explicitly designed. The OSB API does not dictate an organization's data policies on its own.

## 5. Idempotency, Error Handling, and Consistency

Platforms may resend requests on timeouts, dropped connections, or missed responses. Therefore, the broker must design operations to be retry-safe.

With the same service instance ID and same request payload, a retry must not create an unintended separate resource. The broker should use platform-supplied IDs as correlation keys, combined with durably persisted state and provider-side resource identifiers. If the ID already exists yet the new request asks for an incompatible service or plan, the broker must return an appropriate error rather than overwriting the old state.

Idempotency does not mean every request succeeds or never errors. It means repeating the same operation under equivalent conditions produces no duplicate side effects. Delete and access-revocation operations must also be designed for safe retries.

A provisioning workflow can encounter this scenario:

1. The broker receives the request and records the instance as provisioning.
2. The broker calls the provider API to create the database.
3. The provider creates the database successfully.
4. The connection between the broker and the provider drops before the broker receives the result.
5. The platform retries the provision request.

In the final step, the broker must check persisted state or match by identifier key to recognize that the database was already created. If the broker issues a create command without checking, the system may produce duplicate databases.

Multi-step operations must also account for partial failures. For instance, database creation succeeds but user creation fails. The broker must determine whether to retry the user creation step, resume from current state, or delete created resources to compensate. The OSB API does not provide an automatic distributed transaction between the broker and the provider; recovery logic is the broker implementation's responsibility.

## 6. Role and Limitations of Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides abstractions and Spring integration mechanisms for building an OSB API–compliant service broker. The framework handles protocol communication and contract request/response models, allowing the development team to focus on service logic.

In a Spring Boot application, the implementation typically needs to define the catalog, service instance management logic, binding logic, and supporting components for state persistence or provider calls. When the platform sends an OSB request, the framework routes it to the appropriate handler; the broker's business logic performs the actual work on the backing service.

~~~mermaid
flowchart TD
    A[Platform] -->|OSB HTTP request| B[Spring Boot broker]
    B --> C[Spring Cloud Open Service Broker]
    C --> D[Catalog and lifecycle logic]
    D --> E[(Broker state store)]
    D --> F[Provider API / SDK client]
    F --> G[Backing service]
~~~

The framework helps implement the OSB contract in a Spring application, but it does not decide the following on its own:

- How to create provider-specific databases, clusters, queues, or resources.
- How to persist state durably, handle concurrency, and recover after failures.
- Authorization policies, secret protection, and tenant data isolation.
- Retry rules, idempotency, and asynchronous execution at the business layer.
- How the broker is registered with the platform, network setup, TLS, and authentication in the deployment environment.
- Backup, monitoring, billing, usage limits, and operational support policies.

Verify that the Spring Cloud Open Service Broker version in use is compatible with the OSB API version required by the platform. Do not assume every framework version supports every feature or the latest version of the specification. Platform-specific extensions and behaviors must also be tested in a real integration environment.

## 7. Limitations of the Service Broker Model

The OSB API creates a uniform protocol, but it does not turn every service into a product with identical semantics. The limitations below directly affect design and operations.

### 7.1. Protocol Standardization, Not Service Semantics Standardization

Two brokers may publish a service under the OSB API while differing in parameters, performance, availability, backup policies, and billing models. A plan named `production` on one provider is not necessarily equivalent to a `production` plan on another provider.

A platform can use the same workflow for provisioning and binding, yet an application may still depend on backing-service-specific features. Therefore, switching between brokers does not automatically mean migrating applications and data with zero changes.

### 7.2. The Broker Does Not Replace the Data Plane

The broker manages the lifecycle and issues access details. Data transmission, network routing, traffic control, end-to-end encryption, and query performance still depend on the backing service and network infrastructure.

If an application cannot connect to the returned endpoint, a succeeded provision operation alone is not enough to prove the service is ready for the application. You must inspect DNS, network policies, firewalls, TLS, routes, and access permissions in the deployment environment.

### 7.3. No Distributed Transactions or Automatic Rollback

A single operation can involve a database, an IAM system, a secret store, and a cloud platform. The OSB API does not coordinate those systems as one atomic transaction.

The broker must design its own intermediate states, retries, timeouts, compensation, and reconciliation. Some cases cannot be rolled back completely, such as when data has already been written to a database before a subsequent configuration step fails. Such cases require clear handling policies and operator notifications.

### 7.4. Limited Expressiveness of the Instance and Binding Lifecycle

The service instance and binding model fits many infrastructure services, but not every workflow can be expressed naturally with these two concepts.

A workflow involving multiple interdependent resources, multi-stage approvals, or continuous interaction may require a dedicated orchestration layer. The broker can still invoke that workflow, but the platform only sees the operations and states the broker exposes through the OSB API.

### 7.5. Capabilities Depend on the Platform

The OSB API standardizes requests and responses, while the platform decides how to render the catalog, attach services to applications, pass context, handle credentials, and poll asynchronous operations.

Cloud Foundry and an integration layer on Kubernetes can differ in context models, identifiers, and user experience. The broker must understand those differences and be tested against each platform. Never treat a broker working on one platform as proof it will work unchanged on another.

### 7.6. The Broker Becomes a Critical Operational Component

If the broker goes down, the platform may become unable to provision, update, or deprovision services through that broker. Applications that already have connection details can continue talking directly to backing services, but lifecycle management operations will be impacted.

Consequently, the broker must be deployed with appropriate observability, logs, metrics, alerts, state backups, and recovery. Monitor both broker state and provider-side resource state to detect drift.

### 7.7. The OSB API Does Not Provide Complete Governance Out of the Box

The specification does not automatically provide billing systems, global quotas, SLAs, backups, disaster recovery, auditing, cost management, or user support workflows. The broker or surrounding systems must supply these capabilities if operational requirements demand them.

Policies such as per-tenant instance limits, storage quotas, post-deletion data retention periods, and restore procedures must be designed explicitly. Publishing a plan in the catalog does not automatically enforce all of those policies.

## 8. Example: Choosing a Model for a PostgreSQL Service

Suppose an organization provides PostgreSQL to development teams. Each team can choose either the `small` or `production` plan.

1. The broker publishes the PostgreSQL service with both plans in its catalog.
2. The platform displays the catalog to authorized users.
3. A user selects the `small` plan and requests to create a service instance.
4. The broker authenticates and validates the request, persists state, and calls the infrastructure API to create the database.
5. If creation takes time, the broker returns asynchronous processing status; the platform polls `last_operation` until completion.
6. The user attaches the service instance to an application. The platform calls binding; the broker creates a dedicated user and returns connection details.
7. The application uses the issued credentials to connect directly to PostgreSQL.
8. When the application stops using the database, the platform calls unbind to revoke the corresponding user or permissions.
9. When the user requests to delete the service instance, the platform calls deprovision; the broker applies its data policy and deletes the resource.

In this example, the OSB API standardizes how the platform requests services and tracks lifecycles. The broker still has to decide how databases are created, how users are created, backup policies, how data is handled on deletion, and how recovery works if the provider fails.

If the organization wants to use the same broker for Cloud Foundry and Kubernetes, it must verify how each platform sends context, manages bindings, and handles state. Separate adapters or configurations may be required to translate each platform's model into the broker's shared business logic.

## 9. Adoption Decision Table

| Need | Suitability | Rationale |
|---|---|---|
| On-demand provisioning of databases or message brokers | High | Clear service instances, plans, and lifecycle |
| Issuing dedicated credentials per application | High | Bindings represent consumer access grants |
| Managing multiple providers via one protocol | High | OSB API standardizes how the platform calls the broker |
| Services needing slow resource creation and progress tracking | High if platform supports async | Asynchronous operations and status polling can be used |
| A fixed endpoint requiring no provisioning or deprovisioning | Low | Little benefit from instance and binding models |
| Short-lived per-request application tasks | Low | Service instance lifecycle does not fit individual requests |
| Multi-step workflows needing approvals and complex orchestration | Case-by-case | May need a workflow engine or additional orchestration layer |
| Services requiring provider-specific capabilities | Conditional | A common protocol does not eliminate semantic differences across services |

Before choosing the OSB API, the architecture team should be able to answer: which platform will call the broker; which API version is supported; how services and plans are identified; which operations can be asynchronous; where state is persisted; whether retries are safe; what permissions bindings contain; and how data is handled upon deprovision.

## 10. Implementation Checklist

The following checklist can be used during design and integration:

- [ ] The platform or adapter is confirmed to support the OSB API and corresponding version.
- [ ] The broker publishes a catalog with accurate service IDs, plan IDs, and bindability.
- [ ] Provision, update, bind, unbind, and deprovision operations are clearly defined.
- [ ] Backing systems expose the required APIs or automation mechanisms.
- [ ] Instance, binding, and operation states are durably persisted.
- [ ] Retries do not create duplicate resources or credentials.
- [ ] Long-running operations have asynchronous handling and status polling.
- [ ] TLS, authentication, tenant authorization, and secret protection are designed.
- [ ] Recovery mechanisms exist when the broker or provider fails mid-operation.
- [ ] Monitoring, logging, alerting, and resource-state reconciliation procedures exist.
- [ ] Backup, data-deletion, quota, and operational support policies are defined.
- [ ] Tested against each target platform, including timeout, retry, and failure scenarios.

The OSB API is a strong choice when an organization needs a shared contract for a platform to manage services with a clear lifecycle. The model's effectiveness depends on the backing service's automatability, the broker's reliability, how the platform integrates, and the operational policies built around it. Spring Cloud Open Service Broker supports implementing the contract inside a Spring application; provisioning logic, security, state management, and provider integration still must be engineered for each specific system.
