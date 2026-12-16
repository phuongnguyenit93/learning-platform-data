# Splitting Business Modules Based on Cohesion and Actual Dependencies

Splitting modules in Clean Architecture is a decision about business ownership and dependency direction, not just moving classes into different packages. A good module groups rules that tend to change together, owns consistent data and behavior, and exposes a clear contract to the rest of the system. Boundaries should reflect how the business actually operates rather than an org chart or database table names.

The goal is to increase internal cohesion (high cohesion), reduce cross-module dependencies (low coupling), and uphold the Dependency Rule: core code depends on stable inner contracts; technical and integration details sit on the outside. Splitting too little turns a module into a monolith hard to change; splitting too much creates unnecessary cross-module calls, mappings, and transactions.

## 1. Find boundaries from reasons to change

Start by examining actual changes in the system:

- Which rules are usually modified together in a single business request?
- Which classes, tables, and APIs usually change together in the same pull request?
- Which team is responsible for explaining and deciding those rules?
- Which data must be updated atomically to protect an invariant?
- Which modules call each other frequently, in which direction, and for what purpose?
- Does a change in one module force another module to understand its internal details?

Commit history, pull requests, incidents, and request flows provide better evidence than merely looking at directory structure. If `Order`, `PriceCalculator`, and `PromotionRule` always change together due to the same order pricing policy, they likely belong to one business boundary. If `ProductCatalog` changes independently following catalog management workflows, it can be a separate module.

| Signal | Boundary hint |
| --- | --- |
| Rules and data frequently change together | Likely belong to the same module |
| Same invariant must be protected in one transaction | Consider the same aggregate or same module owning the operation |
| Distinct business language and lifecycle | Likely a separate bounded context/module |
| Many callers access internal data directly | Unclear boundary or insufficient module API |
| Circular dependencies or constant back-and-forth calls | Boundaries may be poorly split or missing an abstraction |
| Minimal communication through stable contracts | Good sign of independent modules |

Do not use class count, line count, or table count as the sole criterion. A module with few classes containing critical rules may still deserve its own boundary; a large module whose rules always change together may be better kept intact.

## 2. Distinguish cohesion, coupling, and data ownership

**Cohesion** reflects whether the components inside a module serve a single business capability together. An `Ordering` module might own order creation, order confirmation, and order status rules because those behaviors together protect the lifecycle of an order.

**Coupling** reflects how much one module must know about another. Depending on a small interface like `ProductCatalogQuery` creates much less coupling than reading Catalog's ORM entities, tables, or internal classes directly.

**Data ownership** determines which module has the authority to mutate data. Other modules may receive data through APIs or events, but they should not write directly into the owning module's internal tables. If two modules frequently need to update a shared invariant within a single transaction, re-examine the boundary before splitting them into two independent modules.

## 3. Example: from a large sales module to modules with clear responsibilities

Suppose an application initially has a `sales` package containing:

- Managing products, SKUs, sellable status, and looking up catalog information.
- Creating orders, calculating totals, applying discounts, and managing order lifecycles.
- Creating shipments, choosing carriers, and tracking deliveries.

After reviewing change history, the team notices that the product catalog changes according to merchandising processes; orders change according to sales and payment rules; and fulfillment changes according to carriers and warehouse workflows. Three modules can be formed within the same modular monolith:

```mermaid
flowchart LR
    A[HTTP / Message adapters] --> O[Ordering]
    O -->|ProductCatalogQuery| C[Catalog]
    O -->|OrderPlaced event| F[Fulfillment]
    C --> CD[(Catalog data)]
    O --> OD[(Order data)]
    F --> FD[(Fulfillment data)]
```

Each module owns its own data. `Ordering` queries Catalog for the information needed when creating an order, then stores a snapshot of the product name, SKU, and applied unit price on the order line. After the order is confirmed, Ordering emits `OrderPlaced`; Fulfillment receives the event and creates a shipment in its own model. Fulfillment does not modify order tables and does not depend on the `Order` entity.

