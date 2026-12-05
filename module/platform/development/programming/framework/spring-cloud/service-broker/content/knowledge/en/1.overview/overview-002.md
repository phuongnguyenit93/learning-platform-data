# The Self-Service Resource Problem and the Role of a Service Broker

An application often requires many resources outside its source code: a PostgreSQL database, Redis, a message queue, object storage, or a search service. When every request must go through an operations team to create resources, issue accounts, distribute connection details, and decommission them when no longer needed, development slows down and becomes harder to control. A service broker solves this problem by providing a standard interface so platforms can request to create, modify, connect to, and delete resources in a controlled, self-service manner.

In the `SPRING_CLOUD_SERVICE_BROKER` module, we build a broker using the Spring Cloud ecosystem and conform to the **Open Service Broker API (OSB API)**. The focus is not just creating a REST API, but also managing the resource lifecycle, operation state, asynchronous processing, idempotency, credential security, and integration with deployment platforms such as Cloud Foundry or Kubernetes.

## Learning Objectives

After this lesson, you will be able to:

- Explain why platforms need a self-service resource mechanism and how a service broker participates in that workflow.
- Distinguish between service, service plan, service instance, and service binding.
- Identify the main operations of the OSB API: catalog, provision, update, deprovision, bind, and unbind.
- Understand why a provisioning operation may need asynchronous handling, and how the platform tracks the result.
- Explain how a broker avoids creating duplicate resources when a platform resends a request, while protecting credentials.
- Describe the role of Spring Cloud Open Service Broker in implementing the OSB API contract.

## 1. The Self-Service Resource Problem

Imagine a development team preparing to deploy an e-commerce application. The application needs a database, a cache, and a message queue. If the workflow is completely manual, the development team must submit a request, wait for an operator to choose the configuration, create the resources, set up access permissions, and send connection details through another channel. Whenever a new test environment is needed, capacity needs to increase, or a resource is retired, the process repeats.

This approach creates several problems:

- **Long wait times:** the development team depends on the operations team's schedule and workload.
- **Lack of consistency:** each person may create resources with different configurations, naming conventions, and security policies.
- **Difficult access control:** connection details might be shared manually, granted excessive privileges, or not revoked on time.
- **Orphaned resources:** test environments have ended, yet databases, accounts, or storage volumes still exist and continue incurring costs.
- **Difficult auditing:** the platform lacks a unified history of who requested a resource, which environment it belongs to, and whether the operation completed.

Self-service allows users to request resources via a platform UI or API without performing manual operational steps one by one. However, self-service does not mean users have unrestricted permission to create any resource. The platform still needs to enforce an approved service catalog, limits by organization or environment, quotas, access policies, and activity logging.

For example, a developer selects the PostgreSQL service with the `small` plan in the catalog. The platform sends the request to the broker. The broker validates the request, calls the PostgreSQL provisioning system to create the database, and reports the status. Next, the application requests a binding to receive connection details. When the environment is no longer needed, the platform calls the operations to remove the binding and delete the instance.

## 2. What Is a Service Broker?

A service broker is an intermediary component that provides a unified API contract between the platform and the system that actually creates resources. The broker receives requests from the platform, translates them into operations appropriate for the service provider, tracks the result, and returns status in a format the platform understands.

The broker typically belongs to the **control plane**: it orchestrates resource creation and management. Application data is still handled by backing services such as PostgreSQL, Redis, or Kafka; the broker does not necessarily store or transport the application's business data.

A typical workflow has four components:

1. **User or application:** selects a service and plan, and requests access.
2. **Platform:** presents the catalog, receives requests, identifies the identity and organization/environment context, and calls the broker.
3. **Service broker:** implements the OSB API contract, validates requests, orchestrates the lifecycle, persists state, and manages binding information.
4. **Provider or backing system (backing service):** actually creates and operates the database, cache, queue, or other resource.

For example, a broker might call the management API of a PostgreSQL cluster to create a database and user. For another service, the broker might call a cloud provider's API to create a storage bucket. The platform does not need to know the specific details of each provider; it only needs to understand the broker contract.

