# Distinguishing Service Broker from Service Discovery, API Gateway, and Message Broker

In microservice architectures and cloud platforms, four terms—*service broker*, *service discovery*, *API gateway*, and *message broker*—often appear together. They all sit between components or provide a common entry point, yet they solve four different problems: **provisioning services**, **locating service addresses**, **routing API traffic**, and **transporting messages**.

In the **SPRING_CLOUD_SERVICE_BROKER** module, a service broker is understood in the context of the Open Service Broker API (OSB API). It is the interface through which a platform such as Cloud Foundry requests creating, updating, deprovisioning, or binding a managed service. Spring Cloud Open Service Broker provides the framework for building a broker compliant with this interface using Spring.

After this lesson, you should be able to distinguish the role of each component, identify their inputs and outputs, and explain why a system can use all four without overlapping responsibilities.

## 1. Service Broker: Managing the Service Lifecycle

A service broker provides a management interface for a platform or operator to request provisioning and managing services. The provisioned service can be a database, cache, message broker, object storage, or an external SaaS service.

For example, a development team wants a dedicated PostgreSQL database for an application. Instead of manually provisioning a server, configuring the database, creating accounts, and distributing passwords, the development team selects a PostgreSQL service in the platform's catalog. The platform sends a request to the service broker. The broker calls the provider's or infrastructure system's API to create the database, persists the state, and returns the result to the platform.

The service broker focuses on the **control plane**: describing services that can be provided, accepting state-change requests, and orchestrating operations on resources. It does not necessarily operate the database itself or store application data. Many brokers act purely as an integration layer between the platform and the provider's management API.

### Catalog and Service Plans

The catalog tells the platform which services the broker provides. Each service can have multiple plans, for example:

- **postgresql** with **small**, **standard**, and **high-availability** plans.
- **redis** with plans differing in memory capacity and replica count.
- **object-storage** with plans differing in quota and retention policy.

A minimal catalog entry under the OSB API looks like:

~~~json
{
  "services": [
    {
      "id": "postgres-service-id",
      "name": "postgresql",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "plans": [
        {
          "id": "postgres-small-plan-id",
          "name": "small",
          "description": "A database with basic resources"
        }
      ]
    }
  ]
}
~~~

**service_id** identifies the service; **plan_id** identifies the offering tier of that service. These identifiers must be stable so the platform can reference them consistently across API calls.

### Lifecycle Operations

The OSB API standardizes the main operations a platform sends to a broker:

| Operation | Purpose | Expected Outcome |
|---|---|---|
| Catalog | Read the list of services and plans | The platform learns what the broker offers |
| Provision | Create a service instance for a service and plan | The resource is created or the creation request is accepted |
| Update | Change configuration or plan if supported by the service | The instance transitions to the new configuration |
| Bind | Create connection details for an application or consumer | Returns credentials and connection details |
| Unbind | Remove a consumer's binding | Corresponding credentials or access permissions are revoked |
| Deprovision | Release a service instance | The resource is deleted or enters a deprovisioning workflow |
| Last operation | Query progress of an asynchronous operation | The platform learns whether the operation is in progress, succeeded, or failed |

A typical provision request is sent to:

~~~http
PUT /v2/service_instances/{instance_id}?accepts_incomplete=true
Content-Type: application/json
~~~

~~~json
{
  "service_id": "postgres-service-id",
  "plan_id": "postgres-small-plan-id",
  "organization_guid": "org-123",
  "space_guid": "space-456",
  "parameters": {
    "database_name": "orders"
  }
}
~~~

**instance_id** identifies a specific provisioned allocation. The broker uses this identifier to track state and handle retries. If the operation finishes immediately, the broker can return a synchronous success result. If it needs time to call a cloud API, create resources, or wait on an external system, the broker can accept an asynchronous operation and provide an operation identifier for the platform to poll progress via **last_operation**.

When an application needs to use the service, the platform sends a bind request to an endpoint of the form:

~~~http
PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}
Content-Type: application/json
~~~

The broker returns connection details per the OSB API contract, typically inside the **credentials** field:

~~~json
{
  "credentials": {
    "uri": "postgres://db.example.internal:5432/orders",
    "username": "orders_app",
    "password": "secret-value"
  }
}
~~~

The application uses the binding details to connect directly to the database. In production environments, credentials must be transmitted over secure channels, stored in an appropriate secret store, and never written to logs.

### What Part Does Spring Cloud Open Service Broker Handle?

Spring Cloud Open Service Broker is a server-side framework for building an OSB API–compatible broker application on Spring. The broker application still needs its own business implementation, typically including:

1. **Catalog**: declaring services, plans, bindability, and metadata to publish.
2. **Service instance handling**: executing provision, update, and deprovision upon request.
3. **Binding handling**: creating and revoking credentials or access permissions.
4. **State management**: persisting instances, bindings, operations, and execution results to recover after application restarts.
5. **Provider integration**: calling the management APIs of the actual cloud, database, cache, or message broker.
6. **Security and operations**: authenticating calls from the platform, protecting secrets, recording errors, and supporting safe retries.

The framework handles implementing the protocol and request-handling structure under the OSB API; it does not inherently know how to create a company's specific database or cloud resource. Provider integration and lifecycle policies still belong to the broker application.

## 2. Service Discovery: Finding the Location of a Running Service

Service discovery answers the question: **"Where is a service currently running, and at what address do I call it?"**

In distributed systems, an instance's IP address or port can change when containers restart, pods are rescheduled to another node, or the system autoscales. If every application manually hardcodes addresses of all services, configurations quickly become stale.

Service discovery provides a mechanism to register and look up service locations. Depending on the platform, it may rely on a service registry, DNS, health checks, or built-in infrastructure discovery mechanisms.

For example:

- **order-service** needs to call **inventory-service**.
- **inventory-service** has multiple instances and its addresses can change.
- The discovery mechanism provides the address or list of currently available instances.
- The client or load-balancing layer picks an instance to send the request to.

Common technologies include Kubernetes Service and DNS, Consul, Eureka, and cloud platforms' built-in discovery mechanisms.

Key distinction: service discovery finds **the address of an already-existing service**. It is not responsible for creating a new database, selecting a service plan, issuing credentials, or decommissioning resources. Those tasks belong to the service broker lifecycle.

The two components can work together. A service broker might use service discovery to locate a provider's management API endpoint. Conversely, a broker might also provision a discovery service as a managed product. Working together does not merge the two roles into one.

## 3. API Gateway: Receiving and Routing API Traffic

An API gateway is a centralized entry point for API requests, typically sitting between external clients and backend services. It answers the question: **"Where do requests enter the system, how are they routed, and what policies must be applied?"**

A gateway can handle:

- Routing requests to the appropriate service based on path, host, or headers.
- Authentication, token verification, and enforcing authorization policies at the edge.
- Rate limiting, quotas, and request size limits.
- TLS termination, access logging, and metrics collection.
- Header or request/response transformations when integration requires them.

For example, a client calls **https://api.example.com/orders**. The API gateway receives the request, verifies the token, applies rate limits, and forwards the request to **order-service**. The client does not need to know the internal address or number of instances of the service.

Spring Cloud Gateway is one option for building a gateway in the Spring ecosystem. A gateway can use service discovery to locate target instances, yet the two components keep separate responsibilities: discovery finds locations; the gateway handles requests and traffic policies.

A service broker can also be placed behind a gateway to restrict access to its management API. However, the gateway only forwards requests and applies policies. Only the broker understands the semantics of OSB operations like provision, bind, or deprovision and is responsible for orchestrating the resource lifecycle.

## 4. Message Broker: Delivering Messages Between Components

A message broker answers the question: **"How do components exchange data asynchronously without calling each other directly at the same moment?"**

Producers send messages to a queue, topic, or routing mechanism. Consumers receive and process messages according to the model supported by the system. A message broker typically provides capabilities such as:

- Temporary or durable message persistence.
- Routing messages to appropriate queues or subscribers.
- Acknowledgements, retries, and dead-lettering.
- Decoupling send time from processing time.
- Supporting queue, publish/subscribe, or streaming models.

