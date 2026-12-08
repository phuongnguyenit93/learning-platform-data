# Comparing technical layering with domain modeling in DDD

When organizing source code, a team might split an application into `controller`, `service`, `repository`, and `entity`. This clarifies technical responsibilities, yet does not necessarily reveal which business concepts matter, which rules belong to ordering or payment, or how two business groups should communicate with each other. Domain-Driven Design (DDD) approaches the problem from the domain model and business language. Both approaches are often placed side by side, yet they address different dimensions of design and can be combined.

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aimed at learning how to organize software using layered architecture. In the **Architecture Selection and Evolution** chapter, we compare technical layering with domain modeling in DDD, examine when each is useful, and see how to combine them in a Java/Spring application without treating DDD as a mandatory template.

## Two approaches answer two different questions

**Technical layering** answers the question: how is source code divided according to execution responsibilities? For example:

- Presentation receives requests and returns results over HTTP or another interface.
- Application orchestrates use cases and transaction boundaries.
- Domain holds the model and business rules if the application has a dedicated domain model.
- Data access/infrastructure performs queries, persistence, and technical integrations.

**Domain-Driven Design (DDD)** answers the question: how do we model a complex business domain, align terminology between domain experts and the development team, and define boundaries between models? DDD emphasizes deep domain understanding, splitting the domain into bounded contexts, establishing a ubiquitous language, and choosing a suitable model for each context.

Thus, layering primarily organizes code by kind of responsibility; DDD organizes thinking and models by business meaning. A system can have technical layers without using full DDD. Conversely, a bounded context modeled with DDD still needs to decide how to organize presentation, application, domain, and infrastructure.

## Comparing along key criteria

| Criterion | Technical layering | DDD |
|---|---|---|
| Starting point | Technical responsibilities of the software | Understanding and rules of the business domain |
| Central question | Does this component receive requests, orchestrate, process business logic, or access data? | What does this concept mean in the domain, which context does it belong to, and which invariants must hold? |
| Common code grouping | `controller`, `application`, `domain`, `repository`, `infrastructure` | By bounded context or capability, which may be further layered internally |
| Key modeling units | Layer, component, interface, and dependency | Entity, value object, aggregate, domain service, repository, bounded context |
| Boundaries | Responsibility boundaries and dependency direction | Language, model, and business ownership boundaries |
| Notable benefits | Easy to locate code by technical role, easy to standardize processing flows | Reduces domain misunderstandings, protects invariants, and scopes models by context |
| Cost | May introduce many technical classes or broad packages | Requires time for domain discovery, collaboration with experts, and maintaining the model |

One should not conclude that one approach is always superior to the other. If the problem is mostly simple CRUD with few rules, organizing by layers may suffice. If the business involves many policies, states, exceptions, and differing terminology across departments, DDD thinking can help identify appropriate models and boundaries. A large system often needs both perspectives.

## Limitations of grouping solely by technical layer

Suppose an e-commerce application is organized as follows:

```text
com.example.shop
├── controller
│   ├── OrderController.java
│   ├── PaymentController.java
│   └── ProductController.java
├── service
│   ├── OrderService.java
│   ├── PaymentService.java
│   └── ProductService.java
├── repository
│   ├── OrderRepository.java
│   ├── PaymentRepository.java
│   └── ProductRepository.java
└── entity
    ├── OrderEntity.java
    ├── PaymentEntity.java
    └── ProductEntity.java
```

This structure helps readers find any controller or repository. However, to understand the order confirmation workflow, they have to navigate across multiple packages. As the system grows, `service` may end up containing pricing logic, credit policies, payment orchestration, inventory synchronization, and notification delivery. Package names only tell you which technical category a class belongs to; they do not express business boundaries or who owns each rule.

An `OrderService` can become the place that orchestrates everything, while `OrderEntity` is merely a data structure mirroring a table. If rules are scattered across services or controllers, the application may still have all its layers yet lack a clear domain model. This is the limitation of grouping packages purely by layer: code grouping alone does not produce a good domain model.

## DDD adds the business domain perspective

DDD is commonly presented through two related groups of activities:

**Strategic design** focuses on the overall domain and model boundaries. The team explores:

- **Domain:** the business area the system serves, such as e-commerce or logistics management.
- **Subdomain:** a smaller part of the domain, which may be core, supporting, or generic depending on competitive advantage and specificity.
- **Bounded context:** a boundary within which a particular model and language have consistent meaning.
- **Ubiquitous language:** a shared language used by developers and domain experts in discussions, design, source code, and tests.
- **Context map:** how bounded contexts relate to, integrate with, or depend on one another.