The broker is responsible for advertising available services and plans, executing lifecycle operations, managing state, handling errors, and providing access information during binding. The service provider is responsible for actual resource provisioning capability, capacity, availability, and operational characteristics of that resource. This boundary makes it possible to change providers without forcing applications to change how they request services.

## 3. Core Concepts

| Concept | Meaning | Example |
|---|---|---|
| **Service** | A type of service that the broker offers in its catalog. | `postgresql`, `redis`, `message-queue` |
| **Service plan** | A configuration or service tier describing features, limits, capacity, or quality level. | `small`, `standard`, `high-availability` |
| **Service instance** | A specific resource created from a service and plan. | Database `orders-db` created under the `small` plan |
| **Service binding** | An access-granting relationship between an application and a service instance; usually includes credentials. | User/password and JDBC URL for the `orders-api` application |

Services and plans describe what users can choose. An instance is a provisioned resource. A binding describes how an application is permitted to use that resource. An instance can have multiple bindings if the service and policy allow it; each binding can have its own credentials to make limiting and revoking permissions easier.

Not every service supports binding. A service may provide a shared endpoint or another access mechanism. The broker must declare binding capability in the catalog so the platform does not send operations that the service does not support.

## 4. Open Service Broker API Standardizes Communication

The Open Service Broker API is an HTTP REST contract for platforms to manage services through a broker. Thanks to a shared contract, the platform does not need to integrate a separate API for each type of database, cache, or cloud service. The broker is responsible for mapping standard requests to the provider's API or management tools.

The main operations include:

| Operation | HTTP Endpoint | Purpose |
|---|---|---|
| Get catalog | `GET /v2/catalog` | Publishes the services and plans supported by the broker. |
| Provision | `PUT /v2/service_instances/{instance_id}` | Creates a service instance. |
| Update | `PATCH /v2/service_instances/{instance_id}` | Changes the plan or parameters permitted by the service. |
| Deprovision | `DELETE /v2/service_instances/{instance_id}?service_id={service_id}&plan_id={plan_id}` | Revokes and releases the service instance. |
| Bind | `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Grants access to an application or consumer. |
| Unbind | `DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}?service_id={service_id}&plan_id={plan_id}` | Revokes access granted through a binding. |
| Poll operation | `GET /v2/service_instances/{instance_id}/last_operation?operation={operation}` | Returns the status of an instance operation that is being or has been processed. |

The endpoints live under the `/v2` prefix of the OSB API. Requests also carry the `X-Broker-API-Version` API version header so the broker and platform agree on the contract version being used. Under the OSB API contract, the broker must support HTTP Basic Authentication; communication should be protected with HTTPS to safeguard credentials in transit. Deprovision and unbind requests pass `service_id` and `plan_id` as query parameters. When the platform allows asynchronous operations, the request sends `accepts_incomplete=true`; if the broker returns an `operation`, the platform passes that identifier when calling `last_operation` to track the exact operation.

### 4.1. Catalog and Service Plans

The catalog tells the platform which services the broker provides, whether a service supports binding, and which plans can be chosen. A condensed catalog might look like this:

```json
{
  "services": [
    {
      "id": "svc-postgres",
      "name": "postgresql",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "plan_updateable": true,
      "plans": [
        {
          "id": "plan-small",
          "name": "small",
          "description": "Suitable for development and testing environments"
        },
        {
          "id": "plan-standard",
          "name": "standard",
          "description": "Designed for applications with steady workloads"
        }
      ]
    }
  ]
}
```

The `id` fields are stable identifiers that the platform uses in lifecycle requests. Names and descriptions help users understand the options; `bindable` indicates whether the service supports binding; `plan_updateable` indicates whether the broker supports changing plans under the contract. A plan should represent meaningful differences such as capacity, connection limits, availability, or features. A broker should not advertise a plan if it cannot fulfill that plan's commitments.

### 4.2. Provisioning a Service Instance

When a user selects a service and plan, the platform sends a provision request. Example request body:

```json
{
  "service_id": "svc-postgres",
  "plan_id": "plan-small",
  "organization_guid": "org-42",
  "space_guid": "space-dev",
  "parameters": {
    "database_name": "orders",
    "storage_gb": 10
  }
}
```

`service_id` and `plan_id` reference the catalog. `organization_guid` and `space_guid` provide the context where the resource is requested. `parameters` holds service-specific options; the broker must validate them against its schema and policies rather than blindly trusting every value from the client.

`instance_id` is in the URL and managed by the platform. The broker uses this identifier to link the request, the underlying resource, and the state record. If the operation finishes quickly, the broker can return a synchronous success result. If it takes longer, the broker can accept the request in asynchronous mode when the platform sends `accepts_incomplete=true`, then return `202 Accepted` along with an `operation` identifier for the platform to poll.

### 4.3. Bind and Unbind

Provision creates the resource; bind grants permission for a consumer to use that resource. For example, after creating a database, the broker can create a dedicated database user, set permissions on the database, and return credentials:

```json
{
  "credentials": {
    "uri": "postgresql://db.example.internal:5432/orders",
    "username": "orders_app_7",
    "password": "<secret>",
    "sslmode": "require"
  }
}
```

This is illustrative data; real credentials must be generated and stored securely. The platform delivers the connection details to the application according to the platform's configuration mechanism. When the application stops using the service, unbind revokes the corresponding permissions or credentials. Unbind does not mean deleting the database: the service instance can still exist and be bound by another consumer.

### 4.4. Update and Deprovision

Update allows changing the plan or parameters supported by the broker, such as increasing storage. The broker must check transition eligibility, plan limits, and current state before executing. If the service does not support updating a property, the broker must clearly reject the request instead of silently applying a different configuration.

Deprovision asks the broker to decommission the service instance and release underlying resources. Depending on policy, this may include deleting the database, revoking users, releasing addresses, or deleting data. This is a high-impact operation, so it requires authentication, authorization checks, audit logging, and an appropriate data retention policy.

## 5. Lifecycle and Interaction Flow

A common lifecycle begins with the platform reading the catalog, then provisioning an instance, creating a binding for an application, and finally removing the binding and deprovisioning the instance when it is no longer used.

```mermaid
sequenceDiagram
    autonumber
    actor Dev as Developer
    participant Platform as Platform
    participant Broker as Service broker
    participant Provider as Service provider

    Dev->>Platform: Select service and plan
    Platform->>Broker: GET /v2/catalog
    Broker-->>Platform: List of services and plans
    Platform->>Broker: PUT service_instances/{id}
    Broker->>Provider: Create resource
    Provider-->>Broker: Provisioning result
    Broker-->>Platform: 201 or 202 + operation
    opt Asynchronous operation
        Platform->>Broker: GET last_operation
        Broker-->>Platform: in progress / succeeded / failed
    end
    Platform->>Broker: PUT service_bindings/{binding_id}
    Broker->>Provider: Create permissions and credentials
    Provider-->>Broker: Binding details
    Broker-->>Platform: Credentials
    Platform-->>Dev: Configure access for application
    Note over Platform,Provider: At teardown: unbind first, then deprovision instance
