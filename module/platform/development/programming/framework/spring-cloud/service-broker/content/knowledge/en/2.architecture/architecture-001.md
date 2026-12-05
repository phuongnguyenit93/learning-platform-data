# Platform – Broker – Resource Provisioning Architecture

## Context and Objectives

In the Spring Cloud ecosystem, a service broker is an intermediary layer that exposes services that a platform can provision on demand. A platform such as Cloud Foundry or a controller integrating the Open Service Broker API (OSB API) calls the broker to discover services, select a service plan, create a service instance, create a binding for an application, change configuration, or deprovision resources when users no longer need them.

A broker does not necessarily host databases, queues, or Kubernetes clusters itself. It provides a unified contract for the platform to request those resources, then orchestrates downstream systems such as PostgreSQL, Redis, Kafka, object storage, cloud APIs, or Kubernetes. As a result, users work with a consistent provisioning workflow instead of needing to know how to create, configure, grant permissions, and clean up each type of resource across different providers.

This lesson focuses on the platform – broker – resource provisioning architecture in the Spring Cloud Service Broker module. The main objectives are:

- Understand the boundary of responsibilities between the platform, the broker, and the resource provisioning system.
- Understand the catalog, service definitions, and service plans published via the OSB API.
- Trace the lifecycle of provision, update, bind, unbind, and deprovision.
- Design persistent state, asynchronous processing, retries, and idempotency.
- Structure a Spring Cloud Service Broker application into testable layers with swappable backends.
- Integrate the broker with Cloud Foundry and Kubernetes integration models.
- Protect tenant information, credentials, and resource access permissions.

## 1. Overall Architecture

A service broker system typically has three main areas:

1. **Platform:** where users or applications request services. The platform manages identities, organizations, deployment spaces, applications, and request lifecycles at the platform level.
2. **Service broker:** publishes the catalog and implements the OSB API contract. The broker authenticates requests, validates plans, persists state, orchestrates work, and returns results to the platform.
3. **Provisioning backend:** where actual resources are created and operated, such as a database cluster, namespace, queue, bucket, or service account.

~~~mermaid
flowchart LR
    U[User / Application] --> P[Platform]
    P -->|HTTPS + OSB API| A[Spring Cloud Service Broker]
    subgraph Broker["Broker responsibility boundary"]
        A --> S[Authentication and request validation]
        S --> C[Catalog and Plan]
        S --> L[Application Service / Lifecycle]
        L --> R[(Instance, Binding, Operation)]
        L --> O[Outbox / Job Queue]
        O --> W[Worker / Reconciler]
    end
    W --> D[Backend Adapter]
    D --> B[(Database / Cache / Queue / Storage / Kubernetes)]
    P -->|GET last_operation| A
    A --> M[Logs, Metrics, Tracing, Audit]
    W --> M
~~~

The main data flow starts from the platform. The platform sends an HTTP request to an OSB API endpoint. The broker's transport layer validates the API version, authentication credentials, and input payload. Next, the application layer applies business rules, records state, and invokes the corresponding adapter. If an operation takes time, the broker creates a persistent operation and delegates work to a worker. The platform can poll the operation status until the operation completes.

Two types of state must be distinguished:

- **Business state:** the current state of the service instance or binding, such as provisioning, ready, updating, or deprovisioning.
- **Operation state:** the outcome of a specific execution, such as in progress, succeeded, or failed.

An instance can go through many operations over its lifecycle. Therefore, a single status column should not be used to simultaneously represent both the instance and every request that has acted upon it.

## 2. Responsibility Boundaries and Core Concepts

### 2.1. Platform

The platform provides the user interface, manages application lifecycles, and calls the broker according to the OSB API contract. The platform is typically responsible for:

- Displaying the services and plans published by the broker.
- Associating requests with the user's organization, space, or tenant.
- Generating and managing instance and binding identifiers.
- Calling provision, update, bind, unbind, and deprovision.
- Polling asynchronous operations via the last operation endpoint.
- Delivering credentials returned from bind operations to applications using the platform's mechanism.

The platform should not need to know which SQL statements, cloud APIs, or Kubernetes resource structures the backend uses.

### 2.2. Service Broker

The broker is responsible for fulfilling the contract invoked by the platform. Typical responsibilities include:

- Publishing the catalog and valid plans.
- Authenticating requests and checking permissions on the tenant or context.
- Validating the service ID, plan ID, parameters, and plan update eligibility.
- Storing identifiers and state for service instances, bindings, and operations.
- Orchestrating operations to the backend and handling outcomes.
- Providing a status polling endpoint for asynchronous operations.
- Revoking access and cleaning up resources when requested.
- Recording audit logs and emitting metrics for system operations.

The broker is where service product policies are enforced. For example, a plan may restrict storage capacity, connection limits, deployment region, backup policies, or data retention periods. These policies must be validated before the broker calls the backend.

### 2.3. Resource Provisioning System

The backend performs the actual technical operations. For example:

- Creating databases, schemas, or users on PostgreSQL.
- Creating a Redis instance or allocating a database index.
- Creating topics, queues, and access permissions on a messaging system.
- Creating buckets, policies, and access keys on object storage.
- Creating namespaces, Secrets, Deployments, or custom resources in Kubernetes.
- Calling a cloud provider's API to create managed resources.