**Tactical design** focuses on the model inside a bounded context. Common concepts include entity, value object, aggregate, aggregate root, domain service, domain event, and repository. Not every project needs all of these patterns.

### Bounded contexts avoid a single model shared everywhere

In an online store, the word "product" can carry different meanings:

- In Catalog, a product has a name, description, images, and display categories.
- In Inventory, a product is tied to a SKU, warehouse location, and available stock quantity.
- In Ordering, an order line needs a description of the purchased item and the price at the time of ordering.
- In Shipping, an item has dimensions, weight, and packaging requirements.

Forcing all contexts to share one large `Product` class allows fields and rules of one context to unnecessarily affect others. Bounded contexts let each model express its own language and needs. Contexts communicate via APIs, events, or explicit integration contracts rather than directly accessing each other's internal entities.

```mermaid
flowchart TD
    C[Catalog context\nProduct description] -->|Product published| O[Ordering context\nOrder line and agreed price]
    I[Inventory context\nSKU and stock] -->|Availability result| O
    O -->|Order accepted event| P[Payment context\nPayment obligation]
    O -->|Fulfillment request| S[Shipping context\nPackage and delivery]
```

Contexts do not have to be microservices. They can be modules/packages within the same application. A bounded context is a model and language boundary; a deployment boundary is a separate deployment decision. Splitting a context into a service requires additional reasons related to scaling, ownership, security, or operations.

## Combining DDD with layered architecture

A bounded context can be organized into layers. For example, the `ordering` context:

```text
com.example.shop.ordering
├── api
│   ├── OrderController.java
│   ├── PlaceOrderRequest.java
│   └── OrderResponse.java
├── application
│   ├── PlaceOrderService.java
│   └── PlaceOrderCommand.java
├── domain
│   ├── Order.java
│   ├── OrderLine.java
│   ├── Money.java
│   ├── PricingPolicy.java
│   └── OrderRepository.java
└── infrastructure
    ├── JpaOrderRepository.java
    ├── OrderJpaEntity.java
    └── SpringDataOrderRepository.java
```

In this structure, `ordering` is the bounded context; `api`, `application`, `domain`, and `infrastructure` are the technical responsibilities inside the context. This organization helps readers both identify the business area and understand the role of each component.

Dependency direction also needs to be kept clear. Domain should not depend on controllers, HTTP, or JPA APIs. Application orchestrates the domain and necessary abstractions. Infrastructure implements those abstractions using concrete technologies. Dependency injection can wire the implementations at runtime.

### Example of an aggregate protecting invariants

In the Ordering context, an order can be modeled as an aggregate root `Order`. State changes must go through the aggregate's behavior to protect invariants:

```java
public class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private OrderStatus status;

    public void confirm() {
        if (lines.isEmpty()) {
            throw new EmptyOrderException(id);
        }
        if (status != OrderStatus.DRAFT) {
            throw new InvalidOrderTransitionException(status);
        }
        status = OrderStatus.CONFIRMED;
    }
}
```

`Order` controls the state of the aggregate itself. `OrderId`, `OrderLine`, and `OrderStatus` are types belonging to the Ordering model; constructors, getters, and implementation details are omitted in this example. An application service orchestrates the use case:

```java
@Service
class ConfirmOrderService {
    private final OrderRepository orders;

    ConfirmOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void confirm(OrderId orderId) {
        Order order = orders.getById(orderId);
        order.confirm();
        orders.save(order);
    }
}
```

`OrderRepository` is the contract used by application/domain; its JPA implementation lives in infrastructure. With JPA, a managed entity may be updated through dirty checking without necessarily calling `save()` to trigger SQL; the `save()` call here illustrates the repository contract in the example, and concrete implementations may vary. The `@Transactional` boundary wraps the use case so loading, modifying, and saving belong to the same transaction.

Do not create aggregates that are too large. An aggregate defines a consistency boundary and the place where invariants are enforced; grouping weakly related objects into a single aggregate can cause updates to lock too much data and create contention. Rules spanning multiple aggregates may need a domain service, application orchestration, or eventual consistency workflows depending on requirements.

## Difference between DDD and simply renaming packages

Renaming `service` to `domain`, `repository` to `port`, or creating a `bounded-contexts` directory does not automatically turn an application into DDD. You need a model that reflects the true language and rules of the domain. An `Order` class containing only getters/setters while all decisions live in `OrderService` may still be an anemic domain model. An anemic model is not always wrong, but when the business has many invariants and state transitions, keeping only data in entities scatters the rules.

