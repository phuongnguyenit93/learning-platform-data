# Architecture Selection and Evolution

## Distinguishing internal service layering from microservices decomposition

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module — **Learning to organize software with layered architecture** — it is essential to distinguish two architectural decisions that are frequently confused: organizing source code into responsibility layers inside a service versus splitting a system into multiple independently deployable microservices.

**Layering** answers the question: how is source code inside an application divided by responsibility and allowed to depend on one another? **Microservices** answers the question: which independent services is the system divided into, and what business capabilities, data, and deployment lifecycle does each service own? A microservice can still be organized internally into presentation, application, domain, and data access layers. The two organizations sit at different levels and can be used together.

This lesson uses a Java/Spring e-commerce example to separate logical boundaries from deployment boundaries, understand the modular monolith, recognize the benefits and costs of microservices, and choose an appropriate evolutionary path.

## 1. Two architectural questions at two different levels

### Layering internal to a service

A layer is a **logical** boundary in source code. Each layer groups related responsibilities and defines dependency direction. A common structure:

| Layer | Responsibility | Java/Spring example |
| --- | --- | --- |
| Presentation | Receives external communication and converts requests/responses | REST controller, request DTO |
| Application | Orchestrates use cases and transaction boundaries | `PlaceOrderService`, command handler |
| Domain | Models and business rules | `Order`, `Money`, domain policy |
| Data access / Infrastructure | Data retrieval and technical integration | JPA repository adapter, HTTP client |

These layers typically reside in the same application, the same process, and the same deployment unit. They can be organized using packages, Java modules, or build modules. The number of layers is not fixed; projects can merge or split responsibilities as needed.

### Microservices decomposition

Microservices is an approach that splits a system into smaller services, each owning a business capability or relatively independent domain boundary. Each service can have its own source code, data, deployment pipeline, operational configuration, and release cadence. Services communicate through contracts such as HTTP APIs, gRPC, or messages/events.

For example, a retail system might include:

- `Order Service`: accepts and manages the order lifecycle.
- `Inventory Service`: manages stock levels and item reservations.
- `Payment Service`: manages payment transactions and refunds.
- `Shipping Service`: manages fulfillment and delivery tracking.

Each service can contain internal logical layers. `Order Service` has its own controllers, application services, domain model, and data adapters; `Inventory Service` likewise has an internal structure suited to inventory responsibilities.

## 2. Distinguishing logical layers, deployment tiers, and microservices

These three concepts describe different dimensions:

| Concept | Unit described | Key question |
| --- | --- | --- |
| Layer (logical layer) | Group of responsibilities and dependency rules in source code | Which component is allowed to call or depend on which component? |
| Deployment tier | Where or in which process software executes | Which part runs on which server, process, or environment? |
| Microservice | Service boundary and independently deployable business capability | Which capability has independent ownership, data, and release lifecycle? |

A monolithic Spring Boot application can have four logical layers yet only a single application deployment unit. The database may run on a separate tier. When splitting a system into four microservices, each service can continue to have four internal logical layers. Therefore, you cannot deduce the number of microservices from the number of layers, nor should every logical layer be deployed as a separate networked service.

A common anti-pattern is creating a `Presentation Service`, `Business Service`, and `Database Service` simply because the application has three layers. In that setup, every request must traverse the network between layers even though they still implement the same single business capability and lack independent data or lifecycles. This creates a distributed system organized along technical seams rather than business capabilities.

## 3. Example: layering inside a modular monolith

A fitting choice for many systems is a **modular monolith**: the application is deployed as one unit, while source code is divided into business modules with explicit internal APIs and dependency rules.

Conceptual Gradle or package structure example:

```text
shop-app/
├── bootstrap/
│   └── ShopApplication.java
├── order/
│   ├── api/                 # public internal contracts
│   ├── application/         # order use cases
│   ├── domain/              # Order, OrderPolicy
│   └── infrastructure/      # JPA adapter, messaging adapter
├── inventory/
│   ├── api/
│   ├── application/
│   ├── domain/
│   └── infrastructure/
└── payment/
    ├── api/
    ├── application/
    ├── domain/
    └── infrastructure/
```

Modules can communicate through internal APIs or interfaces/ports. For example, `order.application` requests stock reservation through `InventoryPort`; the implementation resides in the corresponding adapter. In a modular monolith, calls can be direct Java method invocations inside the same JVM while still respecting module boundaries.

```java
// Contract used by the order module
public interface InventoryPort {
    ReservationResult reserve(ReservationRequest request);
}
```

