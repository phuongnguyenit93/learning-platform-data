# Dependencies from Calling Static Methods

In Java, when code belonging to **module A** calls a `static` method defined in **module B**, A already has a **source-code dependency on B**. The call may be a simple calculation with no object creation, no `@Service`, no bean injection, and no Spring context. Even so, Java still needs to know the class owning the method, and the bytecode can contain an invocation instruction targeting that class.

This is a lesson in the **Dependency rules** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. The course aims to use `ApplicationModules` and dependency rules to verify Spring Modulith boundaries, practice `@ApplicationModuleTest`, event testing, database testing, and integration testing, and introduce CI quality gates to prevent invalid dependencies or regressions. This lesson focuses on **dependencies caused by calling static methods**, how to determine dependency direction, identify violations, and run appropriate verification.

## 1. How Does Calling a Static Method Create an A → B Relationship?

Suppose an e-commerce application has two application modules:

- `orders` (**A**): prepares quotes and creates orders.
- `pricing` (**B**): manages pricing calculation rules.

If `orders.OrderQuoteService` calls `pricing.PriceRules.discountedAmount(...)`, the dependency direction is **`orders → pricing`**: `orders`'s code uses a method declared on a type belonging to `pricing`.

```mermaid
flowchart LR
    A["orders (A)"] -->|"PriceRules.discountedAmount(...)"| B["pricing (B)"]
```

**The arrow goes from the caller to the module owning the called type.** The return value going from B back to A does not create a reverse edge. Nor can you conclude that `pricing` depends on `orders` simply because `pricing` is called frequently.

In Spring Modulith, the application typically runs in a single Spring Boot process, and direct sub-packages beneath the application's root package are application modules under default detection conventions:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderQuoteService.java
│   └── internal
│       └── OrderRepository.java
└── pricing
    ├── PriceRules.java
    ├── PricingCalculator.java
    └── internal
        └── InternalPriceRules.java
```

In this example, `orders` and `pricing` are two application modules. `pricing.internal` belongs to **`pricing`'s internals**, not as a sibling application module. Under the standard closed-module model, types in the `pricing` root package belong to its default API; types in sub-packages must be properly exposed before other modules may use them.

## 2. Full Example: Calling a Valid Static API of Module B

The `pricing` module exposes a pricing utility in its root package:

```java
// com/example/shop/pricing/PriceRules.java
package com.example.shop.pricing;

import java.math.BigDecimal;
import java.util.Objects;

public final class PriceRules {

    private PriceRules() {
        // Utility class: do not instantiate.
    }

    public static BigDecimal discountedAmount(
            BigDecimal original, BigDecimal discountRate) {
        Objects.requireNonNull(original, "original");
        Objects.requireNonNull(discountRate, "discountRate");

        if (original.signum() < 0
                || discountRate.compareTo(BigDecimal.ZERO) < 0
                || discountRate.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalArgumentException("Invalid price or discount rate");
        }

        return original.multiply(BigDecimal.ONE.subtract(discountRate));
    }
}
```

The `orders` module calls that method:

```java
// com/example/shop/orders/OrderQuoteService.java
package com.example.shop.orders;

import com.example.shop.pricing.PriceRules;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
public class OrderQuoteService {

    public BigDecimal quote(BigDecimal unitPrice,
                            int quantity,
                            BigDecimal discountRate) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        BigDecimal subtotal = unitPrice.multiply(
                BigDecimal.valueOf(quantity)
        );
        return PriceRules.discountedAmount(subtotal, discountRate);
    }
}
```

At the line `PriceRules.discountedAmount(subtotal, discountRate)`, `orders` code references the `static` method of `pricing.PriceRules`. There is no constructor injection for `PriceRules`; nor does it need to be a Spring bean. Nevertheless, **`orders → pricing` already exists**.

With a call like `quote(100, 2, 0.10)` in decimal `BigDecimal` terms, the pre-discount price is 200 and the discounted price is 180. This is purely a business example; the calculation does not need database access to represent an architectural dependency edge.

**Why can this dependency be valid?** `PriceRules` is in the root package, which is part of `pricing`'s default API. If `orders` is allowed to depend on `pricing` and no cycle is formed, using this API conforms to the published boundary.

## 3. `import static` Does Not Eliminate the Dependency

Instead of qualifying with the class name, Java allows importing a static method:

```java
// com/example/shop/orders/OrderQuoteService.java
package com.example.shop.orders;

