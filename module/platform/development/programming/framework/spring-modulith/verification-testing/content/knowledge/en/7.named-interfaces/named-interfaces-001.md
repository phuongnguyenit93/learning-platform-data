# How do named interfaces represent module APIs?

In Spring Modulith, a **named interface** is a group of types that an *application module* explicitly exposes so that other modules are allowed to use them. It helps describe precisely **what contract a module provides**, **where the contract lives**, and **which parts a consuming module is permitted to depend on**. As a result, architectural boundaries can be verified with `ApplicationModules.verify()` and integrated into testing/CI workflows.

This topic belongs to the **Named interfaces** section of the **SPRING_MODULITH_VERIFICATION_TESTING** track: developing skills in verifying the architectural boundaries of a Spring Modulith application with `ApplicationModules`, inter-module dependency rules, and regression tests. The word “interface” here means a **module's public interface**, not specifically the Java `interface` keyword, a user interface, or a REST API.

## 1. Why does a module need an explicit API?

A Spring Boot application structured as a modular monolith has multiple business modules running together in a single JVM process. By default convention, each direct subpackage of the package containing the `@SpringBootApplication` class can be recognized by Spring Modulith as an application module.

Suppose the main application class is in `com.acme.shop`, organized as follows:

```text
com.acme.shop
├── ShopApplication.java
├── order/                       ← application module: order
│   ├── OrderManagement.java     ← Default API (root package)
│   ├── spi/
│   │   ├── package-info.java
│   │   ├── OrderLookup.java
│   │   └── OrderSnapshot.java
│   └── internal/
│       ├── OrderLookupAdapter.java
│       └── OrderRepository.java
└── inventory/                   ← application module: inventory
    ├── package-info.java
    └── InventoryReservationService.java
```

For a **closed module** (the standard mode):

- `public` types in the **root package** `com.acme.shop.order` belong to the default API of the `order` module (also called the *unnamed interface*).
- Types in **subpackages** such as `order.internal` or `order.spi` are treated by default as internal to the module, even when declared `public` so internal packages can use them together.
- `public` is a **Java** access level; it does not state that a type is allowed to become a dependency of **another business module**. Spring Modulith adds an architectural rule on top of package structure.

Common issue: `inventory` needs an order lookup capability from `order`, but should not access `order.internal.OrderRepository`. Putting every public type into the root package for convenient reuse bloats the API. **Named interfaces allow exposing a dedicated group of APIs in a subpackage**, keeping the implementation internal.

## 2. What constitutes a named interface?

A named interface consists of three interrelated elements:

| Component | Role | Example |
| --- | --- | --- |
| **Providing module** | Owner of the API and its implementation | `order` |
| **Interface name** | Identifies a part of the API exposed by the module | `spi` |
| **Exposed types** | Classes, Java interfaces, records, enums, events, etc. belonging to the interface | `OrderLookup`, `OrderSnapshot` |

The full name another module uses to reference this interface in dependency declarations is **`order::spi`**: `order` is the module's logical name, `::` is the separator, and `spi` is the named interface name. `spi` usually stands for *Service Provider Interface*, though domain-oriented names such as `events`, `query`, or `integration` can also be used.

To expose the `order.spi` package, create `src/main/java/com/acme/shop/order/spi/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.order.spi;
```

The two types located in that package are the exposed contracts:

```java
// src/main/java/com/acme/shop/order/spi/OrderSnapshot.java
package com.acme.shop.order.spi;

public record OrderSnapshot(String orderId, String status) {}
```

```java
// src/main/java/com/acme/shop/order/spi/OrderLookup.java
package com.acme.shop.order.spi;

import java.util.Optional;

public interface OrderLookup {
    Optional<OrderSnapshot> findById(String orderId);
}
```

Note: `OrderSnapshot` also resides in the exposed package. If a public API returns or accepts a type that only exists in `order.internal`, consumers of the API could be pulled into a dependency the architecture intends to forbid. Therefore, **the API signature must also respect module boundaries**.

A Spring bean in `order.internal` can implement `OrderLookup`; that bean executes the business logic while other modules only need to see `OrderLookup` and `OrderSnapshot`. Annotating a package with `@NamedInterface` **does not automatically create beans, register endpoints, or generate implementations**. It is a declaration of the module's *architectural surface area*.

```mermaid
flowchart LR
    subgraph inventory[inventory module]
        Consumer[InventoryReservationService]
    end
    subgraph order[order module]
        Root[Default API: OrderManagement]
        SPI[Named interface spi: OrderLookup and OrderSnapshot]
        Impl[Internal: OrderLookupAdapter and OrderRepository]
        SPI -. internal implementation .-> Impl
    end
    Consumer -->|allowed dependency: order::spi| SPI
    Consumer -.->|not accessible| Impl
    Consumer -.->|restricted by allowedDependencies| Root
```

In this diagram, the **`order` module is the API owner**; `inventory` is the **API consumer** module. Even though both run in the same JVM, `inventory` should not know storage details or how `order` implements its business logic.

