# Distinguishing Logical Layers from Physical Tiers in Deployment

Layered architecture describes how responsibilities are organized in source code; multi-tier architecture describes how software components are deployed and communicate at runtime. The two concepts are related yet not identical. A Java application can be divided into presentation, application, domain, and data access layers while still packaged as a single Spring Boot application running in one process. Conversely, a system can deploy its UI, backend, and database in separate environments while the backend still contains multiple logical layers inside.

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module—learning software organization with layered architecture—distinguishing these two concepts helps you choose an appropriate codebase structure and deployment topology. Separating logical layers aims to manage dependencies and responsibilities. Separating deployment tiers aims to meet operational needs such as load scaling, fault isolation, security, resource management, and independent deployment. You should not infer that every logical layer must run on its own server or container.

## 1. What is a logical layer?

A **logical layer** is a way of grouping components by responsibility and dependency rules in software design. In a layered application, you may encounter the following groups:

| Logical layer | Responsibility | Examples in a Java application |
|---|---|---|
| Presentation | Receive requests from communication channels, validate structure, convert data, and build responses. | Spring MVC controller, REST endpoint, view adapter. |
| Application | Orchestrate use cases, invoke business logic and required ports, manage units of work. | `PlaceOrderService`, `TransferUseCase`. |
| Domain/business | Represent concepts, state, invariants, and business policies. | `Order`, `Account`, `Money`, domain policy. |
| Data access/infrastructure | Interact with databases, message brokers, files, or external services. | JPA adapter, Spring Data repository, HTTP client. |

These layers are boundaries in source code and in reasoning about responsibilities. They can be expressed using packages, Gradle/Maven modules, interfaces, adapters, or dependency conventions. They do not automatically create a network boundary or an independent process.

For example, inside a single Spring Boot application, a controller calls an application service, the service calls the domain and repository, and the repository adapter uses JPA to access PostgreSQL. All these classes can be packaged into a single JAR file and executed in the same JVM. Even within one process, layering remains valuable because the controller does not need to know JPA details and the domain does not need to depend on Spring Web.

## 2. What is a deployment tier?

A **deployment tier** is a part of the system deployed and operated as a runtime unit. Depending on the architecture, a tier may be a process, a group of servers, an independently deployed service, or a runtime environment with its own network and operational boundaries.

A three-tier web system is commonly described as:

1. **Client/presentation tier:** the browser or mobile application rendering the UI and sending requests.
2. **Application tier:** the backend handling requests, orchestrating use cases, and enforcing business rules.
3. **Data tier:** the database storing data and executing queries.

Each tier can have multiple replicas to increase serving capacity. For instance, the application tier may have four Spring Boot instances running behind a load balancer. They still belong to the same deployment role, even across multiple processes or containers.

In modern environments, a tier may run across multiple containers or pods, and multiple pods may run on the same node or across multiple nodes. Thus, "physical tier" does not necessarily mean a separate physical server. What matters are deployment, communication, configuration, access-control, and operational boundaries.

## 3. Logical layers and deployment tiers do not map one-to-one

You can picture a single backend divided into multiple logical layers while residing in one deployment unit:

~~~mermaid
flowchart TB
    subgraph Runtime["One deployment unit: Spring Boot application"]
        P["Presentation layer<br/>Controller"]
        A["Application layer<br/>Use case service"]
        D["Domain layer<br/>Entity, value object, policy"]
        I["Infrastructure layer<br/>Repository adapter"]
        P --> A
        A --> D
        A --> I
    end
    I --> DB[(PostgreSQL tier)]
~~~

In this diagram, four logical layers live inside a single Spring Boot application. The database is a separate runtime tier. It does not mean presentation, application, domain, and infrastructure each require their own server.

Another deployment layout may split frontend and backend into separate deployment units while keeping multiple logical layers inside the backend:

~~~mermaid
flowchart LR
    Browser["Browser / Mobile<br/>Presentation client"]
    Web["Web frontend<br/>Static hosting / CDN"]
    API["Backend deployment<br/>Spring Boot"]
    DB[("Database deployment")]
    Browser --> Web
    Browser --> API
    API --> DB
~~~

Here, the frontend and backend can be built, deployed, and scaled independently. The backend can still contain a presentation adapter for REST, application services, domain models, and persistence adapters. The presentation layer inside the backend (REST controller) does not have to run in the same runtime as the UI executing in the browser.

Mapping possibilities can be summarized as:

| Logical organization | Deployment approach | Example |
|---|---|---|
| Multiple logical layers | One deployment unit | Layered-monolith Spring Boot app; controller, application, domain, and infrastructure packages in one JAR. |
| Multiple logical layers | Several deployment units | Separate frontend, backend with multiple logical layers, and separate database. |
| Separated logical modules | Multiple deployment units | Independent services aligned to business capabilities, each still having its own presentation, application, domain, and infrastructure layers. |
| One runtime with multiple replicas | One horizontally scaled tier | Multiple backend instances behind a load balancer; each instance has the same logical layer structure. |

The key takeaway: the number of logical layers does not dictate the number of deployment tiers. A backend with four logical layers does not need four tiers. Nor does a three-tier system mean each tier has only one class or one responsibility.

## 4. Java/Spring example: layered monolith running in one application tier

Suppose a retail system has an order-creation feature. The source code can be structured as:

~~~text
com.example.shop
├── presentation
│   ├── OrderController.java
│   └── CreateOrderRequest.java
├── application
│   ├── PlaceOrderUseCase.java
│   └── PlaceOrderService.java
├── domain
│   ├── Order.java
│   ├── OrderLine.java
│   └── Money.java
└── infrastructure
    └── persistence
        ├── JpaOrderRepositoryAdapter.java
        └── OrderJpaEntity.java
~~~

When the application starts, Spring creates beans inside the same `ApplicationContext`. `OrderController` receives HTTP requests and calls `PlaceOrderUseCase`. `PlaceOrderService` orchestrates the use case. Domain `Order` checks invariants and performs calculations. `JpaOrderRepositoryAdapter` uses Spring Data/JPA to persist data.

A common deployment topology:

~~~text
Internet / Internal network
          |
     Load balancer
          |
   +------+------+
   |             |
Spring Boot   Spring Boot       <- application tier
instance A    instance B
   |             |
   +------+------+
          |
      PostgreSQL                 <- data tier
~~~

Both Spring Boot instances contain the exact same logical layers. They can be deployed on two VMs or two containers. Adding instances scales the deployment tier horizontally; it does not create a new logical layer.

This model has several advantages:

- Clear logical boundaries while calls between layers in the same JVM avoid going over the network.
- The backend can be deployed and rolled back as a single unit.
- Local transactions can span multiple repositories when sharing a compatible transaction manager and resource.
- Easy to start with a small team and a system that does not yet require splitting into multiple services.

In return, parts inside the same deployment unit are usually released together and share runtime resources. If a background task consumes excessive CPU or memory, it can impact APIs on the same instance. You can mitigate this via resource limits, separate pools, splitting out a worker deployment, or later extracting a service when operational needs are clear.

## 5. Multi-tier deployment example

A larger system may split components with different operational requirements:

~~~mermaid
flowchart TB
    User["Browser / Mobile"]
    CDN["CDN / Web frontend"]
    Gateway["API gateway"]
    Order["Order service<br/>Presentation + Application + Domain + Infrastructure"]
    Catalog["Catalog service<br/>Presentation + Application + Domain + Infrastructure"]
    Payment["Payment service<br/>Presentation + Application + Domain + Infrastructure"]
    OrderDB[("Order database")]
    CatalogDB[("Catalog database")]
    PaymentDB[("Payment database")]
    User --> CDN
    User --> Gateway
    Gateway --> Order
    Gateway --> Catalog
    Order --> Payment
    Order --> OrderDB
    Catalog --> CatalogDB
    Payment --> PaymentDB
