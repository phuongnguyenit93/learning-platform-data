# Deploying Multiple Logical Layers in a Single Process or Monolith

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module—**Learning Software Organization with Layered Architecture**, in the **Performance and Deployment** chapter. An application can divide its codebase into presentation, application, domain, and data access while still being packaged, deployed, and executed as a single application. Layers then act as logical boundaries inside the program; they do not have to become separate servers, containers, or services.

This deployment style is commonly called a **monolith** or, when internal modules are organized with clearly protected boundaries, a **modular monolith**. Understanding how it deploys helps the team preserve internal structure, leverage in-process calls, and accurately evaluate trade-offs in releasing, scaling, reliability, and operations.

## 1. Logical layers do not equal deployment tiers

A **logical layer** is a division of responsibilities in source code. For instance, controllers belong to presentation, application services orchestrate use cases, domain holds business rules, and repository adapters perform data access.

A **deployment tier** is an execution or infrastructure boundary: a process, VM, container, server, or separately deployed service group. One tier can host multiple logical layers; conversely, one logical layer can run across multiple instances when the system scales out.

For example, a Spring Boot application can contain these packages:

~~~text
com.example.shop
├── presentation
│   └── web
├── application
│   └── order
├── domain
│   └── order
└── infrastructure
    └── persistence
~~~

These packages describe responsibilities in the codebase. When built, the application can be packaged into a single executable JAR and run inside one JVM. Controllers invoke application services via Java method calls; application services invoke domain and repositories via injected objects. Layers do not need to talk over HTTP just because they reside in separate packages.

**Logical diagram inside the application**

~~~mermaid
flowchart TD
    P[Presentation] --> A[Application]
    A --> D[Domain]
    A --> R[Repository port]
    I[Persistence adapter] --> R
    I --> DB[(Database)]
~~~

**Deployment diagram of a monolith**

~~~mermaid
flowchart TB
    U[Browser / Client] -->|HTTP| APP
    subgraph APP["One application / one JVM process"]
        P[Presentation]
        A[Application]
        D[Domain]
        I[Infrastructure]
        P --> A
        A --> D
        A --> I
    end
    I -->|JDBC / protocol| DB[(Database)]
~~~

In the deployment diagram, all layers live inside one application process. The database can still be a separate external system. Therefore, "monolith" does not mean the entire system, including the database, must run in the same process.

## 2. A monolith can still be clearly layered

Monolith describes how an application is packaged and deployed. Layering describes how responsibilities and dependencies are organized internally. The two concepts complement each other:

- A monolith can have crisp layer boundaries and internal modules with independent responsibilities and contracts.
- A monolith can also devolve into hard-to-maintain code if every package calls every other package and business rules scatter everywhere.
- Splitting into multiple services does not automatically create good architecture; if boundaries are unclear, the system merely turns entanglement into network calls and harder operations.

A **modular monolith** generally has one primary deployment unit while dividing into business or technical modules with well-defined internal APIs. Each module controls the data and behavior it owns. Modules may be packaged as multiple build modules or packages, yet assembled into the same application at runtime.

For example, an online store may separate **orders**, **catalog**, **inventory**, and **payments** modules. The **orders** module exposes order placement use cases; **catalog** exposes product lookups; **inventory** manages stock. They can share a JVM while refraining from reaching arbitrarily into one another's internal tables or classes.

### Organizing packages by layer or by capability

Two common layouts exist:

~~~text
shop/
├── presentation/
├── application/
├── domain/
└── infrastructure/
~~~

or:

~~~text
shop/
├── orders/
│   ├── presentation/
│   ├── application/
│   ├── domain/
│   └── infrastructure/
├── catalog/
│   ├── application/
│   ├── domain/
│   └── infrastructure/
└── inventory/
    ├── application/
    ├── domain/
    └── infrastructure/
~~~

Organizing by layer can be simple in small apps, though code for one feature spreads across multiple trees. Organizing by business module keeps related code together and clarifies ownership. A project can combine both: business modules form top-level boundaries, and each module subdivides into layers.

No single folder layout fits every project. Pick one the team can understand, verify, and sustain; then enforce dependency rules using package visibility, build modules, or architecture testing tools.

## 3. Execution flow within a single process

Suppose a customer submits an order placement request. A single-process Spring Boot application can handle it as follows:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final PlaceOrderUseCase placeOrder;

    public OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> place(
            @RequestBody PlaceOrderRequest request) {
        PlaceOrderResult result = placeOrder.handle(
                new PlaceOrderCommand(
                        request.customerId(),
                        request.lines()));
        return ResponseEntity.status(201)
                .body(new OrderResponse(result.orderId()));
    }
}
~~~

The application service orchestrates the use case:

~~~java
@Service
public class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    @Transactional
    public PlaceOrderResult handle(PlaceOrderCommand command) {
        Order order = Order.place(
                new CustomerId(command.customerId()),
                command.lines().stream()
                        .map(line -> OrderLine.of(
                                new ProductId(line.productId()),
                                line.quantity()))
                        .toList());

        OrderId savedId = orders.save(order);
        return new PlaceOrderResult(savedId.value());
    }
}
~~~