```java
@Service
class PlaceOrderService {
    private final InventoryPort inventory;
    private final OrderRepository orders;

    PlaceOrderService(InventoryPort inventory, OrderRepository orders) {
        this.inventory = inventory;
        this.orders = orders;
    }

    @Transactional
    public void handle(PlaceOrderCommand command) {
        // Apply domain rules and orchestrate the use case.
        // Call InventoryPort per the internal contract.
        // Save the order; body omitted in this example.
    }
}
```

This snippet illustrates where the contract lives, not a complete implementation. In a monolith, modules may share one physical database, but you should specify which module owns which tables or aggregates. Sharing a database does not mean every module may query and update every other module's tables directly.

A modular monolith lets teams keep clear boundaries without yet having to operate network communication, service discovery, distributed deployments, or inter-service error handling. If a module later needs independent deployment, clear contracts and data ownership make extraction easier to manage.

## 4. A microservice also needs internal layering

When `Inventory` is extracted into a microservice, the communication boundary shifts from internal Java calls to an API or message. Yet inside `Inventory Service`, responsibilities still need organization:

```text
Inventory Service (an independently deployable unit)
├── presentation
│   └── InventoryController / MessageConsumer
├── application
│   └── ReserveStockService
├── domain
│   └── StockItem / ReservationPolicy
└── infrastructure
    ├── JpaInventoryRepository
    └── EventPublisher
```

The call flow may look like:

```text
Order Service
    |
    | HTTP/gRPC or command message
    v
Inventory Service
    |
    v
Controller / Consumer
    |
    v
ReserveStockService
    |
    v
StockItem + ReservationPolicy
    |
    v
Repository Adapter
    |
    v
Inventory Database
```

Inventory's presentation layer receives the protocol; application orchestrates the reservation use case; domain protects inventory invariants; adapters persist state. Layers remain the logical structure inside a service. Deploying a service independently does not remove the need for layering.

## 5. Practical differences when moving from in-process calls to microservices

| Aspect | Modules in the same monolith | Microservices |
| --- | --- | --- |
| Communication | In-process calls, interfaces, or internal events | HTTP/gRPC/messaging over the network |
| Deployment | Usually released together with the application | Can be built, deployed, and rolled back independently |
| Data | Can share a physical database, but should have module ownership | Each service typically owns its data and schema; others access via contracts |
| Transactions | Can use one database transaction across modules if sharing a transaction manager and data source | Local transactions per service; cross-service coordination requires saga/outbox or equivalent mechanisms |
| Failures | In-process exceptions and errors | Timeouts, dropped connections, retries, partial failures, and uncertain outcomes |
| Observability | Can be traced within one process | Requires correlation IDs, distributed tracing, centralized logging, and cross-service metrics |
| Security | Can rely on internal boundaries and in-app permissions | Requires service-to-service authentication/authorization, API protection, and secrets management |
| Operations | Fewer components to deploy and monitor | Multiple pipelines, configurations, dashboards, alerts, and incident workflows |

When moving to microservices, a fast method call that fails predictably with an exception becomes a network call with latency, timeouts, and uncertain outcomes. If a client sends a request, the server succeeds, but the response is lost, the client cannot tell for sure whether the operation completed. Therefore, API contracts need clear idempotency rules, error codes, and retry policies.

### Data ownership

A service should be responsible for mutating the data it owns. If `Order Service` and `Payment Service` both write directly to each other's tables, the database schema becomes an implicit contract and the two services cannot evolve independently.

Other services needing information use well-designed APIs, events, or read models. Each service owning its own data does not necessarily require a separate database server; what matters is that data access and mutation are controlled across service boundaries.

### Consistency and multi-service workflows

In a monolith, a single transaction can update orders and inventory in the same database when operations participate in the same transaction. After splitting, each service typically has local transactions. You cannot assume `@Transactional` in `Order Service` will roll back a transaction already committed in `Inventory Service`.

A distributed order placement workflow may use a saga: Order creates a pending state; Inventory reserves stock; Payment confirms payment; Order transitions to confirmed. If payment fails, the workflow issues a command to release inventory or performs the corresponding compensating action. You must design for idempotency, timeouts, retries, intermediate states, and duplicate message handling.

## 6. When should layering stay within a single service?

A well-layered and modularized monolith is usually a sensible choice when:

- The team is small or does not yet need multiple teams releasing independently.
- Business areas frequently change together or require transactions spanning multiple datasets.
- Traffic and scaling demands do not yet require scaling individual capabilities independently.
- The system benefits from prioritizing deployment, debugging, and operational simplicity.
- Business boundaries are not yet stable enough to freeze into network contracts.
- The team lacks readiness to operate distributed tracing, monitoring, CI/CD, service-to-service security, and distributed failure handling.

Keeping a monolith does not mean accepting a tangled codebase. Quality can be improved by creating modules around business capabilities, restricting internal APIs, verifying dependency directions, and establishing data ownership. A well-modularized monolith can serve reliably for a long time.

