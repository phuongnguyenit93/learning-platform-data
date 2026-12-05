# Provided Interface and Required Interface

In a modular monolith, each application module can provide functionality to other modules while simultaneously needing functionality owned by other modules. These two perspectives are commonly described as **provided interface** and **required interface**. Distinguishing between them helps determine which module owns a contract, which module is using that contract, and how dependencies should be controlled.

In Spring Modulith, the module model is built from packages. The API that a module provides is expressed through its root package and exposed named interfaces. The dependencies a module requires are identified from its usage of other modules' types and can be restricted using `@ApplicationModule(allowedDependencies = ...)`. Spring Modulith does not require creating separate annotations named `@ProvidedInterface` or `@RequiredInterface`; these are two architectural concepts for reading the relationship between provider and consumer.

## 1. Two concepts viewed from two sides

A **provided interface** is a contract that a module exposes so other modules can use it. The contract describes the operations or data that the module provides, while the implementation remains owned by the providing module.

A **required interface** is a contract that a module needs to use to fulfill its responsibilities. The consuming module depends on the capability described by that contract. In the typical case, the required interface on the consumer side is the provided interface exposed by another module.

For example, the `inventory` module is responsible for managing stock and provides the ability to check available sellable quantity. The `order` module needs that capability before confirming an order:

```mermaid
flowchart LR
    Order["order module\nRequired: StockAvailability"] -->|uses contract| Inventory["inventory module\nProvided: StockAvailability"]
    Inventory --> Impl["Internal implementation\nRepository and rules"]
```

In this diagram:

- `inventory` is the provider. It defines the `StockAvailability` contract and is responsible for fulfilling it.
- `order` is the consumer. It needs `StockAvailability` to check stock when processing an order.
- `order` depends on the published contract and does not need to depend on `inventory`'s implementation classes or repositories.

A module can both provide and require interfaces. For instance, `order` provides an order creation API to other modules while requiring `inventory` to check stock and `payment` to process payments. Thus, provided and required describe roles in each dependency relationship, not fixed labels for an entire module.

## 2. Provided interface in Spring Modulith

Spring Modulith determines the public API of an application module based on package structure. By default convention, types located directly in the module's root package are exposed. Sub-packages do not automatically become public API; they are treated as internal unless explicitly exposed via a named interface or the module is configured as open.

Suppose the application root package is `com.example.shop`, and the inventory module has the following structure:

```text
com.example.shop.inventory
├── StockAvailability.java
├── StockItem.java
└── internal
    ├── DefaultStockAvailability.java
    └── StockRepository.java
```

`StockAvailability` sits directly in the root package `com.example.shop.inventory`, so it is a type belonging to the provided API of the `inventory` module:

```java
package com.example.shop.inventory;

public interface StockAvailability {

    boolean isAvailable(String sku, int quantity);
}
```

The interface describes the business capability that outsiders need to know: checking whether an item SKU has sufficient quantity. It does not reveal database queries, table schemas, or stock calculation algorithms.

The implementation resides in the `internal` sub-package:

```java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.StockAvailability;
import org.springframework.stereotype.Service;

@Service
class DefaultStockAvailability implements StockAvailability {

    private final StockRepository repository;

    DefaultStockAvailability(StockRepository repository) {
        this.repository = repository;
    }

    @Override
    public boolean isAvailable(String sku, int quantity) {
        return repository.availableQuantity(sku) >= quantity;
    }
}
```

The `inventory` module can replace `DefaultStockAvailability`, change how it queries data, or swap repositories without forcing the `order` module to change, as long as the `StockAvailability` contract retains its semantics and usage.

### When is a named interface needed?

The root package is suitable for a module's primary API. If a module needs to expose additional groups of contracts with distinct purposes, you can place them in a sub-package and annotate that package with `@NamedInterface`.

For example, the `inventory` module has a group of contracts intended for extended integrations:

```java
@org.springframework.modulith.NamedInterface("stock-api")
package com.example.shop.inventory.stock;
```

Types in `com.example.shop.inventory.stock` then belong to the named interface named `stock-api`. Other modules can intentionally depend on this group of contracts. The named interface name should express the role of the API group, such as `stock-api`, `reporting`, or `spi`, rather than using a generic name that conveys no purpose.

