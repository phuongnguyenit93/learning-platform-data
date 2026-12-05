# Dependencies via Parameter, Field, and Return Types

When verifying architecture with **Spring Modulith**, you cannot only look for places where module A calls methods on module B. **Simply declaring a type belonging to B in a parameter, field, or return type causes A to form a source-code dependency on B.** That dependency exists even if the method never runs, even if the field is `private`, or even if bean injection is handled automatically by Spring.

This lesson belongs to the **Dependency rules** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. The goal of this learning module is to build the skill of using `ApplicationModules` to verify architectural boundaries, combined with `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent invalid dependencies and regressions. In this lesson, we focus on accurately identifying three sources of dependencies through *Java types* and how they affect `ApplicationModules.verify()` results.

## 1. First, Understand the Dependency Direction Correctly

Suppose an application has two application modules:

- `orders`: manages order placement, referred to as **module A**.
- `inventory`: provides stock lookup capabilities, referred to as **module B**.

If a class in `orders` references `inventory.StockLookup`, the dependency direction is **`orders → inventory`**: A's code needs to know about a type defined by B.

```mermaid
flowchart LR
    A[orders / module A] -->|references StockLookup type| B[inventory / module B]
```

This is the **static dependency direction of the Java code**, not necessarily the runtime data flow through the system. For instance, B returns a result to A during execution, but that does not turn the edge into `inventory → orders`. A reference to standard library types such as `String`, `List`, or `Instant` also does not by itself create an edge between two *application modules* in the application.

With Spring Modulith's default module detection, direct sub-packages beneath the application's root package are the modules. For example:

```text
com.example.store
├── StoreApplication.java
├── orders
│   ├── OrderPreviewService.java
│   └── OrderPreview.java
└── inventory
    ├── StockLookup.java
    ├── StockStatus.java
    └── internal
        └── JpaStockLookup.java
```

`inventory` is a module, while `inventory.internal` is an internal package within that module. Under the standard closed-module model, types in the `inventory` root package belong to the default API that other modules may use; types in `inventory.internal` must not be accessed arbitrarily across boundaries even if declared `public` in Java.

## 2. Three Declaration Sites That Can Create an A → B Edge

Look at the table assuming all code resides in the `orders` module, while `StockLookup` and `StockStatus` are declared in the `inventory` module:

| Site | Declaration in A | Why does it create `orders → inventory`? |
| --- | --- | --- |
| **Field** | `private StockLookup stockLookup;` | The type of object state is defined by B |
| **Constructor parameter** | `OrderService(StockLookup lookup)` | The initialization signature must know B's type |
| **Method parameter** | `void assess(StockStatus status)` | The method input uses a type from B |
| **Return type** | `StockStatus inspect(String sku)` | The output in the method signature uses a type from B |

A type may appear in **multiple sites simultaneously**, but that does not create multiple different dependency directions: at the module level, the conclusion is still that A depends on B. These references are determined from Java type structure; no business path needs to execute for them to exist.

### 2.1. Dependency via a Field

```java
package com.example.store.orders;

import com.example.store.inventory.StockLookup;

class OrderService {
    private StockLookup stockLookup;
}
```

Right at the line `private StockLookup stockLookup;`, `OrderService` already knows about `inventory`'s `StockLookup`. `private` only restricts where the field can be read in Java; **it does not eliminate the architectural dependency**. Even before any method on `stockLookup` is called, the `orders → inventory` edge already exists.

This also holds for a `static` field, a `final` field, or an array-typed field like `StockStatus[]`, because the declaration still references a type belonging to B.

### 2.2. Dependency via Parameter Types

```java
package com.example.store.orders;

import com.example.store.inventory.StockLookup;
import com.example.store.inventory.StockStatus;

class OrderService {
    OrderService(StockLookup lookup) {         // Constructor parameter
        // lookup may not be called here yet.
    }