## 7. When can microservices be appropriate?

Microservices can deliver value when there is a genuine need for independence:

- A business capability has its own release cadence and owning team.
- Load or scaling requirements for one area differ significantly from the rest.
- A component needs fault isolation, resource limits, or separate security/operational requirements.
- Domain boundaries and data ownership are clear enough for the service to operate without directly accessing another service's internal data.
- The organization has foundations for automated deployment, observability, configuration/secret management, and distributed incident handling.

Do not split merely because a class is too big, packages are hard to read, or you want to try a different technology. Those issues can usually be resolved first through layering, service refactoring, modularization, and explicit internal contracts. Microservices do not automatically fix a weak domain model or unclear responsibilities; they can make changes harder because every boundary now involves networking and distributed data.

## 8. Identifying a distributed monolith and splitting along the wrong boundaries

Having multiple processes does not guarantee the benefits of microservices. The following signs indicate a system may be turning into a **distributed monolith**:

- Every small change requires deploying multiple services together.
- Services make long chains of synchronous calls to one another to complete one request.
- Multiple services read/write the same schema or database without clear ownership.
- One service cannot run or be tested without booting several other services.
- Contracts break frequently and lack version compatibility rules.
- A failure or slowdown in an auxiliary service breaks the entire business flow due to missing timeouts, fallbacks, or graceful degradation.

Splitting along technical layers also creates problems: `Controller Service` calls `Business Logic Service`, which then calls `Database Service`. Here, services do not own distinct business capabilities; they are simply parts of the same request placed in separate processes. Latency, operational overhead, and distributed failures rise without a matching gain in independence.

Split along business boundaries and ownership, not by class kind or technical layer. A service can have multiple internal layers; a logical layer does not need to become an independent service.

## 9. Evolving from a layered monolith to microservices

When extracting services is justified, evolve incrementally rather than rewriting the entire system:

1. **Clarify business modules:** group code by capabilities such as Order, Inventory, Payment; define internal APIs and dependency rules.
2. **Restrict data access:** identify which module owns which tables/aggregates; replace direct access with ports or internal APIs.
3. **Separate contracts from implementation:** define business-meaningful commands, queries, APIs, or events; do not let JPA types or internal classes become contracts.
4. **Measure independence needs:** confirm which service truly needs separate releases, scaling, security, or fault isolation.
5. **Choose a relatively independent boundary:** prioritize an area with clear data and lifecycle and minimal bidirectional synchronous coupling.
6. **Design distributed communication:** specify timeouts, retries, idempotency, versioning, authentication, observability, and error handling.
7. **Migrate data safely:** transfer write authority to the new service, synchronize needed data, and define transition handling.
8. **Split deployment and observe:** deploy independently, trace request flows via correlation IDs/traces, and verify behavior before extracting more.

The Strangler pattern can help migrate gradually: certain requests are routed to the new service while the rest remain in the monolith. During transition, avoid having two sources of truth for the same business data. Clarify write authority, synchronization, and the plan to retire the old path.

## 10. Decision framework

| Question | Favors a layered monolith | Favors microservices |
| --- | --- | --- |
| Do parts need independent releases? | No or rarely | Frequent need with clear reasons |
| Can data ownership be separated? | Data still needs shared transactions or boundaries are unstable | Each capability has clear data ownership and APIs |
| Is independent scaling/resource isolation needed? | Relatively uniform load | Certain capabilities have distinct load or isolation requirements |
| Is distributed operations capability ready? | Not yet; prefer one pipeline and one runtime | CI/CD, tracing, monitoring, security, and incident processes are in place |
| Can inter-area communication be asynchronous or via stable contracts? | Needs direct calls and shared transactions | Can accept latency, network failures, and appropriate eventual consistency |

There is no single optimal score or service count that fits every organization. Weigh full-lifecycle ownership costs: development, testing, deployment, observability, security, incident response, and contract evolution. If the gains from independence do not outweigh distributed costs, continuing to modularize the monolith is often the right decision.

## Self-check

1. Is a Spring Boot application with four logical layers deployed as one artifact a microservice? Why or why not?
2. When extracting `Inventory` into a microservice, which logical layers still need to exist inside that service?
3. Why does splitting into `Presentation Service`, `Business Service`, and `Database Service` rarely yield good microservice boundaries?
4. How does data ownership change when a module inside a monolith is extracted into a microservice?
5. Why can local transactions of two microservices not automatically replace a shared database transaction?
6. What signs indicate that a multi-service system is becoming a distributed monolith?
7. Before extracting a module into a microservice, which boundaries and operational capabilities should the team establish?