The broker should communicate with the backend through an adapter. The adapter translates the broker's business commands into provider-specific operations while normalizing errors and results. This structure allows swapping backends without changing the OSB API contract.

### 2.4. Service, Plan, Instance, and Binding

| Concept | Meaning | Example |
|---|---|---|
| Service definition | A category of service provided by the broker | PostgreSQL Database |
| Service plan | A configuration or service tier of a service | Dev, Standard, High Availability |
| Service instance | A specific resource provisioned from a service and plan | Database for the billing application |
| Service binding | An access grant relationship for a consumer to use an instance | Credentials for the billing-api application |
| Operation | A single execution of an action on an instance or binding | Database provision in progress |
| Backend resource | The actual resource in the downstream system | Database and role in PostgreSQL |

A service can have multiple plans. A plan describes how a type of resource is provisioned and its limits. A service instance is the result of a provision request for a specific service and plan. An instance can have multiple bindings if the service allows multiple consumers to share it.

A service instance should not be conflated with a binding. An instance represents the managed resource; a binding represents the permissions or connection details of a single consumer to that resource. When an application is deleted, the broker may need to revoke that application's binding while keeping the instance intact for other applications to continue using.

## 3. Open Service Broker API Contract

The OSB API standardizes communication between the platform and the broker over HTTP. Commonly used endpoints include:

| Action | HTTP endpoint | Purpose |
|---|---|---|
| Fetch catalog | GET /v2/catalog | Read the list of services and plans |
| Provision | PUT /v2/service_instances/{instance_id} | Create a service instance |
| Update | PATCH /v2/service_instances/{instance_id} | Change configuration or plan |
| Deprovision | DELETE /v2/service_instances/{instance_id} | Reclaim a service instance |
| Bind | PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id} | Grant access to a consumer |
| Unbind | DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id} | Revoke a binding |
| Check operation | GET /v2/service_instances/{instance_id}/last_operation | Retrieve the operation status of an instance |

Endpoints for fetching instances or bindings should only be advertised when the broker actually supports the corresponding capability. Request and response details must conform to the OSB API version implemented by the broker.

OSB API requests typically carry the API version header supported by the broker, such as the `X-Broker-API-Version` header. The broker must check this version and handle incompatible cases according to the contract. The broker also needs a request authentication mechanism, usually via credentials issued to the platform when registering the broker.

### 3.1. Provision: Provisioning a Service Instance

The platform sends a PUT request to the service instance endpoint. The instance ID is usually generated by the platform and reused consistently across retries of the same request.

Example request:

~~~http
PUT /v2/service_instances/inst-7f82?accepts_incomplete=true
Authorization: Basic <broker-credentials>
X-Broker-API-Version: <supported-version>
Content-Type: application/json
~~~

~~~json
{
  "service_id": "8b5d3d7a-1f10-4b2c-9e70-7f4e8d0a1001",
  "plan_id": "2b10d3a0-40a0-4b19-a0f4-12a9b8000002",
  "organization_guid": "org-123",
  "space_guid": "space-456",
  "parameters": {
    "storage_gb": 50,
    "backup_enabled": true
  },
  "context": {
    "platform": "cloud-foundry"
  }
}
~~~

The broker processes the request in the following steps:

1. Authenticate the platform and verify permission to call the broker.
2. Verify that the service ID and plan ID exist in the catalog.
3. Verify that the plan belongs to the correct service, parameters are valid, and tenant quota is sufficient.
4. Check whether the instance ID already exists.
5. Record the instance and operation in the data store.
6. Execute or enqueue the backend resource creation job.
7. Return a synchronous response if the resource is already ready, or return an asynchronous response if work continues in the background.

If provisioning completes immediately, the broker returns a success response per the OSB API. If asynchronous execution is needed and the request allows it via `accepts_incomplete=true`, the broker can return HTTP 202 Accepted with an operation token:

~~~json
{
  "operation": "provision-op-001",
  "dashboard_url": "https://broker.example.com/instances/inst-7f82"
}
~~~

The operation token is an identifier for the platform to track the work. This token should be an opaque value; the platform does not need to know how the broker stores or processes operations internally.

If the broker needs to process asynchronously but the request does not allow `accepts_incomplete`, the broker must return an error per the OSB API contract rather than pretending the resource is ready. This informs the platform that it needs to adjust how it sends the request or notify the user.

### 3.2. Polling Asynchronous Operations

When provision, update, or deprovision has not yet completed, the platform polls the last operation endpoint. The request typically includes the `service_id`, `plan_id`, and corresponding operation token.

Example:

~~~http
GET /v2/service_instances/inst-7f82/last_operation?service_id=<service-id>&plan_id=<plan-id>&operation=provision-op-001
Authorization: Basic <broker-credentials>
X-Broker-API-Version: <supported-version>
~~~

The response might indicate:

~~~json
{
  "state": "in progress",
  "description": "Creating database and configuring backup"
}
~~~

When completed:

~~~json
{
  "state": "succeeded",
  "description": "Database is ready"
}
~~~

Operation states are typically represented as `in progress`, `succeeded`, or `failed`. The description should be concise, helpful for operations, and must not contain credentials, secret tokens, or sensitive internal details.

