# What Does a Dependency from Module A to Module B Mean?

In **Spring Modulith**, a Spring Boot application can be organized into multiple *application modules* running within a single process. Modules have distinct responsibilities and communicate through published entry points. Therefore, the question "module A depends on module B" is a question about **architectural boundaries and source-code usage direction**; it does not mean A and B have to be two separate microservices or two separate JAR files.

This lesson belongs to the **`SPRING_MODULITH_VERIFICATION_TESTING`** scope: learning how to use `ApplicationModules`, dependency rules, and tests to detect boundary crossings between modules before those changes cause regressions. The focus of this **Dependency rules** section is understanding the exact meaning of a dependency edge so you can accurately interpret architectural verification results.

## 1. What Does a Dependency Edge A → B Express?

**A → B** means **code in A references or uses a type belonging to B**. A is the consumer (*dependent*), and B is the provider (*dependency*). For example, A declares a field with a type from B, receives a B object via its constructor, calls a method on B's API, or uses an event type defined by B.

```mermaid
flowchart LR
    A[Module A<br/>Consumer] -->|references type/API| B[Module B<br/>Provider]
```

In a sales application, if `orders.OrderService` uses `inventory.StockChecker` to check stock availability, the dependency direction is **`orders → inventory`**. Do not read it backward as `inventory → orders` just because the check result is returned to `orders`.

Several important consequences follow:

- **It is a directed relationship**: A depending on B does not implicitly mean B depends on A.
- **It is a code/architectural relationship**: Spring Modulith analyzes references between Java types to determine relationships. The mere fact that two modules coexist in one `ApplicationContext` is not enough to conclude they depend on each other.
- **A valid dependency does not mean arbitrary coupling**: A may be allowed to use B's public API without being allowed to reach into B's internal implementation.
- **Dependencies propagate impact**: changes to B's public contract may force updates in A; this is why controlling the number and direction of dependencies matters.

Do not confuse this relationship with an HTTP call, a row in a database table, or bean startup order. Those activities may create operational coupling, but they do not always create a Java type dependency edge visible to the architectural verifier.

## 2. How Does Spring Modulith Determine the Boundaries of A and B?

With the default layout, each direct sub-package beneath the Spring Boot application's root package is an application module. For example:

```text
com.example.shop
├── ShopApplication.java
├── orders                          ← orders module (A)
│   ├── OrderService.java           ← orders API/root package
│   └── internal
│       └── OrderRepository.java    ← orders internal implementation
└── inventory                       ← inventory module (B)
    ├── StockChecker.java           ← inventory API/root package
    └── internal
        └── JpaStockChecker.java    ← inventory internal implementation
```

Here, `orders` and `inventory` are two sibling modules. `orders.internal` belongs **inside** the `orders` module; it does not automatically become another sibling module under default detection. Spring Modulith allows customizing how modules are identified, so conclusions about a specific structure should always be based on the project's module detection configuration.

For a closed module (*closed module*, the typical setup), types directly inside the module's **root package** form its default API; types in sub-packages, such as `inventory.internal`, belong to its internals. Declaring an internal class `public` in Java **does not automatically make it part of the module's API**. Additional packages can be exposed via *named interfaces*, but they must be explicitly declared.

## 3. Example: `orders` Validly Depends on `inventory`

The `inventory` module exposes a contract in its root package:

```java
// com/example/shop/inventory/StockChecker.java
package com.example.shop.inventory;

public interface StockChecker {
    boolean inStock(String sku, int quantity);
}
```

The `orders` module only uses that contract:

```java
// com/example/shop/orders/OrderService.java
package com.example.shop.orders;

import com.example.shop.inventory.StockChecker;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final StockChecker stockChecker;

    public OrderService(StockChecker stockChecker) {
        this.stockChecker = stockChecker;
    }

    public void placeOrder(String sku, int quantity) {
        if (!stockChecker.inStock(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }

        // Continue the order creation process.
    }
}
```

A bean in `inventory.internal` can implement `StockChecker` and be injected by Spring into `OrderService`. `orders` does not need to know the implementation class name, repository, or storage mechanism. The fact that `OrderService` references `StockChecker` alone is enough to establish the **`orders → inventory`** edge.

If you want to explicitly state the policy for the `orders` module, you can create a `package-info.java` in that package:

```java
// com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.orders;
```

This declaration means `orders` is only allowed to depend on the `inventory` application module within the API scope it exposes (aside from configured exceptions such as shared modules). It does **not** allow `orders` to access any class inside `inventory.internal`. If `orders` starts referencing the `payments` module, the `allowedDependencies` rule will report a violation.

> **Note:** `allowedDependencies` describes **permitted dependencies**, and does not generate a dependency edge by itself. Only when code in `orders` actually uses a type from `inventory` does the `orders → inventory` edge appear in the actual dependency graph.

## 4. Three Common Violation Patterns

| Scenario | Verdict | Why? |
| --- | --- | --- |
| `orders` uses `inventory.StockChecker` | Valid under the example configuration | Accesses the API in the root package of an allowed module |
| `orders` imports `inventory.internal.JpaStockChecker` | API boundary violation | Reaches directly into another module's internals, even if the class is `public` |
| `orders` uses `payments.PaymentService` when only `allowedDependencies = "inventory"` is declared | Allowed-dependencies violation | `payments` is outside the set of modules `orders` is allowed to reference |
| `inventory` uses a type from `orders` while `orders → inventory` already exists | Creates a cycle `orders ↔ inventory` | The default rule requires the dependency graph between application modules to be acyclic |

