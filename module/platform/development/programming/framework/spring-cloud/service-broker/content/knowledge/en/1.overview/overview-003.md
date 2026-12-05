# Participating Parties: Platform, Broker, Service Provider, and Application

The Open Service Broker API (OSB API) standardizes how a **platform** requests a **service broker** to provide and manage services used by applications. Through a unified HTTP(S) contract, the platform can display a service catalog, create service instances, issue connection details to applications, and decommission resources without needing to know the implementation details of each service provider.

To understand the architecture accurately, it is necessary to distinguish four roles: the platform orchestrates the lifecycle; the broker receives requests according to the OSB API; the provider creates and operates the actual service; and the application consumes the service through binding information. In some systems, the broker and the provider may be implemented by the same organization or the same application, yet the responsibilities of the two roles remain architecturally distinct.

## Overall Picture

~~~mermaid
flowchart LR
    U["Developer / Operator"] -->|"Select service, plan, application"| P["Platform"]
    P <-->|"OSB API: catalog, provision, bind, update, delete"| B["Service broker"]
    B <-->|"API, SDK, or internal protocol"| S["Service provider"]
    P -->|"Distribute binding configuration"| A["Application"]
    A -->|"Connect to service endpoint"| S
~~~

The control flow typically goes from the platform through the broker to the provider. Once the resource is ready, the platform delivers binding details to the application. At runtime, the application usually connects to the service endpoint or gateway published by the provider; the application does not need to call the broker's management API for each data access.

| Component | Primary Responsibility | Information or Resources Typically Managed |
|---|---|---|
| Platform | Provide user experience, call the broker, and orchestrate the lifecycle | Registered brokers, service instance ID, binding ID, request status, configuration distributed to applications |
| Service broker | Implement the OSB API contract and translate requests into concrete operations | Catalog, service plans, mapping OSB IDs to provider-side resources, operation status |
| Service provider | Create, operate, and maintain the actual service | Databases, clusters, queues, buckets, accounts, endpoints, and access permissions |
| Application | Consume the provisioned service | Endpoints, credentials, certificates, or connection configuration received via binding |

## 1. Platform

The platform is the party that **calls the service broker's API**. It may be a PaaS platform, an internal marketplace, a service management controller, or an integration layer sitting between users and the broker.

The platform typically handles the following tasks:

- **Registering and connecting to the broker:** stores the broker URL, configures authentication, checks connectivity, and sends the appropriate OSB API version header.
- **Reading the catalog:** calls **GET /v2/catalog**, then displays the service offerings and plans published by the broker. Users can choose a service and configuration suited to their needs.
- **Orchestrating provisioning:** creates a service instance request using a stable ID, sending the service ID, plan ID, context information, and configuration parameters.
- **Tracking operations:** receives a synchronous result or continues polling the **last_operation** endpoint if the broker processes asynchronously.
- **Managing bindings:** asks the broker to create or delete a binding when an application needs to use or stop using a service instance.
- **Distributing configuration:** delivers credentials and connection details to applications via the platform's configuration mechanism.
- **Enforcing policies:** controls which users are allowed to create which services, as well as limits on quantity, cost, deployment region, and access permissions.

The platform serves as the orchestrator and provides a unified experience. It does not necessarily need to know how to create a database, queue, or bucket in the underlying infrastructure. Those details belong to the broker and the provider.

### Examples on Cloud Foundry and Kubernetes

On Cloud Foundry, users can select services from the marketplace or use the CLI to create a service instance and bind it to an application. The platform calls the broker over the OSB API, then provides binding details to the application, typically via the **VCAP_SERVICES** environment variable.

In a Kubernetes environment, it is important to clearly identify which component acts as the OSB platform. The Kubernetes API server itself is not synonymous with an OSB platform. A controller, service catalog, or integration layer can call the broker, track request status, and place binding information into a Kubernetes Secret, volume, or corresponding configuration mechanism. The concrete implementation depends on the integration component being used.

## 2. Service Broker

The service broker is the **entry point implementing the OSB API**. The platform sends requests to the broker; the broker authenticates and validates the request, applies business rules, and then calls the provider's API or SDK to perform the work.

The broker is not merely an HTTP forwarding proxy. It is also responsible for lifecycle management, identifier mapping, state persistence, error handling, and ensuring that repeated requests do not create unintended resources.

### Broker Responsibilities

**Publishing the catalog.** The broker returns the list of service offerings and plans it supports. The catalog informs the platform of service names, descriptions, binding capability, and selectable plans. Each offering and plan has its own ID so subsequent requests can reference them accurately.

**Provisioning and updating service instances.** Upon receiving a provision request, the broker validates the service ID, plan ID, parameters, context, and authorization. The broker then asks the provider to create the resource, such as a database or message queue. Upon receiving an update request, the broker determines allowed changes and translates the request into an update operation on the provider.