The key point is that the price snapshot belongs to the order once finalized. When catalog prices change the next day, totals on past orders must not change automatically. This illustrates how data boundaries are defined by business rules and the moment value ownership transfers.

## 4. Design module APIs instead of sharing internal classes

For example, Catalog publishes a small query API:

```java
// Public contract of the Catalog module
package com.acme.catalog.api;

import java.util.Optional;

public interface ProductCatalogQuery {
    Optional<SellableProduct> findSellableProduct(String sku);
}

public record SellableProduct(
    String sku,
    String displayName,
    Money currentUnitPrice
) {}
```

Ordering uses that contract to create a snapshot owned by its own domain:

```java
package com.acme.ordering.application;

import com.acme.catalog.api.ProductCatalogQuery;

public final class CreateOrderService {
    private final ProductCatalogQuery catalog;
    private final OrderRepository orders;

    public CreateOrderService(ProductCatalogQuery catalog, OrderRepository orders) {
        this.catalog = catalog;
        this.orders = orders;
    }

    public OrderId create(CreateOrderCommand command) {
        var lines = command.items().stream().map(item -> {
            var product = catalog.findSellableProduct(item.sku())
                .orElseThrow(() -> new ProductNotSellable(item.sku()));
            return new OrderLineSnapshot(
                product.sku(), product.displayName(),
                product.currentUnitPrice(), item.quantity()
            );
        }).toList();

        Order order = Order.create(command.customerId(), lines);
        orders.save(order);
        return order.id();
    }
}
```

`OrderLineSnapshot`, `OrderRepository`, `Order`, and `CreateOrderCommand` are types owned by Ordering. Ordering does not pull `ProductEntity` or `ProductJpaRepository` from Catalog. In a real project, explicitly decide whether the synchronous API returns the current price or a time-limited quote; if prices can change between quoting and checkout, price confirmation rules must be reflected in the contract.

For Fulfillment, the integration contract can be an immutable event:

```java
public record OrderPlaced(
    String eventId,
    String orderId,
    String destination,
    List<ShipmentLine> lines
) {}

public record ShipmentLine(String sku, int quantity) {}
```

The event contains the data Fulfillment needs to start its work, not the entire Ordering aggregate. In systems requiring guaranteed event delivery, write the event to an outbox in the same transaction that confirms the order; a relay publishes the event after commit. The Fulfillment consumer handles messages idempotently since deliveries can be repeated.

## 5. Automated dependency direction checks

Structure packages by module and separate public APIs from implementations:

```text
com.acme.catalog.api
com.acme.catalog.domain
com.acme.catalog.infrastructure
com.acme.ordering.api
com.acme.ordering.application
com.acme.ordering.domain
com.acme.ordering.infrastructure
com.acme.fulfillment.api
com.acme.fulfillment.application
com.acme.fulfillment.domain
com.acme.fulfillment.infrastructure
```

ArchUnit can verify that Ordering does not depend on Catalog's implementation packages and that there are no cyclic dependencies across modules:

```java
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@AnalyzeClasses(
    packages = "com.acme",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class ModuleBoundaryTest {
    @ArchTest
    static final ArchRule ordering_uses_only_catalog_api =
        noClasses()
            .that().resideInAPackage("com.acme.ordering..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("com.acme.catalog.domain..",
                                "com.acme.catalog.infrastructure..");

    @ArchTest
    static final ArchRule business_modules_are_acyclic =
        slices().matching("com.acme.(*)..")
            .should().beFreeOfCycles();
}
```

The `com.acme.(*)..` pattern must match your actual package layout; if APIs and implementations live in separate build modules, also use build configuration to restrict module-level dependencies. ArchUnit inspects imported bytecode, so tests must scan all relevant production modules in scope.

## 6. Testing contracts and data ownership