### 4.1. Piercing Module B's Internals

Suppose B has `inventory.internal.JpaStockChecker`. If A injects this class directly instead of `inventory.StockChecker`, A becomes tightly coupled to B's implementation details. When B changes its persistence technology, A may also have to change. The fix is to place the **shared contract** into B's API, keep the implementation in the internal package, and inject only by the contract.

### 4.2. Overly Broad Declarations or Missing Dependency Policies

If a module has too many references to other modules, a small change can affect many places. `@ApplicationModule(allowedDependencies = ...)` turns the intended design into a verifiable rule. Declaring it on every module is not mandatory; without this list, Spring Modulith still checks for cycles and internal access according to the active rules.

### 4.3. Cyclic Dependencies

```mermaid
flowchart LR
    O[orders] --> I[inventory]
    I --> O
```

A dependency cycle makes both modules hard to change and test independently. If a business flow appears to force both to call each other, consider shifting responsibilities, extracting an intentional shared contract, or publishing events from the owning module so the other can react. Do not merely rename packages to hide a real dependency cycle.

## 5. How Is Dependency Direction Calculated When Using Events?

The direction of business event publication and the direction of referencing the **event type** can differ. Suppose `orders` defines a public `OrderPlaced` type and publishes an event, and the `notifications` module listens for it:

```mermaid
flowchart LR
    O[orders] -->|publishes OrderPlaced| N[notifications]
```

The diagram above represents the **event processing flow**. If the listener in `notifications` imports `orders.OrderPlaced`, the **source-code dependency** graph instead contains the edge `notifications → orders`: `notifications` needs to know the event contract owned by `orders`, while `orders` does not need to reference `notifications`.

This is usually a sound coupling direction: the publishing module does not have to know who will consume the event. However, **using events does not automatically eliminate all architectural dependencies**. If `orders` also calls `notifications`'s API directly, the two opposing edges can form a cycle. When designing events, clearly identify which module owns the event type, the type's public package, and the dependency relationship introduced by subscribers.

## 6. Verifying Boundaries with `ApplicationModules`

Spring Modulith lets you build the module model and check rules with a JUnit test:

```java
import com.example.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Calling `verify()` checks the default architectural constraints, including:

1. The dependency graph between application modules has no cycles.
2. Other modules only access types published via the target module's API; for closed modules, internal packages are not accessed.
3. If a module declares `allowedDependencies`, all cross-module references must adhere to that list.

When a violation exists, verification fails and the test can fail the CI pipeline. This is a useful **quality gate**: developers get immediate feedback when adding an import or reference that breaks the architecture, before merging.

`@ApplicationModuleTest` serves a complementary purpose: bootstrapping a module-scoped Spring context for behavioral and integration testing. `STANDALONE` mode runs only the current module; `DIRECT_DEPENDENCIES` adds the modules it directly depends on; `ALL_DEPENDENCIES` adds the entire dependency tree. These tests help catch bean wiring, database, or event issues at the appropriate scope, but they **do not replace** static verification via `ApplicationModules.verify()`.

Similarly, verifying Java type dependencies is not enough to prove every runtime interaction is valid: cross-table database queries, topic names in strings, reflection, or network calls may require additional integration tests and dedicated design rules.

## 7. Named Interface: Allowing Access to a Subset of B's API

Not every API that needs to be exposed belongs in the root package. If `inventory` has an `inventory.spi` package containing contracts for other modules, it can be exposed as a *named interface*:

```java
// com/example/shop/inventory/spi/package-info.java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.inventory.spi;
```

Then the `orders` module can be permitted to use only that subset of the contract:

```java
// com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.example.shop.orders;
```

For the configuration above to be valid, the types `orders` needs must reside in `inventory.spi`. The `inventory::spi` rule is narrower than permitting all APIs exposed by `inventory`; it does not implicitly allow `orders` to use types in the `inventory` root package. This is how you specify **exactly which part of B that A is allowed to know about**.

## 8. Self-Check on Reading a Dependency Graph

Given three modules `orders`, `inventory`, and `notifications`:

```mermaid
flowchart LR
    O[orders] --> I[inventory]
    N[notifications] --> O
```

Try answering before reading the answers:

1. If `inventory`'s public API changes, which module is directly at risk of needing modifications?
2. If `orders` adds an import to `notifications.NotificationSender`, what problem arises in the graph?
3. If `notifications` only receives events of type `orders.OrderPlaced`, why does `orders` not necessarily depend on `notifications`?

**Answers:** (1) `orders` directly depends on `inventory`; (2) it creates the edge `orders → notifications` while `notifications → orders` already exists, resulting in a cycle; (3) `notifications` is the one referencing the event type, whereas the publisher `orders` does not need to know about concrete listeners.

Whenever you encounter a new dependency relationship, ask three questions: **Who is using whose type? Does that type belong to a permitted API or to internals? Does the new edge violate the allowed list or create a cycle?** Being able to answer these three questions is the foundation for using Spring Modulith to verify architecture, build module tests, and set up effective quality gates in CI.

## References

- [Spring Modulith — Fundamentals (module, API, allowed dependencies, named interfaces)](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