The broker must store operation state persistently. If the application process restarts while the backend is creating the resource, the platform must still be able to query the latest status. An operation cannot live solely in an in-memory variable of a single Spring Boot instance.

### 3.3. Update: Updating an Instance

The platform uses PATCH to change an instance's plan or parameters. The request may contain the new plan ID, new parameters, `previous_values`, and `context`.

The broker needs to clearly define which changes are supported. For example:

- Increasing storage capacity may be supported in place.
- Decreasing capacity may not be supported if the backend cannot shrink safely.
- Switching from a development plan to a production plan may require enabling backups or creating replicas.
- Changing regions may require data migration and cannot be handled as a simple attribute update.

The update workflow should check the current instance state, tenant permissions, plan updateability, and compatibility between the old and new configurations. If a change requires multiple steps, the broker creates a dedicated operation and executes it via a workflow capable of retry or compensation.

A failed update operation should not leave the broker's database record showing the new configuration while the backend still holds the old configuration. The broker needs to store the desired configuration, the applied configuration, and the transition state clearly enough to resume or recover.

### 3.4. Deprovision: Reclaiming an Instance

The platform sends DELETE to ask the broker to reclaim the resource. The broker must verify the service ID, plan ID, and corresponding instance before calling the backend.

Typical steps include:

1. Verify the instance exists and belongs to the corresponding tenant.
2. Check active bindings and apply dependency handling policies.
3. Transition the instance to the deprovisioning state.
4. Revoke or disable backend accounts, access permissions, and resources.
5. Confirm that the resource has been deleted or placed into an unusable state.
6. Save the outcome and finish the operation.

The platform normally performs unbind before deprovision. However, the broker must still protect data and resources against receiving requests out of the expected order. Depending on service policy, the broker may reject deprovision while bindings remain or execute a defined dependent cleanup flow.

Deprovision must be idempotent. If the resource has already been deleted and the platform resends the request due to a timeout, the broker needs to return a result consistent with the completed state rather than trying to recreate it or returning an inconsistent error.

### 3.5. Bind and Unbind

Bind creates a relationship between a service instance and a consumer, usually an application. The broker may create a username/password, grant roles, generate access keys, configure network policies, or provide a set of connection details.

Example bind request:

~~~http
PUT /v2/service_instances/inst-7f82/service_bindings/bind-2a91
Authorization: Basic <broker-credentials>
X-Broker-API-Version: <supported-version>
Content-Type: application/json
~~~

~~~json
{
  "service_id": "<service-id>",
  "plan_id": "<plan-id>",
  "app_guid": "app-789",
  "bind_resource": {
    "app_guid": "app-789"
  },
  "parameters": {
    "role": "read-write"
  },
  "context": {
    "platform": "cloud-foundry"
  }
}
~~~

The bind response can return credentials:

~~~json
{
  "credentials": {
    "hostname": "db.internal.example",
    "port": 5432,
    "database": "billing",
    "username": "billing_app",
    "password": "<generated-secret>",
    "sslmode": "require"
  }
}
~~~

The platform uses this information to supply connection configuration to the application. In Cloud Foundry, binding details typically appear in `VCAP_SERVICES`. In Kubernetes, an adapter or controller may store credentials in a Secret.

Unbind must revoke the granted access. For a database, this operation may delete or lock a role; for object storage, it may revoke an access key or policy; for a queue, it may remove a principal or ACL. Unbind must be safe when sent repeatedly.

Binding is typically designed to complete synchronously and quickly. If a specific integration requires an asynchronous workflow, the OSB API version and platform support must be checked before designing an extended contract. One should not assume all platforms handle async bind the same way as async provision.

## 4. Catalog and Service Plans

The catalog is the directory that the broker publishes to the platform via the `GET /v2/catalog` endpoint. It is the contract describing which services can be requested and the capabilities of those services.

A simple catalog might look like:

~~~json
{
  "services": [
    {
      "id": "8b5d3d7a-1f10-4b2c-9e70-7f4e8d0a1001",
      "name": "managed-postgresql",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "plan_updateable": true,
      "instances_retrievable": true,
      "bindings_retrievable": false,
      "tags": ["database", "sql", "postgresql"],
      "plans": [
        {
          "id": "2b10d3a0-40a0-4b19-a0f4-12a9b8000001",
          "name": "development",
          "description": "Development environment",
          "free": false
        },
        {
          "id": "2b10d3a0-40a0-4b19-a0f4-12a9b8000002",
          "name": "production",
          "description": "Production environment with backup",
          "free": false
        }
      ]
    }
  ]
}
~~~

The IDs in the example are for illustration purposes only. In a real system, service IDs and plan IDs must remain stable across restarts and deployments. You should not generate new IDs every time the broker returns the catalog, because the platform stores those IDs to reference existing instances.

### 4.1. Service Definition

A service definition describes the service product at an overall level. Some important fields include:

- **id:** stable identifier of the service.
- **name:** technical name recognizable by the platform and operators.
- **description:** description of the service's purpose.
- **bindable:** indicates whether the service supports creating bindings.
- **plan_updateable:** indicates whether the broker supports updating the plan for an instance.
- **instances_retrievable:** indicates whether the broker supports retrieving service instance information per OSB API capabilities.
- **bindings_retrievable:** indicates whether the broker supports retrieving binding information per OSB API capabilities.
- **tags:** labels helping the platform categorize or search for services.
- **requires:** declares special capabilities required by the service, if any.
- **metadata:** additional information for UI or integration purposes.

