# Choosing layers and tiers by system requirements rather than folder count

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, in the **Architecture Selection and Evolution** chapter. The module focuses on organizing software with layered architecture, clearly separating responsibilities such as presentation, application, business/domain, and data access. When selecting an architecture, distinguish two decisions: dividing logical responsibilities into layers and arranging components into deployment tiers. The two decisions are related, yet not identical.

The number of folders, packages, or modules in a repository does not determine how many layers or tiers an application needs. An application can have multiple logical layers while being deployed in a single process. Conversely, a system can deploy multiple processes or services across machines even though each process still has its own internal layers. Choices should rest on business requirements, system quality attributes, data constraints, team size, and operational capacity.

## 1. Distinguishing logical layers from deployment tiers

### 1.1. Layers describe responsibilities and dependencies

A layer is a way to divide a system by logical responsibility. Each layer has its own duties and collaboration contracts. In a Java/Spring application, common responsibilities include:

- **Presentation:** receives requests from HTTP, UI, CLI, or messaging; validates input structure and formats results according to the protocol.
- **Application:** orchestrates use cases, calls required components, defines transaction boundaries, and coordinates side effects.
- **Business/domain:** represents business concepts, rules, policies, and invariants.
- **Data access/infrastructure:** accesses databases, filesystems, message brokers, and external services; implements technical adapters.

This is a breakdown by responsibility, not a rigid formula requiring exactly four layers. A small CRUD app may only need controllers, services, and repositories. A complex domain may need additional domain services, policies, adapters, or dedicated modules. Responsibilities can be merged or split when change boundaries provide a clear reason.

What matters is that dependencies between parts are intentional. For example, controllers call application use cases; application uses needed contracts for reading/writing; persistence adapters implement those contracts. Business rules should not depend directly on HTTP requests or table schema details merely because components reside in the same application.

### 1.2. Tiers describe where components run

A tier is a separated deployment unit or execution environment. Depending on an organization's terminology, a tier can be a machine, container, process, or group of services with distinct deployment and communication boundaries.

For example:

- **Single deployment tier:** the entire application and data access run in one process or deployment unit; the database may be an externally managed resource, so the project's tier-counting convention should be stated clearly.
- **Two tiers:** client runs in one place, backend runs in another; the backend may connect directly to the database or through a data service.
- **Three deployment tiers:** presentation, application, and data run in separate deployment units, communicating over the network or defined protocols.
- **Multi-tier / services:** parts are split into multiple independent processes or services that can be deployed and scaled separately.

Some references use the phrase "three-tier architecture" to describe splitting presentation, application, and data into three tiers. That phrasing sometimes blurs logical responsibilities with physical placement. When designing, state explicitly which parts are logical layers and which are deployment tiers, and draw both views if helpful.

### 1.3. Examples with the same layers but different tiers

| Logical structure | Deployment layout | Meaning |
|---|---|---|
| Controller, application service, domain, repository | One Spring Boot app running in one process; database is a separate service | Multiple logical layers, one backend deployable |
| Presentation, application, data access | Three separate processes communicating over HTTP or suitable protocols | Layers distributed across multiple tiers |
| Each service has its own controller, application/domain, and adapters | Multiple independent services, each potentially running multiple replicas | Services are deployment units; each service still contains layers internally |
| One application split into packages by responsibility | A single container | Multiple packages do not equate to multiple tiers |

Conceptual diagram:

```text
Logical layer view in a single application
+--------------------------------------+
| Presentation                         |
+--------------------------------------+
| Application                          |
+--------------------------------------+
| Business / Domain                    |
+--------------------------------------+
| Data access / Infrastructure         |
+--------------------------------------+
              |
              v
       Database / External systems

Deployment view could be
+--------------------------------------+
| Single backend deployable            |
|  - Presentation                      |
|  - Application                       |
|  - Business / Domain                 |
|  - Data access adapter               |
+--------------------------------------+
              |
              v
       Database service
```

The diagram shows that layers can coexist inside a single deployment unit. If application is later extracted into a separate service, that is a change in deployment topology and communication, not just renaming folders.

## 2. Why should you not choose based on folder count?

Creating `controller`, `service`, `domain`, and `repository` folders can make code easier to find, yet by itself does not create good architecture. If controllers still query the database directly, domain still imports Spring MVC, or services contain all rules and side effects, folder structure fails to protect boundaries.

Likewise, splitting one folder into multiple packages or Gradle modules does not automatically require adding deployment tiers. Packages and modules mainly organize code, control visibility, and govern compile-time dependencies. Tiers concern processes, environments, deployments, networking, and operations.

Common mistaken decisions include:

- Deploying each layer as its own service just to match "three-tier architecture."
- Adding folders for every class kind despite lacking independent responsibilities.
- Turning the database into an HTTP-fronted service just to make the data access layer look independent.
- Dumping everything into one package because the app deploys as one unit, mixing up responsibilities.
- Counting Gradle modules and concluding the system has the same number of tiers.

Start from the questions: which parts have different reasons to change, which parts need separate security or deployment boundaries, and do the benefits outweigh the new communication costs?

## 3. Requirements that should drive layer decisions

Logical layers should help control change and dependencies. The following factors typically determine whether to merge or split responsibilities.

### 3.1. Business complexity

If the application is primarily CRUD with few rules, controllers, application services, and repositories may be enough. Building a behavior-rich domain model, numerous mappers, and interfaces for every class can add overhead without solving a concrete problem.

If the domain has many invariants, states, policies, and diverse usage flows, clearer domain boundaries are needed. Application services orchestrate use cases; the domain model protects rules; adapters isolate databases or external services. Layers allow UI or persistence changes with minimal impact on rules.

### 3.2. Number of interfaces and entry channels

A use case invoked from a REST API, scheduled job, and message consumer can benefit from a shared application contract. Presentation and messaging adapters translate payloads into appropriate commands, while application orchestrates the same behavior.

If there is only one simple interface, there is no need to create speculative adapters. But if multiple entry paths are reimplementing the same rules, that is a sign to separate contracts and responsibilities.

### 3.3. Technology volatility

If the database schema changes frequently, or the system must support multiple data sources, clear persistence adapters and data access contracts can reduce blast radius. If the application is stable and JPA entities share semantics with the internal model, sharing entities can be a pragmatic choice.

Do not create an interface for every repository without a reason related to substitution, testing, or dependency protection. Abstractions have value when they represent a contract the caller genuinely needs.

### 3.4. Ownership boundaries and team coordination

When multiple teams develop together, modules or layers with clear contracts reduce teams directly editing each other's code. However, splitting packages along an org chart can force a single use case through excessive coordination layers. Balance technical boundaries against actual business flows.

## 4. Requirements that should drive tier decisions

Splitting into multiple tiers changes how a system communicates, deploys, and handles failures. Split only when requirements are clear enough.

### 4.1. Independent load scaling

If HTTP handling needs many replicas while background jobs have a different resource profile, separating a worker from the web application enables independent scaling. If the entire application has fairly uniform load, one backend can scale by adding replicas without splitting every layer into a service.

Splitting a tier only helps when separate demands can be measured and managed. If parts always scale together, splitting adds cost without meaningful gain.

### 4.2. Availability and fault isolation

A separate process can help isolate faults or resources, yet also introduces a network dependency. When a service stops responding, callers need timeouts, bounded retries, circuit breakers, or suitable fallbacks. More tiers do not automatically improve availability; they can add failure points and indeterminate outcomes.

If a processing step is not critical to a synchronous response, it can be offloaded to a background job or message to reduce direct coupling. This requires accepting latency and designing appropriate consistency.

### 4.3. Security and trust zones

Tier separation can establish network and access boundaries. For example, only the backend is permitted to connect to the database, while browser clients never access the database directly. A service handling sensitive data can be placed in a private network with restricted permissions.

However, adding a tier does not secure a system automatically. Every new connection needs authentication, authorization, encryption, secret management, and monitoring. Security boundaries must match actual data and threats, not just deployment diagrams.

### 4.4. Latency and communication

In-process calls usually avoid serialization and network round trips. When split into services, every communication hop must address latency, timeouts, retries, contract versioning, and connection errors. A use case making five sequential service calls can increase latency substantially.

If multiple operations require a single ACID transaction, splitting them across independent databases/services complicates consistency. That requires considering distributed transactions, outbox, sagas, or adjusting data boundaries. Never split a component solely because that layer has its own folder.

### 4.5. Operational capacity

Each independent tier needs build/deploy pipelines, configuration, secrets, logging, metrics, tracing, health checks, alerting, version management, and incident support. The team must have capacity to operate those pieces.

A modular monolith keeps code boundaries clear while needing only one primary deployment pipeline. When independent scaling, security, or ownership needs arise, a module can be extracted with its contract already prepared.

## 5. Comparing common layouts

| Layout | When often suitable | Trade-offs to understand |
|---|---|---|
| Layered monolith | Application has one primary deployment unit, parts release together, and simple internal transactions are needed | Scales as one unit; must keep inter-layer dependencies clean |
| Modular monolith | Multiple business areas need module boundaries without needing separate deployment yet | Coupling can still grow if module APIs are left unchecked |
| Client-server | UI and backend need separate execution environments or trust zones | Introduces network communication and API versioning |
| Three-tier deployment | Presentation, application, and data must be deployed/governed separately | Adds network hops, configuration, and operational work |
| Microservices | Domains need independent ownership, release, and scaling; team can operate distributed systems | Increases data complexity, observability, security, and inter-service communication overhead |