import static com.example.shop.pricing.PriceRules.discountedAmount;

import java.math.BigDecimal;

class OrderQuoteService {
    BigDecimal quote(BigDecimal subtotal, BigDecimal rate) {
        return discountedAmount(subtotal, rate);
    }
}
```

Here the call only writes `discountedAmount(...)`, yet the type owning the method is still `com.example.shop.pricing.PriceRules`. Therefore, **the dependency direction does not change: `orders → pricing`**.

The two forms have equivalent architectural impact:

| Syntax inside `orders` | Referenced module | Is there an A → B edge? |
| --- | --- | --- |
| `PriceRules.discountedAmount(amount, rate)` | `pricing` | Yes |
| `discountedAmount(amount, rate)` after `import static pricing.PriceRules.discountedAmount` | `pricing` | Yes |
| `Math.max(x, y)` | Standard Java library | Does not create an edge to a business application module |
| `LocalMath.round(amount)` with `LocalMath` in `orders` | `orders` itself | Does not create a cross-application-module edge |

**Note when reading code:** an import is not runtime behavior. An unused import may be omitted by the compiler and is not by itself sufficient to conclude there is a call in bytecode. You must analyze the actual compiled types and invocations, rather than merely grepping for `import` strings in source code.

## 4. Three Common Misconceptions Around Static Calls

### 4.1. Referencing a Static Method Without Directly Calling It

Java supports *method references*:

```java
package com.example.shop.orders;

import com.example.shop.pricing.PriceRules;
import java.math.BigDecimal;
import java.util.function.BiFunction;

class DiscountPipeline {
    private final BiFunction<BigDecimal, BigDecimal, BigDecimal> calculator =
            PriceRules::discountedAmount;
}
```

`PriceRules::discountedAmount` is a reference to a `static` method belonging to `pricing`. It still **couples `orders`'s code to `pricing`'s API** even before `calculator.apply(...)` is called. When inspecting results from ArchUnit/Spring Modulith, note that detection of forms like method references depends on the library version and the generated bytecode representation. From a design standpoint, never treat method references as a way to avoid dependencies.

### 4.2. Calling a `static` Method Through an Intermediate Class

Consider:

```java
// com/example/shop/orders/OrderDiscounts.java
package com.example.shop.orders;

import com.example.shop.pricing.PriceRules;
import java.math.BigDecimal;

public final class OrderDiscounts {
    private OrderDiscounts() {}

    public static BigDecimal forCampaign(BigDecimal amount) {
        return PriceRules.discountedAmount(
                amount, new BigDecimal("0.05")
        );
    }
}
```

Another class in `orders` only calls `OrderDiscounts.forCampaign(...)`, so that call directly targets **a type in `orders` itself**. However, `OrderDiscounts` still calls `pricing.PriceRules`; therefore, at the **module level**, `orders → pricing` still exists.

Placing a *wrapper* inside A can centralize changes to B's API in one place, but **does not remove the A → B dependency edge**. To eliminate the edge, you must change which module owns the contract or how they collaborate, not merely rename methods.

### 4.3. Class Name or Method Name Only Inside a String

Example:

```java
// In a class belonging to orders
String targetMethod = "com.example.shop.pricing.PriceRules.discountedAmount";
```

The string above is not a static Java method invocation. It might later be used via reflection or another configuration mechanism, creating runtime coupling, but **it does not by itself create a static method-call edge** detected from bytecode just because the string resembles a class name.

Similarly, writing the literal `"pricing"` in YAML, `@Qualifier`, or a URL does not prove a static call exists to the `pricing` module. Conversely, if the code contains `PriceRules.class`, that is a **type** reference—a different structural relationship from a **static method invocation**.

## 5. `public static` Does Not Mean a Permitted API

Suppose the `pricing` module has an internal utility:

```java
// com/example/shop/pricing/internal/InternalPriceRules.java
package com.example.shop.pricing.internal;

import java.math.BigDecimal;

public final class InternalPriceRules {
    private InternalPriceRules() {}

    public static BigDecimal rawDatabaseDiscount(BigDecimal amount) {
        return amount.subtract(BigDecimal.ONE);
    }
}
```

The `orders` module calls:

```java
// com/example/shop/orders/internal/OrderPricingAdapter.java
package com.example.shop.orders.internal;

import com.example.shop.pricing.internal.InternalPriceRules;
import java.math.BigDecimal;

