# Relationships Between Service, Service Plan, Service Instance, and Service Binding

In a Service Broker conforming to the Open Service Broker API (OSB API), the four concepts **service**, **service plan**, **service instance**, and **service binding** describe four distinct layers of the same resource provisioning lifecycle. A service and service plan describe what the broker can supply; a service instance is a concrete resource created from a catalog selection; a service binding grants connection details or access permissions for an application or workload to use that resource.

Spring Cloud Service Broker helps implement this API boundary and lifecycle handling in a Spring application. When designing a broker, keep the relationships between objects clear so the catalog accurately reflects provisioning capabilities, provision/update/deprovision operations target the right instance, and bind/unbind manage access permissions independently from the resource lifecycle.

## 1. The Four Concepts in the Model

### 1.1. Service

A service is **the definition of a type of service** that the broker publishes to the platform. It is a catalog entry, not an already-running database or queue. A service definition describes the name, identifier, description, bindability, and the set of plans users can select.

For example, a broker might publish a service named `postgresql`. This definition indicates that the broker can provide PostgreSQL and that the platform can request creating instances from that service. The Service ID is the stable identifier that OSB API requests use to reference this definition; the display name can be friendlier but should not be used in place of the ID in processing logic.

A service definition typically includes:

- **ID and name:** ID is used in API communication; name helps users recognize the service.
- **Description and metadata:** explains functionality, documentation, icons, or display details for the platform UI.
- **bindable:** indicates whether instances of the service support creating bindings.
- **plans:** list of service plans belonging to the service.
- **plan_updateable:** indicates whether the broker declares support for changing an instance's plan after creation. The broker still must validate eligibility and conditions for each update.

Service definitions usually change less frequently than instances. Changing a display name or description does not mean modifying running resources. Conversely, removing a service from the catalog should not cause the broker to arbitrarily delete instances already provisioned from that service.

### 1.2. Service Plan

A plan is **a configuration choice or service tier inside a service**. If a service answers "what type of service does the broker provide?", a plan answers "what configuration, capacity, or feature set of that service does the user want?".

For a PostgreSQL service, a broker might publish:

| Plan | Illustrative Configuration | Purpose |
|---|---|---|
| `starter` | 1 vCPU, 1 GB RAM, small storage | Testing or development environments |
| `standard` | 2 vCPU, 4 GB RAM, scheduled backups | General applications |
| `production` | Larger resources, HA, and stricter backup policy | Production systems |

The numbers above only illustrate how plans are differentiated; actual configuration is determined by the broker and backing infrastructure.

Each plan has its own ID, name, description, and metadata. In the OSB API catalog, plans are nested inside a service definition. Therefore, a plan is not an independent service: a plan is only meaningful when identified together with the service containing it. The pair `service_id` and `plan_id` specifies the exact selection the platform requests.

A plan can represent:

- Resource sizing: CPU, RAM, storage capacity, connection count.
- Availability level: single-node, replica, multi-zone, or HA.
- Features: backup, monitoring, encryption, read replica.
- Operational policies: retention period, usage limits, SLA, or support level.

A plan should not be treated as merely a pricing label. When creating an instance, the broker must translate the plan into actual configuration and persist that choice. If a plan is hidden from the catalog in the future, the broker still needs enough data to manage existing instances and handle valid requests involving them.

### 1.3. Service Instance

A service instance is **a specific provisioned allocation** of a service under a plan. It is a resource with its own state and lifecycle, such as a specific PostgreSQL database, a Redis cluster, a message queue, or a storage bucket.

If the service is the `postgresql` definition and the plan is `production`, an instance might be the database for the order system. Another instance could use the same service but choose the `starter` plan for a testing environment. These two instances are two independent resources even though both originate from one service definition.

A service instance is typically associated with:

- **instance_id:** identifier sent by the platform in the API path; the broker uses it to look up and manage the instance.
- **service_id:** service definition selected when creating the instance.
- **plan_id:** plan selected for the instance.
- **context:** information about the platform, organization, space, or workload initiating the request; exact structure depends on the platform.
- **parameters:** optional parameters to customize configuration within limits permitted by the broker.
- **state and operation:** provisioning, updating, or deprovisioning state; operation identifier used when an operation runs asynchronously.
- **backing resource information:** identifier of the database, cluster, queue, or actual resource managed by the broker.

In a normal lifecycle, an instance is created from one service and one plan at a time. It can be updated to another plan if the service supports it and the broker accepts the transition. Changing plans may require upgrading resources, migrating data, or changing configuration; therefore, changing a plan must not be treated as merely replacing a string in a database.

