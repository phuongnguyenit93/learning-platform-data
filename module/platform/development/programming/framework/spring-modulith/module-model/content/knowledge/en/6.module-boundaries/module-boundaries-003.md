# Direct Access to Internal Packages Is Considered a Violation

In Spring Modulith, an application module has a clearly defined API surface. Other modules are allowed to use that API, while internal implementation packages must remain encapsulated. Therefore, when code in the `orders` module directly references a class located in an internal package of `inventory`, Spring Modulith considers that a module boundary violation, even if that class is declared `public` and the Java compiler compiles it successfully.

Within the scope of **SPRING_MODULITH_MODULE_MODEL**, this rule helps protect the public API and reduce coupling to implementation details across packages in a Spring Boot application. `ApplicationModules.verify()` can check such dependencies so the team catches violations right inside the architectural test suite.

## 1. Which packages are API and which are internal?

According to Spring Modulith's default convention, an application module has a root package and sub-packages. The root package forms the module's default API. Other sub-packages are considered internal unless explicitly exposed via a named interface.

For example:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   └── internal
│       └── OrderPolicy.java
└── inventory
    ├── InventoryOperations.java       // Default API
    └── internal
        ├── InventoryRepository.java
        └── ReservationPolicy.java
```

In this structure:

- `com.acme.shop.orders` is the root package and default API of the `orders` module.
- `com.acme.shop.inventory` is the root package and default API of the `inventory` module.
- `com.acme.shop.inventory.internal` is the internal implementation package of `inventory`.
- `orders` can use public types in `inventory`'s API, but must not depend directly on types in `inventory.internal`.

The package name `internal` is a human-readable naming convention. Spring Modulith's rule is not based solely on the word `internal`: any sub-package not exposed via a named interface is internal under the default model. Hence, a package named `repository`, `persistence`, or `implementation` is also internal if not explicitly exposed.

## 2. Why is direct access considered a violation?

Suppose `InventoryRepository` is declared `public`:

```java
package com.acme.shop.inventory.internal;

public class InventoryRepository {

    public boolean hasAvailableStock(String sku) {
        // Query inventory stock data
        return true;
    }
}
```

A class in `orders` can directly import this class:

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.internal.InventoryRepository;

public class OrderManagement {

    private final InventoryRepository inventoryRepository;

    public OrderManagement(InventoryRepository inventoryRepository) {
        this.inventoryRepository = inventoryRepository;
    }

    public void placeOrder(String sku) {
        if (!inventoryRepository.hasAvailableStock(sku)) {
            throw new IllegalStateException("Insufficient stock");
        }
    }
}
```

Java may allow this code to compile if the class and constructor have sufficient visibility. However, from an architectural standpoint, `orders` now depends on how `inventory` stores and queries data. When the team changes `InventoryRepository`, switches the persistence framework, or alters how stock is calculated, the `orders` module may have to change along with it.

It is important to distinguish between two kinds of control:

| Mechanism | Question answered |
|---|---|
| Java access modifiers (`public`, `protected`, package-private, `private`) | Is the source code allowed to reference a type or member under Java's access rules? |
| Spring Modulith application module boundaries | Is the current module allowed to depend on the other module's package and type? |

`public` only concerns accessibility at the Java language level. It does not automatically turn a class in an internal package into a public API of the application module.

## 3. How does Spring Modulith detect violations?

Spring Modulith discovers application modules from the application package and builds a model of their APIs and inter-module dependencies. When a module references a type belonging to an internal package of another module, that dependency crosses the permitted API boundary and becomes a violation.

Dependencies can take many forms, such as:

- Importing and using an internal class as a field or constructor parameter.
- Calling a method or accessing a member of an internal type.
- Using an internal type in a return type, parameter, generic, or inheritance relationship.
- Placing an internal type in an annotation or another declaration that creates a static dependency.

You can include the check in your test suite:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

If `orders` depends directly on `inventory.internal`, `verify()` will report a module structure violation. This ensures architectural rules are enforced automatically every time tests run rather than remaining only in documentation or relying on developers to remember conventions.

This check is a static architectural check against the model and detected dependencies. It does not mean the Java compiler automatically rejects every internal import. Without running architectural verification during development or CI, code may still compile and package even though it has broken the intended boundaries.

## 4. How to fix it: depend on the module's public API

Instead of using the internal repository, `inventory` should provide a business contract in its root package:

```java
package com.acme.shop.inventory;

public interface InventoryOperations {

    boolean hasAvailableStock(String sku);
}
```

Keep the implementation inside the module:

```java
package com.acme.shop.inventory.internal;

import org.springframework.stereotype.Service;

@Service
class InventoryOperationsImpl implements InventoryOperations {

    private final InventoryRepository repository;

    InventoryOperationsImpl(InventoryRepository repository) {
        this.repository = repository;
    }

    @Override
    public boolean hasAvailableStock(String sku) {
        return repository.hasAvailableStock(sku);
    }
}
```

`orders` only depends on the public contract:

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.InventoryOperations;

public class OrderManagement {

    private final InventoryOperations inventory;

    public OrderManagement(InventoryOperations inventory) {
        this.inventory = inventory;
    }

    public void placeOrder(String sku) {
        if (!inventory.hasAvailableStock(sku)) {
            throw new IllegalStateException("Insufficient stock");
        }
    }
}
```

Now `orders` knows the business operation needed to check stock, without knowing which repository, SQL, or storage mechanism `inventory` uses. The `inventory` module can change its internal implementation as long as it preserves a compatible public contract.

## 5. Exposing a package via a Named Interface when needed

Not every API needs to live in the root package. If you want to group a set of public types into a sub-package, you can declare a named interface.

For example, the `inventory` structure:

```text
inventory
├── internal
│   └── InventoryRepository.java
└── api
    ├── package-info.java
    └── InventoryOperations.java
```

Annotate the `api` package in `inventory/api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.inventory.api;
```

The `orders` module declares allowed dependencies in `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.acme.shop.orders;
```

Then, `orders` uses the public type from the `inventory.api` package:

```java
import com.acme.shop.inventory.api.InventoryOperations;
```

A named interface adds the `api` package to `inventory`'s public surface. The `allowedDependencies` rule restricts `orders` to using that named interface. The `inventory.internal` package remains encapsulated, and direct access to it is still a violation.

Expose only the types that other modules genuinely need. Do not mark every sub-package as a named interface, because doing so makes the boundary between API and implementation details meaningless.

## 6. When to use an API vs. when to use events?

Direct calls through a public API are suitable when the calling module needs a result to make an immediate decision. For example, `orders` asks `inventory` whether stock can be reserved and needs an immediate answer during the order placement workflow.

Business events are suitable when a module broadcasts that something has occurred and does not need to invoke each consumer directly. For example, after an order is confirmed, `orders` publishes `OrderConfirmed` for the notification or analytics module to handle independently.

Do not use events merely to bypass a package violation. If the business flow requires a synchronous result, design a public API with a clear contract. If the business logic truly suits event-driven processing, also define requirements around transactions, retries, deduplication, and consistency.

## 7. Process for finding and fixing violating dependencies

When `ApplicationModules.verify()` reports internal package access, you can handle it in the following order:

1. **Identify the module owning the accessed type.** Check the class's full package name in the violation message.
2. **Confirm whether that package is an API.** Check whether it belongs to the root package or an exposed named interface.
3. **Locate where the dependency is created.** Check imports, fields, constructors, method signatures, generics, annotations, and inheritance relationships.
4. **Determine the actual business need.** Does the calling module need a business operation, read data, or an event notification?
5. **Move the contract into the public API.** Create or adjust a facade/service contract in the root package or an appropriate named interface.
6. **Keep implementation details internal.** Move repositories and policies to internal packages, allowing only classes in the owning module to use them.
7. **Re-run architectural verification and business tests.** Confirm the violating dependency is gone and application behavior remains correct.

A good refactoring usually shifts dependencies toward a stable business contract. If the new API simply wraps every repository method verbatim, the team may have just exposed persistence details under a different name; design the contract around the consumer's needs.

## 8. Common misconceptions

- **“If a class is public, any module can use it.”** Language-level access permitted by Java does not equate to a valid dependency under Spring Modulith boundaries.
- **“Only packages named internal are internal.”** By convention, any unexposed sub-package is internal regardless of its name.
- **“Renaming the package fixes the violation.”** The violation comes from a dependency crossing the module API, not merely from the word `internal` in the name.
- **“Disabling the check solves the problem.”** Skipping verification only hides the dependency; it does not make boundaries right or reduce coupling.
- **“Putting the repository in a Named Interface is enough.”** That exposes persistence details. Generally, you should expose a business contract and keep the repository internal.
- **“All cross-module communication should use events.”** Choose between APIs and events based on business requirements for results, processing timing, and consistency.

## Conclusion

Direct access to another module's internal package is a violation because it creates a dependency on implementation details outside the exposed API. Java's `public` modifier does not alter this architectural rule. Place the required operations in the root package or a `Named Interface`, declare allowed dependencies when needed, and use `ApplicationModules.verify()` to protect boundaries between modules in a modular monolith.