**Creating and revoking bindings.** When the platform requests a bind, the broker may create a database user, issue a token, create a service account, or prepare connection configuration. On unbind, the broker revokes the corresponding credentials or access permissions. Unbinding typically revokes only one consumer's access; it does not equate to deleting the entire service instance.

**Deprovisioning.** When the platform requests to delete a service instance, the broker coordinates with the provider to release provisioned resources and updates its internal state. Because this operation affects real data or resources, identifiers and policies must be checked prior to execution.

**Persisting state and handling asynchronous operations.** The broker persists the relationship between IDs sent by the platform and resource IDs returned by the provider. If an operation takes a long time, the broker can accept the request, record the job, return **202 Accepted** optionally with an operation identifier, and process it in the background. The platform continues polling **last_operation** until the state becomes **succeeded** or **failed**.

**Ensuring idempotency.** Networks can fail after the provider has created a resource but before the platform receives a response. When the platform resends the request, the broker must use the received instance ID or binding ID to look up existing state and handle the repeated request safely. It must never assume that every incoming request requires creating a new resource.

### Common OSB API Endpoints

| Operation | HTTP Method and Endpoint | Meaning |
|---|---|---|
| Read catalog | **GET /v2/catalog** | Platform fetches service offerings and plans |
| Provision | **PUT /v2/service_instances/{instance_id}** | Creates a service instance |
| Update | **PATCH /v2/service_instances/{instance_id}** | Updates configuration or plan if supported |
| Poll instance status | **GET /v2/service_instances/{instance_id}/last_operation** | Retrieves status of an asynchronous provision, update, or deprovision |
| Bind | **PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}** | Creates access details for a consumer |
| Poll binding status | **GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}/last_operation** | Tracks an asynchronous bind or unbind |
| Unbind | **DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}** | Revokes a binding |
| Deprovision | **DELETE /v2/service_instances/{instance_id}** | Releases a service instance |

The IDs in the URL have distinct meanings. **instance_id** identifies a service instance throughout its lifecycle; **binding_id** identifies a specific grant of access by a consumer to that instance. The broker needs to persist the mapping from these IDs to the corresponding resources at the provider.

Not every service needs binding. The broker declares this capability in the catalog via the **bindable** attribute. If an offering or plan does not support binding, the platform should not send bind requests for that service.

## 3. Service Provider

The service provider is the system that actually supplies the capability an application needs to use. For example:

- A PostgreSQL or MySQL database management system.
- A message broker cluster such as RabbitMQ or Kafka.
- An object storage service.
- A search, cache, or observability service.
- An external SaaS service with its own management API and consumption API.

The provider is responsible for creating and operating resources, keeping resources healthy, enforcing plan limits, managing capacity, and exposing endpoints for consumers to access. The provider may reside in the same infrastructure as the broker or be an external cloud service.

### How Do a Broker and a Provider Differ?

These two roles are often confused because they may belong to the same organization. Distinguish them by the type of requests each handles:

- The broker understands the OSB API, service ID, plan ID, instance ID, and binding ID. It knows which operation the platform is requesting and must return responses conforming to the OSB contract.
- The provider understands the product's native management API, resource types, infrastructure configuration, and operational state. The provider is not required to understand the OSB API.
- The broker translates requests from the platform's generic model into the provider's concrete model. For example, the **small** plan might map to a database configuration with specific CPU, RAM, and storage limits.

Therefore, the OSB API standardizes communication **between the platform and the broker**. It does not require every provider to implement the OSB API directly. One broker can integrate with multiple different providers; conversely, one provider can be accessed through multiple brokers or platforms.

## 4. Application

The application is the end consumer of the service. The application generally does not directly call the broker's management endpoints to provision or deprovision resources. A developer or operator asks the platform to create a service and bind it to the application; the platform coordinates with the broker to complete the workflow.

After binding succeeds, the platform supplies the required information to the application, which may include:

- Host address, port, or service URI.
- Database, queue, bucket, or resource name.
- Username, password, access token, or equivalent credentials.
- TLS certificates, client authentication details, or other connection parameters.

The application reads these values from the configuration mechanism provided by the platform, initializes its client, and connects to the service. For example, a Spring Boot application can use the URI and credentials to configure a DataSource for PostgreSQL. The application does not need to know which API the broker called on the provider or which server cluster hosts the database.

A service instance can be bound to multiple applications if the offering allows it. Each binding can have its own credentials so the broker can revoke access for one application without deleting a service instance still used by other applications.

## 5. Distinguishing Offering, Plan, Instance, and Binding

These four concepts describe four different levels in the service lifecycle:

| Concept | Meaning | PostgreSQL Example |
|---|---|---|
| Service offering | Type of service published by the broker | PostgreSQL Database |
| Service plan | A configuration or service tier of an offering | **small**: limited storage and resources |
| Service instance | Specific resource created from an offering and plan | Database **orders-prod** provisioned for a team |
| Service binding | Information or access grant for a consumer to use an instance | User **orders_app** with URI and password |

You can think of the catalog as a product directory, a plan as a product configuration, an instance as a provisioned resource, and a binding as the access grant to use that resource.

The condensed catalog example below illustrates a bindable offering and one plan. The IDs are illustrative values only:

~~~json
{
  "services": [
    {
      "id": "service-postgresql",
      "name": "postgresql",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "plans": [
        {
          "id": "plan-small",
          "name": "small",
          "description": "Trial plan with limited resources"
        }
      ]
    }
  ]
}
~~~

The catalog describes what the broker can supply; it does not create any database yet. A resource only comes into existence when the platform sends a provision request and the broker executes it successfully.

## 6. Interaction Flow from Catalog to Application Usage

Suppose a development team has an order management application and wants to use PostgreSQL.

1. **The platform reads the catalog.** The platform calls **GET /v2/catalog**. The broker returns the PostgreSQL offering and the **small** plan.
2. **The user chooses a service.** The developer selects the offering, plan, and target application. The platform generates a unique **instance_id** for the request.
3. **The platform requests provisioning.** The platform calls **PUT /v2/service_instances/{instance_id}** with the service ID, plan ID, and required parameters. If the platform accepts asynchronous operations, the request may include the query parameter **accepts_incomplete=true**.
4. **The broker calls the provider.** The broker validates the request, persists initial state, and calls the provider's management API to create the database. The provider may finish immediately or need processing time.
5. **The platform tracks the result.** If the broker returns **202 Accepted**, the platform uses the **last_operation** endpoint to poll. The broker updates the state to **in progress**, **succeeded**, or **failed**. The platform only proceeds with dependent steps once the operation reaches an appropriate terminal state.
6. **The platform requests a bind.** Once the instance is ready, the platform generates a **binding_id** and calls the bind endpoint. The broker asks the provider to create a user or credentials for the application.
7. **The broker returns binding details.** The broker returns the credentials and required endpoints according to the OSB API contract. The platform stores and distributes this information using its security mechanism.
8. **The application connects.** The application receives the configuration, opens a connection to PostgreSQL, and starts processing data.
9. **When usage ends.** The platform calls unbind so the broker revokes the application's credentials. When the service instance is no longer needed, the platform calls deprovision so the broker asks the provider to release the database.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant P as Platform
    participant B as Service broker
    participant S as Provider
    participant A as Application

    Dev->>P: Select PostgreSQL and small plan
    P->>B: GET /v2/catalog
    B-->>P: Offering and plan list
    Dev->>P: Request service instance creation
    P->>B: PUT /v2/service_instances/{instance_id}
    B->>S: Create database
    S-->>B: Result or request in progress
    alt Asynchronous processing
        B-->>P: 202 Accepted + operation
        loop Until terminal state
            P->>B: GET .../last_operation
            B-->>P: in progress / succeeded / failed
        end
    else Synchronous processing
        B-->>P: 201 Created
    end
    P->>B: PUT .../service_bindings/{binding_id}
    B->>S: Create user or credentials
    S-->>B: Access details
    B-->>P: Binding response
    P-->>A: Provide secure connection config
    A->>S: Connect and use service
~~~

### An Illustrative Provision Request

The body of a provision request might contain information such as the following. Specific context fields depend on the platform and the contract supported by the broker:

~~~json
{
  "service_id": "service-postgresql",
  "plan_id": "plan-small",
  "organization_guid": "org-123",
  "space_guid": "space-456",
  "parameters": {
    "database_name": "orders",
    "storage_gb": 20
  }
}
~~~

**accepts_incomplete** is a query parameter on the request, not a field in the JSON body. When the platform sends **true** and the broker needs to process asynchronously, the broker can return **202 Accepted**, along with an operation identifier if provided by the broker. The platform uses this identifier when polling status.

A binding response might contain a credential structure similar to this example:

~~~json
{
  "credentials": {
    "uri": "postgresql://db.example.internal:5432/orders",
    "username": "orders_app",
    "password": "<secret>"
  }
}
~~~

Real values must be protected as secrets. The broker and platform should not write passwords or tokens to regular logs; the application should also never print credentials to the console or embed them in source code.

## 7. Responsibilities in Spring Cloud Service Broker

Spring Cloud Open Service Broker provides a Spring Boot framework for building an application implementing the OSB API. The framework handles HTTP integration and the request/response model under the contract; developers focus on the catalog, lifecycle business logic, and provider connectivity.

