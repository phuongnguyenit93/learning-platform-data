# Evaluating feature-based or vertical slice organization and combining with layering

As an application grows, how source code is arranged directly affects how quickly developers understand it, the blast radius of changes, and a team's ability to work in parallel. A project might place all controllers in one package, all services in another package, and all repositories in a third. This organization highlights technical layers, yet a small change to one feature can force a developer across multiple directories. An alternative is grouping code by feature or by complete usage flow (vertical slice), so components serving the same business capability sit close together.

The two organizations are not mutually exclusive. A system can organize at the top level by feature, then divide each feature into presentation, application, domain, and infrastructure layers. It can also organize by vertical use-case slices while keeping the abstractions and dependency rules of layered architecture. What needs evaluating is cohesion, change scope, dependency direction, data ownership, and team coordination cost—not merely folder names.

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aimed at learning to organize software with layered architecture. This content helps evaluate package-by-layer, package-by-feature, and vertical slices, then choose a combination suited to the system's scale and evolution needs.

## 1. Two different axes of organization

First, separate two questions:

- **Along which axis is source code organized?** By technical kind (controller, service, repository) or by business capability (orders, catalog, billing)?
- **How are responsibilities and dependency directions divided?** Through which contracts do presentation, application, domain, and infrastructure communicate, and which layer is allowed to know about which?

Package-by-layer and package-by-feature primarily answer the first question. Layered architecture answers the second. Thus, a project with feature packages can still adhere to layered architecture; a project with packages named `presentation`/`application`/`domain`/`infrastructure` can still violate boundaries if layers reference one another arbitrarily.

### 1.1. Organizing by technical layer

A package-by-layer structure often looks like:

~~~text
com.example.shop
  presentation
    OrderController.java
    ProductController.java
    CustomerController.java
  application
    CreateOrderService.java
    CancelOrderService.java
    UpdateProductService.java
  domain
    Order.java
    Product.java
    Customer.java
  infrastructure
    JpaOrderRepository.java
    JpaProductRepository.java
    JpaCustomerRepository.java
~~~

The advantage is that readers can easily locate a given kind of technical component. Layer-wide rules can be applied across an entire package, such as forbidding controllers from calling repositories directly. This structure can work well for small applications, few features, or teams needing a simple convention.

As the number of features grows, layer packages accumulate many components that do not serve the same change. To modify the order creation flow, a developer may need to open a controller in presentation, a service in application, an entity in domain, and a repository in infrastructure. Classes from many features sit side by side technically yet remain far apart in business context. A generic service can also gradually bloat if every use case is added into the same package or orchestration class.

### 1.2. Organizing by feature

Package-by-feature groups components related to one business capability into the same area:

~~~text
com.example.shop
  orders
    OrderController.java
    CreateOrderService.java
    CancelOrderService.java
    Order.java
    JpaOrderRepository.java
  catalog
    ProductController.java
    UpdateProductService.java
    Product.java
    JpaProductRepository.java
  customers
    CustomerController.java
    RegisterCustomerService.java
    Customer.java
    JpaCustomerRepository.java
~~~

When modifying the orders feature, most relevant code can be found in one area. This improves business cohesion and helps a team owning a feature see change scope more clearly. When a module needs to be extracted later, a feature package can serve as a starting point for defining boundaries.

However, grouping by feature does not automatically create good boundaries. If `OrderController` directly calls `JpaCustomerRepository` inside the `customers` package, or every feature accesses every other feature's entities, coupling remains high. Package-by-feature only improves code locality; dependency rules and contracts still need to be designed.

## 2. What is a vertical slice?

A **vertical slice** cuts across the parts required to complete a single usage flow or specific capability, from entry point to output and data effects. For example, an order creation slice might include an endpoint or message handler, an application command/handler, order creation rules, a persistence port, a persistence adapter, and a response.

A slice is typically defined by a behavior a user or external system needs to perform, such as:

- Create an order.
- Cancel an order.
- Look up delivery status.
- Change shipping address.
- Refund a transaction.

Vertical slices do not mean every feature must become a microservice or a separate deployment process. Slices can run together inside a modular monolith, sharing a database and infrastructure. Nor does it mandate CQRS, a mediator, or any specific framework. The core idea is organizing code around a complete business flow, enabling that flow to be developed and tested with reasonable dependencies.

### 2.1. How are package-by-feature and vertical slice related?

Package-by-feature groups code by relatively broad business areas, such as `orders`. Vertical slices can go further, dividing that area into individual use cases such as `orders.create`, `orders.cancel`, and `orders.get`. Both are frequently combined:

~~~text
com.example.shop
  orders
    create
      CreateOrderController.java
      CreateOrderHandler.java
      CreateOrderCommand.java
      CreateOrderResult.java
    cancel
      CancelOrderController.java
      CancelOrderHandler.java
      CancelOrderCommand.java
    query
      GetOrderController.java
      GetOrderHandler.java
      OrderDetails.java
    domain
      Order.java
      OrderLine.java
      OrderStatus.java
    infrastructure
      JpaOrderRepository.java
~~~

This example has dedicated slices for creation, cancellation, and querying, while some domain models and adapters can be shared within the `orders` scope. If slices have completely different data models and rules, there is no need to force them to share one service or DTO just to reduce file count.

Conversely, if multiple use cases genuinely protect the same invariants on an aggregate or need the same policy, they can share the domain model. The goal is sharing concepts and rules that have the same ownership, not eliminating all duplication with an overly generic shared class.

## 3. Can vertical slices be combined with layered architecture?

Yes. A practical option is to organize at the top level by feature, then keep layered responsibilities inside each feature:

~~~text
com.example.shop
  orders
    presentation
      OrderController.java
    application
      CreateOrderUseCase.java
      CreateOrderService.java
      OrderRepository.java
    domain
      Order.java
      OrderLine.java
    infrastructure
      JpaOrderRepository.java
  catalog
    presentation
    application
    domain
    infrastructure
  shared
    ...
~~~

In this structure:

- Feature-based organization keeps changes to `orders` close together and separate from `catalog`.
- The presentation layer receives external communication and translates it into an appropriate command or query.
- The application layer orchestrates the use case and defines the ports it needs.
- The domain layer holds invariants and business rules belonging to the feature.
- The infrastructure layer implements ports using JPA, an HTTP client, or specific technologies.

This combines a business-oriented organizational axis with technical responsibility boundaries. The number of layers inside each feature can vary. A simple feature might need only a handler and an adapter; a complex feature may need multiple internal packages. Do not create four empty directories for every feature just for structural uniformity.

~~~mermaid
flowchart TB
    subgraph Orders["Feature: Orders"]
        OP["Presentation"]
        OA["Application"]
        OD["Domain"]
        OI["Infrastructure"]
        OP --> OA
        OA --> OD
        OI --> OA
        OI --> OD
    end
    subgraph Catalog["Feature: Catalog"]
        CP["Presentation"]
        CA["Application"]
        CD["Domain"]
        CI["Infrastructure"]
        CP --> CA
        CA --> CD
        CI --> CA
        CI --> CD
    end
    OA -. "public contract if needed" .-> CA
~~~

The diagram illustrates just one possibility for integration between features. Dependency paths between `Orders` and `Catalog` must go through a public contract with clear ownership. `Orders` should not arbitrarily import internal classes of `Catalog`. If a use case needs product information, it can call a port or application API published by the feature owning that data.

## 4. Comparing package-by-layer, package-by-feature, and vertical slice

| Criterion | Package-by-layer | Package-by-feature | Vertical slice by use case |
|---|---|---|---|
| Unit of organization | Technical kind | Business capability group | A specific flow or action |
| Locating code for feature edits | May require traversing multiple packages | Core components sit close together | Most code for a flow is grouped within the slice |
| Reuse | Easy to see shared components, yet easy to create generic services/repositories | Clearer sharing within a feature | May intentionally duplicate across slices to preserve independence |
| Change scope | Can span multiple layer packages | Usually more concentrated by feature | Usually narrow by use case |
| Dependency boundaries | Easy to enforce rules by layer | Needs access control between features | Needs control over sharing between slices and shared models |
| Best suited for | Small applications, simple technical rules | Applications with multiple business groups | Systems with many flows changing independently or differing significantly |
| Primary risk | Large layer packages, technical coupling | Feature packages become free-for-all dependency zones | Duplication, fragmentation, or overly tiny slices |

No single structure wins on every criterion. Package-by-layer can be easy to adopt early on; package-by-feature typically improves business cohesion; vertical slices can reduce coupling between use cases when they must evolve independently. Choices should be based on how the system changes and how the team works.

## 5. Evaluating by cohesion and change scope

A useful question is: when a requirement changes, how many components must be modified, and do they belong to the same business capability?

For instance, changing the order creation rule from "each customer can place many orders" to "customers are limited in the number of pending orders" may impact:

- The order creation use case.
- The domain rule checking pending order counts.
- The port querying orders by customer.
- Potentially the API returning an error or error code to clients.
- Related integration and domain tests.

If these components reside in the `orders` feature or `create order` slice, the change scope is easy to identify. But if the rule was placed in a common service class used by multiple features, changes can have wide, unpredictable impacts.

Consider:

- **Cohesion:** do classes in the same package/module share the same reason to change?
- **Coupling:** how many internal details of another feature does a feature need to know?
- **Change locality:** within what scope can a change to a use case be carried out?
- **Ownership:** can the team or owner clearly identify who owns contracts and data?
- **Reuse:** does a shared part genuinely share the same semantics or merely look structurally similar temporarily?

If an `orders` package contains many unrelated classes solely because they use the same database, that may be overly broad technical organization. If every slice copies the same tax calculation rule and the copies start diverging, consider consolidating the semantically identical rule into an abstraction with clear ownership.

## 6. Controlling dependencies between features

Organizing by feature brings up a new question: which parts of another feature is this feature allowed to use?

For example, `Orders` needs to verify whether a SKU can be sold. Several options exist:

1. `Orders` calls a public application contract provided by `Catalog`.
2. `Orders` defines its own `ProductAvailability` port and an integration adapter that calls `Catalog`.
3. If two features genuinely share a stable concept, the contract can live in a clearly governed contract module.

Do not let `Orders` directly access `Catalog`'s internal `JpaProductRepository` or `ProductEntity`. Doing so turns `Catalog`'s storage structure into an implicit contract for `Orders`. When `Catalog` changes its schema or persistence strategy, other features can break.

~~~java
// Catalog publishes the application contract
public interface ProductAvailability {
    boolean canBeOrdered(String sku, int quantity);
}

// Orders depends on the capability, not on Catalog's JPA adapter
public class CreateOrderHandler {
    private final ProductAvailability availability;
    private final OrderRepository orders;

    public CreateOrderHandler(
            ProductAvailability availability,
            OrderRepository orders) {
        this.availability = availability;
        this.orders = orders;
    }

    public void handle(CreateOrderCommand command) {
        for (OrderItemRequest item : command.items()) {
            if (!availability.canBeOrdered(item.sku(), item.quantity())) {
                throw new ProductNotAvailableException(item.sku());
            }
        }
        orders.save(Order.create(command));
    }
}
~~~

This snippet illustrates a contract between two features; in a real application you must decide which feature owns the interface, who provides the implementation, and how to guarantee transaction/consistency when two features use different data sources. If checking availability and creating the order cannot be atomic within the same database transaction, you need to handle the possibility of data changing between the check and placing the order.

Dependency rules can be checked with ArchUnit or build module rules. For example, the `orders` package must not reference `infrastructure.persistence` inside `catalog`. Architecture tests prevent a convenient import from leaking internal details.

## 7. When to share and when to keep separate?

A common mistake is treating every similar-looking snippet as a reuse opportunity. Two use cases may both have an `amount` field, yet differ in meaning, rounding rules, and lifecycle. Forcing them to share one type or service can introduce unnecessary coupling.

Consider sharing when:

- Features use the same concept with the same meaning and rules.
- A policy must be enforced consistently across multiple places.
- A contract is used by multiple consumers and has a clear owner.
- The cost of changing a shared abstraction is lower than maintaining duplicates.

Keep separate when:

- Two flows only look structurally similar but have different semantics.
- Features need to change independently at different rates.
- A shared abstraction requires multiple flags or conditional branches to serve different cases.
- Sharing forces one feature to know internal details of another feature.

A `common` or `shared` package can be helpful for value types, technical utilities, or genuinely shared contracts. But if every hard-to-place class gets dropped into `common`, that package becomes an unowned hub of dependencies. Name and bound packages by semantics—such as `money`, `identity`, or a narrowly scoped shared kernel—rather than an arbitrary `misc` bucket.

## 8. Choosing structure by system context

| Context | Potentially suitable organization | What to watch |
|---|---|---|
| Small app, few features, one team | Simple package-by-layer or lightweight feature-first | Avoid premature abstractions and modules |
| Multiple business groups, independent features | Package/module by feature, keeping layer boundaries inside features when needed | Ownership, contracts, and dependencies between features |
| Many use cases changing at different rates | Vertical slice by use case | Slice independence and intentional duplication level |
| Modular monolith system | Feature modules combined with internal layering | Public APIs, module boundaries, no access to internal packages |
| System with multiple adapters/technologies | Feature-first or module-first with clear ports/adapters | Dependency direction toward abstractions and adapter replaceability |
| Team improving legacy code | Migrate gradually by feature or high-risk flow | Characterization tests, small change scope, and rollback capability |

Do not choose vertical slices merely because of a trend or because you want every use case to have its own folder. If use cases share domain rules and change together, a feature module with internal layers can be easier to understand. If use cases differ significantly and need to evolve independently, slicing can reduce cross-interference.

## 9. A hybrid structure for a modular monolith application

For example, a sales application can organize by feature at the module level:

~~~text
shop
  orders
    api
      CreateOrderUseCase.java
      OrderView.java
    application
      CreateOrderHandler.java
      CancelOrderHandler.java
    domain
      Order.java
      OrderPolicy.java
    infrastructure
      JpaOrderRepository.java
  catalog
    api
      ProductAvailability.java
      ProductDetails.java
    application
      ProductQueryService.java
    domain
      Product.java
    infrastructure
      JpaProductRepository.java
  payments
    api
      PaymentAuthorization.java
    application
    domain
    infrastructure
  bootstrap
    ApplicationConfiguration.java
~~~

In this structure, a feature's `api` package is the surface permitted for use by other features; internal `application`/`domain`/`infrastructure` packages are not accessible by default. `bootstrap` or the composition root wires implementations. Java modules, build modules, or architecture tests can be used to enforce boundaries once scale warrants it.

Not every feature needs the exact same number of classes or packages. A simple query feature may only have a query handler and an adapter. A complex payment feature may need a domain model, transaction orchestration, integration ports, and extensive tests. Asymmetry reflects varying business complexity, not necessarily inconsistency.

## 10. Evolving from package-by-layer to feature-first

There is no need to migrate the entire system at once. You can migrate one flow at a time:

1. Pick a feature with a clear scope and reliable tests.
2. List the related controllers, services, domain objects, repositories, and adapters.
3. Move the classes into the new feature package without changing behavior.
4. Identify the feature's public contract and restrict access to internal details.
5. Check dependency directions and update architecture rules.
6. Run relevant tests, review the diff, and verify wiring configuration still works.
7. Repeat with the next feature; only create shared abstractions when there is evidence of shared semantics.

~~~mermaid
flowchart TD
    A["Select a business flow"] --> B["Document behavior and dependencies"]
    B --> C["Create feature boundary"]
    C --> D["Move code, preserving behavior"]
    D --> E["Publish required contracts"]
    E --> F["Check dependencies and tests"]
    F --> G{"Boundaries clear and tests pass?"}
    G -->|Yes| H["Pick next feature"]
    G -->|No| I["Adjust contracts / dependencies"]
    I --> F
~~~

While migrating, avoid simultaneously renaming everything en masse, rewriting business logic, changing databases, and splitting deployment services. Too many changes make it hard to pinpoint the cause if regressions appear. Keeping refactoring steps small and reviewable reduces risk.

## 11. Testing structure and boundary quality

A feature-first structure only matters if boundaries are maintained. You can use:

- Unit tests for domain rules and individual use cases.
- Integration tests for repositories, transactions, and adapters.
- Contract tests for public APIs between features.
- Architecture tests to forbid importing internal packages or reverse dependencies.
- End-to-end tests for critical flows from entry point to output.

For example, an ArchUnit rule can forbid the `Orders` feature from directly referencing `Catalog`'s infrastructure:

~~~java
@ArchTest
static final ArchRule ordersMustNotDependOnCatalogInfrastructure =
    noClasses().that().resideInAPackage("..orders..")
        .should().dependOnClassesThat()
        .resideInAPackage("..catalog.infrastructure..");
~~~

Specific rules should be adapted to actual packages and may need exceptions for bootstrap or integration adapters. An architecture test cannot by itself verify that a feature API has good semantics; contracts, exposed data, and error cases still require review.

## 12. Signs the current structure no longer fits

- A small change consistently requires editing multiple unrelated technical packages.
- A service package holds many use cases from unrelated contexts and makes ownership hard to assign.
- One feature frequently imports repositories, entities, or internal classes of another feature.
- The `common` package keeps growing while no one takes responsibility for the abstractions inside.
- A use case must pass through multiple pass-through classes just to invoke a simple operation.
- Each vertical slice reimplements an important rule, and the copies begin to diverge.
- The team struggles to decide where to place tests, contracts, or transaction ownership.

These signs are reasons to re-evaluate, not proof that you must switch to one specific model. It may suffice to reorganize packages, extract a module, publish a contract, or group classes that share the same reason to change.

## 13. Selection checklist

Before choosing an organization or changing the current structure, answer:

1. Is the most common unit of change a technical layer, a feature, or a single use case?
2. Do classes that are frequently modified together sit close to one another?
3. Can a feature be tested and developed without knowing internal details of another feature?
4. Do shared contracts have clear semantics and an owner?
5. Is it necessary to keep logical layers inside features to manage dependency direction?
6. Does the new structure add excessive pass-through classes, abstractions, or duplication?
7. Can migration happen incrementally with tests protecting behavior?
8. Does the structure reflect how the team owns and operates the system?

Package-by-layer, package-by-feature, and vertical slice are different lenses on the same codebase. Feature-first organizes by business capability; vertical slice groups a complete flow; layering controls responsibilities and dependency direction. Combine them when needed, but keep contracts clear, restrict internal access, and choose a level of separation proportional to the true complexity of the system.