In this example, the controller and service are objects inside the same JVM. The controller calls `handle` via an interface; Spring injects the `PlaceOrderService` implementation. The service invokes the domain and repository through injected collaborators. There is no internal HTTP request between presentation and application.

High-level runtime flow:

~~~mermaid
sequenceDiagram
    actor Client as HTTP Client
    participant C as OrderController
    participant S as PlaceOrderService
    participant D as Order domain
    participant R as JpaOrderRepository
    participant DB as Database

    Client->>C: POST /orders
    C->>S: handle(command)
    S->>D: Order.place(...)
    D-->>S: Order
    S->>R: save(order)
    R->>DB: INSERT
    DB-->>R: Result
    R-->>S: OrderId
    S-->>C: PlaceOrderResult
    C-->>Client: HTTP 201
~~~

Layers can be tested and modified independently in code, yet they share a process, heap, configuration, and deployment lifecycle. A critical failure in any layer can crash or halt the entire process.

## 4. Packaging and deploying a single application

A straightforward deployment flow for a monolith typically includes:

1. Build source modules into a runnable application.
2. Package required dependencies into an executable JAR or container image.
3. Supply environment configuration such as database URL, credentials, connection pool limits, and logging.
4. Start the application, verify readiness, and establish required resource connections.
5. Admit the instance to traffic; on shutdown, stop accepting new requests and complete or bound in-flight requests.

Minimal Dockerfile example for the built application:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/shop-app.jar app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

This container runs one artifact holding multiple logical layers. During deployment, the team replaces the artifact version to update the whole application. Environment settings and secrets should come from the runtime's configuration/secret management mechanism rather than being hardcoded in source code or images.

### One artifact can run multiple instances

A monolith does not mean only a single running instance. You can deploy multiple replicas of the same artifact behind a load balancer:

~~~mermaid
flowchart TD
    C[Clients] --> LB[Load balancer]
    LB --> A1[Shop application instance 1]
    LB --> A2[Shop application instance 2]
    LB --> A3[Shop application instance 3]
    A1 --> DB[(Shared database)]
    A2 --> DB
    A3 --> DB
~~~

Each instance holds the same layers and usually runs the same application version during a rollout. This is horizontal scaling of a monolith. It differs from splitting the application layer or data access layer into independently deployed services.

If the application keeps sessions or workflow state in local memory, subsequent requests may route to another instance and lose that state. Use a shared session store, stateless tokens, or appropriate routing mechanisms. For background jobs, ensure multiple replicas do not execute the same work unexpectedly; use queues, distributed locks, or atomic work-claiming mechanisms when suitable.

## 5. Performance benefits of in-process calls

When layers live in the same process, calls between them are usually in-memory method calls. Compared to network communication, this avoids several costs:

- No need to open network connections between internal layers.
- No need to serialize and deserialize payloads over HTTP or a message protocol on every call.
- No need to handle network timeouts, network retries, and discovery between layers residing in the same application.
- Objects or value objects can be passed in memory under internal contracts.
- A single transaction can cover multiple operations when they participate in a compatible transaction manager and resource.

This typically lowers latency and simplifies control flow. However, calls within the same JVM are not free. A slow database query, CPU-heavy algorithm, lock contention, or overly long synchronous processing can still slow requests down. Adding layers does not make an application faster on its own; it primarily organizes responsibilities. Performance should be measured via profiling, tracing, metrics, and load testing.

### Avoid adding pass-through layers without value

Each abstraction or mapping can help protect boundaries, yet too many layers merely forwarding data without clear contracts or policies make execution hard to trace. Do not mechanically create a service, mapper, or wrapper for every method. Add a boundary when it expresses a real responsibility, rule, or axis of change.

## 6. Transactions and consistency in a monolith

A practical advantage of a monolith is that multiple business operations can share a database and transaction manager. For example, creating an order and audit entry can commit together:

~~~java
@Transactional
public OrderId place(PlaceOrderCommand command) {
    Order order = createDomainOrder(command);
    orderRepository.save(order);
    auditRepository.append(OrderCreated.from(order));
    return order.id();
}
~~~

If repositories participate in the same transaction on the same resource, a failure mid-way rolls back changes atomically. This keeps certain workflows simpler than coordinating multiple independent databases.

However, **same process does not automatically mean same transaction**. If modules use separate databases, separate transaction managers, external HTTP calls, or message broker sends, those side effects do not roll back automatically with the application transaction. Check which resources truly participate in the transaction and adopt patterns like an outbox or compensating workflows when a flow crosses those boundaries.

A monolith must also avoid keeping transactions open too long. Do not hold a database transaction while waiting on an external API if you can separate read/lookup steps beforehand or use an asynchronous workflow. Long transactions extend lock hold times and can reduce throughput.

## 7. Scaling and limits of a single deployment unit

A monolith usually scales horizontally by running additional replicas of the entire application. This is simple when load grows fairly evenly and every instance needs the same capabilities. Yet if only one feature consumes heavy CPU or memory, replicas still carry the whole application and scale other features simultaneously.

