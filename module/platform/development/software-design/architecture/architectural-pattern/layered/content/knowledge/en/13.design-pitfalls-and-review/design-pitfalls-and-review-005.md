# Reviewing Layer Responsibilities, Contracts, and Ownership

*Chapter: Design Pitfalls and Review*

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aimed at **Learning to organize software using a layered architecture**. When reviewing a layered design, the key question is not whether the project has packages named presentation, application, domain, and data access. You need to determine what each component is responsible for, whether contracts between it and other components are clear, and which layer actually owns the rules or data being processed.

A design can have a neat folder structure and still be hard to change if controllers decide business rules themselves, repositories contain orchestration flows, or multiple layers mutate state in their own ways. Conversely, a small application with few packages can still be well-layered if every responsibility has a clear owner, dependencies point in an intentional direction, and boundaries are tested.

This lesson presents how to evaluate responsibilities, contracts, and ownership using an order-placement flow in Java/Spring. The layer groupings below are a reference model; projects may merge or split them depending on scale and complexity. There is no single mandatory number of layers for every system.

## 1. Three Core Questions During Review

For every class, package, or module, ask three questions:

1. **Responsibility:** What job does this component exist to do? Is it doing extra work belonging to a different reason to change?
2. **Contract:** What does the component accept, return, what errors can it raise, and what conditions may callers expect?
3. **Ownership:** Who has authority to decide rules, change state, or maintain this data? Are multiple places mutating it without a single point of control?

These three questions are closely linked. If responsibility is unclear, contracts often expose too many details. If contracts are unclear, callers easily rely on implicit behavior. If ownership is unclear, a rule can be duplicated or modified from multiple paths.

For example, when cancelling an order, the controller might receive the request and call the use case; the application service defines the steps of the use case; the order model decides whether the current status allows cancellation; the repository is responsible for persisting the state. If the controller, service, and repository all perform their own checks and directly set the `CANCELLED` status, rule ownership has become fragmented.

## 2. Reviewing Responsibilities of Each Layer

The following table is a starting point for evaluating a common design:

| Layer | Primary Responsibility | Should Not Become a Place That |
|---|---|---|
| Presentation | Communicates with HTTP/UI, validates input structure, converts requests/responses | Holds all business rules or SQL |
| Application | Orchestrates use cases, manages work boundaries, coordinates ports and services | Duplicates the business model or knows protocol/storage details |
| Business/domain | Expresses business concepts, states, behavior, and invariants | Depends on HTTP, database schemas, or web frameworks |
| Data access | Executes queries, mappings, and persistence operations | Decides entire business flows itself or returns HTTP responses |

### Presentation Layer

The presentation layer knows about the protocol it serves. For a REST API, it may know HTTP methods, status codes, headers, JSON, and Bean Validation. It translates communication data into commands or queries that the application layer understands.

A controller should be thin in the sense of having clear responsibilities, not because line count must be small. If a controller performs price calculations, decides state transitions, opens transactions itself, accesses multiple repositories, and sends emails, it owns too many reasons to change. When the API format changes, business rules should not have to change alongside it.

### Application Layer

The application layer expresses a use case: placing an order, confirming an order, cancelling an order, or looking up history. It may load objects, check use-case-level permissions, invoke business behavior, save results, and coordinate other steps.

An application service does not necessarily contain detailed domain rules. For example, it can call `order.cancel()` instead of manually checking every status and calling `order.setStatus(CANCELLED)`. It orchestrates *when* capabilities are invoked; the business model decides *whether that action is valid* according to the rules it owns.

### Business Layer

The business layer expresses the meaning of the system: what an order is, which states are valid, and what conditions govern confirmation or cancellation. A rule can live in an entity/value object if tied to that concept, or in a domain service if the rule coordinates multiple concepts without naturally belonging to a single object.

Not every application needs a complex domain model or full DDD adoption. For simple CRUD, a thin data model may suffice. However, when important invariants and state transitions exist, it is necessary to clearly establish where they are protected so different entry paths do not interpret them differently.

### Data Access Layer

The data access layer knows about JPA, JDBC, SQL, schemas, indexes, and how stored data is converted. It fulfills the contract required by inner layers. A repository may return business models or projections suited to the use case, depending on the design.

Do not let controllers call `EntityManager` or construct SQL statements themselves. Nor should a repository silently decide a rule like "this order may be cancelled" by only returning matching records and treating that as the entire business decision. Queries can support decisions; rule ownership must remain explicit.