The service instance is the object managed by **provision**, **update**, and **deprovision** operations. Creating or deleting a binding does not equate to creating or deleting an instance.

### 1.4. Service Binding

A service binding is **an access-granting relationship between a service instance and a consumer**. The consumer is typically an application or workload that needs to connect to the provisioned resource.

For example, a database might be used by both `orders-api` and `billing-worker`. The broker can create two separate bindings, each with its own binding ID and its own set of credentials. This approach makes it possible to revoke one consumer's access without deleting the database or disrupting the other consumer.

A binding typically contains or references:

- **binding_id:** identifier of the binding sent by the platform.
- **instance_id:** the instance the consumer wants to use.
- **consumer context:** information identifying the application or workload, if provided by the platform.
- **credentials:** authentication details or connection configuration needed by the consumer, such as hostname, port, database, username, password, or token.
- **state and secret reference:** binding state and a reference to where the secret is stored if the broker does not store secrets directly in the record.

A binding does not necessarily mean an open network connection. It is usually an authorization record and a set of configuration details so the application can connect on its own. Depending on the service type, a bind operation might create a database user, grant a role, issue a token, create a policy, or generate a connection configuration.

An instance can have multiple bindings. Each binding can be created and revoked independently. When unbinding one consumer, the broker revokes that binding's permissions or credentials; other bindings and the instance itself continue to exist.

## 2. Relationships and Cardinality Between Objects

You can visualize the structure from the catalog down to running resources as follows:

~~~mermaid
flowchart TD
    C["Broker catalog"] --> S["Service definition"]
    S --> P1["Plan: starter"]
    S --> P2["Plan: standard"]
    S --> P3["Plan: production"]
    S -->|"service_id + plan_id"| I["Service instance"]
    P1 --> I
    P2 --> I
    P3 --> I
    I --> B1["Binding: orders-api"]
    I --> B2["Binding: billing-worker"]
    B1 --> K1["Dedicated credentials / access permissions"]
    B2 --> K2["Dedicated credentials / access permissions"]
~~~

Key relationships:

| Relationship | Meaning |
|---|---|
| Catalog — Service | A catalog publishes multiple service definitions. |
| Service — Plan | A service can have multiple plans; each plan belongs to one service. |
| Service + Plan — Instance | A provision request selects one service and one plan to create one specific instance. |
| Instance — Binding | An instance may have zero bindings, one binding, or multiple bindings. |
| Binding — Consumer | Each binding represents one consumer's access rights to an instance. |

These relationships have several important consequences:

1. **A plan does not own an instance.** An instance references both the selected service and plan. The broker must verify that the plan actually belongs to the service sent in the request.
2. **A binding depends on an instance.** A valid binding cannot be created if the instance does not yet exist, is being deprovisioned, or does not allow binding.
3. **A binding does not own the resource.** Deleting a binding only revokes the corresponding consumer's permissions; deprovisioning the instance is what releases the resource.
4. **The catalog is a description of provisioning capabilities.** The catalog is not a list of running instances. Reading the catalog should not create resources or alter instance state.
5. **IDs have distinct roles.** Service ID, plan ID, instance ID, and binding ID are not interchangeable. The broker must validate each ID in the proper context.

## 3. Representing Relationships in the OSB API Catalog

The platform fetches the catalog from the broker via the `GET /v2/catalog` endpoint. An illustrative catalog entry might look like:

~~~json
{
  "services": [
    {
      "id": "svc-postgresql",
      "name": "postgresql",
      "description": "Managed PostgreSQL relational database",
      "bindable": true,
      "plan_updateable": true,
      "plans": [
        {
          "id": "plan-postgresql-starter",
          "name": "starter",
          "description": "Small plan for development environments",
          "free": true
        },
        {
          "id": "plan-postgresql-production",
          "name": "production",
          "description": "Plan with higher resources and availability",
          "free": false
        }
      ]
    }
  ]
}
~~~

This example shows plans declared within a service. The `bindable` field describes the service's bindability; if its value is `false`, the platform should not allow creating bindings for instances of that service. The `plan_updateable` field declares plan update support at the service level. The broker still needs to validate the request, instance state, target plan, and transition constraints before executing.

The IDs in the example are illustrative values. In a real system, IDs must remain stable across broker restarts and deployments. Do not generate new random IDs each time the catalog is returned, because the platform will not be able to match stored selections with subsequent lifecycle requests.

## 4. Lifecycle from Service to Binding

### 4.1. Publishing the Catalog and Choosing a Plan