    void evaluate(StockStatus status) {       // Method parameter
        // status may not be used yet.
    }
}
```

Both signatures pull B's types into A. **Constructor dependency injection** is a good design practice when A uses B's public contract, but Spring injection **does not remove the static dependency edge**: A still names B's type.

For method parameters, the boundary is also reflected in the input contract. If `evaluate(StockStatus status)` is made public for multiple modules to call, callers may also need to know the `StockStatus` type. That is a form of coupling propagation to consider when designing APIs.

### 2.3. Dependency via Return Types

```java
package com.example.store.orders;

import com.example.store.inventory.StockStatus;

class OrderService {
    StockStatus previewRawStock(String sku) {
        throw new UnsupportedOperationException("Method signature example");
    }
}
```

`StockStatus` before the method name alone creates a reference from `orders` to `inventory`. The fact that the method always throws an exception in the example does not affect the type relationship: **the compiler still needs to know `StockStatus`**.

If the method is `public`, type B also becomes part of the API surface exposed by A. The practical impact can extend beyond A: a module C wanting to work with the return value may also have to import a type owned by B.

## 3. End-to-End Example: One Business Feature with All Three Forms

The `inventory` module exposes two types in its root package:

```java
// inventory/StockStatus.java
package com.example.store.inventory;

public record StockStatus(String sku, int availableQuantity) {}
```

```java
// inventory/StockLookup.java
package com.example.store.inventory;

public interface StockLookup {
    StockStatus findBySku(String sku);
}
```

The `orders` module defines its own business result type:

```java
// orders/OrderPreview.java
package com.example.store.orders;

public record OrderPreview(String sku, int requestedQuantity,
                           boolean sufficientStock) {}
```

Then `orders` uses `inventory`'s API:

```java
// orders/OrderPreviewService.java
package com.example.store.orders;

import com.example.store.inventory.StockLookup;
import com.example.store.inventory.StockStatus;
import org.springframework.stereotype.Service;

@Service
public class OrderPreviewService {
    private final StockLookup stockLookup;               // [1] Field type

    public OrderPreviewService(StockLookup stockLookup) { // [2] Constructor parameter
        this.stockLookup = stockLookup;
    }

    public OrderPreview preview(String sku, int quantity) {
        StockStatus stock = stockLookup.findBySku(sku);
        return toPreview(stock, quantity);
    }

    private OrderPreview toPreview(StockStatus stock, int quantity) { // [3] Parameter
        return new OrderPreview(
                stock.sku(), quantity,
                stock.availableQuantity() >= quantity
        );
    }

    public StockStatus inspectStock(String sku) {        // [4] Return type
        return stockLookup.findBySku(sku);
    }
}
```

Each site marked `[1]` through `[4]` uses a type owned by `inventory`. As long as even one of those sites exists, the dependency graph contains the `orders → inventory` edge. At `[3]`, even though `toPreview` is `private`, the method still references type B. At `[4]`, `inspectStock()` also **exposes the `StockStatus` type on `orders`'s public API**.

The `preview()` method demonstrates another option: A converts B's data into `OrderPreview`, a type owned by A, before returning. This spares modules calling `orders`'s API from having to depend on `inventory`'s `StockStatus` structure. However, because `orders` still uses `StockLookup` and `StockStatus` internally, **the `orders → inventory` edge still exists**. Cleaner API design does not mean all internal dependencies have been removed.

## 4. Types Nested in Collections and Generic Types

References to B do not always appear directly at the top level of a signature. For example:

```java
import com.example.store.inventory.StockStatus;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.CompletionStage;

// Declarations inside a class belonging to the orders module.
private List<StockStatus> statuses;

public Optional<StockStatus> findStock(String sku);

public void receive(List<StockStatus> updates);

public CompletionStage<StockStatus> fetchAsync(String sku);
```

`List`, `Optional`, and `CompletionStage` are library types, but **the generic type argument `StockStatus` is still a type named in the Java contract**. In design terms, A depends on B's type; generics are not a mechanism for hiding module boundaries.

The lines above are **standalone signature snippets for analysis**, not a complete Java file meant to compile as-is. When checking a specific project, use the project's actual Spring Modulith/ArchUnit version to confirm how the tool collects every form of bytecode or generic reference. What matters in code review is inspecting the types inside `<...>`, not only the outer wrapper type.

## 5. When a Dependency Becomes a Boundary Violation

Detecting A → B is **not enough to conclude an error**. You must also check **whether A is allowed to depend on B** and **whether the type A uses belongs to the API exposed by B**.

### 5.1. Using a Type in B's Internal Package

Suppose `inventory.internal.StockEntity` is solely for persistence. The following code is placed in `orders`:

```java
package com.example.store.orders;