Architecture tests verify dependency direction, but they do not prove that module APIs preserve business semantics. Add tests for contracts and behavior:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class CreateOrderServiceTest {
    @Test
    void stores_price_snapshot_returned_by_catalog() {
        ProductCatalogQuery catalog = sku -> Optional.of(
            new SellableProduct(
                sku, "Keyboard", new Money(new BigDecimal("800000"), "VND")
            )
        );
        var orders = new InMemoryOrderRepository();
        var useCase = new CreateOrderService(catalog, orders);

        var id = useCase.create(new CreateOrderCommand(
            "customer-1", List.of(new CreateOrderItem("KB-1", 1))
        ));

        var saved = orders.findById(id).orElseThrow();
        assertEquals("Keyboard", saved.lines().get(0).productName());
        assertEquals(new BigDecimal("800000"),
            saved.lines().get(0).unitPrice().amount());
    }

    @Test
    void refuses_unknown_product_without_saving_order() {
        ProductCatalogQuery catalog = sku -> Optional.empty();
        var orders = new InMemoryOrderRepository();
        var useCase = new CreateOrderService(catalog, orders);

        assertThrows(ProductNotSellable.class, () -> useCase.create(
            new CreateOrderCommand("customer-1", List.of(new CreateOrderItem("BAD", 1)))
        ));

        assertTrue(orders.all().isEmpty());
    }
}
```

`InMemoryOrderRepository` is a fake in the test source set. In a real project, add the following test groups:

- **Contract tests:** verify the Catalog API returns accurate semantics for sellable products, prices, and currencies; changing internal fields does not break consumers.
- **Module integration tests:** initialize the module with real adapters or test adapters, verifying wiring and transactions within module scope.
- **Event contract tests:** verify the `OrderPlaced` schema is compatible with consumers and versioned when changed.
- **Data ownership tests:** verify Fulfillment does not write to Ordering tables, and Catalog does not mutate order snapshots.
- **Consumer idempotency tests:** the same `eventId` delivered twice creates only one shipment.

## 7. Splitting modules incrementally

You do not need to move everything at once. Follow this sequence:

1. **Map dependencies:** locate callers, packages, tables, events, and transaction flows related to the business capability.
2. **Identify the owner:** choose the module owning the rules and data; explicitly document public APIs and internal types.
3. **Create a facade/port:** migrate consumers to the public contract before moving implementations.
4. **Move implementations into the owning module:** keep existing adapters, changing only their placement and mapping across the boundary.
5. **Eliminate cross-module direct access:** replace internal class imports or direct table queries with APIs/events.
6. **Add architecture and contract tests:** block new unwanted dependencies and verify boundary behavior.
7. **Observe and adjust:** monitor cross-module call counts, integration errors, cross-module transactions, and changes touching multiple modules.

If an operation frequently requires an atomic transaction over data belonging to two modules, do not rush to split the database or physical module. You can keep them in the same deployable modular monolith while clarifying ownership first, or design a workflow/eventual consistency if the business allows. Splitting packages, splitting build modules, and splitting microservices are three separate decisions that do not need to happen at the same time.

## 8. When to keep together and when to split

| Situation | Decision direction |
| --- | --- |
| Two sets of rules frequently change together and protect a shared invariant | Keep in the same module or same aggregate boundary |
| A business area has its own terminology, lifecycle, data, and owner | Consider a separate module |
| Another module needs to read a few stable pieces of information | Publish a query API or read model |
| Another module needs to react to an event that occurred | Use appropriate domain/integration events |
| Two modules call each other back and forth to complete one simple operation | Re-examine boundaries and use case ownership |
| Splitting a module merely to shrink folder size | Not a sufficient reason to split |

## 9. Module boundary review checklist

- The module has a single business capability and an easily explainable reason to change.
- Rules and data that must stay consistent together have a clear owner.
- Consumers use only public APIs/events and do not access internal entities or tables.
- Dependency direction is acyclic and checked in CI.
- Contract tests protect the semantics of APIs and events.
- Cross-module transactions, retries, idempotency, and eventual consistency are explicitly decided.
- Change history and operational evidence show the new boundary reduces coupling.

A good module is not merely a separate folder; it owns a meaningful piece of the business, controls its own data, and communicates over stable contracts. Relying on actual cohesion and dependencies helps teams pick right-sized boundaries that grow the system without creating a web of mutually dependent modules.