## 3. Distinguishing Logical Layers from Deployment Tiers

During review, check whether the team is confusing logical architecture with deployment topology. Controllers, application services, domain models, and repository adapters can reside in the same Spring Boot application, run in the same JVM, and be deployed on the same server. They remain distinct logical layers.

Conversely, a deployment tier is a separated process or execution environment—for instance, a web application calling a database server over the network. Separating logical layers does not automatically require creating microservices, separate containers, or network services for each layer.

Splitting deployment can be helpful when independent scaling, fault isolation, operational ownership, or separate release cycles are needed. However, it also adds network latency, distributed failures, versioning, and operational overhead. Reviews should ask for deployment rationale before concluding that every layer needs its own process.

## 4. Evaluating Contracts at Every Boundary

A contract is not just a method signature. It encompasses inputs/outputs, semantics, preconditions, errors, and side effects that callers can rely on.

| Contract Aspect | Review Question |
|---|---|
| Input | What must the caller provide? Which fields are required and which may be absent? |
| Output | Does the component return entities, DTOs, business results, or processing status? |
| Semantics | Do fields have clear units, time zones, precision, and meaning? |
| Errors | What expected errors can occur? How do callers distinguish business errors from technical errors? |
| Side effects | Does the component persist data, emit events, or call external services? |
| Transaction | Which changes are committed together? |
| Compatibility | Does changing signatures or schemas affect existing callers? |

For example, `OrderRepository.findById(OrderId)` can return `Optional<Order>`, meaning the order might not exist. This contract should not force callers to know `EntityManager` or table names. Similarly, `POST /api/orders` can accept `CreateOrderRequest` and return `OrderResponse`; the API does not need to return a JPA entity directly with all internal relationships.

A good contract clearly states what callers need to know and hides implementation details that do not belong to callers. However, overly vague abstractions are also harmful. A method `process(Object data)` does not clearly express business meaning, data types, or errors. Keep contracts specific enough for consumers to understand how to call them and predict outcomes.

## 5. Reviewing Data and State Ownership

Ownership in layered design does not mean one class must be the sole physical place holding data. It means one component or boundary is assigned responsibility for protecting the meaning and mutation rules of the data.

For example, with orders:

- The `Order` model owns valid state transitions such as confirming, shipping, and cancelling.
- The application service owns the use case sequence, such as loading the order, checking permissions, requesting cancellation, and saving the result.
- The repository owns how the order is read from and written to storage.
- The controller owns how the use case outcome is represented as an HTTP response.

The database can still define constraints to protect data against concurrent updates or alternate write paths. That does not make the database the sole place expressing all rules. Uniqueness constraints, foreign keys, and not-null checks are storage safeguards; business meaning and appropriate responses still need to be modeled in the application.

When multiple modules or services update the same type of data, identify the authoritative source (source of truth), synchronization rules, and integration contracts. Do not let two services directly mutate a shared table without an ownership agreement, because each side can break invariants expected by the other.

## 6. Example Review of an Order Cancellation Flow

Suppose the system only allows cancelling an order when it is still in `DRAFT` or `CONFIRMED` status and has not been shipped. A design lacking boundaries might look like this:

~~~java
@RestController
public class OrderController {
    private final OrderRepository orders;
    private final EmailClient emailClient;

    @PostMapping("/api/orders/{id}/cancel")
    public ResponseEntity<?> cancel(@PathVariable UUID id) {
        Order order = orders.findById(id).orElseThrow();

        if (order.getStatus() == OrderStatus.SHIPPED) {
            return ResponseEntity.badRequest().build();
        }

        order.setStatus(OrderStatus.CANCELLED);
        orders.save(order);
        emailClient.sendCancellation(order.getCustomerEmail());

        return ResponseEntity.ok().build();
    }
}
~~~

Upon review, several issues can be spotted:

- The controller decides the status rule itself and assigns status directly.
- The cancellation rule is only protected on the HTTP path; background jobs or message handlers can bypass it.
- The controller knows about the repository and persistence details.
- The email call is executed synchronously during the request, making the response depend on an external service.
- Error contracts are unclear: missing orders, non-cancellable orders, and email failures can be conflated.
- There is no visible transaction boundary covering data changes that need to commit together.