DDD also does not require all logic to live inside entities. Some decisions belong in a domain service because they do not naturally belong to a specific entity or value object. Application services are still needed to orchestrate use cases, control transactions, and coordinate external ports. The goal is to place decisions where they carry business meaning, not to dump everything into a generic `DomainService` class.

## When should each approach be used?

| Context | Often suitable approach | Reason |
|---|---|---|
| Simple CRUD, few and stable rules | Lean technical layering | Discovery and modeling overhead of DDD may outweigh benefits |
| Application with many use cases but fairly clear domain | Layered combined with feature-based organization | Keeps technical responsibilities while locating code by feature |
| Complex business, many invariants and specialized terminology | DDD within appropriate bounded contexts | Modeling reduces misunderstandings and protects rules |
| Multiple departments using the same words with different meanings | Strategic DDD and context mapping | Defines model boundaries and integration contracts |
| A part needing independent deployment or scaling | Consider extracting a module/service once boundaries are clear | Separate deployment carries operational and communication costs |

DDD requires ongoing collaboration with domain experts, discovery time, and effort to maintain a shared language. If a team lacks those conditions or the problem does not have matching complexity, applying all tactical patterns can create extra ceremony without improving outcomes. Valuable ideas such as ubiquitous language, splitting modules by capability, and protecting invariants can still be used without adopting all of DDD.

## Common mistakes when selecting and combining

- **Treating DDD as a deployment architecture:** DDD does not mandate microservices, event sourcing, or CQRS. Those are separate choices that can be combined when needed.
- **Treating each layer as a bounded context:** A layer describes technical responsibility; a bounded context describes a model and language boundary. One context has multiple layers; one application can contain multiple contexts.
- **Sharing one entity across all contexts:** A shared model can introduce coupling and cascading changes. Share contracts or data only when semantics are genuinely stable and have a clear owner.
- **Splitting services too early:** Bounded contexts can live in the same process. Introducing network boundaries unnecessarily increases latency, partial failures, and operational cost.
- **Creating too many aggregates or domain services:** Each abstraction should protect an invariant or express a meaningful concept.
- **Ignoring the domain expert's language:** Class names invented purely by the technical team without validation can reinforce misunderstandings instead of resolving them.

## Evolving from technical layering to a clearer domain model

You do not need to rewrite the system to start applying DDD thinking. You can evolve incrementally:

1. **Explore one business area.** Talk with people who understand the workflow, and document terminology, rules, exceptions, and key states.
2. **Find language boundaries.** Identify which terms mean different things across Catalog, Ordering, Inventory, or Payment; avoid forcing one model for all.
3. **Pick one high-value bounded context.** Start with an area that has complex rules or frequent changes; no need to model the entire enterprise at once.
4. **Place rules close to the owning model.** Move invariants and behaviors into the appropriate entity, value object, or policy; let the application service orchestrate.
5. **Maintain contracts between contexts.** Use APIs, events, or adapters to exchange data; do not directly access tables or internal entities of another context.
6. **Protect boundaries with tests.** Unit tests for the domain, integration tests for repositories/adapters, and architecture tests for dependencies between packages or modules.
7. **Re-evaluate separate deployment.** Only split a module into a separate process/service when there is an independent requirement for scaling, ownership, security, or operations.

A modular monolith can be a good place to grow DDD: bounded contexts are organized as modules within the same application, communicating through clear interfaces or application contracts. When a context truly needs separate deployment, the team already has the model and contracts to evaluate the split. Whether keeping one process or multiple services, model boundaries still need protection.

## Architecture selection checklist

Before choosing pure technical layering, applying DDD, or combining both, ask yourself:

- Are business rules few and stable, or are there many invariants, exceptions, and complex states?
- Do business groups use the same terms with the same meanings?
- Can bounded contexts and model owners be identified?
- Are current layers grouping unrelated business areas into the same service or package?
- Are there rules that should be protected by aggregates or policies?
- Do contexts communicate through clear contracts, or do they depend directly on each other's entities/databases?
- Can the team sustain regular collaboration with domain experts and test the model?
- Does splitting deployments yield concrete benefits that outweigh network and operational costs?

Technical layering helps organize responsibilities in source code; DDD helps organize models and boundaries around the business. When the problem is simple, a lean layered architecture can be a sensible choice. When the domain is complex, DDD can be brought inside the layers and organized by bounded context. Choose a modeling level that matches actual complexity, protect key boundaries, and let the architecture evolve with your understanding and system needs.