Capabilities in the catalog must accurately reflect actual behavior. For example, do not advertise `bindable` if the broker cannot yet safely create and revoke credentials. Do not advertise `plan_updateable` if the backend has no mechanism to change plans or the broker has not defined a safe transition path.

### 4.2. Service Plan

A plan describes a variant of a service. For a database service, plans may differ in:

- CPU, RAM, and storage capacity.
- Number of concurrent connections.
- Number of replicas and fault tolerance.
- Backup, retention, and recovery policies.
- Region or availability zone.
- Quotas, limits, and service tiers.
- Scaling or monitoring features.

A plan needs a stable ID and clear semantics. The plan name can be displayed to users, while the ID is the technical identifier used in the API. Changing the semantics of a plan currently in use can make older instances hard to manage. For major changes in limits or behavior, consider creating a new plan instead of silently altering the old definition.

### 4.3. Parameters and Schema

Parameters are optional data sent by the platform during provision or update. For example:

~~~json
{
  "storage_gb": 50,
  "region": "ap-southeast-1",
  "backup_enabled": true,
  "maintenance_window": "SUN:02:00"
}
~~~

The broker must validate parameters against the schema and plan policies. It must check data types, minimum/maximum values, required fields, disallowed fields, and backend compatibility. Arbitrary JSON from users must never be forwarded verbatim to cloud management APIs or Kubernetes.

Schemas in the catalog can help the platform render forms and perform early validation. However, the broker must still re-validate on the server side because requests can be sent by other clients or modified after rendering.

## 5. Structuring an Application with Spring Cloud Service Broker

Spring Cloud Open Service Broker provides an integration layer for Spring applications to implement the OSB API contract. The library handles the HTTP communication layer, converts requests into business objects, and translates the results of service implementations into appropriate responses.

A broker application should be separated into layers with clear responsibilities:

~~~mermaid
flowchart TB
    HTTP[OSB HTTP Endpoints]
    HTTP --> LIB[Spring Cloud Service Broker]
    LIB --> CAT[Catalog Service]
    LIB --> SIS[Service Instance Service]
    LIB --> SBS[Service Instance Binding Service]
    CAT --> CFG[Catalog Configuration]
    SIS --> APP[Application Services]
    SBS --> APP
    APP --> DOMAIN[Domain Model and Policies]
    APP --> REPO[(Repositories)]
    APP --> WF[Workflow / Operation Coordinator]
    WF --> ADAPTERS[Provisioning Adapters]
    ADAPTERS --> TARGETS[Database, Cache, Queue, Cloud, Kubernetes]
~~~

### 5.1. Catalog Service

The catalog service returns the list of service definitions and plans supported by the broker. The catalog should be built from controlled configuration or stable product data. If the catalog varies by environment, those changes should be managed as product configuration changes.

The catalog should not call resource-creation APIs. Its job is to describe what the broker can provide.

### 5.2. Service Instance Service

The service instance service handles requests related to the instance lifecycle, typically including:

- Creating an instance.
- Fetching an instance if the capability is advertised.
- Updating an instance.
- Deprovisioning an instance.
- Returning the latest operation status.

In Spring Cloud Service Broker, these roles are represented through abstractions such as `CatalogService` and `ServiceInstanceService`. The application implements the corresponding logic, while the library handles connecting that logic to the OSB API protocol.

### 5.3. Binding Service

The service instance binding service handles creating and revoking bindings. This component should call a dedicated business service to generate credentials and apply access permissions. The logic to create users, roles, keys, or ACLs should reside in a backend adapter or domain service rather than directly inside the HTTP endpoint.

### 5.4. Application Service and Backend Adapter

The application service orchestrates use cases. For example, `ProvisionService` receives a normalized provision command, checks policies, creates an instance record, creates an operation, and emits an event requesting a worker to perform the work.

A backend adapter encapsulates communication with a provider. An internal interface might be designed as follows:

~~~java
public interface ResourceProvisioner {
    ProvisionOutcome provision(ProvisionCommand command);

    UpdateOutcome update(UpdateCommand command);

    DeprovisionOutcome deprovision(DeprovisionCommand command);

    BindingCredentials bind(BindCommand command);

    void unbind(UnbindCommand command);
}
~~~

This is an illustrative interface for the project's application layer. Actual data types and signatures should be adjusted according to the backend, library version, and asynchronous model in use.

Multiple adapters can implement this interface:

- `PostgreSQLProvisioner` creates databases and database roles.
- `RedisProvisioner` creates namespaces or ACL users.
- `KubernetesProvisioner` creates custom resources or resources within a namespace.
- `CloudStorageProvisioner` creates buckets and access policies.

The application service does not need to know the details of each backend API. It works solely with commands and outcomes at the business level.

### 5.5. Illustrating Provision Orchestration

The following code snippet illustrates the idea of recording a request and creating persistent work. This is illustrative code for the business flow, not a complete implementation of the library's interface:

~~~java
public ProvisionResult provision(ProvisionCommand command) {
    return transactionTemplate.execute(transaction -> {
        ServiceInstance existing =
                instanceRepository.findById(command.instanceId());

        if (existing != null) {
            if (existing.matches(command)) {
                return ProvisionResult.replay(existing.operationId());
            }
            throw new InstanceConflictException(command.instanceId());
        }

        ServiceInstance instance =
                ServiceInstance.provisioning(command);

        BrokerOperation operation =
                BrokerOperation.pendingProvision(command.instanceId());

        instanceRepository.save(instance.withOperation(operation.id()));
        operationRepository.save(operation);
        outboxRepository.save(
                OutboxEvent.provisionRequested(operation.id(), command));

        return ProvisionResult.accepted(operation.id());
    });
}
~~~

The database transaction only records the state, operation, and outbox event. A worker reads the event and calls the backend. This approach prevents HTTP requests from holding connections open for the entire resource-creation duration and avoids losing work when the application process restarts.

If the application uses the reactive API of Spring Cloud Service Broker, it must follow the rule of not performing long blocking calls directly on the event loop. Work can be offloaded to an appropriate scheduler or a separate worker. A database creation operation taking several minutes should not occupy an HTTP processing thread for that entire duration.

## 6. Data Model and State Management

The broker needs a persistent store to track business objects. A reference relational model includes:

| Table | Key data | Purpose |
|---|---|---|
| service_instance | instance_id, service_id, plan_id, tenant, state, backend_ref, version | Manage instance lifecycle |
| service_binding | binding_id, instance_id, consumer_id, state, secret_ref, version | Manage consumer permissions |
| broker_operation | operation_id, target_id, operation_type, state, attempt, description | Track each operation |
| idempotency_record | key, request_fingerprint, result_ref | Identify duplicate requests |
| outbox_event | event_id, aggregate_id, event_type, payload, published_at | Emit work persistently |

It is not mandatory to create these exact five tables in every project. What matters is storing the state of instances, bindings, and operations along with a recoverable work-dispatch mechanism.

### 6.1. Service Instance States

A simple internal state machine can be:

~~~mermaid
stateDiagram-v2
    [*] --> PROVISIONING
    PROVISIONING --> READY
    PROVISIONING --> FAILED
    READY --> UPDATING
    UPDATING --> READY
    UPDATING --> FAILED
    READY --> DEPROVISIONING
    FAILED --> DEPROVISIONING
    DEPROVISIONING --> DELETED
    DEPROVISIONING --> FAILED
~~~

Meaning of the states:

- `PROVISIONING`: the broker has received the request and is creating the resource.
- `READY`: the resource has been confirmed ready.
- `UPDATING`: the broker is changing the configuration or plan.
- `DEPROVISIONING`: the broker is reclaiming the resource.
- `DELETED`: the resource has been reclaimed.
- `FAILED`: the latest operation failed and retryability or manual intervention must be determined.

In practice, it may be necessary to distinguish between `FAILED_RETRYABLE` and `FAILED_TERMINAL`, or store the desired state separately from the state observed from the backend. An instance should not transition to `READY` merely because the resource-creation command was sent; there must be evidence that the backend completed according to the service's readiness criteria.

### 6.2. Binding States

Bindings have their own lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> BINDING
    BINDING --> BOUND
    BINDING --> FAILED
    BOUND --> UNBINDING
    UNBINDING --> UNBOUND
    UNBINDING --> FAILED
~~~

A binding is only considered `BOUND` after the broker has created access permissions and saved a reference to the credentials to be returned. If creating the user succeeds but saving the binding record fails, the broker must have a way to recover or revoke the newly created user.

### 6.3. Operation Record

Each operation should store at minimum:

- Operation ID and operation type.
- Target instance ID or binding ID.
- Current state.
- Created, updated, and completed timestamps.
- Attempt count and normalized error information.
- Reference to the backend resource if needed.
- Request fingerprint or idempotency key.
- Data version to detect concurrent updates.

Do not store passwords, access tokens, or raw secrets in descriptions and logs. If an operation needs credentials to resume, use a secret manager or an appropriate encryption mechanism.

## 7. Asynchronous Processing and Reliability

Provisioning often takes longer than the processing time of an HTTP request. For instance, creating a managed database might involve provisioning networking, storage, the database engine, users, backup policies, and verifying connectivity. Keeping the request open until all steps finish exposes the broker to timeouts at the load balancer, platform, or client.

For long-running operations, an asynchronous model is usually more suitable:

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Broker API
    participant DB as Broker Database
    participant Q as Outbox / Queue
    participant W as Worker
    participant R as Resource Backend

    P->>B: PUT service_instances
    B->>DB: Save instance and operation
    B->>Q: Write outbox event
    B-->>P: 202 Accepted + operation
    Q->>W: Dispatch job
    W->>R: Provision resource
    R-->>W: Result
    W->>DB: Update instance and operation
    P->>B: GET last_operation
    B->>DB: Read state
    B-->>P: in progress / succeeded / failed
~~~

### 7.1. Why Persistent Operations Are Needed

A workflow can be interrupted by:

- Broker process restarts.
- Worker losing connection to the queue.
- Backend API timing out after receiving a command.
- Network interruption while the broker waits for a result.
- The platform resending a request because it did not receive a response.
- A multi-step operation where only some steps have completed.

