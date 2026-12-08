# MVC in Monoliths and Modular Monoliths

Model–View–Controller (MVC) is often introduced as a way to split a web application into Model, View, and Controller. However, MVC does not dictate whether an application must run in a single process or across multiple services. An MVC application can be packaged as a single deployment unit, or organized into multiple business modules with clear boundaries while still running together inside one application.

Two concepts to distinguish:

- **Monolith:** an application built and deployed as a single unit. Components typically run together in one process or one deployment package.
- **Modular monolith:** still a single deployment unit, but the codebase and components are divided into business modules with controlled APIs, data ownership, and dependency rules.

MVC is a pattern for organizing interaction and presentation; monolith and modular monolith describe system organization and deployment boundaries. Therefore, MVC can be used inside each module of a modular monolith. This combination preserves the familiar web flow while preventing business logic from becoming tangled into a hard-to-change mass.

## 1. Distinguishing the MVC pattern from deployment architecture styles

MVC focuses on receiving interactions, processing state, and presenting results:

- **Model:** the state and business rules that the application must protect.
- **View:** how data is presented to the user or client.
- **Controller:** receives the request, converts input data, invokes application behavior, and chooses the response.

Monolith answers different questions:

- How is the application packaged and deployed?
- Do components run in the same process?
- Which modules is the codebase divided into?
- Which component is allowed to depend on which?
- Where are data and transactions owned?

Thus, MVC should not be seen as an architecture opposed to monoliths or microservices. MVC can appear in:

- A monolithic application divided into Controller, Service, Repository, and View layers.
- A modular monolith, where each business module has its own web adapter, application service, and domain model.
- A web service in a microservices system, where MVC is simply the way to organize that service's HTTP communication layer.

~~~mermaid
flowchart TD
    A[System Deployment Style] --> B[Monolith]
    A --> C[Modular Monolith]
    A --> D[Microservices]
    B --> E[MVC can reside inside the application]
    C --> F[Each module can have its own MVC adapter]
    D --> G[Each service can use MVC]
~~~

## 2. MVC in a traditional monolith

A monolithic application usually has one codebase, one build pipeline, and one deployment unit. In a common layered organization, Controllers receive requests and call Services; Services handle business logic and call Repositories; Views display data placed into the model by Controllers.

Example structure:

~~~text
src/main/java/com/example/shop/
├── controller/
│   ├── OrderController.java
│   ├── ProductController.java
│   └── AccountController.java
├── service/
│   ├── OrderService.java
│   ├── ProductService.java
│   └── AccountService.java
├── repository/
│   ├── OrderRepository.java
│   ├── ProductRepository.java
│   └── AccountRepository.java
├── model/
│   ├── Order.java
│   ├── Product.java
│   └── Account.java
└── resources/templates/
    ├── orders/
    ├── products/
    └── accounts/
~~~

The advantage of this structure is that technical layers are easy to recognize. Newcomers can find Controllers in one place, Services in another, and Repositories in a third. However, as the system grows, a business change often requires editing multiple shared packages. These packages contain code belonging to many different business capabilities.

For example, a change to order rules might affect:

- `OrderController` in the `controller` package.
- `OrderService` in the `service` package.
- `OrderRepository` in the `repository` package.
- `Order` and related types in the `model` package.
- Templates in `resources/templates`.

When all business capabilities are grouped by technical kind, boundaries between capabilities such as orders, products, and accounts can become blurred. Services may call each other directly, share entities, or query each other's tables. Over time, the application is still deployed as a single unit, but internally an unmanageable web of dependencies forms.

### 2.1. Request flow in a monolith

~~~mermaid
sequenceDiagram
    actor User as User
    participant C as Controller
    participant S as Application Service
    participant R as Repository
    participant DB as Database
    participant V as View

    User->>C: POST /orders
    C->>C: Bind and validate request
    C->>S: createOrder(command)
    S->>R: Save order
    R->>DB: INSERT / UPDATE
    DB-->>R: Result
    R-->>S: Order
    S-->>C: Use case result
    C-->>V: Data model
    V-->>User: HTML response
~~~

This flow is completely valid in a monolith. The key points to note are that the Controller should not hold all business rules, and the View should not directly access Repositories or lazy entities to load data on its own.