First, the broker publishes the catalog. The platform reads the list of services and plans, then presents appropriate options to users or automated workflows. At this step, no service instance has been created yet.

The platform must store the selected IDs. When a user selects the `postgresql` service and `production` plan, the platform uses those exact `service_id` and `plan_id` values when sending the provision request. The broker should not infer a plan from a display name or pick a default plan if the request is missing required fields.

### 4.2. Provision — Creating a Service Instance

The platform sends an instance creation request to:

`PUT /v2/service_instances/{instance_id}`

The request typically contains `service_id`, `plan_id`, platform context, and optional parameters. The broker performs these main steps:

1. Authenticate and validate the request, and verify that the service ID is supported by the broker.
2. Verify that the plan ID exists and belongs to the right service ID.
3. Validate context, tenant permissions, and parameters according to policy.
4. Record the instance creation request with the instance ID to handle idempotency.
5. Create the backing resource or submit a job to the infrastructure management system.
6. Persist the relationship among instance ID, service ID, plan ID, state, and the actual resource.

If the resource is created immediately, the broker returns a success result per the OSB API contract. If the operation takes time, the broker can accept asynchronous processing when the request allows it, return an operation identifier, and the platform polls:

`GET /v2/service_instances/{instance_id}/last_operation`

The broker updates the operation state until it completes or fails. While provisioning is in progress, the instance should not be considered ready for binding.

Condensed request example:

~~~json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-postgresql-production",
  "organization_guid": "org-123",
  "space_guid": "space-456",
  "parameters": {
    "database_name": "orders"
  },
  "context": {
    "platform": "cloud-foundry"
  }
}
~~~

Context fields and organization/space identifiers depend on the integrating platform. The broker should normalize them into a clear internal model and avoid letting business logic depend on an unvalidated, arbitrary context structure.

### 4.3. Bind — Creating a Binding for a Consumer

Once the instance is ready and the service allows binding, the platform sends a request to:

`PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}`

The request references service ID, plan ID, and may include consumer details such as app GUID, bind resource, or parameters. The broker must verify:

- The instance exists and belongs to the service/plan referenced by the request.
- The instance has been provisioned successfully and has not started deprovisioning.
- The service is bindable.
- The consumer is permitted to access the instance under tenant and access policies.
- The binding ID has not already been used for a different relationship.

The broker then creates dedicated access for the consumer. For PostgreSQL, this operation might create a user with permissions only on the required database; for a message broker, it might create a user and permissions on a set of queues; for object storage, it might issue credentials or a scoped policy on a bucket.

The binding response returns the information the platform delivers to the consumer, typically inside the `credentials` field. Example:

~~~json
{
  "credentials": {
    "uri": "postgresql://db.example.internal:5432/orders",
    "hostname": "db.example.internal",
    "port": 5432,
    "database": "orders",
    "username": "orders_api",
    "password": "<secret>"
  }
}
~~~

The data in the example only illustrates the structure. The broker should not write passwords or tokens into logs, include secrets in error messages, or return credentials from another binding. Each consumer should have dedicated credentials so they can be revoked and audited independently.

### 4.4. Unbind — Revoking a Binding

When an application no longer needs the service, the platform sends a binding deletion request:

`DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}`

The broker looks up the binding by the pair of instance ID and binding ID, revokes the granted credentials or permissions, and updates the binding state. For example, with PostgreSQL, the broker can lock or drop the user created for the binding and revoke associated privileges.

Unbind affects only the consumer identified by that binding. If the instance still has a binding for `billing-worker`, unbinding `orders-api` must not delete the credentials or permissions of `billing-worker`.

### 4.5. Update and Deprovision — Modifying or Releasing an Instance

When the platform requests an instance update, the broker handles it via:

`PATCH /v2/service_instances/{instance_id}`

The request can change the plan or parameters according to declared capabilities and broker policy. The broker must verify that the new plan belongs to the right service, check transition eligibility, and persist operation state if the update is asynchronous. Changing plans may require upgrading resources, adjusting quotas, or migrating data; error handling and recovery strategies are needed.

When a user deletes a service, the platform sends:

`DELETE /v2/service_instances/{instance_id}`

The broker releases the underlying resource and marks the instance as deleted once completed. Platforms typically orchestrate unbinding before deprovisioning to revoke consumer permissions. The broker also needs to guard against repeated requests, in-progress operations, or backing resources already deleted beforehand.

## 5. End-to-End Example: One Database, Multiple Consumers