If state is kept only in memory, the broker cannot reliably recover from these situations. Operation records, an outbox, and workers allow work to resume after a process restarts.

### 7.2. Retry and Backoff

Retries should only be applied to recoverable errors, such as network timeouts, temporary rate limits, or temporary backend unavailability. Errors like invalid input, non-existent plans, or tenant quota exhaustion usually cannot be resolved by continuous retrying.

A retry strategy should include:

- Maximum attempt count.
- Exponential backoff combined with jitter.
- Classification of retryable vs. terminal errors.
- Per-call timeouts for backend calls.
- Dead-letter queue or an intervention-required state when limits are exceeded.
- Audit records of attempt counts and causes.

Before retrying a timed-out backend call, the broker needs to determine whether the backend already executed the operation. A timeout does not prove the operation failed. Calling resource creation again without checking can cause the broker to create duplicate resources.

### 7.3. Reconciliation

Reconciliation is the process of comparing the desired state in the broker against the actual state of the backend. A worker or controller can periodically check for:

- An instance in `PROVISIONING` where the resource already exists on the backend.
- A `READY` instance whose backend resource no longer exists.
- An operation stuck beyond its allowed duration.
- A binding revoked on the backend that the broker has not yet updated.
- A resource created successfully where the broker failed to save the backend reference.

Reconciliation helps the system self-heal from failures occurring between two systems without a shared distributed transaction.

## 8. Idempotency and Duplicate Request Handling

The platform may resend the same request when a response is lost or times out. The broker must ensure that repeated requests do not create multiple resources or multiple unintended credentials.

Idempotency means that processing the same business request multiple times leads to one consistent outcome. In the OSB API, the instance and binding identifiers supplied by the platform are key foundations for the broker to detect duplicate requests.

For example, the platform sends two `PUT` provision requests with the same instance ID:

- If the instance does not yet exist, the broker creates one instance and one operation.
- If the instance already exists with the same service, plan, and an equivalent request, the broker returns the result corresponding to the current or completed operation.
- If the instance ID belongs to a request with a conflicting service, plan, or parameters, the broker returns a conflict error per the contract.

Several commonly used techniques include:

1. **Unique constraint:** place unique keys on instance ID and binding ID so the database prevents duplicate records.
2. **Request fingerprint:** normalize key fields and compute a hash to identify identical or differing requests.
3. **Idempotency key:** store the key and outcome of an execution so repeated requests can receive the previous result.
4. **Backend resource naming:** name backend resources using stable identifiers or attach tags containing the instance ID.
5. **Optimistic locking:** use a version field to prevent two workers from updating the same instance unaware of each other's changes.
6. **Distributed lock or lease:** use when it is necessary to guarantee only one worker orchestrates a given instance at a time.

You cannot rely on a single database lock to guarantee exactly-once execution across multiple independent systems. A typical scenario is when the backend creates a database successfully, but the broker loses connection before saving the result. The next retry must locate the already-created database based on the instance ID or stable metadata, then continue updating state instead of creating a second database.

A useful principle is to design the system around at-least-once delivery combined with idempotent handlers. A queue may deliver an event multiple times; the worker must still ensure the same event does not cause repeated side effects.

## 9. Security and Tenant Isolation

Because the broker sits between the platform and resource management systems, it holds significant privileges. A flaw in authentication or tenant verification could allow one application to access another application's data.

### 9.1. Communication Authentication

- Allow communication only over TLS.
- Issue separate credentials for each platform or environment.
- Store credentials in a secret manager, never in source code.
- Maintain a process for rotating and revoking credentials.
- Restrict the broker account's permissions to only what is necessary.
- Protect administrative and internal endpoints from unnecessary public access.

The `X-Broker-API-Originating-Identity` header can provide information about the user or request origin for auditing. The broker needs to understand the format and source of this header, while never relying on a single header value as an authentication mechanism replacing platform credentials and authorization checks.

### 9.2. Tenant Isolation

Context typically carries information about the platform, organization, space, or namespace. The broker should normalize the context into an internal tenant model and enforce authorization checks on every operation.

For example, when receiving a `DELETE` instance request, the broker must verify that the instance belongs to an authorized tenant. It must not simply check whether the instance ID exists and immediately tell the backend to delete the resource.

Key principles:

- Attach the tenant ID to instance and binding records.
- Verify permissions before reading, updating, or reclaiming resources.
- Do not allow parameters to override the tenant identity provided by the platform.
- Isolate backend credentials across tenants if required by the security model.
- Enforce quotas and rate limits per tenant.
- Record audit logs for creation, permission grants, modifications, and reclamation.

### 9.3. Credential Management

Credentials returned during bind are sensitive data. The broker needs to:

- Generate secrets using an appropriate cryptographic random source.
- Store secrets in a secret manager or store encrypted data when retrieval is needed.
- Restrict secret read permissions and log audit events upon access.
- Never write secrets into logs, traces, exceptions, or metric labels.
- Maintain rotation and revocation policies.
- Never return credentials from another binding when receiving duplicate requests or requests with conflicting IDs.

If the platform requires retrieving a binding again, the broker must design credential lookup consistent with the advertised capability. If retrieval is not needed, it can store a secret reference instead of storing plaintext in the binding table.