Named interfaces allow a module to offer multiple API surfaces with different scopes. Exposing one sub-package does not make all other sub-packages public.

## 3. Required interface from the consumer module's perspective

The consuming module needs to know the contract it depends on. For example, `order` checks stock before creating an order. The service class in `order` only references the `StockAvailability` interface:

```java
package com.example.shop.order.internal;

import com.example.shop.inventory.StockAvailability;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {

    private final StockAvailability stockAvailability;

    PlaceOrderService(StockAvailability stockAvailability) {
        this.stockAvailability = stockAvailability;
    }

    void place(String sku, int quantity) {
        if (!stockAvailability.isAvailable(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }

        // Continue processing order creation.
    }
}
```

Here, `order` is requiring the stock checking capability. The required interface of `order` is expressed in code by the contract it references. The `order` module does not need to know how Spring creates the bean from `DefaultStockAvailability`; configuring and providing the bean is the responsibility of the application and the `inventory` module.

An important distinction is that **a required interface does not imply that the Java interface must necessarily be declared by the consuming module itself**. In the example above, the interface is defined and owned by the providing module `inventory`. The `order` module uses it as a dependency. In a ports-and-adapters design, the consuming module may also define a port it owns and require an external adapter to implement that port. That is a different design choice; when applying it, consider package dependency direction and contract ownership.

## 4. Declaring dependency limits with `allowedDependencies`

Spring Modulith analyzes the module model and detects dependencies between modules. If a class in `order` references a type provided by `inventory`, the model records a dependency relationship from `order` to `inventory`.

You can restrict which modules `order` is allowed to depend on using `@ApplicationModule` in `package-info.java` of `order`'s root package:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

`allowedDependencies` is an allowlist of modules that the current module is permitted to depend on. This declaration expresses architectural policy on the consuming module side. It does not create a provided interface; the provided API is still determined from the root package and named interfaces of the target module.

When a module needs only a specific named interface, you can specify both the module and the interface name using the `module::named-interface` syntax. For example, if `StockAvailability` is placed in the `stock-api` named interface package of `inventory`, the `order` module can declare:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::stock-api"
)
package com.example.shop.order;
```

In this case, the `order` module declares a dependency on the `stock-api` named interface of `inventory`. This declaration scopes the contract the module uses more narrowly than allowing dependencies on every public interface of the target module.

If no `allowedDependencies` list is declared, Spring Modulith's default dependency rules still apply. When a project needs to whitelist dependencies, declare the list and update it alongside intentional architectural changes. Do not add a module to the list just to make a test pass without examining why the dependency arose.

## 5. Reading a complete provided/required relationship

A simple relationship between two modules can be read through three questions:

1. **Who owns the contract?** The providing module defines and maintains the meaning of the API. In the example, `inventory` owns `StockAvailability`.
2. **Who needs the contract?** The consuming module uses the API to fulfill its responsibilities. In the example, `order` needs to check stock.
3. **At what level is the dependency allowed?** The consuming module's rules determine which modules or named interfaces it is permitted to reference. In the example, `order` allows depending on `inventory` or more specifically `inventory::stock-api`.

| Aspect | Provider (`inventory`) | Consumer (`order`) |
|---|---|---|
| Role | Provides stock availability checking capability | Requires stock availability checking capability |
| Contract | Defines `StockAvailability` | References and calls `StockAvailability` |
| Package location | Root package or exposed named interface | Internal package of `order` can use the published API |
| Implementation | `DefaultStockAvailability` and internal repository | `PlaceOrderService` orchestrates order business logic |
| Dependency rules | Maintains stable API and contract ownership | Declares allowed modules/named interfaces in `allowedDependencies` when whitelisting is applied |

The overall model can have multiple relationships at once:

```mermaid
flowchart LR
    Order["order"] -->|requires StockAvailability| Inventory["inventory"]
    Order -->|requires PaymentProcessing| Payment["payment"]
    Order -->|provides Order API| Client["other modules"]