## 3. How do named interfaces and `allowedDependencies` work together?

`@NamedInterface` is placed on the **providing module** to select what is exposed. `@ApplicationModule(allowedDependencies = ...)` is placed on the **consuming module** to restrict which modules or named interfaces it is allowed to depend on.

For example, `inventory` is only allowed to rely on the lookup interface of `order`:

```java
// src/main/java/com/acme/shop/inventory/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::spi"
)
package com.acme.shop.inventory;
```

Using that API:

```java
// src/main/java/com/acme/shop/inventory/InventoryReservationService.java
package com.acme.shop.inventory;

import com.acme.shop.order.spi.OrderLookup;
import org.springframework.stereotype.Service;

@Service
public class InventoryReservationService {

    private final OrderLookup orders;

    public InventoryReservationService(OrderLookup orders) {
        this.orders = orders;
    }

    public boolean canReserveFor(String orderId) {
        return orders.findById(orderId)
                .map(order -> "CONFIRMED".equals(order.status()))
                .orElse(false);
    }
}
```

If `order` has a Spring bean implementing `OrderLookup`, Spring can inject that bean into `InventoryReservationService`. **The source code dependency targets the contract** `order.spi.OrderLookup` instead of the implementation class in `order.internal`.

Keep in mind the two layers of rules:

1. **Is it exposed?** A type in `order` must belong to the default API or a named interface for other modules to validly depend on it (for closed modules).
2. **Is the consuming module allowed to select that interface?** If `inventory` declares `allowedDependencies`, it may only use targets listed in the allowlist. This list does not make an unexposed internal type valid.

With `allowedDependencies = "order::spi"`, the following three references produce different results:

| Reference from `inventory` | Valid? | Reason |
| --- | --- | --- |
| `order.spi.OrderLookup` | **Yes** | Belongs to named interface `order::spi` and is allowed |
| `order.OrderManagement` | **No** | Belongs to `order`'s default API, but `inventory` only declared permission for `spi` |
| `order.internal.OrderRepository` | **No** | Belongs to internals; not exposed through the module API |

If `inventory` **does not declare** `allowedDependencies`, it still must obey the rule against accessing `order.internal`, but it can reference the **exposed** parts of other modules. Declaring `allowedDependencies` narrows that scope into an explicit, verifiable contract.

### Commonly confused dependency syntaxes

| Declaration on consuming module | Part of `order` API allowed |
| --- | --- |
| `"order"` | Only the **default** interface, i.e., the API in `order`'s root package |
| `"order::spi"` | Only the named interface `spi` |
| `"order::*"` | **All explicitly declared named interfaces** of `order`, **excluding** the default API in the root package |
| `"order::**"` | All **exposed** parts of `order`: both the default API **and** named interfaces |

For example, when `inventory` needs both the root API and `spi` without opening up every other named interface, you can write:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "order", "order::spi" }
)
package com.acme.shop.inventory;
```

You should not use `"order::**"` just to make a verification check pass: a broader allowed scope makes boundaries less useful. Conversely, `"order::spi"` does not automatically grant access to the root API; the `::` delimiter carries semantic meaning in the declaration.

> **Distinction:** `@NamedInterface` *defines the API a module provides* (provided interface). `allowedDependencies` *restricts the APIs another module consumes* (required dependency). The two declarations sit on opposite sides of the dependency relationship.

## 4. Verifying boundaries with `ApplicationModules`

Spring Modulith builds a module model from packages and annotations, then uses `verify()` to detect invalid references. Create a JUnit test for the whole application:

```java
// src/test/java/com/acme/shop/ModulithArchitectureTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the `@SpringBootApplication` class in the `com.acme.shop` package enclosing both modules. The test requires the appropriate Spring Modulith libraries on the classpath, such as the core/test artifacts in the project's Maven or Gradle configuration.

When executed, architectural verification checks key rules including:

- **No dependency cycles between modules** (module dependency cycles).
- **No direct references to internal types** of a closed module from another module.
- **No exceeding declared `allowedDependencies`**, if the consuming module sets this constraint.

Suppose someone modifies `InventoryReservationService` to add:

```java
// WRONG example: illustrates a dependency rejected by verification.
import com.acme.shop.order.internal.OrderRepository;
```

Assuming `OrderRepository` is declared `public` so the code still compiles, `ApplicationModules.verify()` still detects the cross-module access into the unexposed `internal` package. Similarly, using `order.OrderManagement` inside `inventory` violates the **specific constraint** `allowedDependencies = "order::spi"`, even though `OrderManagement` is `order`'s default API.

To fix the root cause, route the lookup requirement through the `OrderLookup` contract in `order.spi`, letting `order` decide how to fetch data from the repository. If another business requirement arises, add an appropriate operation to the exposed API or design interaction via events rather than widening access unconditionally.

This verification is **architectural analysis**, not a database connectivity test or a full Spring context startup executing business flows. That is why the `verify()` test should remain standalone, fast, and included in every quality check.