### 9.4. Parameter Validation and Abuse Prevention

Parameters must not be treated as trusted input. The broker needs to validate schemas, limit request sizes, whitelist allowed fields, and validate every value before calling the backend.

If the broker calls a user-supplied URL, it must defend against SSRF by validating the scheme, host, IP address, DNS resolution, and restricting destination networks. If the broker creates Kubernetes resources, avoid concatenating raw input directly into resource names, labels, annotations, or manifests without sanitization.

## 10. Integration with Cloud Foundry and Kubernetes

The OSB API is a common communication contract, yet each platform has its own way of managing users, context, and lifecycles. The broker should keep business logic platform-independent, then use adapters to translate platform context and characteristics into an internal model.

### 10.1. Cloud Foundry

Cloud Foundry has a direct service broker integration model. Administrators register the broker with its endpoint and credentials, then grant access to service plans for users or organizations.

Typical flow:

1. Cloud Controller fetches the catalog from the broker.
2. A user selects a service and plan to create a service instance.
3. Cloud Controller calls provision with organization and space information.
4. The broker creates the resource or returns an asynchronous operation.
5. Cloud Controller polls last operation if needed.
6. When an application requests a bind, Cloud Controller calls the binding endpoint.
7. The broker returns credentials and Cloud Foundry provides them to the application, typically via `VCAP_SERVICES`.
8. When an application removes a binding or a user deletes the instance, Cloud Controller calls unbind and deprovision according to the lifecycle.

The broker can use Cloud Foundry context to partition resources, enforce quotas, or attach metadata. However, business logic should not depend rigidly on a single context structure. Context should be translated into a clear internal model so other platforms can be integrated later.

### 10.2. Kubernetes

Kubernetes does not natively provide an OSB service broker API like Cloud Foundry. There was a Service Catalog model that integrated the OSB API with Kubernetes via resources such as `ServiceInstance` and `ServiceBinding`. This is a historical integration model; when deploying on modern clusters, verify which controllers and Service Catalog versions are currently supported.

Another integration approach is building a custom controller or adapter. The controller watches a Custom Resource Definition (CRD) describing service requests, then calls the broker's OSB API. For example:

- One custom resource represents a service instance.
- Another custom resource represents a binding.
- The controller translates the spec into provision or bind requests.
- Operation status is reflected in the resource's status and conditions.
- When the resource is deleted, a finalizer ensures the controller calls deprovision or unbind before Kubernetes permanently removes the object.
- Credentials are stored in a Kubernetes Secret and granted only to workloads that need them.

Illustrative flow:

~~~mermaid
flowchart LR
    U[Developer applies YAML] --> API[Kubernetes API Server]
    API --> CRD[Service Request CRD]
    CRD --> C[Broker Integration Controller]
    C -->|OSB API| B[Service Broker]
    B --> P[Provisioning Backend]
    P --> R[Actual Resource]
    B --> C
    C --> ST[CR Status / Conditions]
    C --> SEC[Kubernetes Secret]
    SEC --> APP[Workload]
~~~

When designing a Kubernetes integration, clearly define:

- Whether the resource scope is namespaced or cluster-scoped.
- How the namespace UID and tenant identity are passed to the broker.
- How the controller handles retries and backoff.
- How finalizers behave when the broker is unreachable.
- How Secrets are created, updated, rotated, and deleted.
- Whether the controller can recover state after a restart.
- Which RBAC permissions are needed to read CRDs, create Secrets, and call the broker.

One should not assume every Kubernetes resource automatically becomes a service instance. The broker still needs to define the catalog, plans, provisioning policies, and mapping between OSB API operations and cluster resources.

### 10.3. Keeping Business Logic Platform-Independent

If multiple platforms need to be supported, normalize the context into an internal object:

~~~java
public record TenantContext(
        String platform,
        String organizationId,
        String spaceId,
        String namespaceId,
        String consumerId
) {}
~~~

This is an illustrative model. Actual fields depend on the platforms and tenant isolation policies. A Cloud Foundry adapter can populate `organizationId` and `spaceId`; a Kubernetes adapter can populate `namespaceId` and the cluster identifier. The application service works only with the validated and normalized `TenantContext`.

## 11. Errors, Observability, and Operations

The broker needs to distinguish input errors, authorization errors, state errors, and backend errors. Error mapping should adhere to the HTTP status codes and error responses of the OSB API.

| Scenario | Common handling |
|---|---|
| Malformed request or missing data | 400 Bad Request |
| Missing or invalid credentials | 401 Unauthorized |
| Unauthorized for tenant or resource | 403 Forbidden |
| Instance or binding does not exist | 404 Not Found |
| ID already used for a conflicting request | 409 Conflict |
| Operation invalid for current state or capability | 422 Unprocessable Entity |
| Backend temporarily unavailable | 503 Service Unavailable or appropriate gateway error |
| Unexpected error inside the broker | 500 Internal Server Error |

Stack traces or internal connection details should not be returned in responses. Responses should include an error code and description sufficient for the platform or operator to understand how to proceed without leaking sensitive data.

### 11.1. Logging and Tracing

Every request should carry a correlation ID or trace ID propagating from the platform through the broker, worker, and backend adapter. Logs should help answer:

- Who or which platform sent the request?
- Which instance or binding did the request affect?
- Which operation was created?
- Which worker is processing it?
- Which backend was called?
- At which step did the operation fail?
- How many retry attempts occurred?

Do not include credentials, access tokens, passwords, or sensitive parameter data in logs. Instance, operation, and tenant identifiers should be logged according to the system's data protection policies.

### 11.2. Metrics

Some useful metrics include:

- Request count by endpoint and HTTP outcome.
- Processing duration for provision, update, bind, and deprovision.
- Number of active operations and stuck operations.
- Operation success/failure rate.
- Retry count by backend type.
- Queue lag and age of the oldest message.
- Number of instances by state and plan.
- Counts of authentication, authorization, and quota errors.

Do not use instance IDs, user IDs, or secrets as metric labels because of high cardinality and potential information leakage.

### 11.3. Audit

Audit logs record changes affecting resources: creating instances, changing plans, issuing bindings, revoking bindings, and deprovisioning. Records should include the actor or platform, tenant, resource ID, operation ID, timestamp, and outcome. Audit logs must be protected from unauthorized modification and retained for an appropriate period.

## 12. Example of a Complete Lifecycle Flow

Suppose a development team needs a PostgreSQL database for the billing application.

1. The platform reads the catalog and displays the `managed-postgresql` service along with its plans.
2. The user selects the `production` plan and submits an instance creation request.
3. The broker validates the tenant, quota, service ID, plan ID, and parameters.
4. The broker saves the instance in the `PROVISIONING` state, creates an operation, and emits an outbox event.
5. The worker calls the PostgreSQL backend to create the database, configure backups, and create required administrative details.
6. The worker confirms the backend is ready, saves the backend reference, and transitions the instance to `READY`.
7. The platform polls last operation and receives the `succeeded` state.
8. The application requests a bind. The broker creates a dedicated database role, stores a secret reference, and returns credentials.
9. The platform delivers the credentials to the application.
10. When storage needs to be increased, the platform calls update. The broker creates a new operation and orchestrates the backend.
11. When the application no longer uses the database, the platform calls unbind to revoke the role.
12. When the user deletes the service instance, the broker performs deprovision and confirms the resource has been reclaimed.

This flow shows that the broker manages both resources and resource usage permissions. Creating a database alone is not enough; the broker must also ensure credentials are issued to the right consumer, can be revoked, and cannot be reused after a binding has ended.

## 13. Architectural Decisions to Clarify

When building a real-world broker, the development team needs to align on several decisions before implementation:

**Source of truth for state:** where does the broker store desired state, operation state, and backend references? When the broker and backend are out of sync, how will the reconciliation process determine the true state?

**Provisioning strategy:** which operations can complete synchronously, and which require async? What is the maximum wait time? How will the platform receive operation tokens and poll status?

**Idempotency:** how are instance IDs and binding IDs used as keys? Which fields comprise the request fingerprint? Can the backend locate an already-created resource after a timeout?

**Update and rollback:** which plans can transition to which other plans? Are any changes irreversible? When the third step fails after the first two steps succeed, will the broker resume, compensate, or require manual intervention?

**Permissions and credentials:** does the broker create a separate backend identity per binding or share one? Where are secrets stored? Who can retrieve them and when does rotation happen?

**Deprovision:** are resources deleted immediately or is there a retention period? Do backups need to be kept? How are remaining bindings or an unresponsive backend handled?

**Platform integration:** which context fields are mandatory? Which capabilities are advertised in the catalog? Does the platform support the required OSB API version and async flows?

These decisions must be reflected in the domain model, catalog, and workflows. Handling them solely inside controllers will make the system difficult to keep consistent when adding new backends or platforms.

## 14. Common Design Pitfalls

- **Storing operations in memory:** restarting the broker loses the ability to track running jobs.
- **Calling the backend directly during long requests:** prone to timeouts and ties up HTTP resources unnecessarily.
- **Lacking idempotency:** platform retries can create multiple databases, buckets, or credentials.
- **Updating state before backend confirmation:** the broker may report `READY` while the resource is not yet usable.
- **Conflating instances and bindings:** makes it difficult to revoke access for one consumer while keeping the resource for another.
- **Unstable catalog:** changing service IDs or plan IDs can break references to existing instances.
- **Trusting client parameters:** can lead to quota bypass, excessive privilege grants, or out-of-policy resource creation.
- **Logging credentials:** leaks access secrets via log aggregation or tracing.
- **No reconciliation:** broker state can drift from the backend for long periods after timeouts or crashes.
- **Tight coupling to Cloud Foundry or Kubernetes:** makes business logic hard to reuse when integrating other platforms.

## Conclusion

The service broker architecture creates a contract layer between platforms and resource provisioning systems. The OSB API standardizes how catalogs are published, plans are selected, and service instance and binding lifecycles are managed. Spring Cloud Service Broker helps implement this contract in Spring applications, while application services, domain models, and backend adapters handle policies and business operations.

A reliable broker needs persistent state storage, asynchronous operation support, safe duplicate-request handling, tenant isolation, and the ability to recover when backends or networks fail. When these responsibilities are organized into clear layers, the broker can integrate with Cloud Foundry, Kubernetes, or other platforms while maintaining a consistent resource provisioning model.