Common limitations:

- **Whole-app scaling:** cannot easily scale the instance count of one logical layer alone.
- **Coupled releases:** changing one module typically triggers rebuilding and redeploying the shared artifact; cross-module compatibility must be managed.
- **Shared blast radius:** memory leaks, thread pool exhaustion, or misconfigurations can impact every feature inside the process.
- **Shared resources:** thread pools, connection pools, heap, and CPU can be saturated by one feature.
- **Shared lifecycle:** a module cannot easily adopt a completely different runtime, framework version, or release schedule from the main application.

You can mitigate some risks by isolating pools per workload, bounding concurrency, setting timeouts, adding bulkheads, rate limiting, and monitoring resources per feature. These techniques isolate load at the logic or resource level within one process, though they do not provide as strong a fault boundary as separate processes.

## 8. When to keep a monolith, when to consider splitting services?

A monolith can be the right choice when:

- The product is still small or the development team is small.
- Features evolve at a similar pace and often require coordinated transactions over shared data.
- Deploying a single artifact is fast and simple enough.
- Workloads across features do not yet need independent scaling.
- The team wants to avoid operational costs of networking, discovery, observability, and distributed failure handling.

Consider extracting a module into a separate service when real needs emerge, such as:

- A capability has sharply different independent scaling needs.
- A module requires a distinct release cadence or availability level.
- Clear data boundaries and stable contracts exist, with minimal need to access another module's internal data directly.
- A team can own the full lifecycle, deployment, and operations of that service.
- Process/deployment-level resource, fault, or security isolation is required.

Splitting services brings deployment and scaling independence, yet also adds network communication overhead, contract management, versioning, retries, timeouts, observability, inter-service security, and distributed data consistency. Do not split simply because packages already bear layer names or to put every layer on its own server.

A prudent evolutionary path is starting with a modular monolith: keep internal modules with clear APIs and data ownership; measure load and change frequency; split a module only when operational and organizational benefits outweigh distribution costs.

## 9. Enforcing boundaries inside a monolith

Shared deployment is no excuse to skip architectural governance. Ways to preserve boundaries:

1. Use dedicated packages or modules for each layer or business module.
2. Restrict class and constructor visibility to prevent accessing internal implementations.
3. Have other modules call through defined public APIs or application ports.
4. Avoid accessing another module's repositories or database tables directly without an explicit contract.
5. Use ArchUnit or architecture tests to catch inverted dependencies.
6. Write integration tests for wiring, transactions, persistence, and actual configuration.

For example, you can enforce that domain does not depend on Spring Web and application does not import JPA adapter classes. An architecture test can verify these rules automatically. Rules should reflect the project's actual design; there is no need to force a rigid identical set of layers on every module.

## 10. Safe operations and deployment

Because the whole application deploys together, pay attention to process-level operational practices:

- **Health and readiness:** distinguish a started process from an application ready to receive traffic, especially when connections to databases or critical systems are required.
- **Graceful shutdown:** stop accepting new requests, allow in-flight requests a reasonable window to finish, and close active background tasks cleanly.
- **Database migrations:** sequence schema changes to remain compatible with running app versions during rollouts; avoid deploying code expecting new columns before the schema is ready.
- **Logging and tracing:** attach request/correlation IDs to trace across layers; never log secrets.
- **Resource limits:** size thread pools, connection pools, heap, timeouts, and concurrency based on real load.
- **Multi-replica coordination:** ensure schedulers, consumers, and periodic tasks coordinate so they do not run duplicate work unexpectedly.
- **Version rollbacks:** maintain schema and message contract compatibility long enough to roll back to the previous version when necessary.

When deploying a new version, not every database change can roll back safely alongside the artifact. For breaking schema changes, use an expand-and-contract workflow: add compatible new structures, deploy transition code, migrate data, and remove old structures only once no running version uses them.

## 11. Design and deployment checklist

Before deploying a layered application as a monolith, verify:

- Do logical layers have clear responsibilities and dependency directions?
- Do packages or modules protect boundaries despite sharing one JVM?
- Do layers communicate via internal calls rather than creating unnecessary network hops?
- Does the deployment artifact package the right modules and runtime configuration?
- Do transactions truly share a compatible resource/transaction manager as assumed by the design?
- Are thread pools, connection pools, timeouts, and concurrency limits sized appropriately?
- Do multiple replicas handle sessions, scheduled jobs, and message consumers safely?
- Are health checks, graceful shutdown, migrations, and rollbacks accounted for?
- Are scaling decisions backed by latency, throughput, error, and resource metrics?
- Is there a concrete, operationally grounded reason before splitting a module into a separate service?

Deploying multiple logical layers in one process lets an application keep a layered structure alongside a unified artifact and deployment lifecycle. The benefits are simple internal calls, lower latency compared to cross-layer networking, and local transactions when resources align. In exchange, modules share resources and release together, requiring internal boundary protection, load control, and careful process operations. Evaluate a monolith based on real scale, change cadence, and isolation needs; the number of logical layers does not determine how many services must be deployed.