## 3. Limits of packaging by layer as the application grows

Packaging by technical layer does not automatically create business boundaries. Common symptoms include:

- The `service` package contains dozens of unrelated classes.
- A service needs to access repositories from many different business areas.
- An entity from one business area is used as the input or output type of another.
- Changing one table or entity forces changes across many parts of the application.
- Packages have circular dependencies or reverse dependencies.
- It is impossible to tell who owns a given business rule.
- Testing a single use case requires booting too many unrelated components.

For instance, `OrderService` might directly call `ProductRepository` to read inventory, `AccountRepository` to read addresses, and `PaymentRepository` to update payments. If those queries and rules are executed arbitrarily, `OrderService` becomes a central data coordinator for the entire system.

Not every call between business areas is wrong. An ordering use case may need product and payment information. The problem lies in directly accessing another module's internal structures instead of going through a published contract.

## 4. What is a modular monolith?

A modular monolith is still built and deployed as a single application. The difference is that internally it is divided into modules with distinct business responsibilities, for example:

- Catalog: manages products and catalog information.
- Inventory: manages stock and availability.
- Ordering: manages orders and order lifecycle.
- Payment: manages payment requests and statuses.
- Identity: manages accounts and identities.

Each module can contain web, application, domain, and persistence classes suited to its responsibility. Other modules only consume published capabilities through internal APIs or events, rather than arbitrarily accessing internal classes.

~~~mermaid
flowchart TB
    subgraph APP[Modular Monolith - single deployment unit]
        subgraph ORDER[Ordering]
            OC[Order Controller]
            OA[Order Application]
            OD[Order Domain]
            OR[Order Repository]
            OC --> OA
            OA --> OD
            OA --> OR
        end
        subgraph CATALOG[Catalog]
            CA[Catalog API]
            CD[Catalog Domain]
            CR[Catalog Repository]
            CA --> CD
            CA --> CR
        end
        subgraph PAYMENT[Payment]
            PA[Payment API]
            PD[Payment Domain]
            PR[Payment Repository]
            PA --> PD
            PA --> PR
        end
        OA --> CA
        OA --> PA
    end
    DB[(Database)]
    OR --> DB
    CR --> DB
    PR --> DB
~~~

The diagram illustrates modules living within the same application. They can share a physical database, but table, schema, or data ownership must be clear. Sharing a database does not mean every module is allowed to read and write every table.

## 5. Organizing MVC inside each module

In a modular monolith, Controllers do not have to live in a single global package. Web adapters can be placed alongside the business module they serve:

~~~text
com.example.shop/
├── ordering/
│   ├── web/
│   │   ├── OrderController.java
│   │   └── OrderRequest.java
│   ├── application/
│   │   ├── CreateOrderUseCase.java
│   │   └── OrderQueryService.java
│   ├── domain/
│   │   ├── Order.java
│   │   └── OrderPolicy.java
│   └── infrastructure/
│       └── JpaOrderRepository.java
├── catalog/
│   ├── api/
│   │   ├── CatalogQueries.java
│   │   └── ProductSummary.java
│   ├── domain/
│   └── infrastructure/
├── payment/
│   ├── api/
│   ├── domain/
│   └── infrastructure/
└── shared/
    └── ...
~~~

Here, MVC still plays its role at the web boundary:

- `OrderController` receives user requests.
- Request DTOs contain only allowed input data.
- `CreateOrderUseCase` orchestrates ordering logic.
- The `Order` domain protects invariants and the order lifecycle.
- The Repository persists state owned by Ordering.
- Views or response DTOs contain only data allowed to be displayed.

The Catalog module does not need to know `OrderController` exists. It publishes a product query API so Ordering can retrieve the required information. The Payment module likewise publishes its own contract for payment requests.

## 6. Module boundaries and public contracts

A module should expose the behaviors other modules need while keeping implementation details internal.

Example internal API of Catalog:

~~~java
package com.example.shop.catalog.api;

public interface CatalogQueries {
    Optional<ProductSummary> findPurchasableProduct(String productId);
}

public record ProductSummary(
        String productId,
        String displayName,
        BigDecimal currentPrice
) {}
~~~

Ordering can depend on this contract:

~~~java
package com.example.shop.ordering.application;