class OrderPricingAdapter {
    BigDecimal adjustedAmount(BigDecimal amount) {
        return InternalPriceRules.rawDatabaseDiscount(amount);
    }
}
```

This is **`orders → pricing`**, yet the call target resides in **`pricing.internal`**. Under the closed-module model, this sub-package is not an API permitted to other modules unless properly exposed. The `public` modifier lets Java compile calls from other packages on the classpath; it **does not automatically expose a type as a Spring Modulith API**.

This violation is sneaky because the code usually compiles and even runs. The real risk is that `orders` starts relying on persistence handling details, temporary formulas, or internal conventions that `pricing` ought to be free to change. When `pricing` refactors, `orders` is unintentionally forced to change as well.

The good fix is to **promote a business-meaningful contract** to `pricing`'s API. For example, `pricing.PriceRules.discountedAmount` in the root package can represent the pricing business capability, while `InternalPriceRules` stays inside B to implement the details.

## 6. `allowedDependencies` Controls `static` Calls Too

Spring Modulith lets you declare the modules that A is permitted to depend on:

```java
// com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "pricing"
)
package com.example.shop.orders;
```

This declaration specifies that **`orders` may only depend on the `pricing` application module via its permitted API** (aside from exceptions such as shared modules if configured). It does not require dependencies to take the form of Spring beans, constructor injection, or interfaces.

| Action in module `orders` | Evaluation against example policy |
| --- | --- |
| Calling `pricing.PriceRules.discountedAmount(...)` in API package | Valid if it causes no cycles and satisfies other rules |
| Calling `pricing.internal.InternalPriceRules.rawDatabaseDiscount(...)` | Violation because it enters an internal package |
| Calling `payments.PaymentTools.createReceipt(...)`, with `payments` as another module | Violates the `allowedDependencies` list |
| Declaring `allowedDependencies = "pricing"` without referencing `pricing` in code | Does not create an actual dependency edge from that policy string alone |

In other words, **`allowedDependencies` describes *permitted* edges**, whereas **a static method call is one source of an *actual* edge**.

### Permitting Only a Single Named Interface

If `pricing` exposes its dedicated pricing calculations in `pricing.api`:

```java
// com/example/shop/pricing/api/package-info.java
@org.springframework.modulith.NamedInterface("calculator")
package com.example.shop.pricing.api;
```

```java
// com/example/shop/pricing/api/PriceCalculator.java
package com.example.shop.pricing.api;

import java.math.BigDecimal;

public final class PriceCalculator {
    private PriceCalculator() {}

    public static BigDecimal withFee(BigDecimal base, BigDecimal fee) {
        return base.add(fee);
    }
}
```

The `orders` module can restrict its dependency permission:

```java
// com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "pricing::calculator"
)
package com.example.shop.orders;
```

Then calling `pricing.api.PriceCalculator.withFee(...)` falls within the permitted API. Calls to `pricing.internal` remain forbidden; calls to other API parts outside the listed named interface must also be checked against the policy. A named interface **does not create a dependency by itself**: an edge only appears if code actually references a type or member of module B.

## 7. Cycles Can Form Through Just Two Static Calls

Suppose:

1. `orders` calls `pricing.PriceRules.discountedAmount(...)`, creating **`orders → pricing`**.
2. Later, a method in `pricing` calls `orders.OrderFlags.isVipCustomer(...)`, creating **`pricing → orders`**.

```mermaid
flowchart LR
    O[orders] -->|"PriceRules.discountedAmount(...)"| P[pricing]
    P -->|"OrderFlags.isVipCustomer(...)"| O
```

A concise example for the reverse direction:

```java
// com/example/shop/pricing/internal/PromotionRules.java
package com.example.shop.pricing.internal;

import com.example.shop.orders.OrderFlags;