A clearer organization:

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final CancelOrderService cancelOrder;

    public OrderController(CancelOrderService cancelOrder) {
        this.cancelOrder = cancelOrder;
    }

    @PostMapping("/{id}/cancellation")
    public ResponseEntity<Void> cancel(@PathVariable UUID id) {
        cancelOrder.execute(new OrderId(id));
        return ResponseEntity.noContent().build();
    }
}
~~~

The application layer orchestrates the use case:

~~~java
@Service
public class CancelOrderService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public CancelOrderService(
            OrderRepository orders,
            OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public void execute(OrderId id) {
        Order order = orders.findById(id)
                .orElseThrow(OrderNotFoundException::new);

        order.cancel();

        orders.save(order);
        outbox.save(OrderCancelledEvent.from(order));
    }
}
~~~

The business model protects state transitions:

~~~java
public class Order {
    private OrderStatus status;

    public void cancel() {
        if (status != OrderStatus.DRAFT
                && status != OrderStatus.CONFIRMED) {
            throw new OrderCannotBeCancelledException(status);
        }

        status = OrderStatus.CANCELLED;
    }
}
~~~

In this example, the event is written to an outbox within the same transaction as the order update. A separate publisher sends notifications after commit. This keeps the order update and the intent to emit an event consistent in the database, while network calls do not sit inside the use case transaction.

The classes and data types in this example are illustrative; projects need to define concrete constructors, mappings, exception handlers, and authorization rules. If cancelling an order also requires a refund in a payment system, that is a cross-system coordination step with appropriate states and compensating actions, and one should not assume it can roll back together with the database transaction.

## 7. Checking Dependency Direction

A maintainable design usually has an easy-to-explain dependency direction. Outer layers invoke capabilities of inner layers; storage details implement contracts required by the application. Domain rules should not depend on HTTP or database table names.

~~~mermaid
flowchart TD
    A["Presentation: Controller / DTO"] --> B["Application: Use case"]
    B --> C["Business: Domain model / policy"]
    B --> D["Repository port"]
    E["Data access adapter"] -. "implements" .-> D
    E --> F[("Database")]
~~~

The diagram illustrates a common organization. Where repository interfaces are declared can vary between projects; what needs review is that application/domain are not forced to depend on concrete JPA/JDBC implementations.

Symptoms worth examining:

- Domain models import `HttpServletRequest`, `ResponseEntity`, or controller DTO types.
- Application services instantiate `EntityManager`, connections, or SQL statements directly.
- Repositories call controllers or construct HTTP responses.
- Packages form cyclic dependencies—for instance, application directly calls a data adapter while the adapter needs an application service to finish a query.
- One layer directly accesses multiple other layers without clear rules.

Some projects use **closed layering**, where a layer only calls the adjacent layer. This rule helps prevent controllers from bypassing application services to call repositories. Other projects use **open layering**, allowing a layer to call past an intermediate layer in justified cases, such as simple read queries. Both can be reasonable if the rule is agreed upon and does not blur ownership.

Do not judge a design solely by the number of hops through interfaces. An abstraction is useful when it protects a contract, separates reasons to change, or provides a testing seam. If a middle layer merely forwards parameters with no clear responsibility, it can make the code harder to read.

## 8. Signs of Design Problems

| Symptom | Risk | Review Direction |
|---|---|---|
| Fat controller | Protocol, business logic, and persistence are mixed | Move orchestration to use cases; put rules in the appropriate model |
| Application service contains all calculations | Domain rules scattered across use case flows | Identify behaviors belonging to entities, value objects, or domain services |
| Anemic model in a rule-heavy domain | State can be mutated arbitrarily | Protect invariants with clearly named behavioral methods |
| Overly generic or bloated repository | Callers struggle to understand queries and responsibilities | Organize contracts around meaningful access needs |
| JPA entity crossing every layer | Schema and ORM affect API/domain | Consider DTOs or mappers at justified boundaries |
| Multiple places mutating the same state | Rules duplicated, inconsistent outcomes | Designate a single owner for state transitions |
| Cyclic dependencies or arbitrary layer skipping | Hard to test and swap implementations | Check dependency direction and closed/open layering rules |
| One interface for everything | Vague contracts, bloated abstractions | Narrow down by use case and caller needs |
| Logical layers split into too many deployment services | Unnecessary latency and operational overhead | Verify independent scaling, deployment, or ownership rationale |