~~~

Here, each service can internally organize itself into multiple logical layers. Services are separate deployment units with independent configuration, scaling, and release lifecycles. Service decomposition is usually driven by business boundaries, data ownership, scaling needs, and independent operability; you should not split services just to give each logical layer its own process.

Splitting deployment units introduces several consequences:

- Network calls bring latency, timeouts, and distinct failure modes.
- Each service needs configuration, monitoring, logging, tracing, and version management.
- Local transactions do not automatically span another service's database.
- Retries, idempotency, eventual consistency, or sagas are needed when a workflow crosses multiple services.
- Network boundaries can help restrict access, though service-to-service authentication and secrets management are required.

A multi-tier system does not automatically deliver better performance or higher reliability. Turning a fast in-process call into an HTTP call between two services can raise latency and add failure points. Split only when benefits in independent deployment, security, scalability, ownership, or fault isolation outweigh distribution costs.

## 6. Distinguish types of boundaries when designing

A design should distinguish at least three types of boundaries:

| Boundary | Answers the question | Example |
|---|---|---|
| Logic/code boundary | Which component owns which responsibility and what may it depend on? | Controller only calls use cases; domain does not import JPA. |
| Module/build boundary | Which parts are built, tested, or packaged independently at the source level? | Gradle modules `domain`, `application`, `infrastructure` with explicitly declared dependencies. |
| Deployment/runtime boundary | Which parts are released, configured, scaled, and operated as separate units? | Spring Boot service, frontend hosting, PostgreSQL cluster, message broker. |

A separate Gradle module is not necessarily a separate deployment tier. Multiple modules can be packaged into the same JAR. Conversely, one deployment unit can contain multiple build modules. Separate packages do not automatically create a security or network boundary either.

When designing, state clearly which type of boundary you want to establish. If the goal is preventing the domain from depending on Spring Data, use package/module boundaries and build rules—you do not need to move the domain to its own server. If the goal is scaling static frontend assets independently, deploy the frontend to a CDN without altering domain structure. If the goal is isolating an image-processing worker from APIs, deploy the worker separately while still sharing suitable logical modules.

## 7. Performance impact of splitting tiers

When logical layers run in the same JVM, calls are typically in-memory method calls. When a part is split into a separate tier, communication usually occurs via HTTP, gRPC, message brokers, or another protocol. Network costs include serialization, data transmission, protocol handling, queueing, timeouts, and retries.

| Aspect | Same deployment/runtime | Split tiers over the network |
|---|---|---|
| Call latency | Typically lower, minimal protocol overhead. | Adds network latency and serialization. |
| Scaling | Often requires scaling the whole deployment unit. | Can scale each tier according to its own load. |
| Resource isolation | Components may share CPU, heap, and thread pools. | Can set separate CPU/memory limits and deployment schedules. |
| Failure modes | A process crash can affect everything running together. | Can isolate certain faults, yet introduces network failures and cross-tier dependencies. |
| Operations | Fewer endpoints, configs, and pipelines. | Requires service discovery, health checks, tracing, secrets, and pipelines per unit. |
| Transactions | Can use local transactions on the same resource manager. | No local transaction automatically spans all tiers. |

Splitting tiers can improve scalability when workloads differ sharply across parts. For example, a high-traffic catalog read API may need far more instances than a report-generation worker. If both share one deployment, scaling the API also duplicates the worker or causes the worker to compete for resources. Separate deployments allow independent instance counts and resource allocation.

However, independent scaling requires measuring load and identifying bottlenecks. If the API is slow due to database queries, adding application instances can overload the database further. If latency stems primarily from an external service, adding tiers will not fix the root cause. Use metrics, profiling, and tracing to locate bottlenecks before changing topology.

## 8. Impact on security and reliability

