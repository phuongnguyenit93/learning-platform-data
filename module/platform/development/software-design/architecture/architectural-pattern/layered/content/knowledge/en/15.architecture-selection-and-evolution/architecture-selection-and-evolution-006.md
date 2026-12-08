# Combining layering with feature boundaries in a modular monolith

A modular monolith is an application deployed as a single unified unit whose source code is divided into modules with clear responsibilities and boundaries. Each module typically represents a feature or business capability, owns its related logic and data, and exposes a controlled interface for other modules to use.

Layered architecture and feature boundaries answer two different questions. Layering answers "which responsibility does code perform, and in which direction do dependencies point?". Feature boundaries answer "which module owns which business logic, and who is allowed to access it?". Combining both perspectives helps an application maintain a clear technical structure while avoiding every feature depending directly on one giant group of shared packages.

In the **Learning to organize software with layered architecture** module, a modular monolith is a fitting evolutionary choice when a team wants to divide a system by business capability while keeping a simple build and deployment process. There is no single mandatory package diagram; what matters is that each feature has clear ownership, internal layers have concrete responsibilities, and cross-module dependencies are controlled.

## 1. Layering and feature boundaries complement each other

Layering typically splits code by technical responsibility:

- Presentation handles external communication.
- Application orchestrates use cases.
- Domain models business rules and state.
- Infrastructure/Data Access implements persistence and integrations.

Dividing by feature/module groups code by business capabilities such as Orders, Catalog, Billing, or Shipping. A module can contain the layers needed for that capability.

~~~mermaid
flowchart TB
    subgraph App["Modular monolith application"]
      subgraph Orders["Orders Module"]
        OP[Presentation/API]
        OA[Application]
        OD[Domain]
        OI[Infrastructure]
        OP --> OA
        OA --> OD
        OI --> OD
        OI --> OA
      end
      subgraph Catalog["Catalog Module"]
        CA[Public API]
        CD[Domain]
        CI[Infrastructure]
        CA --> CD
        CI --> CD
      end
      subgraph Billing["Billing Module"]
        BA[Public API]
        BD[Domain]
        BI[Infrastructure]
        BA --> BD
        BI --> BD
      end
    end
    OA -->|uses public contract| CA
    OA -->|uses public contract| BA
~~~

This diagram illustrates just one organizational approach. Presentation can be an application-level layer that routes requests to the corresponding module. Some modules only need Application and Infrastructure; another module may have a richer Domain model. Do not create all four packages in every module if the corresponding responsibility does not exist.

You can think of the two axes as follows:

| Split axis | Grouped by | Question answered |
|---|---|---|
| By layer | Technical responsibility | Does this component receive requests, orchestrate, protect rules, or access data? |
| By feature | Business capability | Which module owns this feature, who owns it, and who may modify it? |

If you only split by layer at the application-wide level, features get scattered everywhere: all controllers in one package, all services in another package, and all repositories in a third. Modifying a single feature then requires touching multiple areas, and business boundaries become hard to see. Splitting by feature keeps related code together; layering inside a feature keeps responsibilities separated.

## 2. How does a modular monolith differ from a monolith with packages only?

An application with multiple packages is not automatically a modular monolith. Modules require enforced contracts and access rules.

| Characteristic | Loosely packaged monolith | Modular monolith |
|---|---|---|
| Code organization | May group by name or layer | Grouped by business capability, with explicit boundaries |
| Internal access | Any package can import any other package | Uses only published APIs of other modules |
| Data | Multiple features can directly access each other's tables | Modules have clear ownership over their own data |
| Dependencies | Cycles form easily | Module dependency graph is specified and checked |
| Deployment | Usually a single artifact | Still a single artifact or unified deployment unit |
| Testing | Primarily whole-application testing | Modules and contracts can be tested independently |

A modular monolith can still run in a single JVM, use one database, and be deployed as a single Spring Boot application. Module boundaries are design and source-code boundaries. They do not automatically create process, resource, or fault isolation like microservices do.

For modules to be meaningful, you must clearly specify public APIs, internal packages, data ownership, dependency direction, and testing practices. If the `Orders` module can import any class in `Catalog` or directly query `Catalog` tables without going through a contract, the boundary exists only on diagrams.

## 3. Organizing packages by feature, layered internally