import com.example.store.inventory.internal.StockEntity;

class OrderService {
    private StockEntity stock;                  // Cross-boundary field

    void reserve(StockEntity stock) {           // Cross-boundary parameter
        this.stock = stock;
    }

    StockEntity currentStock() {                // Cross-boundary return type
        return stock;
    }
}
```

If `inventory` is a closed module and the `internal` package is not exposed, **all three declarations** pull B's implementation into A. Even though `StockEntity` is marked `public`, Java allows it to compile under many classpath configurations, yet Spring Modulith's architectural rules may reject that usage.

The fix is to place the **truly shareable contract** in `inventory`'s API (for example, `StockLookup` and `StockStatus` in the root package) and let `inventory.internal` handle the entity itself. Do not move the entire internal entity to the API just to pass verification: doing so renders B's boundary meaningless.

### 5.2. Using a Module Not in the Allowed List

The `orders` module can declare its dependency policy in its root package:

```java
// com/example/store/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.store.orders;
```

In this example, `orders` is allowed to use the default API of `inventory`. If you add a field `private PaymentGateway paymentGateway;` where `PaymentGateway` belongs to the `payments` module, or add a parameter/return type belonging to `payments`, then **`orders → payments`** can violate `allowedDependencies` even if no method call is ever executed.

For a *named interface* of B, you can specify the exact permitted API subset using the `inventory::interfaceName` syntax in `allowedDependencies`, provided B has exposed that named interface with `@NamedInterface`. **The allowed-dependencies list only restricts which edges are valid**; declaring `allowedDependencies = "inventory"` does not by itself create a dependency if `orders` code does not yet use any type from `inventory`.

### 5.3. Dependency Cycles Can Appear Right in Signatures

Suppose `orders` declares a `StockLookup` field belonging to `inventory`, creating `orders → inventory`. If `inventory` later adds a method:

```java
// In package inventory
public void acknowledge(com.example.store.orders.OrderPreview preview) {
    // No method on orders needs to be called yet.
}
```

Because `OrderPreview` belongs to `orders`, this signature adds the edge `inventory → orders`. The graph becomes a dependency cycle:

```mermaid
flowchart LR
    O[orders] -->|field StockLookup| I[inventory]
    I -->|parameter OrderPreview| O
