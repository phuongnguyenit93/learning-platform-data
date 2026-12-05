# Narrowing open modules step by step

`@ApplicationModule(type = Type.OPEN)` helps bring a legacy codebase into Spring Modulith without having to encapsulate every sub-package right away. However, an open module allows other modules to access many internal types and places those types into the unnamed interface. If kept in this state long-term, architectural boundaries become difficult to protect.

Therefore, treat `OPEN` as a transitional state. You can narrow the API scope in iterations: inventory existing accesses, identify contracts to preserve, group them into the base package or named interfaces, migrate each caller onto those contracts, then close the module and run architecture verification.

## 1. Understand the exact scope of an open module

Suppose the `inventory` module has the structure:

```text
com.example.shop.inventory
├── InventoryManagement.java
├── api
│   └── StockReservation.java
├── service
│   └── StockService.java
└── persistence
    ├── StockRepository.java
    └── StockEntity.java
```

When `inventory` is an open module:

- Types in the base package continue to belong to the default unnamed interface.
- Types in sub-packages are also placed into the unnamed interface, except for types or packages explicitly assigned to a named interface.
- Other modules can generally access internal types of `inventory`.
- `inventory` is excluded from the dependency cycle detection algorithm.

Declare the open module in `inventory/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.example.shop.inventory;
```

This explains why merely adding `@NamedInterface` or moving a few classes to the base package is not enough to finish the process. While the module remains `OPEN`, internal types not assigned to a dedicated named interface still reside in the unnamed interface and can continue to be used by callers.

## 2. First step: list cross-module accesses

Before changing packages, find the modules referencing sub-packages of `inventory`. Focus on imports and method signatures containing types from `inventory.internal`, `inventory.persistence`, `inventory.service`, or similar sub-packages.

You can use workspace-wide search or your IDE's Find Usages feature. The goal is to record the calling relationship, the type being used, and the business purpose of each usage.

Example inventory table:

| Caller | Type used from `inventory` | Purpose | Action plan |
|---|---|---|---|
| `orders` | `StockRepository` | Read stock directly | Replace with stock check API |
| `shipping` | `StockEntity` | Read quantity and warehouse | Return an appropriate business DTO |
| `reporting` | `StockService` | Retrieve reporting data | Create a clearly scoped reporting query API |
| `inventory` | `StockRepository` | Internal implementation | Keep inside the module |

Distinguish callers outside the module from internal code of `inventory` itself. The goal is to migrate cross-module dependencies; internal classes can continue calling internal repositories and services as before.

## 3. Classify types into API, SPI, and implementation

Not every type currently in use needs to be exposed. For each type in the list, determine its role:

- **Business API:** operations other modules need to request, such as checking stock or reserving items.
- **DTO/return value:** stable data that callers need to complete a use case.
- **SPI:** contracts owned by the module that it wants other modules to implement or provide, if there is a real need.
- **Implementation:** entities, repositories, adapters, internal services, and framework details; callers should not depend on them directly.

For example, `orders` needs to know whether a SKU has enough stock. It does not need to know which table stores stock or how the repository uses JPA. We can place the business contract in the base package:

```java
package com.example.shop.inventory;

public interface StockAvailability {

    boolean isAvailable(String sku, int quantity);
}
```

If the caller needs more data, return a stable, business-meaningful data type instead of exposing `StockEntity`:

```java
package com.example.shop.inventory;

public record StockPosition(
        String sku,
        int availableQuantity) {
}
```

The implementation remains inside the module:

```java
package com.example.shop.inventory.persistence;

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
        return repository.findAvailableQuantityBySku(sku)
                .orElse(0) >= quantity;
    }
}
```

The example illustrates contract boundaries. In a real project, return types and method names should reflect the use cases, stock policies, and business errors the module wants to expose.

## 4. Group contracts by named interface

If a module has multiple API groups, you do not need to put everything in the base package. Group related contracts into sub-packages and annotate them with `@NamedInterface`.

For example, the `inventory` module has an API group dedicated to reservation operations:

```text
com.example.shop.inventory
├── InventoryManagement.java
├── reservation
│   ├── package-info.java
│   ├── StockReservation.java
│   └── ReservationResult.java
└── internal
    ├── StockRepository.java
    └── DefaultStockReservation.java
```

Contents of `reservation/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("reservation")
package com.example.shop.inventory.reservation;
```