These layouts are not mandatory steps that every system must climb. A system can stay a layered monolith for years and remain a sound choice. Another system may need a few independent services due to data boundaries, load, or team structure. Do not view microservices as a required evolutionary stage of layered architecture.

## 6. Java/Spring example: multiple layers in one backend deployable

A sales application can organize code by responsibility inside one Spring Boot application:

```text
com.example.orders
  presentation/
    OrderController
    OrderHttpMapper
  application/
    PlaceOrderUseCase
    PlaceOrderService
    PlaceOrderCommand
  domain/
    Order
    OrderLine
    OrderPolicy
  infrastructure/
    persistence/
      JpaOrderRepository
      OrderJpaEntity
    messaging/
      OrderEventPublisher
```

This is an illustrative package layout. All of it can be packaged in the same JAR/container and deployed as a single backend. The database can run as a separate platform-managed service.

The call flow may look like:

```text
HTTP Request
     |
     v
OrderController
     |
     v
PlaceOrderService
     |
     +----> Domain: Order.place(...)
     |
     +----> OrderRepository (contract)
                    |
                    v
            JpaOrderRepository
                    |
                    v
                Database
```

A controller can be very thin:

```java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final PlaceOrderUseCase placeOrder;

    OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        OrderId id = placeOrder.handle(
                new PlaceOrderCommand(
                        request.customerId(),
                        request.lines()));

        return ResponseEntity
                .created(URI.create("/orders/" + id.value()))
                .body(new OrderResponse(id.value()));
    }
}
```

The application service orchestrates the use case and can define the transaction:

```java
@Service
class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;

    PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public OrderId handle(PlaceOrderCommand command) {
        Order order = Order.place(command);
        orders.save(order);
        return order.id();
    }
}
```

This snippet is abbreviated to illustrate responsibility separation. The domain model can be plain Java; the persistence adapter maps to JPA entities. Yet if the app has few rules, the team can use a simpler model. There is no need to duplicate every data type or create sub-packages just to match a layer count.

## 7. Example of the same system when another tier is needed

Suppose HTTP traffic grows heavily while report generation jobs run long and consume CPU. The team can split the worker into a separate deployment unit while keeping the necessary logical layers:

```text
                    +----------------------+
Client ------------>| Web application      |
                    | Presentation         |
                    | Application          |
                    | Domain               |
                    | Persistence adapter  |
                    +----------+-----------+
                               |
                         Database / Outbox
                               |
                               v
                    +----------------------+
                    | Background worker    |
                    | Message adapter      |
                    | Application          |
                    | Domain               |
                    | Persistence adapter  |
                    +----------------------+
```

The web application and worker are two deployment units. Each process can include application/domain and adapters suited to its task. Both processes may share certain Java modules or domain libraries if contracts and lifecycles match, provided data access and duplicate message handling are aligned.

Splitting the worker allows independent scaling and resource limits. In return, the system needs a message broker, retries, dead-letter handling, idempotency, observability, and data coordination. If reports only run a few times per day and do not impact web latency, a simple worker or scheduler in the same app may suffice.

## 8. Making decisions via requirements and trade-offs

A layer/tier decision should be driven by identified drivers rather than technology preferences.

You can follow this sequence:

1. **Identify business behavior:** which use cases matter, which rules need protection, and which data must remain consistent?
2. **Identify quality attributes:** how critical are latency, throughput, availability, security, modifiability, testability, and operability?
3. **Identify logical boundaries:** which responsibilities change independently, where do rules live, and which contracts must stay stable?
4. **Identify deployment needs:** which parts need independent scaling, releasing, fault isolation, or dedicated network zones?
5. **Check data and transactions:** must parts commit together, or is eventual consistency acceptable?
6. **Estimate operational cost:** are pipelines, monitoring, tracing, security, incident support, and team capacity ready?
7. **Choose the simplest option meeting requirements:** document rationale, risks, and conditions to revisit.
8. **Verify with measurement:** use workloads, benchmarks, production metrics, or bounded experiments to validate assumptions.

A decision comparison table can support team discussion:

| Driver | Keep one deployable | Split additional tier/service |
|---|---|---|
| Load | Parts share similar load profiles | One part has distinctly different load or resource profile |
| Release | Parts generally change together | Frequent independent releases are required |
| Data | Requires shared transactions and tight data sharing | Clear data boundaries, asynchronous communication acceptable |
| Security | One backend inside a trust zone meets requirements | Separate network zones or access permissions required |
| Latency | Many internal calls must remain fast | Controlled network hops and timeouts are acceptable |
| Operations | Team wants one simple pipeline and runtime | Team has capacity to operate multiple deployables |
| Ownership | One team or tightly coordinated teams | Teams have independent ownership and contracts |