import com.example.shop.catalog.api.CatalogQueries;
import com.example.shop.catalog.api.ProductSummary;

public class CreateOrderUseCase {
    private final CatalogQueries catalogQueries;
    private final OrderRepository orderRepository;

    public CreateOrderUseCase(
            CatalogQueries catalogQueries,
            OrderRepository orderRepository
    ) {
        this.catalogQueries = catalogQueries;
        this.orderRepository = orderRepository;
    }

    public OrderId execute(CreateOrderCommand command) {
        ProductSummary product = catalogQueries
                .findPurchasableProduct(command.productId())
                .orElseThrow(ProductUnavailableException::new);

        Order order = Order.create(
                product.productId(),
                product.displayName(),
                product.currentPrice(),
                command.quantity()
        );
        orderRepository.save(order);
        return order.id();
    }
}
~~~

This example shows Ordering using `ProductSummary` instead of depending on a Catalog entity or `CatalogRepository`. The price is retrieved from the product's authoritative source at the time the use case runs; Ordering can store a price snapshot on the order so order history does not change when product prices are updated later.

A public contract should:

- Contain only operations or data types needed by callers.
- Not expose ORM entities, repository implementations, or database tables.
- Have business meaning, rather than merely wrapping every internal method.
- Have clear error and nullability rules.
- Avoid overly generic data types that force callers to know internal details.

## 7. Dependency direction between modules

Module boundaries are only valuable when dependencies are controlled. A useful rule is that a calling module depends on public APIs, not on the internal persistence or domain details of another module.

Example dependency direction:

~~~mermaid
flowchart LR
    WEB[Ordering Web] --> APP[Ordering Application]
    APP --> DOM[Ordering Domain]
    APP --> REPO[Ordering Repository Port]
    REPO -. implementation .-> INF[Ordering Infrastructure]
    APP --> CAT[Catalog Public API]
    APP --> PAY[Payment Public API]
    INF --> DB[(Database)]
~~~

Rules that should be established:

- The web adapter only calls the module's application use cases or query services.
- The application layer orchestrates the domain and required ports.
- The domain does not depend on Spring MVC, Servlet, JPA, or template engines.
- Infrastructure implements repository ports and technical adapters.
- Other modules only depend on public APIs.
- Do not let two modules directly access each other's internal repositories.
- Avoid circular dependencies between modules.

Not every project needs all four sub-packages in every module. A small module can have a simpler structure. What matters is that boundaries and dependency directions are understood, not the number of folders.

## 8. Avoid sharing entities and repositories across modules

A sign of broken modularity is the Ordering module directly using a `Product` entity managed by Catalog:

~~~java
// Example design that easily creates coupling
Product product = productRepository.findById(productId).orElseThrow();
order.setProduct(product);
~~~

This makes Ordering depend on Catalog's ORM mappings, lifecycle, and internal changes. When Catalog changes its entity structure, Ordering may have to change as well.

Instead, use public data types:

~~~java
ProductSummary product = catalogQueries
        .findPurchasableProduct(productId)
        .orElseThrow(ProductUnavailableException::new);

order.addLine(
        product.productId(),
        product.displayName(),
        product.currentPrice(),
        quantity
);
~~~

The order holds the snapshot data needed for its business logic. If current product information needs to be displayed, Ordering can call the Catalog query API or use an appropriate read model. This decision depends on historical and screen consistency requirements.

## 9. Synchronous communication and internal events

Modules in the same process can communicate synchronously via interfaces or asynchronously via internal events.

### 9.1. Calling internal APIs synchronously

Suitable when a use case needs an immediate result:

- Ordering asks Catalog whether a product is available for purchase.
- Ordering asks Payment to initiate a payment and needs a payment reference back.
- Account asks Identity about verification status.

The advantage is straightforward control flow and immediate error return. The drawback is that the calling module depends on the availability and execution time of the called module, even though all run in the same process.

### 9.2. Domain events or application events

Suitable when one module announces that an event has occurred so other modules can react:

- `OrderPlaced`.
- `PaymentCompleted`.
- `InventoryReserved`.
- `AccountEmailVerified`.

Example:

~~~java
public record OrderPlaced(
        UUID orderId,
        Instant occurredAt
) {}
~~~