| Component in Spring Cloud Open Service Broker | Role in the Broker |
|---|---|
| **CatalogService** | Provides the catalog for the platform to read service offerings and plans |
| **ServiceInstanceService** | Handles service instance lifecycle operations such as create, update, delete, and operation status |
| **ServiceInstanceBindingService** | Handles creating, fetching when declared supported, and deleting bindings |
| Service definition and plan model | Describes published offerings, binding capability, and configuration options |
| Request/response model | Converts OSB API payloads into Java objects for business processing |

A maintainable way to organize a broker is to keep clear boundaries between layers:

- **API/framework layer:** receives OSB requests, validates structure, and dispatches data to the appropriate service.
- **Broker business layer:** validates plans, parameters, permissions, current state, and state transition rules.
- **Provider integration layer:** calls APIs or SDKs of the PostgreSQL service, cloud vendor, or internal system.
- **Storage layer:** retains instance ID, binding ID, provider resource ID, operation ID, state, and information needed to recover after restarts.

For example, when **ServiceInstanceService** receives a provision request, the business logic can create an instance record in the **PROVISIONING** state, record the job to run, and call the provider. If the provider takes a long time, the broker returns an asynchronous result and a background worker updates the state. The **last_operation** endpoint reads the persisted state so the platform knows when it can proceed.

For bindings, **ServiceInstanceBindingService** can ask the provider to create a dedicated user for the application, store the mapping between the binding ID and that user, and return connection details. On unbind, the broker uses the stored mapping to revoke the exact user or credential. This way, binding management does not rely on guessing resources from the application name.

## 8. Security and State Boundaries

Each boundary between components requires appropriate authentication and secret management:

- **Platform → broker:** only registered platforms may call management APIs. Connections should be secured with HTTPS and the authentication mechanism prescribed by the deployment environment.
- **Broker → provider:** the broker uses a service identity with just enough permissions to create, update, and delete resources. Administrative credentials of the provider must not be passed down to applications.
- **Broker → platform → application:** credentials in a binding grant only the permissions needed by the consumer. Prefer per-binding credentials if the provider supports them, with clear rotation and revocation procedures.
- **Storage and logs:** protect sensitive data at rest; mask or strip secrets from logs, exceptions, and traces; restrict who can read state and binding information.

State must also have a clear owner. The platform knows which request is pending; the broker knows which provider resource ID corresponds to that request; the provider knows whether the physical resource is active or experiencing issues. The broker must persist enough data to resume tracking after a process restart. If operations are kept only in memory, a single restart can break polling responses or cause duplicate resource creation when a request is retried.

A safe provisioning flow typically follows these steps: authenticate and validate the request, verify IDs and plan, persist state along with a correlation key, call the provider, store the provider resource ID and result, and return the appropriate response. For asynchronous operations, recording the operation and updating state must remain consistent so the **last_operation** endpoint always reflects verifiable progress.

## 9. Common Misconceptions

**Are the platform and the application the same party?** No. The platform orchestrates and distributes configuration; the application consumes the service. Users may interact with the platform's UI or CLI, but that does not make the application an OSB API management client.

**Is the broker a database or message broker?** Not necessarily. A service broker is the component implementing the service management contract. A database or message broker is the actual service operated by the provider. The word "broker" in both contexts sounds the same but refers to two different roles.

**Does creating a service instance mean binding?** No. Provisioning creates or reserves a resource. Binding creates information or access permissions for a consumer to use that resource. Some offerings do not support binding; some service instances can exist without being bound to any application.

**Does unbinding delete the database?** Typically no. Unbinding revokes a consumer's access permissions. Deprovisioning is the operation that requests releasing the service instance. The broker must distinguish the two operations to avoid deleting data when an application merely stops using the service.

**Must the provider understand the OSB API?** No. The OSB API is the contract between the platform and the broker. The broker can call the provider's proprietary management API, SDK, orchestration system, or internal service.

## Conclusion

The platform, broker, provider, and application form a continuous chain of responsibility. The platform provides the experience and orchestration; the broker executes the OSB contract and manages the lifecycle; the provider creates and operates the service; the application receives a binding to consume the service. When designing a broker with Spring Cloud, clearly establishing these boundaries helps organize the catalog, handle provisioning and binding, persist state, recover asynchronous operations, and protect credentials consistently.

## References

- [Open Service Broker API Specification](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md) — contract between platform and broker, catalog, provision, binding, asynchronous operations, and polling.
- [Spring Cloud Open Service Broker Reference](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/) — Spring Boot abstractions for catalog, service instances, and service bindings.
- [Open Service Broker API](https://www.openservicebrokerapi.org/) — introduction to the goals and ecosystem of the OSB API.