The table does not produce an automatic answer. One driver may outweigh others. For example, isolating sensitive data might force separating a tier even when load is low. Conversely, modest independent scaling needs might be met with a worker or replicas before splitting into many services.

## 9. When does the architecture need to change?

Architecture should evolve when evidence shows the current organization no longer satisfies requirements. Signs may include:

- One area frequently bottlenecks and needs independent scaling.
- One team is blocked from releasing because it must wait for the entire application's release.
- Business rules are mixed with HTTP or ORM, making changes hard to control.
- A module has clear data and ownership boundaries, yet is accessed directly from many places.
- Load or security risks require runtime isolation.
- Synchronous integration adds latency or lets one failing dependency bring down entire requests.
- Operational costs of the current architecture are significantly lower or higher than actual needs.

Before adding a tier, check whether the issue can be solved by improving logical layers, queries, caching, connection pools, async jobs, or scaling replicas of the current application. Extracting services is a high-impact decision that must demonstrate benefits outweighing communication and operational costs.

You do not have to wait for an incident to evolve. You can prepare contracts, module boundaries, and architecture tests early so future extraction is easier. However, preparing for change does not mean deploying distributed from day one.

## 10. Documenting architectural decisions and boundaries

An architectural decision should clearly state:

- Context and requirements driving the decision.
- Options considered.
- Why the current number of logical layers and deployment tiers was chosen.
- Trade-offs around latency, transactions, security, and operations.
- Assumptions that need verification.
- Metrics or conditions that will prompt the team to revisit the decision.

Example:

```text
Decision: Keep Order inside a modular monolith
Logical layers: presentation, application, domain, infrastructure
Deployment: single backend deployable, separately managed database
Rationale: Flows need shared transactions; load does not yet need separate scaling
Trade-offs: Order and worker release together initially
Revisit conditions: Reports degrade API latency or require a separate release cadence
Mitigations: Keep application contracts and message boundaries clear; measure latency and worker load
```

This is a decision example, not a mandatory architectural template. When conditions change, the team can extract the worker or a module into an independent service. The new decision should update assumptions and transition plans.

## 11. Testing and measuring to verify choices

Architecture is not evaluated solely on diagrams. Boundaries and key properties must be tested and measured.

- **Unit tests:** verify domain rules and application policies.
- **Integration tests:** check adapters, repositories, transactions, and migrations.
- **Contract tests:** check HTTP, message, or API communication between services.
- **Architecture tests:** verify dependency direction between packages/modules.
- **Load tests:** measure throughput, latency, and resources under representative workloads.
- **Resilience tests:** verify timeouts, retries, circuit breakers, and behavior when dependencies fail.
- **Security tests:** check authentication, authorization, and data access zones.

If you split a tier to reduce latency, measure latency before and after under the same workload. If you split to scale independently, verify resources and scaling behavior under realistic load. If you split for security, verify actual network policies, secrets, identity, and access controls.

Do not use package counts, service counts, or test coverage as the sole metric of architectural quality. Those metrics can be informative in specific contexts, yet do not prove the system meets requirements.

## 12. Checklist for choosing layers and tiers

Before deciding on a structure, answer:

1. Which logical responsibilities genuinely differ in their reasons to change?
2. Do business rules require a separate domain model, or is a simple application service sufficient?
3. Which components need to be deployed, scaled, released, or secured independently?
4. Are shared transactions needed across parts? If split, how will data stay consistent?
5. What latency, timeouts, and failure modes do network calls introduce?
6. Does the team have capacity to operate additional pipelines, runtimes, monitoring, tracing, and security boundaries?
7. Can the current issue be solved by improving code, queries, caching, or scaling replicas?
8. Can logical layers be kept clear inside a modular monolith before splitting tiers?
9. Have assumptions and revisit conditions been documented?
10. Which tests and metrics will prove the architecture is meeting requirements?

## 13. Takeaways

- Layers describe logical responsibilities and dependency direction; tiers describe deployment units or execution environments.
- Multiple layers can live inside a single deployable; multiple services/tiers can still have their own internal layers.
- Folders, packages, and Gradle modules do not determine the number of layers or tiers.
- Choose logical boundaries by business rules, contracts, and reasons to change; choose deployment boundaries by scaling, release, security, fault isolation, and operational needs.
- Splitting tiers adds network communication, latency, distributed failures, security requirements, and operational costs.
- A modular monolith is a valid choice when clear code boundaries are needed without independent deployment demands yet.
- There is no universally optimal number of layers or tiers; decisions depend on specific requirements and trade-offs.
- Document context, alternatives, trade-offs, and revisit conditions; use tests and metrics to verify the decision.