Ordering publishes the event after the order is created. Inventory can listen to reserve stock, while Notification can send an alert.

In a modular monolith, event handlers can run synchronously in the same process or be processed asynchronously via a queue. The two approaches have different error and transaction semantics. Do not call a synchronous event listener a message broker or assume it has durable retry capabilities if the corresponding infrastructure does not exist.

## 10. Transactions and data ownership

A modular monolith can share a database and transaction manager. However, transaction boundaries should follow use cases and consistency policies, not arbitrarily span every module.

For example, order creation might:

1. Read product information from Catalog.
2. Check and reserve inventory through Inventory.
3. Create the order in Ordering.
4. Initiate payment through Payment.

If all operations are synchronous and use the same database transaction, a transaction can be designed to cover part of the operations. However, when external services or asynchronous processing are involved, you cannot assume every step will roll back together.

Principles:

- Each module owns its state and rules for updating its data.
- Other modules do not write directly to tables owned by another module.
- Transactions should be short and tied to a clear use case.
- Do not hold a database transaction open while waiting for a slow HTTP call if avoidable.
- For multi-step processes that can partially fail, consider a state machine or Saga.
- If publishing events must be consistent with data commits, consider a transactional outbox.

### 10.1. Shared database does not mean shared ownership

Modules can share a physical database, but ownership should be defined:

| Data | Owning module | Other modules access via |
|---|---|---|
| Product, category, current price | Catalog | Catalog query API |
| Order, order line, order status | Ordering | Order API or events |
| Payment attempt, payment status | Payment | Payment API or events |
| Stock, reservation | Inventory | Inventory API or events |

Ownership means the module is responsible for the schema, modification rules, and correctness of that data. A cross-module report may need a well-designed read model or aggregated query instead of letting every module arbitrarily join internal tables.

## 11. When multiple modules must coordinate: orchestration and choreography

A use case may require multiple modules to coordinate. Two common organization styles exist:

- **Orchestration:** an application service coordinates the sequence of steps and decides the next action.
- **Choreography:** modules react to each other's events without a single central coordinator.

Example ordering workflow:

~~~mermaid
flowchart TD
    A[Create order] --> B[Reserve inventory]
    B --> C{Reservation succeeds?}
    C -->|No| D[Reject order]
    C -->|Yes| E[Create payment]
    E --> F{Payment succeeds?}
    F -->|Yes| G[Confirm order]
    F -->|No| H[Release inventory]
    H --> I[Mark payment/order failed]
~~~

Orchestration makes the flow clear and is convenient for multi-step use cases. Choreography reduces centralized coordination but can make business flows hard to trace when there are many event handlers.

If everything runs in one process, you can start with explicit orchestration. When asynchronous processing, retries, or failure recovery are needed, design explicit events and state transitions before moving to choreography.

## 12. Splitting Views and routes by module

In a modular monolith, routes and templates can be grouped by business capability:

~~~text
templates/
├── ordering/
│   ├── list.html
│   ├── detail.html
│   └── create.html
├── catalog/
│   ├── products.html
│   └── product-detail.html
└── account/
    ├── profile.html
    └── settings.html
~~~

Each module's Controller should be responsible for routes within its scope. A composite page may need data from multiple modules; in that case, use a dedicated query service or page composition layer to gather the required DTOs.

Do not let templates directly call services or repositories from multiple modules. Views should receive a prepared model with a clear contract containing only data allowed for presentation.

For APIs, each module can expose endpoints by its resources or capabilities. However, public routes do not have to mirror internal package names. HTTP contracts should be stable and designed around client needs.

## 13. A modular monolith does not require a separate database per module

A common misconception is that a modular monolith must use a separate database for each module. That is not required. You can use:

- One shared database and schema, with clear table ownership.
- One physical database with a separate schema per module.
- Some separate databases when operational or security reasons require it.

The core requirement is controlled data ownership and access. If every module modifies each other's tables, splitting packages does not create real modularity.

When one module needs another module's data, choose a contract:

- Synchronous query API for data needed immediately.
- Events to announce changes and build read models.
- Well-managed projections or views for reporting.
- A very small shared kernel for truly stable data types without ownership logic.