A common structure puts feature modules at the top level, then divides layers inside each module:

~~~text
com.example.shop
├── orders
│   ├── api
│   │   ├── OrdersFacade.java
│   │   └── OrderSummary.java
│   ├── application
│   │   ├── PlaceOrderService.java
│   │   └── CancelOrderService.java
│   ├── domain
│   │   ├── Order.java
│   │   └── OrderRepository.java
│   └── infrastructure
│       └── JpaOrderRepositoryAdapter.java
├── catalog
│   ├── api
│   │   ├── CatalogQuery.java
│   │   └── ProductDetails.java
│   ├── application
│   ├── domain
│   └── infrastructure
└── billing
    ├── api
    ├── application
    ├── domain
    └── infrastructure
~~~

The `api` package is the part a module exposes for other modules to use. The `application`, `domain`, and `infrastructure` packages can be treated as internal, depending on how contracts are exposed. The `Orders` module should not have another module directly calling its `JpaOrderRepositoryAdapter`; other modules should also not import `PlaceOrderService` or `OrderJpaEntity`.

Another variant splits modules into separate Java packages and places public interfaces in the root package. A project can use the Java module system or Gradle/Maven build modules to enforce stricter visibility. Choose a level of control that suits your scale, tooling, and development workflow.

There is no need to create an API facade for every class. Publish only the operations or data types that other modules genuinely need. The wider the API, the harder it becomes for a module to change internally because more callers can depend on it.

## 4. Designing public APIs between modules

A public API is a contract between business capabilities. It should speak the language of the owning module without exposing implementation details.

For instance, `Orders` needs to know whether a product exists and can be ordered. `Orders` can call an API exposed by `Catalog`:

~~~java
package com.example.shop.catalog.api;

import java.util.Optional;
import java.util.UUID;

public interface CatalogQuery {
    Optional<ProductDetails> findOrderableProduct(UUID productId);
}

public record ProductDetails(
        UUID productId,
        String name,
        MoneySnapshot currentPrice,
        boolean orderable
) {}
~~~

The `Catalog` module decides what data to fetch and how to query it. The `Orders` module depends solely on the public contract:

~~~java
package com.example.shop.orders.application;

public class PlaceOrderService {
    private final CatalogQuery catalog;
    private final OrderRepository orders;

    public PlaceOrderService(
            CatalogQuery catalog,
            OrderRepository orders) {
        this.catalog = catalog;
        this.orders = orders;
    }

    public OrderId place(PlaceOrderCommand command) {
        ProductDetails product = catalog
                .findOrderableProduct(command.productId())
                .filter(ProductDetails::orderable)
                .orElseThrow(ProductUnavailableException::new);

        Order order = Order.place(
                command.customerId(),
                product.productId(),
                product.currentPrice(),
                command.quantity()
        );

        orders.save(order);
        return order.getId();
    }
}
~~~

This example illustrates how one module invokes a synchronous API. In practice, `Catalog` might return the price at query time or a versioned snapshot; `Orders` must store the accepted price alongside the order so future product price changes do not alter historical orders.

Java interfaces, facades, query services, or command handlers can serve as APIs. Regardless of form, the contract should specify:

- Which operations are supported and their business meaning.
- Input/output types independent of internal classes.
- How missing data, conflicts, or errors are represented.
- Access permissions and tenant scope if applicable.
- Guarantees around transactions, idempotency, or consistency when needed.

Do not return JPA entities or Spring Data `Page` objects across module APIs. Those types couple calling modules to the owning module's internal schema and framework.

## 5. Controlling the dependency graph between modules

A modular monolith needs a clear directed dependency graph. For example:

~~~mermaid
flowchart LR
    Web[Web / Presentation]
    O[Orders]
    C[Catalog]
    B[Billing]
    S[Shared Kernel]
    Web --> O
    O --> C
    O --> B
    O --> S
    C --> S
    B --> S
~~~

In this example, `Orders` uses APIs from `Catalog` and `Billing`; modules may share a few small types in `Shared Kernel`. The graph has no dependency path pointing back to `Orders`. This is just one example; a system might choose a different orchestrating module or communicate via events depending on requirements.

Helpful principles:

- Avoid circular dependencies between modules. If `Orders` needs `Billing` and `Billing` needs `Orders`, identify an orchestrating use case, port, or event to remove bidirectional coupling.
- Depend only on public APIs of other modules.
- Keep dependency direction consistent. A module should not import implementations of another module.
- Do not create a `Common` module containing every DTO, entity, enum, and utility.
- Document allowed dependencies and verify them automatically where possible.

If two modules must share a concept with genuinely shared semantics, a small module like `Shared Kernel` can be extracted. However, a `Shared Kernel` needs a narrow scope, clear ownership, and coordinated change process. If each module interprets the same concept differently, use separate types and map at boundaries instead of forcing a single shared class.

## 6. Data ownership: each module is responsible for its own data

Module boundaries are incomplete if you only govern packages while modules still directly read and write each other's tables.

For example:

- `Catalog` owns products, current prices, and orderable status.
- `Orders` owns orders, order lines, and price snapshots at order time.
- `Billing` owns payment charges, transactions, and reconciliation states.

When another module needs data, it calls a public API or consumes an appropriate event. Do not let `Orders` directly join `Catalog`'s internal tables or update a product status column with `Orders`'s own SQL.

Modules can share a single physical database with other modules. Sharing a database server does not mean every module co-owns every table. You can partition via schemas, naming conventions, database users/permissions, or package/repository conventions. If sharing a single schema, you still need explicit rules on which module may write to which table.

For cross-module reporting, dedicated read models or projections can be created for reporting. This requires a data contract and a controlled update mechanism; do not let reporting become an excuse for every module to directly access every other module's internal tables.

## 7. Synchronous or asynchronous communication?

In a modular monolith, modules can communicate synchronously via in-process interface calls. This is simple, easy to debug, and can participate in the same database transaction when the design permits.

Use events when another module only needs to know that something happened and does not need an immediate synchronous result. For instance, `Orders` emits `OrderPlaced`; `Billing` processes a payment request or a notification module sends a confirmation email. Events reduce direct coupling while adding requirements around ordering, duplicate handling, error handling, and consistency.

| Mechanism | Appropriate when | Costs to consider |
|---|---|---|
| Synchronous API call | Immediate result is needed to complete the use case | Temporal coupling, latency, and cascading failures |
| Internal events | Consumers can process later and do not need immediate results | Event contracts, retries, deduplication, and eventual consistency |
| Orchestrator / coordinating use case | A workflow needs to coordinate multiple modules in a clear sequence | Must decide which module owns the workflow and transaction boundaries |

Do not use events just to avoid a simple interface. Conversely, do not chain synchronous calls across many modules when the business workflow can finish asynchronously and needs lower temporal coupling.

## 8. Transactions when one use case spans multiple modules

A modular monolith commonly shares a transaction manager and database. This lets one use case coordinate changes across multiple modules in the same transaction, though that does not mean doing so indiscriminately.

For example, placing an order might require creating an `Order` and reserving inventory. If both changes must be atomic per business rules, an application orchestrator can coordinate the modules inside a clearly designed transaction. However, if any module directly accesses another module's internal repository, ownership boundaries break down.

You can choose among:

- One module owns the coordinating use case and calls public APIs of other modules.
- The data-owning module provides a business-meaningful operation, such as `reserveStock`, instead of letting callers edit tables directly.
- If the workflow can complete in multiple steps, use states and internal events, accepting intentional eventual consistency.

Transaction boundaries should align with use cases and business guarantees. A repository method should not arbitrarily open its own separate transaction per operation if the use case requires all changes to commit together. Likewise, do not hold a long transaction open while waiting on an external HTTP call.

## 9. Organizing tests by module and contract

A modular monolith lets you test individual modules without deploying each module as a separate service.

- **Domain unit tests:** verify rules and states inside each module.
- **Application unit tests:** replace other modules' APIs/ports with fakes or mocks to test orchestration.
- **Module integration tests:** boot a module with required adapters and a test database.
- **Contract tests:** verify that modules providing APIs honor their contracts and callers use the right data types and semantics.
- **Architecture tests:** prevent importing internal packages, reverse dependencies, or module cycles.
- **End-to-end tests:** verify critical cross-module flows in the complete application.

For example, with ArchUnit, you can forbid the `Orders` module from depending on `Catalog`'s internal `infrastructure` package:

~~~java
@AnalyzeClasses(packages = "com.example.shop")
class ModuleBoundaryTest {

    @ArchTest
    static final ArchRule ordersMustNotUseCatalogInternals =
            noClasses()
                    .that().resideInAPackage("..orders..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..catalog.infrastructure..");

    @ArchTest
    static final ArchRule catalogMustNotUseOrdersInternals =
            noClasses()
                    .that().resideInAPackage("..catalog..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..orders.application..");
}
~~~

Package rules should be tailored to the actual structure. You can add rules allowing `Orders` to access only `Catalog`'s API while banning access to internal domain or persistence packages. Architecture tests turn conventions into automated checks, preventing modules from gradually sliding back into loose packaging.

## 10. Choosing the right level of modularization

Not every feature needs the same degree of separation. A small CRUD module may only need an API, an application service, and a data adapter. A rule-heavy domain may need a rich domain model, dedicated ports, and deeper tests.

You can use these questions:

1. Does this business capability have its own terminology, rules, or lifecycle?
2. Is there a clear team or owner responsible for the module?
3. Which modules need to use this capability, and which operations do they need?
4. Which data does the module own, and which data should only be read via APIs?
5. Can a one-way dependency graph be maintained, or are there cycles?
6. How much independent change and testing does extracting the module enable?
7. Are mapping, API contract, and transaction coordination costs justified?

Do not create a module for every entity or every table. Boundaries should reflect business capabilities and ownership, not merely database structure.

## 11. Evolving from an existing monolith to a modular monolith

You can transition incrementally without rewriting the application:

1. **Audit features:** map existing business flows, packages, services, and database tables.
2. **Group by capability:** bring together components serving one capability such as `Orders`, `Catalog`, or `Billing`.
3. **Define ownership:** decide which module owns the rules, data, and contracts for each capability.
4. **Create module APIs:** expose the operations callers need while keeping implementations internal.
5. **Migrate callers:** replace direct imports with public APIs, adapters, or appropriate events.
6. **Lock internal access:** use package visibility, build modules, or architecture tests.
7. **Separate data incrementally:** move write authority to the owning module and replace cross-module queries with APIs or projections.
8. **Measure and verify:** monitor builds, tests, performance, and cross-dependencies after each step.

A safe approach is starting with a feature that has fairly clear boundaries, such as `Catalog`. Migrate that feature's API, tests, and data ownership first, then apply the lessons to the next module. You do not need to overhaul the entire package structure at once.

## 12. Common mistakes when combining the two approaches

| Mistake | Consequence | Remedy |
|---|---|---|
| Only renaming packages to modules | No real API or ownership | Define contracts and restrict access |
| Giving every module all layers even when unnecessary | Many empty packages and pass-through classes | Create layers based on actual responsibilities |
| Callers importing internal implementations | Changes ripple across modules | Use public APIs only |
| Sharing JPA entities across modules | Coupling to schema and ORM | Use API DTOs or dedicated types and map at boundaries |
| Every module accessing every table | Unclear data ownership | Define owning modules and write authority |
| Putting everything into `Common` | `Common` becomes a dependency hub | Keep the shared kernel small with genuinely shared semantics |
| Overusing events | Hard to trace, unnecessary eventual consistency | Use synchronous calls where appropriate |
| Allowing circular module dependencies | Builds and changes become hard to control | Redesign ownership, ports, or events |

## 13. Modular monolith design checklist

Before considering a feature to have clear module boundaries, check:

- Does the module have an understandable business name and responsibility?
- Is the public API narrow and stable?
- Are implementation packages kept internal?
- Do internal layers have a clear dependency direction?
- Do other modules avoid importing internal entities, repositories, and services?
- Are data ownership and write authority clearly defined?
- Does the module graph avoid circular dependencies?
- Does the Shared Kernel genuinely contain only shared concepts?
- Are synchronous calls, events, and transactions chosen according to use-case needs?
- Are unit tests, contract tests, and architecture tests in place to protect boundaries?

Combining layering with feature boundaries helps a modular monolith preserve clear technical responsibilities while organizing code by business capability. Layers define how a module performs its work; modules define who owns behavior, data, and contracts. When public APIs are narrow, data has clear owners, and dependencies avoid cycles, the system can continue growing within a single deployment unit while remaining changeable piece by piece.