```

In the diagram, `order` is a consumer of `inventory` and `payment`, yet a provider of APIs to other modules. When reading a dependency diagram, trace each arrow from the consuming module to the providing module: the module at the tail of the arrow requires a contract exposed by the module at the head of the arrow.

## 6. Keeping contracts stable and limiting the API surface

A provided interface is a commitment between the providing module and consuming modules. If you change method signatures, data types, or business semantics of the contract, consuming modules may have to change too. Therefore, the public API should contain only capabilities that genuinely need to be shared.

Some useful design principles:

- **Expose contracts with business meaning.** `StockAvailability` expresses the ability to check stock; it is clearer than letting another module call a repository or data-query class directly.
- **Hide implementation details.** Repositories, internal entities, algorithms, and module-specific orchestration classes should remain in unexposed sub-packages.
- **Only create named interfaces when there is a clear consumer group or purpose.** Each named interface clarifies a portion of the API that other modules are allowed to use.
- **Restrict dependencies on the consumer side.** Use `allowedDependencies` to express valid relationships and consider the `module::named-interface` syntax when only one API group is needed.
- **Avoid circular dependencies.** If `order` needs `inventory` and `inventory` also directly needs `order`, review contract ownership or consider another communication mechanism such as business events.
- **Do not use internal types as cross-module contracts.** If another module needs a type, move that type into the published API or redesign the boundaries so contract ownership is clear.

Java may allow importing a `public` class from an internal package, but language-level accessibility does not mean Spring Modulith treats that type as a valid API. Design around module boundaries and let the tool verify violations.

## 7. Verifying dependency relationships

After organizing packages, you can use `ApplicationModules` to check the module model. A basic architectural test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks the architectural rules that Spring Modulith detects, including access to unexposed packages and dependencies incompatible with module configuration. If `order` references a class located in an internal package of `inventory`, or creates an unallowed dependency, the test can report the corresponding error.

When the test fails, check the following in order:

1. Does the referenced type truly need to be a cross-module contract?
2. Is that type located in the root package or an exposed named interface of the owning module?
3. Has the consuming module declared the appropriate dependency in `allowedDependencies`, if the project uses whitelisting?
4. Can the direct dependency be replaced with a smaller contract or a business event?

Do not fix errors by opening the entire module or putting every package into the API. First, identify the exact contract to be shared and expose the appropriate scope.

## 8. Common misconceptions

| Misconception | Correct Understanding |
|---|---|
| Provided interface and required interface are two mandatory Spring Modulith annotations | They are two architectural roles. Spring Modulith represents APIs via root packages/named interfaces and dependencies via the module model together with `allowedDependencies`. |
| The consuming module must own the Java interface it calls | In a typical relationship, the providing module can own the interface and the consuming module references it. A ports-and-adapters model may choose different ownership. |
| A `public` class in any package is a provided interface | An internal package does not automatically become an API just because a class has the `public` modifier. |
| `allowedDependencies` creates an API for the target module | This attribute restricts allowed dependencies on the consuming module side; the API is exposed on the providing module side. |
| Exposing one named interface makes all sub-packages public | Only the annotated package and types belonging to that named interface are exposed according to the corresponding configuration. |
| A module has one fixed role as provider or consumer | A module can provide an API to one module while using the API of another module. |

## 9. Checklist for designing provided and required interfaces

- [ ] Identify the module owning the business responsibility and the contract being provided.
- [ ] Place the API in the root package or expose a sub-package with `@NamedInterface`.
- [ ] Keep implementation classes and repositories in internal packages.
- [ ] Clearly identify which modules need to use the contract and for what purpose.
- [ ] Declare `allowedDependencies` in line with the project's dependency policy.
- [ ] Use `module::named-interface` when restricting a dependency to a specific named interface.
- [ ] Verify the model using `ApplicationModules.of(...).verify()`.
- [ ] Review circular dependencies and overly broad exposed contracts.

## 10. Conclusion

A provided interface describes the contract that an application module offers; a required interface describes the contract that another module needs to use. In Spring Modulith, the provider side is expressed via APIs in the root package or named interfaces, while the consumer side is expressed via detected dependencies and restricted using `@ApplicationModule(allowedDependencies = ...)`.

By clearly defining contract ownership, exposing only the necessary APIs, and verifying dependencies with `ApplicationModules.verify()`, each module can collaborate with others while preserving business boundaries and the ability to change its internal implementation.