## 5. Relationship with `@ApplicationModuleTest`, events, and CI

Named interfaces define the **boundary of valid APIs**, while other test types verify the **behavior of those APIs**:

| Tool/test type | Primary question | Role with named interfaces |
| --- | --- | --- |
| `ApplicationModules.of(...).verify()` | Are there invalid cross-module dependencies or dependency cycles? | Checks structure, exposed APIs, and `allowedDependencies` |
| `@ApplicationModuleTest` | Does the module initialize/run properly in the desired test scope? | Tests Spring wiring and module behavior within the appropriate scope |
| Event/module interaction tests | When an event is published, do listeners react properly? | Verifies asynchronous communication contracts if modules use events |
| Database/integration tests | Do repositories, transactions, and adapters behave properly? | Adds assurance for the implementation behind the API |
| CI quality gate | Does a change break structure or behavior? | Runs architectural and relevant behavioral tests before accepting changes |

For example, `order` can expose an event type in the default API or a named interface such as `order::events`; other modules should only reference event types **that are exposed and permitted as dependencies**. The fact that Spring delivers an event successfully does not prove that the dependency structure between modules is valid. Conversely, a passing `verify()` check does not guarantee that event listeners handle logic properly, transactions behave correctly, or the database is available.

Therefore, a sensible quality gate runs architectural tests alongside behavioral tests in the testing pipeline. With Gradle, an illustrative command is `./gradlew test` (or `gradlew.bat test` on Windows), provided the architectural test is part of the executed test suite. When a violation occurs, the JUnit test fails and the CI job must fail; do not merely log a warning and continue.

## 6. Common misconceptions

**"If a class is `public`, any module can use it."** Java may allow the import, but Spring Modulith also verifies package APIs and dependency rules. A `public` class in `order.internal` remains an implementation detail of `order`.

**"Having `@NamedInterface` automatically lets other modules use all APIs of the providing module."** The annotation only exposes that interface's specific group of types. If the consuming module specifies `allowedDependencies`, it must also permit the corresponding interface; permission to use `order::spi` does not imply permission to use the root API or other named interfaces.

**"A named interface must be a Java `interface`."** Not required. A module interface can contain `interface`s, `record`s, classes, enums, or event types. What matters is that the exposed contract is stable, necessary, and does not leak internal types.

**"Creating an `spi` package is enough."** Package naming is just a convention; in a closed module, the `spi` subpackage only becomes an exposed API when there is a corresponding named interface declaration (or equivalent architectural configuration mechanism).

**"Named interfaces block calls at runtime."** This is an architectural constraint verified from source/bytecode, not a security sandbox, the Java Platform Module System, or a mechanism that blocks reflection at runtime. Include `verify()` in tests/CI to catch violations early.

**"Switching a module to `OPEN` solves API design."** Open modules allow broader access to internals and are useful when migrating legacy systems incrementally; they do not replace defining clear contracts for a long-lived modular monolith.

## 7. Self-verification exercise

Keep the `order`–`inventory` structure from the example and perform these steps in order:

1. **Expose the API:** create `order.spi/package-info.java`, `OrderLookup`, and `OrderSnapshot`. Verify that `order.internal` is not annotated with `@NamedInterface`.
2. **Restrict dependencies:** place `@ApplicationModule(allowedDependencies = "order::spi")` on the `inventory` package. Use `OrderLookup` in `inventory`'s service.
3. **Establish a baseline:** run `ModulithArchitectureTest`. Assuming other modules in the application have no violations, the architectural check should pass.
4. **Intentionally introduce a violation:** replace a reference with `order.internal.OrderRepository` (assuming the type is declared public). Re-run the test and explain why the dependency is rejected even though Java compiles it.
5. **Compare the two violation types:** try depending on `order.OrderManagement` while still only allowing `order::spi`. This is an *allowed dependency* error, distinct from the *internal* access error in the previous step.
6. **Fix and lock against regression:** remove invalid references, use the `OrderLookup` contract, re-run the test, and ensure CI runs this same test on future changes.

To self-evaluate, make sure you can explain three statements: **(a)** `order.spi.OrderLookup` is allowed because it is exposed and permitted by `inventory`; **(b)** `order.OrderManagement` is exposed but not yet permitted by `inventory` under the `order::spi` configuration; **(c)** `order.internal.OrderRepository` does not belong to the closed module's exposed API, so adding the module name to `allowedDependencies` does not fix the root cause.

## 8. Takeaways

**A named interface is a named part of an API owned and exposed by a module for other modules.** The root package is the default API, while subpackages intended to be exposed separately can declare `@NamedInterface`. Consuming modules select the exact API parts they need via `allowedDependencies` using the `module::interface` syntax. Afterwards, `ApplicationModules.verify()` enforces this commitment against source code changes; additional module, event, and database tests confirm behavior behind the contract.

### References

- [Spring Modulith Reference — Fundamentals, Named Interfaces section](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