Suppose the broker publishes a PostgreSQL service with two plans, `starter` and `production`. The development team creates instance `orders-db-prod` using the `production` plan.

After provisioning finishes, the platform creates two bindings:

| Object | Reference | Role |
|---|---|---|
| Service | `svc-postgresql` | PostgreSQL service definition |
| Plan | `plan-postgresql-production` | Selected configuration |
| Instance | `orders-db-prod` | Concrete database for the order system |
| Binding A | `orders-api-binding` | Dedicated credentials for the order API |
| Binding B | `billing-worker-binding` | Dedicated credentials for the billing worker |

Both applications can access the same database while using separate users and permissions. When `orders-api` stops using the database, the broker unbinds Binding A and revokes the corresponding user. Binding B remains active. Only when all usage ends and the platform requests deprovisioning does the broker release the database instance.

This example shows why instances and bindings must be separated. If the broker folded credentials into the instance record, revoking one consumer could break access for other consumers. If the broker treated unbind as deprovision, one departing application could accidentally delete a shared resource.

## 6. Persisting Relationships and Managing State in the Broker

An internal data model can be organized into the following groups:

| Record | Key / Primary Relationship | Important Data |
|---|---|---|
| Service definition | `service_id` | Name, description, bindable, plan update policy |
| Plan definition | `plan_id`, `service_id` | Configuration, limits, and features |
| Service instance | `instance_id` | `service_id`, `plan_id`, tenant/context, state, resource reference |
| Operation | `operation_id`, `instance_id` | Operation type, state, error, update timestamp |
| Service binding | `instance_id`, `binding_id` | Consumer, state, secret reference |
| Credential/secret | Secret reference | Secret or reference to secret store |

Data constraints should reflect business relationships:

- Each instance must reference a valid service and plan.
- Plans are tied to their corresponding service; invalid service/plan pairs must not be accepted.
- Each binding belongs to one instance.
- Binding IDs must be scoped in accordance with the API contract and the broker's storage design.
- Do not delete service/plan records in a way that loses the ability to identify legacy instances; use a deprecation strategy or versioned metadata.
- Secrets should be managed through a dedicated security mechanism, such as a secret manager or encrypted store, storing only a reference in the business record when appropriate.

Instances and operations have asynchronous lifecycles. A simple state model might include `provisioning`, `available`, `updating`, `deprovisioning`, `failed`, and `deleted`. Internal state names can vary, but must map consistently to OSB API operation results. The broker needs to persist state before performing long-running work, then update results safely so retried requests or process restarts do not create unintended resources.

## 7. Idempotency and Handling Repeated Requests

The platform may retry on timeouts or dropped connections. Therefore, the broker must design operations to be idempotent:

- **Provision:** the same instance ID with the same service/plan selection must be recognized as the same logical request. If a repeated request arrives while the prior operation is still running, the broker returns the appropriate status rather than creating a second database.
- **Bind:** the same pair of instance ID and binding ID must not create multiple users or uncontrolled sets of credentials. If the binding already exists, the broker must return a result matching the existing state.
- **Update:** avoid running two concurrent plan changes on the same instance if the previous operation has not completed.
- **Unbind/deprovision:** repeated requests after permissions or resources have already been revoked must be handled safely according to the API contract and stored state.

When the same ID is sent with conflicting content—for example, an instance ID already associated with a different service—the broker must return an appropriate error and log the event for investigation. It must never silently overwrite the existing relationship.

## 8. Security Along Instance and Binding Boundaries

Service, plan, instance, and binding represent distinct security boundaries:

- **Catalog:** publish only permitted metadata; do not place secrets, internal administrative addresses, or private tenant data into a public catalog.
- **Service and plan:** verify IDs against the catalog and enforce plan limits on the broker side. Do not trust user-supplied parameters if they could exceed quotas or escalate permissions.
- **Instance:** bind the instance to an authenticated tenant/context; all update and deprovision operations must verify ownership or administrative permissions.
- **Binding:** grant least-privilege permissions per consumer, generate separate credentials, and support independent revocation. Protect responses containing credentials, logs, traces, and secret storage systems.
- **Transport and authentication:** protect the broker–platform connection with TLS and an authentication mechanism appropriate for the integrating platform.

Separating credentials per binding limits the blast radius when one application's credentials are compromised. When rotating secrets, the broker should coordinate updating permissions and consumer configuration according to platform capabilities; avoid deleting old credentials before consumers have a chance to transition if the workflow requires overlap.

## 9. Mapping Responsibilities in Spring Cloud Service Broker

In a Spring Cloud Service Broker application, handling can be organized directly along the OSB API boundaries:

- The catalog component builds the list of service definitions and plans for the platform to query.
- The service instance component handles provision, fetching operation status, update, and deprovision.
- The service instance binding component handles bind and unbind, including creating, storing, returning, and revoking credentials.
- The backing business/infrastructure layer performs real work such as creating databases, configuring clusters, creating users, granting policies, and releasing resources.
- The data store persists relationships and state; the secret store manages secrets; background workers execute long-running operations.

Keep relationship validation logic in a shared business layer rather than validating only in controllers. For example, a bind operation must load the instance, verify service/plan, and check state and bind permissions before issuing credentials. Organizing this way ensures synchronous calls, asynchronous flows, and background tasks enforce the same rules.

A conceptual processing flow:

~~~mermaid
sequenceDiagram
    participant U as User
    participant P as Platform
    participant B as Spring Cloud Broker
    participant R as Service Infrastructure
    participant A as Application

    U->>P: Select service and plan
    P->>B: GET /v2/catalog
    B-->>P: Service definitions and plans
    P->>B: PUT service_instances/{instance_id}
    B->>R: Create resource per plan
    R-->>B: Provisioning result
    B-->>P: Instance ready or operation
    P->>B: PUT service_bindings/{binding_id}
    B->>R: Create dedicated credentials/permissions
    R-->>B: Credentials or secret reference
    B-->>P: Binding credentials
    P-->>A: Deliver connection config
    A->>R: Use service
    P->>B: DELETE service_bindings/{binding_id}
    B->>R: Revoke consumer permissions
    P->>B: DELETE service_instances/{instance_id}
    B->>R: Release resource
~~~

Specific component names and implementation details may vary across library versions and application architectures. What must remain stable is the boundary of responsibilities: the catalog describes choices; the instance manages the resource; the binding manages consumer access.

## 10. Integration with Cloud Foundry and Kubernetes

**Cloud Foundry** is a classic platform that uses the OSB API. The platform reads the broker's catalog, lets users pick a service/plan, creates service instances, and requests bindings for applications. Cloud Foundry context helps the broker identify the organization, space, or platform details needed. The broker must verify context via a trusted connection mechanism rather than treating values from the request body as standalone authentication proof.

**Kubernetes** has multiple ways to integrate external services. A controller or adapter component can call the broker over the OSB API and then convert binding details into a Secret or configuration consumed by a Pod. Some systems use the Service Binding Specification, operators, or custom controllers to represent connections between workloads and services. Do not assume every Kubernetes cluster provides a built-in OSB API client like Cloud Foundry; clearly identify which component is responsible for calling the broker, persisting state, and distributing secrets.

Even across different platforms, the relationship model stays the same:

1. Service and plan are choices published by the broker.
2. The platform creates an instance ID to track the provisioned resource.
3. The platform requests a binding for each consumer that needs to use the resource.
4. The broker returns connection details via the platform's security mechanism.
5. When the workload no longer needs the service, the binding is revoked; the instance is deprovisioned when no longer needed.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| A service is a running database | A service is a definition in the catalog; a specific database is a service instance. |
| A plan is a different service | A plan is an option belonging to a service definition. |
| Creating an instance means creating a binding | Provisioning creates the resource; binding grants access to one consumer. |
| One instance can only be used by one application | One instance can have multiple independent bindings if the service supports it. |
| Unbind will delete the database | Unbind revokes one consumer's access; deprovision releases the instance. |
| Removing a service from the catalog deletes all instances | Catalog changes do not automatically replace deprovisioning each instance. |
| A binding is just a connection URL string | A binding is a lifecycle and access-control relationship; credentials are only part of it. |
| Plan updateable means changing plans is always safe | The broker still must check transition eligibility, state, quotas, and data impact. |

## 12. Design Principles to Remember

When building a broker with Spring Cloud, keep the four conceptual layers separate in both the data model and processing logic:

- **Service** describes the type of service the broker provides.
- **Plan** describes a configuration option belonging to a service.
- **Service instance** is a specific resource created from a service and plan.
- **Service binding** is the access permission and connection details of a consumer for an instance.

From this separation, OSB API operations become clear: catalog publishes services/plans; provision creates an instance; update modifies an instance's configuration or plan; bind grants access; unbind revokes one consumer's access; deprovision releases the resource. Properly persisting ID relationships, state, and operations enables the broker to handle retries, asynchronous flows, and multiple consumers safely, while integrating with Cloud Foundry or Kubernetes adapters without conflating resource lifecycle with access-permission lifecycle.