public class PromotionRules {
    public boolean allowVipDiscount(String customerId) {
        return OrderFlags.isVipCustomer(customerId);
    }
}
```

Here, assume `orders.OrderFlags` is an API type of `orders` with a `static boolean isVipCustomer(String)` method. Even without recursive calls at runtime, **the inter-module dependency graph now has a cycle** `orders ↔ pricing`. Spring Modulith verifies architecture based on dependency direction, without waiting for an infinite loop at runtime.

The proper adjustment is to determine **which module owns the VIP rule** and the contract remaining modules need to know, or pass the information via an appropriate API/event so mutual type references are unnecessary. Do not merely replace the call with reflection or a class-name string to mask the design issue.

## 8. Structural Verification with `ApplicationModules.verify()`

A small JUnit test can build the application module model and verify dependency rules:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

According to the rules applied to modules, `verify()` checks:

- **No cycles** between application modules.
- **No accessing internal types** of other modules unless exposed via an API/named interface.
- **No depending on modules outside `allowedDependencies`** when that list is declared.

Method invocation relationships in bytecode are an input source for the ArchUnit-based architectural analyzer. In the `orders → pricing.internal` or `orders → payments` examples above, a static call can surface a boundary violation that the standard Java compiler would not prevent.

**Limitation to understand accurately:** Detection of specific syntactic variants—especially method references, compiler-generated code, or calls via reflection—also depends on how bytecode is emitted and the Spring Modulith/ArchUnit version. Read the actual violation report in your project; do not rely on the appearance of the text `pricing` in source files to assume the verifier will catch an edge.

## 9. How Do `static` Tests and `@ApplicationModuleTest` Differ?

A pure static function without I/O or global state can be tested with a **Java/JUnit unit test**:

```java
// src/test/java/com/example/shop/pricing/PriceRulesTests.java
package com.example.shop.pricing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class PriceRulesTests {

    @Test
    void appliesTenPercentDiscount() {
        BigDecimal actual = PriceRules.discountedAmount(
                new BigDecimal("200.00"),
                new BigDecimal("0.10")
        );

        assertEquals(0, new BigDecimal("180.00").compareTo(actual));
    }
}
```

This tests **the pricing calculation result**; it does not ensure `orders` only uses valid APIs of `pricing`. Therefore, you must also run the `ApplicationModules.verify()` test.

If `orders` has Spring beans, repositories, or event publication alongside static calls, you can use:

```java
// src/test/java/com/example/shop/orders/OrdersModuleTests.java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersModuleTests {

    @Test
    void startsModuleWithItsDirectDependencies() {
        // Add business and wiring assertions depending on the application code.
    }
}
```

`DIRECT_DEPENDENCIES` expands the Spring test context scope to the tested module's direct dependencies. However, **pure static calls do not require Spring bean injection** and are not automatically "covered" just by running `@ApplicationModuleTest`. If `pricing` accesses a database or publishes events, place that behavior in an appropriate bean/service and test the corresponding transactions and runtime interactions.

A practical note: `static` calls execute directly on the class, so you cannot rely on Spring AOP bean instance proxies to automatically apply behaviors like `@Transactional` to static methods. If business logic needs transactions, repositories, caching, event publishing, or bean-based observability, consider a service injected via a public interface.

## 10. When to Use `static`, and When to Switch to an Instance Contract?

**Static methods are not architectural violations in themselves.** They fit pure algorithms, data formatting, simple condition checks, or stable calculations. What must be controlled is **which module owns the API** and the level of coupling the caller accepts.

| Design approach | Strengths | Caveats |
| --- | --- | --- |
| `orders` calls `pricing.PriceRules.discountedAmount` (public API) | Concise, easy to call, direct unit testing | `orders → pricing` still exists; no DI to swap implementations via beans |
| `orders` calls `pricing.internal.InternalPriceRules` | May compile on the classpath | Crosses module B's API, tightly couples A to implementation |
| `orders` injects `pricing.PricingCalculator` (public interface) | Swappable implementation via DI, convenient for integration testing | Still creates `orders → pricing` by using B's interface type |
| `orders` calls `orders`'s own static wrapper, which calls B | Centralizes connection points | The module-level edge `orders → pricing` still remains |
| Placing shared formula in a clearly designed standalone contract/calculation module | Can shift dependency ownership | Should only be done when business responsibilities genuinely fit |

An alternative bean-based API for pricing calculation can look like this:

```java
// com/example/shop/pricing/PricingCalculator.java
package com.example.shop.pricing;

import java.math.BigDecimal;

public interface PricingCalculator {
    BigDecimal discountedAmount(BigDecimal amount, BigDecimal rate);
}
```

```java
// com/example/shop/orders/OrderPricingAdapter.java
package com.example.shop.orders;

import com.example.shop.pricing.PricingCalculator;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
public class OrderPricingAdapter {
    private final PricingCalculator calculator;

    public OrderPricingAdapter(PricingCalculator calculator) {
        this.calculator = calculator;
    }