For example, when **order-service** creates an order, it emits an **OrderCreated** event. Consumers such as **notification-service** and **analytics-service** can receive the event to send emails or update reports. **order-service** does not need to call each consumer directly and does not have to wait for all consumers to finish before returning a response to the user.

RabbitMQ and Apache Kafka are common technologies in this category, although their message storage, routing, and consumption models differ.

A message broker handles the **messaging data plane**. It does not inherently expose a catalog and plans under the OSB API, nor is it responsible for managing the full service lifecycle for a platform. However, a message broker can absolutely be a resource provisioned by a service broker. For instance, a service broker creates a RabbitMQ instance, creates a user/vhost or access details, and returns credentials via the bind operation. Applications then use those credentials to publish and consume messages.

## 5. Direct Comparison of the Four Components

| Criterion | Service Broker | Service Discovery | API Gateway | Message Broker |
|---|---|---|---|---|
| Primary problem | Provisioning and managing service lifecycles | Finding locations of running services | Receiving and routing API requests | Delivering messages between producers and consumers |
| Question to answer | Which services and plans can be created, and what is their status? | At what address is the target service currently reachable? | Where does a request enter and which policies apply? | How are messages sent, stored, and delivered to consumers? |
| Managed objects | Service instances, plans, bindings, operations | Service registry, endpoints, available instances | Routes, requests, policies, and traffic | Queues, topics, messages, consumers |
| Typical inputs | Catalog, provision, update, bind, deprovision commands | Service name or registry/DNS query | HTTP requests from clients | Messages from producers |
| Typical outputs | Operation status, credentials, binding details | Address or list of instances | HTTP responses or forwarded requests | Delivered messages or acknowledgement status |
| Technology examples | Spring Cloud Open Service Broker, OSB API–compatible brokers | Kubernetes DNS, Consul, Eureka | Spring Cloud Gateway | RabbitMQ, Apache Kafka |

You can remember them by four verbs:

- **Service broker: provisions** resources and manages their lifecycle.
- **Service discovery: locates** addresses of active services.
- **API gateway: routes** API requests and enforces traffic policies.
- **Message broker: delivers** messages between components.

## 6. A Scenario Using All Four Components

Suppose a platform provides services for an ordering application. The development team wants a dedicated RabbitMQ instance for event processing, while the application also needs to call other microservices and accept requests from clients.

The workflow can unfold as follows:

1. The platform reads the service broker's catalog and displays the RabbitMQ service along with its plans.
2. A user chooses a plan. The platform sends a provision request to the service broker.
3. The service broker calls the infrastructure management API to create a RabbitMQ instance. If creation takes time, the broker processes asynchronously and updates progress for the platform to poll.
4. The platform requests a bind. The service broker creates access details and returns credentials for the application.
5. The application uses the credentials to connect to RabbitMQ and send or receive messages.
6. When **order-service** needs to call **inventory-service**, service discovery helps locate a suitable instance.
7. When external clients call the ordering API, the API gateway receives the request, applies policies, and routes it to **order-service**.

~~~mermaid
flowchart LR
    Platform["Cloud platform"] -->|"Catalog / Provision / Bind"| SB["Service broker"]
    SB -->|"Management API"| Provider["Infrastructure provider"]
    Provider --> Resource["RabbitMQ instance"]
    SB -->|"Binding credentials"| App["Application"]
    App -->|"Publish / Consume"| Resource
    App -->|"Look up instance"| SD["Service discovery"]
    SD -->|"Service address"| App
    Client["External client"] -->|"HTTP request"| GW["API gateway"]
    GW -->|"Route"| App
~~~

In the diagram, the service broker participates only in the resource provisioning and management phase. Once bound, the application communicates directly with RabbitMQ using that service's protocol. Discovery helps locate internal services; the gateway handles API traffic entering the system from outside.

A service broker can provision RabbitMQ, but that does not turn it into a message transport layer. Similarly, a gateway can forward requests to a broker, but it does not replace the broker in handling OSB API provisioning rules.

## 7. How to Choose the Right Component for Your Needs

Start from the problem you need to solve:

| Need | Suitable Component | Example |
|---|---|---|
| Allow development teams to self-select databases, caches, or queues by plan | Service broker | A user requests a dedicated PostgreSQL database |
| Find a running instance when addresses change | Service discovery | **order-service** looks up **inventory-service** |
| Provide a unified API entry point and control external requests | API gateway | Clients call **api.example.com** |
| Send tasks or events for consumers to process independently | Message broker | Publishing **OrderCreated** events to multiple consumers |

If the system only needs to look up the address of an already-deployed service, service discovery is sufficient. If you need to control incoming HTTP requests into the system, consider an API gateway. If you need asynchronous communication and loose coupling between producers and consumers, use a message broker. If you need to offer services by catalog and plan while automating provision, binding, and deprovision on a platform, a service broker is the right component.

A real-world product typically combines these components. For example, a platform may use a service broker to provision a Kafka cluster; applications use the Kafka cluster to stream events; service discovery locates internal endpoints; and an API gateway accepts requests from clients. Each component has its own contract and lifecycle.

## 8. Common Misconceptions

**Confusing a catalog with a service registry.** A service broker's catalog describes products and plans available to be provisioned. A discovery service registry records running instances and their locations. One describes provisioning capabilities; the other describes runtime discovery state.

**Assuming a service broker must run the resources directly.** A broker can call a provider's API to create resources in another system. The broker's core responsibility is executing the lifecycle contract and reflecting consistent state back to the platform.

**Assuming an API gateway and a service broker are both just REST proxies.** Both can accept HTTP requests, but a gateway handles routing and traffic policies; a service broker understands the semantics of OSB operations and changes resource state.

**Assuming a message broker and a service broker are the same thing.** The word "broker" in the two names does not indicate the same role. A message broker transports messages; a service broker provisions and manages services. A message broker can be a product provisioned by a service broker.

**Assuming bind just means returning a URL.** A binding can include credentials, access permissions, and connection metadata. On unbind, the broker must revoke or disable the corresponding permissions according to the service's policy.

**Assuming every provision operation finishes immediately.** Creating cloud resources can take time or depend on external systems. A broker must support asynchronous states, allow the platform to poll progress, and handle retries without creating duplicate resources.

## 9. Key Considerations When Implementing with Spring Cloud Open Service Broker

When building a broker, distinguishing the four components helps establish clean responsibility boundaries. Important implementation principles include:

- **Maintain durable state:** persist relationships among **instance_id**, **binding_id**, service, plan, and operation. After the broker restarts, it must still know which resources were created and which operations remain in flight.
- **Design for idempotency:** platforms may retry on timeouts or dropped connections. The same identifier and same request must be handled safely to avoid creating unintended duplicate resources.
- **Make asynchronous processing observable:** store operation ID, state, error details, and update timestamps. The progress-polling endpoint must reflect the actual status of the operation at the provider.
- **Handle external system errors:** distinguish transient retryable errors from configuration errors or invalid requests. Do not mark an operation as succeeded merely because a request was sent to the provider.
- **Protect credentials:** authenticate the platform calling the broker, authorize per operation, restrict permissions of created accounts, avoid writing secrets to logs, and support revocation on unbind or deprovision.
- **Control resource lifecycles:** handle the case where resource creation succeeds at the provider but the broker fails before persisting the result. A reconciliation strategy is needed to detect and clean up orphaned resources.
- **Separate provider adapters:** keep OSB API logic independent of specific APIs for AWS, Azure, databases, or internal systems. This structure lets you swap providers without changing the contract with the platform.

With Cloud Foundry, an OSB API–compatible service broker can integrate into the platform's service provisioning workflow. In Kubernetes, the integration mechanism depends on the ecosystem and platform version: older setups used Service Catalog to connect OSB brokers, while modern deployments may use operators or dedicated service binding mechanisms. Therefore, check the platform's actual integration mechanism rather than assuming every Kubernetes cluster supports the OSB API directly.

When designing a system, clearly define who requests provisioning, who manages resource state, who resolves endpoints, who handles API requests, and who transports messages. Clear boundaries allow a Spring service broker to focus on the OSB contract while working seamlessly with discovery, gateways, and message brokers across the cloud platform.