Signs are prompts to ask questions, not automatic verdicts. For example, a simple data model can use getters/setters harmlessly. An application service can contain a small calculation if it is part of use case orchestration. What to evaluate is business complexity, number of entry points, and the system's rate of change.

## 9. Process for Reviewing a Specific Change

Reviewing against a real change is usually more effective than inspecting packages in the abstract. You can follow these steps:

1. **Trace the flow:** start from a request, message, or job; follow it to where business decisions are made and where data is saved.
2. **Label responsibilities:** for each class, note whether it receives data, orchestrates, decides rules, or performs persistence.
3. **Find rule ownership:** determine whether key invariants and state transitions have a single protector or are being duplicated.
4. **Read contracts:** inspect input/output types, exceptions, nullability, units, and side effects.
5. **Check dependencies:** identify who imports or calls whom; look for reversed dependencies, cycles, or leaked framework details.
6. **Check transactions and side effects:** identify which changes must commit together, which network calls occur outside transactions, and recovery strategies.
7. **Evaluate testing:** see where rules are unit tested, how contracts are integration tested, and whether cross-layer flows are covered.
8. **Assess cost:** does a new abstraction or layer solve a real problem, or merely increase class count and indirection?

During review, ask for concrete evidence: which rule a method contains, which detail a data type is leaking, or which caller relies on implicit behavior. A comment like "controller is too fat" is only helpful when pointing out which responsibility belongs to another layer and why separating it makes the contract clearer.

## 10. Checklist for Evaluating Responsibilities, Contracts, and Ownership

You can use the following checklist in pull requests or architecture review sessions:

- [ ] Each component has a relatively clear purpose and reason to change.
- [ ] Controllers handle protocol concerns and data translation; they do not own domain rules.
- [ ] Application services express use case sequencing and units of work.
- [ ] Key rules and invariants are protected in the appropriate business models or services.
- [ ] Repositories/adapters encapsulate queries and storage details.
- [ ] Input, output, error, and side-effect contracts are clear enough for callers.
- [ ] HTTP, JPA, or SQL types do not leak across boundaries if callers do not need them.
- [ ] There is a clear responsible owner for each state transition and an authoritative data source.
- [ ] Dependency directions do not form cycles or hard-to-explain reversed dependencies.
- [ ] Transactions only cover data changes that must commit together.
- [ ] Network calls and side effects have appropriate timeout, retry, idempotency, or recovery mechanisms.
- [ ] There are unit tests for rules, integration tests for adapters, and contract tests for critical boundaries.
- [ ] New layers or deployment services have clear justification in scale, operations, security, or release lifecycle.

Not every project needs the same class structure or technology stack. The checklist helps teams spot ambiguous responsibilities, fragile contracts, and uncontrolled shared ownership. Exceptions should be explained by specific system needs.

## 11. How to Give Actionable Review Feedback

Good feedback describes the location, impact, and improvement direction. For example:

- **Unclear:** "This logic is in the wrong layer."
- **More specific:** "`OrderController.cancel()` checks status itself and sets `CANCELLED`. Message handlers could bypass this condition. Suggest moving the state transition check into `Order.cancel()` so all call paths enforce the invariant."

Or:

- **Unclear:** "The repository is doing too much."
- **More specific:** "`OrderRepository` is deciding whether an order can be cancelled based on shipping status. That is a business rule; the repository should provide the needed data while the use case/business model decides validity."

Or:

- **Unclear:** "The DTO is not good."
- **More specific:** "The response currently returns `OrderJpaEntity`, exposing JPA relationship names and internal fields. A dedicated `OrderResponse` will help the API keep a stable contract when schemas or mappings change."

Review comments should distinguish real flaws from stylistic preferences. If the current design fulfills contracts, is easy to test, and carries no significant change risk, do not demand refactoring merely to match a textbook diagram.

## 12. Concluding Principles When Evaluating Layered Design

A good layered design lets readers answer: where data enters, where use cases are orchestrated, where rules are protected, and where persistence details are executed. Contracts between layers should express the caller's actual needs; ownership of state and rules must be clear enough to prevent multiple components from deciding the same thing.

When reviewing, prioritize issues affecting correctness, changeability, testability, and operations. There is no mandatory number of layers, repository style, or level of DDD for every system. What to strive for is intentional responsibility, understandable contracts, and explainable dependencies. If a new layer or abstraction does not clarify one of those, reconsider whether the added complexity is truly necessary.