    public BigDecimal quote(BigDecimal amount, BigDecimal rate) {
        return calculator.discountedAmount(amount, rate);
    }
}
```

With this design, the `pricing` module must provide a bean implementing `PricingCalculator` and the Spring context must find it. The dependency direction **is still `orders → pricing`** because A uses B's type, yet the interface makes swapping implementations and testing wiring easier. Use this design only when variability or runtime integration truly requires it; there is no need to turn every pure calculation function into a Spring service.

## 11. CI Quality Gate for Cross-Module Static Calls

A pipeline can verify both architecture and behavior:

```text
Pull request
    ↓
Compile Java and test classes
    ↓
JUnit: ModularityTests
    └── ApplicationModules.of(...).verify()
    ↓
JUnit: test static pricing function
    ↓
@ApplicationModuleTest / integration tests (if Spring wiring, DB, or events are involved)
    ↓
Merge when all required steps PASS
```

The quality gate must run verification tests against the **latest compiled code**. If a CI job skips tests, or runs only business tests without `ModularityTests`, a cross-boundary `static` call can slip into the main branch. You do not need to write a custom script searching for `SomeUtils.` strings in source code to replace `verify()`.

When a test detects a violation, an effective way to resolve it is:

1. Identify which module calls the class and static method.
2. Identify which module owns the target class; is the class in the root/API package or an internal package?
3. Check the calling module's `allowedDependencies` and named interfaces.
4. Check whether a reverse dependency edge creates a cycle.
5. Adjust API ownership or the connection point, then re-run both architectural and relevant business tests.

## 12. Exercise: Identifying Dependencies

Suppose `orders` is only allowed to depend on `pricing`; `pricing` is a closed module with its default API in its root package; and `payments` is another application module:

| Line of code in `orders` | Cross-module dependency? | Assessment |
| --- | --- | --- |
| `PriceRules.discountedAmount(a, b)` with `PriceRules` in `pricing` | `orders → pricing` | Valid if using an exposed API |
| `discountedAmount(a, b)` after `import static pricing.PriceRules.discountedAmount` | `orders → pricing` | `import static` does not change direction |
| `pricing.internal.InternalPriceRules.rawDatabaseDiscount(a)` | `orders → pricing` | Violation because it accesses internals |
| `PaymentTools.createReceipt(...)` with `PaymentTools` in `payments` | `orders → payments` | Violates `allowedDependencies` |
| `Math.max(a, b)` | Not an edge between two application modules | Belongs to standard Java |
| `"pricing.PriceRules.discountedAmount"` in a string | Cannot infer a static method-call edge | Other runtime coupling may exist |
| `OrderDiscounts.forCampaign(a)` with class in `orders` | No cross-module edge **from this call alone** | Must inspect `OrderDiscounts`'s implementation |

**Question 1.** If `PriceRules.discountedAmount(...)` is changed to `import static PriceRules.discountedAmount` and called succinctly as `discountedAmount(...)`, does `orders → pricing` remain?

**Answer:** Yes. Static import syntax does not change which class owns the called method.

**Question 2.** If the discount formula already passes unit tests, can `ApplicationModules.verify()` be skipped?

**Answer:** No. Unit tests prove an output for test inputs; they do not prove the API is used legitimately, that there are no cycles, or that `allowedDependencies` is respected.

**Question 3.** If you want to mock/swap pricing logic per environment, does switching the static call to a `PricingCalculator` interface owned by `pricing` remove the `orders → pricing` edge?

**Answer:** No. It changes runtime collaboration and enables swapping implementations via DI, yet the constructor still takes `pricing.PricingCalculator`. To change the dependency **direction**, you must reconsider contract ownership and overall design.

Remember three points: **(1)** a `static` call can create a cross-module dependency even without any beans; **(2)** `public static` is merely Java visibility, while Spring Modulith governs APIs/named interfaces and allow rules; **(3)** `ApplicationModules.verify()` verifies static boundaries, whereas unit tests and `@ApplicationModuleTest` verify runtime behavior and interactions. Combining all three blocks architectural regressions in CI.

## References

- [Spring Modulith — Fundamentals: Application Modules, Named Interfaces, and Allowed Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [ArchUnit User Guide — Dependencies and Architecture Rules](https://www.archunit.org/userguide/html/000_Index.html)
- [Java Language Specification — Method Invocations](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.12)