Callers can declare a dependency on that exact contract:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservation"
)
package com.example.shop.orders;
```

Named interfaces should contain only types that are genuine contracts. Do not put repositories, entities, or implementation services into them just to make tests pass. While the module remains `OPEN`, types not assigned to a dedicated named interface still sit in the unnamed interface; moving contract types into named interfaces helps clearly identify which API groups to keep and allows callers to restrict dependencies by interface name.

## 5. Migrate callers in small batches

After defining the API, migrate callers one by one instead of modifying everything at once. For each caller:

1. Replace internal type imports with public interfaces or DTOs.
2. Replace calls to internal repositories/services with the corresponding business methods.
3. Update the caller's dependency declaration to allow only the modules or named interfaces it needs.
4. Run unit tests and integration tests related to the caller's use cases.
5. Re-search for old imports to ensure the caller no longer depends on implementations.

For example, `orders` no longer injects `StockRepository` and only injects `StockAvailability`:

```java
package com.example.shop.orders.internal;

import com.example.shop.inventory.StockAvailability;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    private final StockAvailability stockAvailability;

    OrderService(StockAvailability stockAvailability) {
        this.stockAvailability = stockAvailability;
    }

    void validateOrder(String sku, int quantity) {
        if (!stockAvailability.isAvailable(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock available");
        }
    }
}
```

Once one batch of callers is migrated, you can move on to the next batch. This keeps each refactoring pass small in scope, easy to review, and easy to diagnose if tests fail.

## 6. Narrow the allow-list once callers have migrated

If a caller has not declared `allowedDependencies`, Spring Modulith does not apply an explicit allow-list to that caller. When you want tighter control, declare the specific modules and named interfaces the caller is allowed to use.

For example, `orders` only needs `inventory`'s reservation API:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservation"
)
package com.example.shop.orders;
```

If a caller needs both the base package API and all named interfaces of the target module, the dependency syntax differs; grant only the exact scope needed. Do not use `inventory` or a broader wildcard if the caller only needs `inventory::reservation`.

During the phase when the target module is still `OPEN`, remember that internal types not assigned to a dedicated named interface still belong to the unnamed interface. The caller's allow-list should be configured consistently to permit only the contracts the caller genuinely needs. `OPEN` does not replace the consuming module's allow-list.

## 7. Close the module and address remaining violations

Once callers have moved off internal implementations, remove `type = Type.OPEN` from `@ApplicationModule` or set the module back to `Type.CLOSED`:

```java
@org.springframework.modulith.ApplicationModule
package com.example.shop.inventory;
```

`CLOSED` is the default state, so the annotation can simply retain any other metadata if needed. After closing, the base package is the default API; sub-packages return to being internal except those exposed with `@NamedInterface`.

Run architecture verification:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

If the test reports a dependency on `inventory.persistence.StockRepository`, treat it as the remaining work list. Identify which caller still uses that type, expose an appropriate contract in the API, migrate the caller, and re-run the test. Do not reopen the module just to bypass a violation without understanding the cause.

## 8. Measure module narrowing progress

To tell whether a module is ready to be closed, you can track simple indicators:

| Indicator | Before migration | Target before closing |
|---|---|---|
| External callers importing implementation sub-packages | Many | None |
| Callers depending on internal entities/repositories | Yes | None |
| Public API with clear contracts | Incomplete | Sufficient for external use cases |
| Caller `allowedDependencies` | Broad or undeclared | Specifies only required modules/interfaces |
| `ApplicationModules.verify()` when module is closed | May fail | PASS |

You can record inventory results alongside pull requests or issues for each refactoring pass so the team knows which callers have migrated, which remain, and which APIs have stabilized. When no external callers use the implementation anymore, switching back to `CLOSED` becomes a verifiable change.

## 9. Things to avoid

- Do not open an entire module just because a few internal types are used across modules.
- Do not expose repositories or entities just to avoid updating callers.
- Do not create overly broad named interfaces containing both API and implementation.
- Do not skip `allowedDependencies` if the goal is to control dependency direction between modules.
- Do not treat a passing `verify()` while a module is still `OPEN` as proof that the module is well encapsulated; open modules are exempt from certain boundary checks and cycle detection.

A sound roadmap ends with a `CLOSED` module, a small and intentional API, callers depending on stable contracts, and architecture tests protecting boundaries. `OPEN` helps start the process; migrating callers and narrowing contracts is what produces a modular monolith maintainable over the long term.

Reference: [Open Application Modules in Spring Modulith Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.advanced.open) and [Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html).