Avoid creating a `common` package containing every entity, enum, and utility and having all modules depend on it. A bloated shared kernel becomes a central module causing coupling.

## 14. Enforcing boundaries with Java packages and modules

Package naming only organizes source code; it does not by itself prevent code from accessing internal classes. Protection can be strengthened with:

- Package conventions and visibility: do not make every class `public` if unnecessary.
- JPMS module descriptors when project structure allows.
- Separate build modules with explicit dependencies.
- Architecture tests to detect unauthorized dependencies.

Condensed module descriptor example:

~~~java
module com.example.shop.catalog {
    exports com.example.shop.catalog.api;
}
~~~

Only the API package is exported to other modules. Domain and infrastructure packages remain internal under Java module boundaries. Using JPMS requires considering frameworks, reflection, and build configuration; many Spring applications start with package boundaries and architecture tests before adopting module descriptors.

### 14.1. Testing architectural rules

ArchUnit can be used to verify dependency directions:

~~~java
@AnalyzeClasses(packages = "com.example.shop")
class ModuleBoundaryTest {

    @ArchTest
    static final ArchRule orderingMustNotDependOnCatalogInfrastructure =
            noClasses()
                    .that().resideInAPackage("..ordering..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..catalog.infrastructure..");

    @ArchTest
    static final ArchRule domainMustNotDependOnSpring =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAnyPackage("org.springframework..");
}
~~~

Illustrative examples need package patterns adjusted to the project. Rules can be added so modules only depend on other modules' public APIs and do not form circular dependencies.

## 15. Testing in a modular monolith

A modular monolith needs many of the same test layers as a typical MVC application, plus module boundary tests.

| Scope | What is tested |
|---|---|
| Module domain | Internal rules and invariants |
| Application use case | Orchestration and error handling |
| Module repository | Mapping, queries, transactions, and data ownership |
| Module web adapter | Routes, binding, validation, and responses |
| Public module API | Input/output contracts and errors |
| Module integration | Collaboration across two or more modules |
| Architecture test | Dependency direction, package boundaries, no cycles |
| End-to-end | User journeys across modules |

Public API tests are especially important. They keep calling modules depending on stable contracts instead of implementation details. When Catalog internals change, contract tests prove Ordering still receives the right `ProductSummary`.

### 15.1. Module integration testing

An integration test can initialize the required modules in the same application context and verify a cross-boundary use case:

- Ordering calls the Catalog API to verify the product.
- Ordering calls the Inventory API to reserve stock.
- The Payment API returns a payment initialization result.
- The Order is saved with the required data snapshot.
- An error in one step is mapped properly and does not leave an unintended half-finished state.

You do not need to boot every module for every test. Load only the modules relevant to the behavior under test.

## 16. When to choose a traditional monolith vs. a modular monolith?

A small application with few business capabilities can use a simple layered structure. There is no need to create many modules just to have many folders.

A modular monolith is more suitable when:

- There are multiple relatively independent business capabilities.
- Multiple teams develop in the same codebase.
- Changes frequently conflict across parts of the system.
- Data ownership and business rules need strict control.
- You want to keep a simple deployment unit while reducing coupling.
- Some capabilities may need to be extracted into separate services in the future, without an operational reason to do so immediately.

A layered monolith can still be a reasonable choice when:

- Business scope is small and changes infrequently.
- A small team owns the entire application.
- Capabilities are not independent enough to form modules.
- The cost of establishing module boundaries outweighs current benefits.

Do not choose a modular monolith just because it is a trend. Base the decision on business structure, rate of change, coupling levels, and maintainability.

## 17. Modular monolith and microservices are not two mandatory steps

A modular monolith is often viewed as a favorable foundation if services need to be extracted later. However, not every module needs to become a microservice. A module can stay in the same application for the product's entire lifetime.

Microservices introduce operational and distributed challenges:

- Network communication and timeouts.
- Retries, idempotency, and duplicate message handling.
- Consistency across multiple databases.
- Cross-service observability.
- Per-service deployment, configuration, and security.
- Versioning and API compatibility.
- Fault tolerance when a service is unavailable.

In a modular monolith, internal API calls are usually in-process calls. When extracting a module into a service, that call becomes network communication and requires redesigning contracts, error handling, transactions, and operations. Do not simply turn a Java interface into an HTTP endpoint and assume everything stays the same.