```

The fact that both sides only use data types does not make the dependency cycle disappear. Consider who owns the contract and which side genuinely needs to know about the other, or change how the modules collaborate to avoid bidirectional references.

## 6. Distinguishing Source-Code Dependencies from Bean Injection and Runtime Execution

The following three questions have different meanings:

| Question | Example | Appropriate verification |
| --- | --- | --- |
| Does a type dependency edge A → B exist? | A's constructor takes `StockLookup` from B | Module structure analysis with `ApplicationModules` |
| Does that edge respect boundaries? | A may only use B's API, not `B.internal` | `ApplicationModules.verify()` |
| Does runtime create all required beans and behave properly? | Does Spring have a bean implementing `StockLookup`, and is the stock result accurate? | `@ApplicationModuleTest`, integration and business tests |

For example, A taking `StockLookup` in its constructor may be **architecturally valid** yet still **fail at startup** if Spring cannot find an implementing bean. Conversely, Spring can successfully inject an internal class of B under a standard classpath setup while Spring Modulith's boundary rules still report a violation.

When using events, also read the direction accurately: if `notifications` has a listener parameter of type `orders.OrderPlaced`, then `notifications → orders` is the type dependency, even though **the runtime event flow** goes from the publisher in `orders` to the receiver in `notifications`. Do not infer dependency direction solely from runtime message flow.

## 7. Putting Static Verification into Tests and CI

A module structure test can be written with JUnit:

```java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {
    @Test
    void moduleDependenciesFollowRules() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

`verify()` analyzes the detected modules and checks the applicable architectural rules, including **no cycles**, **no accessing internals of other modules**, and **adhering to `allowedDependencies` when declared**. When a change introduces a forbidden type in a field, parameter, or return type, the architecture test can fail before the feature is ever run for real.

Therefore, run this test as part of your CI test suite and require the pipeline to pass before merging. This catches "just changing a method signature" mistakes that inadvertently break boundaries. This test checks **structure**; it does not assert that all Spring configuration, transactions, database queries, or event delivery work properly.

To test the integration of `orders`, you can add a separate test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersModuleIntegrationTests {
    @Test
    void contextStartsWithDirectDependencies() {
        // Business assertions and bean wiring can be added.
    }
}
```

`DIRECT_DEPENDENCIES` expands the bootstrap scope to direct dependency modules for integration testing. This is a complementary check to `ApplicationModules.verify()`, especially when bean wiring, data, or events are involved; do not use it as a substitute for checking static dependency direction.

## 8. How to Review or Fix an Invalid Dependency

When adding a field, parameter, or return type in module A, you can self-check in this order:

1. **Identify the type's owner**: is the type in A's package, B's public package, B's internal package, or an external library?
2. **Draw the edge direction accurately**: A's class using B's type means A → B, regardless of who calls whom at runtime.
3. **Check the policy**: does A's `allowedDependencies` allow B? Is B's type exposed by module B via its default API or a named interface?
4. **Check exposed APIs**: does a `public` parameter or return type force other modules to depend on B's DTO/implementation?
5. **Check for cycles**: does B already reference any type in A?
6. **Run verification**: run `ApplicationModules.verify()` first, then run relevant module and integration tests if the change touches wiring or business logic.

The usual fix is to **use public interfaces/DTOs** from the module that owns the data, translate data at the boundary, or adjust responsibility allocation to avoid reverse dependencies. If A only needs a simple value, such as `boolean sufficientStock`, consider keeping B's type inside A's implementation and returning A's DTO to API consumers. However, do not try to turn every contract into `Object`, `Map<String, Object>`, or JSON strings just to "pass the check": losing type safety makes the system harder to maintain while the underlying business coupling remains.

## 9. Exercise: Identifying Dependencies

Suppose the following declarations all reside in a class belonging to the `orders` module; `inventory` has `StockLookup` and `StockStatus` in its public API, while `inventory.internal.StockEntity` is an unexposed internal type:

| Code in `orders` | Is there an `orders → inventory` edge? | Could it violate module boundaries? |
| --- | --- | --- |
| `private StockLookup lookup;` | Yes | Valid if `orders` is allowed to use `inventory`'s API |
| `void reserve(StockStatus status)` | Yes | Valid if using an allowed API |
| `StockStatus check(String sku)` | Yes | Valid if using an allowed API; watch out for leaking type B in the signature |
| `private StockEntity entity;` | Yes | Yes, because `StockEntity` belongs to `inventory.internal` |
| `List<StockStatus> results()` | Yes, in terms of type reference | Valid or not depends on policy and how the API is exposed |
| `OrderPreview preview(String sku)` | Cannot conclude an edge to `inventory` **from this signature alone** | Must inspect the method body, fields, and other declarations |

**Inference question:** If `OrderPreview preview(String sku)` internally calls `inventory.StockLookup`, can that call create an A → B edge even though the public signature only uses A's type? **Yes.** This lesson focuses on three commonly overlooked declaration sites, but Spring Modulith also inspects other type relationships and calls in the code; never conclude the entire graph solely by reading public signatures.

Key takeaway: **field, parameter, and return types are all part of the source-code contract**. Every place A mentions B's type is a place to check against module boundaries. Being able to distinguish *having a dependency*, *whether the dependency is allowed*, and *whether runtime works* will help you perform Spring Modulith architectural testing more accurately.

## References

- [Spring Modulith — Fundamentals: Application Modules, Named Interfaces, and Allowed Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