```

The platform orchestrates the user experience; the broker is responsible for fulfilling the contract and interacting with the provider. In a real implementation, the broker needs to persist the relationship between `instance_id`, `binding_id`, the underlying resource, and the corresponding organization/space so that it can handle updates, retries, and deprovisioning accurately.

## 6. State Management and Asynchronous Processing

Creating a database, provisioning a cache cluster, or configuring a queue can take longer than the platform's HTTP timeout. Keeping a request open until everything completes increases the risk of timeouts. When a client times out, the broker may have already finished creating the resource while the platform never receives the response; if the platform resends the request and the broker does not manage state well, duplicate resources can appear.

With asynchronous processing, the broker accepts the request, records the operation, and returns an `operation` identifier. A worker performs the work in the background. The platform calls the `last_operation` endpoint to poll the status until the operation finishes. The standard states in the response are `in progress`, `succeeded`, and `failed`.

For example, the broker might return a response like:

```json
{
  "operation": "provision-job-104"
}
```

While processing, `last_operation` might return:

```json
{
  "state": "in progress",
  "description": "Creating database and configuring access permissions"
}
```

When finished, the state transitions to `succeeded`; if it cannot complete, the broker returns `failed` with an appropriate error description. Do not include passwords, tokens, or sensitive data in the description field or in logs.

A design might manage instance states such as `provisioning`, `active`, `updating`, `deleting`, and `failed`; operations might have their own states such as `queued`, `running`, `succeeded`, or `failed`. This is the broker's internal model, which must map consistently to OSB API states. State persistence must survive restarts; operations should not be kept solely in a single process's memory.

A reliable processing workflow typically follows these steps:

1. Validate the request, permissions, and current state.
2. Record the instance or binding along with the operation in durable storage.
3. Enqueue the job into a queue or background execution mechanism.
4. The worker calls the provider, updates the result, and stores operational error details.
5. The `last_operation` endpoint reads the persisted state to reply to the platform.

If the provider creates the resource but the broker's step to save the result fails, the broker needs a way to reconcile or safely retry. If a multi-step workflow fails midway, it is necessary to determine which steps can be retried, which steps require compensation, and how to clean up partially created resources. The goal is to bring the system to a deterministic state rather than leaving orphaned resources.

## 7. Idempotency: Safety When Requests Are Retried

In distributed systems, requests can be resent due to timeouts, dropped connections, or automatic retries. The broker must handle repetition so that the same logical request does not create unintended duplicate resources. That is idempotency.

The OSB API uses instance and binding identifiers passed by the platform in the URL. The broker must use these stable identifiers as keys to look up and coordinate operations. For example:

- If a provision request arrives again for the same `instance_id` with the matching service and plan, the broker must recognize the existing instance or running operation and return the appropriate result rather than creating a second database.
- If the same identifier is used with incompatible details, the broker must detect the conflict and respond according to the contract; it must never silently overwrite an existing resource.
- If a bind request arrives again with the same `binding_id`, the broker should not create duplicate users or secrets.
- If an unbind or deprovision request is resent after the resource has already been released, the broker must handle it according to the known state and API rules so the system converges to the desired state.

To achieve this, the broker can use unique constraints on identifiers, transactions when creating records, locks or per-instance coordination mechanisms, and an operations table with stable operation IDs. Workers also need to check state before re-executing a task. Relying solely on in-memory checks is insufficient when multiple broker replicas receive requests concurrently.

Idempotency does not mean ignoring every duplicate request. The broker still must compare service, plan, and relevant attributes to distinguish a valid retry from a conflicting request. The goal is to ensure retries are safe and the final state is predictable.

## 8. Security and Access Control

A broker often handles credentials with authority to create or delete resources and return credentials to applications. Therefore, security must be designed across the entire lifecycle:

- **Platform authentication:** verify the credentials the platform uses when calling the broker. Protect connections with HTTPS and manage broker registration secrets securely.
- **Authorization:** determine which organization, space, project, or tenant the request is allowed to affect. Do not treat GUIDs and context in the request as standalone proof of authentication.
- **Principle of least privilege:** the account the broker uses to call the provider should have only the permissions needed for the assigned operations.
- **Credential protection:** generate sufficiently strong secrets, store them in a secret manager or encrypted store, restrict who can read them, and support revocation or rotation.
- **Never leak secrets:** do not write passwords, tokens, or entire binding responses into logs, error messages, or metric labels.
- **Parameter validation:** validate data types, value ranges, resource names, and quotas; prevent parameters from becoming a direct conduit to system commands or unsafe queries.
- **Tenant isolation and auditing:** associate resources with the proper owner, and record who requested which operation, when, and the outcome without storing secret contents.

A binding should be treated as an access grant with its own lifecycle. On unbind, the broker must revoke or disable the corresponding credential at the provider if that service type supports it. On deprovision, the broker must apply the published data policy to avoid accidentally deleting resources that are still in use.

## 9. Integration with Cloud Foundry, Kubernetes, and Spring Cloud

### Cloud Foundry

Cloud Foundry has a service broker model for the platform to register a broker, read its catalog, and display service plans to users. When a user requests a service instance or binding, Cloud Foundry calls the corresponding OSB API endpoints. The broker does not need to know Cloud Foundry's UI; it focuses on fulfilling the contract and returning properly formatted results.

### Kubernetes

In a Kubernetes environment, an OSB-compatible controller, operator, or adapter layer can translate the desired state declared in Kubernetes resources into requests to the broker. The controller tracks status, retries when appropriate, and updates the Kubernetes resource status based on the broker's result. The exact integration depends on the service catalog component or operator the cluster is using; you should not assume every Kubernetes distribution includes the same OSB mechanism out of the box.

### Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides a Spring programming model for implementing a broker according to the OSB API. The library handles protocol communication and maps API requests to business handlers for catalog, provision, update, deprovision, bind, and unbind. As a result, the Spring application can focus on provider integration logic, parameter validation, state persistence, operation handling, and security.

The library does not automatically create databases, caches, or cloud resources in place of a provider. Implementers still have to design durable state storage, connections to backing services, worker mechanisms if asynchronous processing is needed, secret management, authorization, and retry strategies. A complete Spring Cloud broker is the combination of the OSB API contract, business handlers, and reliable operational integration.

## 10. End-to-End Example: Provisioning PostgreSQL for an Application

Suppose the catalog publishes a `postgresql` service with two plans, `small` and `standard`. A development team selects `small` for a test environment:

1. The platform sends a provision request with a stable `instance_id`, `service_id`, `plan_id`, and environment context.
2. The broker validates the request, checks the plan and quota, records the instance in the `provisioning` state, and hands the operation to a worker.
3. The worker calls the PostgreSQL management API to create the database. Upon success, the broker stores the resource reference and transitions the instance to `active`.
4. The platform sends a bind request with a `binding_id`. The broker creates a least-privilege database user, saves the binding association, and returns credentials to the platform.
5. The application receives connection configuration through the platform's mechanism and connects to the database.
6. When the application no longer needs access, the platform calls unbind. The broker revokes that binding's user or credential.
7. When the entire test environment is retired, the platform calls deprovision. The broker checks state, deletes the database according to policy, and releases resources.

If the provision request in step 1 times out and the platform resends it, the broker looks up `instance_id` to resume or return the status of the existing operation. This is where state management and idempotency meet: durably persisted state tells the broker how far the request has progressed, while idempotency ensures retries do not create an extra database.

## 11. Common Design Mistakes

- **Assuming every operation completes immediately:** provisioning large resources often takes time; the broker must support asynchronous processing when appropriate.
- **Not persisting operations durably:** a broker restart can cause it to lose the ability to report status to the platform.
- **Creating a new resource on every incoming request:** retries after timeouts will create duplicate instances and increase costs.
- **Confusing an instance with a binding:** revoking one application's access does not necessarily require deleting a shared resource.
- **Advertising plans beyond actual execution capability:** the catalog is the broker's commitment; plans must correspond to real configurations.
- **Writing credentials to logs:** logs and observability systems are typically accessible to more people or services than a secret store.
- **Ignoring partial failures:** there must be retry, reconciliation, or compensation mechanisms when a provider has completed part of an operation.
- **Skipping tenant-level authorization checks:** a structurally valid request can still affect the wrong organization or environment if the broker does not validate context.

## Conclusion

A service broker turns resource provisioning and management into a self-service workflow with a clear contract. The Open Service Broker API standardizes how platforms discover the catalog, provision, update, bind, unbind, and deprovision; the broker maps those operations to actual service-providing systems. When implemented with Spring Cloud Open Service Broker, the API layer is supported by the Spring framework, while the reliability of the system depends on how state, asynchronous operations, idempotency, security, and platform integration are designed.

When reading or building a broker, always trace three questions: what state change is the platform requesting, how does the broker persist and verify that state, and how can the provider operation be safely retried or rolled back. Answering these three questions is the foundation for building a broker that can operate reliably in production environments.