### 17.1. Signs a module may need extraction

- There is a clear need for independent scaling.
- There are independent deployment requirements or release schedules.
- There are security or data isolation requirements.
- There is a separate operational model and team ownership.
- Business and data boundaries are stable.
- The benefits of extracting the service outweigh distributed communication costs.

Without those needs, keeping the module in the same deployment unit can significantly reduce complexity.

## 18. Roadmap for migrating from a layered monolith to a modular monolith

There is no need to rewrite the whole application. You can proceed step by step:

1. **Identify business capabilities:** group related use cases, data, and rules into capabilities.
2. **Pick an area with clear boundaries:** for example, Catalog or Ordering.
3. **Create packages by module:** gather the web adapter, application, domain, and infrastructure belonging to that area.
4. **Define the public API:** expose only the behaviors and data types callers need.
5. **Hide internal details:** restrict visibility of repositories, entities, and implementations.
6. **Switch direct calls to APIs:** replace direct access to another module's repositories/entities with contracts.
7. **Clarify data ownership:** define which module is allowed to write to which tables or aggregates.
8. **Add architecture tests:** prevent unauthorized dependencies and circular dependencies from returning.
9. **Migrate subsequent areas:** based on actual coupling and change benefits.
10. **Re-measure:** evaluate cross-module dependencies, change scope, and test difficulty.

A good refactoring can start by establishing a single module boundary without changing HTTP interfaces or deployment. This lowers risk and makes before/after behavior easy to compare.

## 19. Common design mistakes

### Only renaming packages to modules

If all modules still access each other's repositories and entities, boundaries exist only on diagrams. Public APIs and checked dependency rules are required.

### Creating an oversized common module

Putting every entity, enum, helper, and service into `common` makes modules depend on one central hub again. Share only small, stable data types with genuine shared meaning.

### Using ORM entities as public APIs

Entities carry mappings, lifecycles, and persistence relationships. Use DTOs or value types for cross-module contracts.

### Letting a Controller orchestrate multiple modules

Controllers should orchestrate web protocols. Cross-module business logic should live in an application use case or a page/query composition service with clear responsibility.

### Using events for every call

If a use case needs an immediate result, a synchronous API call can be clearer. Events suit notifications and intentional asynchronous processing; misusing events makes business flows hard to trace.

### Assuming a transaction covers everything

A database transaction cannot automatically roll back side effects that occurred in external services. Design states, compensation, idempotency, or an outbox when multi-step processing exists.

### Extracting microservices too early

Splitting services before business boundaries stabilize increases network, operational, and consistency overhead. A modular monolith lets you test boundaries in the same process first.

## 20. Checklist for reviewing MVC in monoliths and modular monoliths

- [ ] Distinguished MVC from monolith or microservices deployment styles.
- [ ] Controllers receive requests and coordinate without holding all business logic.
- [ ] Views receive DTOs/ViewModels and do not access repositories.
- [ ] Domain does not depend on web frameworks or persistence frameworks.
- [ ] Modules are divided by business capabilities with clear responsibilities.
- [ ] Each module has a minimal public API.
- [ ] Other modules do not access internal entities or repositories.
- [ ] Dependency directions do not form cycles across modules.
- [ ] Table, schema, and state ownership is defined.
- [ ] Transactions are tied to use cases and have clear error policies.
- [ ] Internal events have defined synchronous/asynchronous semantics.
- [ ] Architecture tests exist for module boundaries.
- [ ] Appropriate unit, persistence, MVC, module integration, and E2E tests exist.
- [ ] Service extraction is considered only when specific scaling, deployment, security, or operational needs exist.

## Conclusion

MVC and monolith address two different questions. MVC organizes the interaction between requests, business logic, and presentation; monolith describes how an application is packaged and deployed. As a monolithic application grows, packaging by technical layer can cause business capabilities to become interdependent. A modular monolith keeps a single deployment unit while establishing business-aligned boundaries, publishing internal APIs, and controlling data ownership. Controllers, application services, domain, and infrastructure can live inside each module, using DTOs, interfaces, and architecture tests to preserve dependency directions. This organization helps the application maintain the simplicity of monolithic deployment while keeping complexity under control as the product grows.