Deployment boundaries can be used to establish distinct network zones and access controls. For example, the database can allow connections only from the application tier rather than opening directly to the Internet. An API gateway can validate tokens, rate-limit traffic, and enforce edge access policies. An internal worker can consume messages only from a broker without exposing public HTTP endpoints.

Yet splitting tiers does not automatically create security. Internal services still require authentication and authorization; secrets must be managed; network policies must be configured; traffic over the network must be encrypted. Inside a single deployment unit, logical layers must still enforce authorization and validation at the right layer.

Reliability changes as well. If the application tier runs multiple instances behind a load balancer, a failing instance can be drained from traffic. Even so, if every instance depends on a single failing database, the system still goes down. Every tier needs appropriate health checks and recovery strategies. Cross-tier calls need timeouts, bounded retries, circuit breakers where appropriate, and handling for ambiguous outcomes.

## 9. How to decide whether to split a part into a separate tier

Do not split simply because a diagram shows four logical layers or a class has multiple responsibilities. Consider these questions:

1. **Do scaling needs differ?** Does one part have substantially different traffic, resource profiles, or growth rates than the rest?
2. **Is independent release needed?** Does the owning team need to deploy frequently without releasing the whole application?
3. **Is fault or resource isolation needed?** Could a heavy workload degrade APIs? Would separating processes limit blast radius?
4. **Is there a clear security boundary?** Does one part require distinct network, data, or secrets access privileges?
5. **Do data and business capabilities have independent ownership?** If two services must mutate the same database or share cross-cutting transactions, a service boundary may be premature.
6. **Are distribution costs acceptable?** Can the team operate additional endpoints, timeouts, retries, tracing, deployment pipelines, and eventual consistency?
7. **Is there measured evidence?** Do metrics, logs, traces, or profiles show the current topology is a real bottleneck?

If the primary need is keeping source code understandable, start with logical boundaries inside the same application. If a worker needs independent scaling, deploy the worker separately without splitting the entire domain into a new service. Only when independent data ownership and release lifecycles are necessary should you consider larger service boundaries.

## 10. Common misconceptions

- **One logical layer equals one server:** false. Multiple logical layers can run in one JVM and one JAR.
- **One tier has only one logical layer:** false. A backend tier typically contains controllers, application services, domain models, and infrastructure adapters.
- **A container is always a separate tier:** a container is a packaging/runtime unit; whether it constitutes an independent tier depends on deployment, communication, and operations.
- **More tiers always improve performance:** false. Network communication adds latency and failure points; scaling benefits must be measured and compared.
- **Separating packages isolates deployment:** false. Packages only organize source code; independent releases require separate build/deploy units and communication contracts.
- **Splitting services just to separate layers:** false. Service boundaries should reflect ownership and operational needs, not the number of layers in a diagram.
- **Same tier means sharing everything:** not necessarily. A deployment may run multiple processes or replicas, each with its own pools and resource limits.

## 11. Workflow from logical layers to deployment topology

When starting a system or revisiting deployment layout, follow this sequence:

1. Identify logical responsibilities: which components receive requests, orchestrate use cases, hold business rules, and access data?
2. Define dependency directions: which layers may call or import which; which contracts must remain stable?
3. Structure packages/modules and test boundaries in the codebase first.
4. Identify runtime requirements: load, latency, availability, security, resources, release cadence, and data ownership.
5. Choose suitable deployment units: a single app, separate frontend and backend, separate workers, or independent services when justified.
6. Design cross-tier communication: HTTP/gRPC/messaging, timeouts, retries, idempotency, authentication, and operational observability.
7. Measure performance and test resilience on the real topology; adjust when evidence warrants it.

A well-designed layered architecture can be deployed across various topologies. Logical layers govern responsibilities and dependencies in code; deployment tiers determine how components run, communicate, scale, and operate. Separating these two decisions lets the team keep a clean codebase structure without prematurely distributing the application, while keeping a clear path to evolve toward independent deployment units when real needs emerge.
