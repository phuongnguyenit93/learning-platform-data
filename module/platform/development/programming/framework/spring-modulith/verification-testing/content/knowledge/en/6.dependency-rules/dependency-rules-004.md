# Dependencies from Inheritance or Interface Implementation

In Java, a class can depend on a class or interface in another module **merely by declaring `extends` or `implements`**. No object creation, method invocation, or application execution is required: the type name in the inheritance/implementation clause establishes the dependency relationship in source code and bytecode.

This topic belongs to the **Dependency rules** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. Within this course scope, we use `ApplicationModules` and dependency rules to verify Spring Modulith architectural boundaries, while practicing `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent invalid dependencies and regressions. This lesson focuses on **dependency direction caused by `extends`/`implements`**, when that relationship is valid, when it crosses module boundaries, and how to verify it.

## 1. Which Direction Does Inheritance Create a Dependency Edge?

Suppose an application has two application modules:

- **A = `sales`**: manages promotional rules for a sales channel.
- **B = `pricing`**: exposes the discount calculation contract.

If `sales.WebCampaignDiscount implements pricing.DiscountPolicy`, then **`sales → pricing`**. The `sales` module knows `pricing`'s interface in order to compile and fulfill the contract. That **does not mean `pricing` must know the `WebCampaignDiscount` class**.

```mermaid
flowchart LR
    A["sales<br/>(implementing class)"] -->|"implements pricing.DiscountPolicy"| B["pricing<br/>(interface owner)"]
```

Similarly, `class SalesRule extends PricingRule` creates `sales → pricing` if `PricingRule` belongs to the `pricing` module. **The arrow points from the subclass/implementing type toward the referenced superclass or interface**, not in the direction of runtime method calls.

One point to remember: `extends`/`implements` is a **static Java-level** dependency. Even if a subclass overrides no methods, even if `@Override` is omitted, or even if no bean has been created, the type relationship still exists.

## 2. Recognizing Forms of Inheritance and Implementation

| Declaration in module A | Type belonging to B | Dependency direction | Meaning |
| --- | --- | --- | --- |
| `class AService extends BBaseService` | Superclass `BBaseService` | A → B | A inherits behavior/state defined by B |
| `class APolicy implements BPolicy` | Interface `BPolicy` | A → B | A commits to fulfilling a contract owned by B |
| `interface AContract extends BContract` | Superinterface `BContract` | A → B | A's API extends B's contract |
| `record AEvent(...) implements BMarker` | Interface `BMarker` | A → B | Records can still implement interfaces |
| `class APolicy extends ABase implements BPolicy` | `ABase` in A, `BPolicy` in B | A → B | The cross-module edge comes from `implements`, not `extends ABase` |

**Not every `extends` is an inter-application-module dependency.** For example, `class X extends RuntimeException` only references a standard Java library type and does not form an edge to another application module in the application. Similarly, `implements Serializable` is a dependency on a Java API, not on a business module.

In Java, a class can normally `extends` **only one class**, but can `implements` **multiple interfaces**. An interface can also `extends` multiple interfaces. Therefore, a single declaration can create edges to multiple modules:

```java
// Syntax illustration: BPolicy belongs to pricing, CAuditable belongs to audit
class CampaignPolicy implements BPolicy, CAuditable {
    // Must implement the abstract methods according to the contract.
}
```

If this class belongs to `sales`, it forms the edges `sales → pricing` and `sales → audit`. This example illustrates type relationships; the hypothetical interfaces are not built-in Spring Modulith APIs.

## 3. Practical Example: Module A Implements B's Public Interface

Consider the package structure:

```text
com.example.shop
├── ShopApplication.java
├── pricing                            ← module B
│   ├── DiscountPolicy.java           ← default API of pricing
│   ├── PricingService.java
│   └── internal
│       └── DefaultPricingRules.java
└── sales                              ← module A
    ├── package-info.java
    ├── WebCampaignDiscount.java
    └── internal
        └── SalesCampaignService.java
```

Under default module detection, `pricing` and `sales` are two application modules; the sub-package `pricing.internal` is an internal detail of `pricing`. Interfaces located directly in the `pricing` package form part of the closed module's default API.

The `pricing` module defines an extensible contract for discount rules:

```java
// com/example/shop/pricing/DiscountPolicy.java
package com.example.shop.pricing;

import java.math.BigDecimal;

public interface DiscountPolicy {
    boolean supports(String salesChannel);
    BigDecimal discount(BigDecimal subtotal);
}
```

The `sales` module implements that contract:

```java
// com/example/shop/sales/WebCampaignDiscount.java
package com.example.shop.sales;

import com.example.shop.pricing.DiscountPolicy;
import java.math.BigDecimal;
import org.springframework.stereotype.Component;

@Component
public class WebCampaignDiscount implements DiscountPolicy {

    @Override
    public boolean supports(String salesChannel) {
        return "WEB".equals(salesChannel);
    }

    @Override
    public BigDecimal discount(BigDecimal subtotal) {
        return subtotal.multiply(new BigDecimal("0.05"));
    }
}
```

In this example, `implements DiscountPolicy` alone is enough to establish **`sales → pricing`**. The `supports` and `discount` methods make the contract useful at runtime, but they are not required for the type relationship to exist. Spring's `@Component` annotation registers the bean; it does not invert the dependency between the two application modules.

The `pricing` module can receive all beans implementing the interface **it owns itself**, without importing concrete classes from `sales`:

```java
// com/example/shop/pricing/PricingService.java
package com.example.shop.pricing;

import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class PricingService {

    private final List<DiscountPolicy> discountPolicies;

    public PricingService(List<DiscountPolicy> discountPolicies) {
        this.discountPolicies = discountPolicies;
    }

    public int availablePolicies() {
        return discountPolicies.size();
    }
}
```

When running in a Spring context that scans the relevant beans, `WebCampaignDiscount` can be populated into the `DiscountPolicy` list. This is a **runtime collaboration relationship**: `pricing` can invoke an implementation provided by `sales`. Meanwhile, the **type dependency graph** of the code above only has the `sales → pricing` edge; `PricingService` uses the `DiscountPolicy` type belonging to `pricing` itself and does not mention `WebCampaignDiscount`.

This matters for plugin/extension design: **the module owning the interface does not need to know in advance all modules that will implement it**. This separation helps avoid cycles, though actual wiring results still need to be tested.

## 4. Extending a Superclass: Deeper Coupling Than a Contract

When using `extends`, a subclass typically inherits methods and potentially `protected` behavior, resulting in tighter coupling than merely implementing an interface.

Suppose `pricing` provides a base class in its API package:

```java
// com/example/shop/pricing/AbstractDiscountPolicy.java
package com.example.shop.pricing;

import java.math.BigDecimal;

public abstract class AbstractDiscountPolicy implements DiscountPolicy {

    protected BigDecimal percentage(BigDecimal subtotal, String rate) {
        return subtotal.multiply(new BigDecimal(rate));
    }
}
```

The `sales` module extends it:

```java
// com/example/shop/sales/LoyaltyDiscount.java
package com.example.shop.sales;

import com.example.shop.pricing.AbstractDiscountPolicy;
import java.math.BigDecimal;
import org.springframework.stereotype.Component;

@Component
public class LoyaltyDiscount extends AbstractDiscountPolicy {

    @Override
    public boolean supports(String salesChannel) {
        return "LOYALTY".equals(salesChannel);
    }

    @Override
    public BigDecimal discount(BigDecimal subtotal) {
        return percentage(subtotal, "0.10");
    }
}
```

`LoyaltyDiscount` has only an `extends` clause pointing to B's class, yet through its superclass it also fulfills the `DiscountPolicy` contract. The cross-module edge remains **`sales → pricing`**. Changes in module B to constructors, `protected` methods, or `AbstractDiscountPolicy` behavior can force module A to change or cause regressions. Thus, when only a contract is needed, **prefer interfaces and composition**; only expose base classes for inheritance when B genuinely intends to support that extension style.

If the base class resides in `pricing.internal.AbstractDiscountPolicy`, then `sales extends` that class constitutes **cross-module internal access** for a closed module, even if the class has the `public` modifier and the Java code compiles on the classpath.

> Note: in the example above, `DiscountPolicy`, `AbstractDiscountPolicy`, and `LoyaltyDiscount` are all illustrative application types. `extends` and `implements` are standard Java syntax; Spring Modulith does not require special annotations for these type relationships to exist.

## 5. Interface Extending Interface and Transitive Relationships

An interface in A can extend an interface in B:

```java
// com/example/shop/pricing/DiscountPolicy.java
package com.example.shop.pricing;

public interface DiscountPolicy {
    boolean supports(String channel);
}
```

```java
// com/example/shop/sales/SalesDiscountPolicy.java
package com.example.shop.sales;

import com.example.shop.pricing.DiscountPolicy;

public interface SalesDiscountPolicy extends DiscountPolicy {
    String campaignCode();
}
```

`SalesDiscountPolicy` contains `extends DiscountPolicy`, so there is a **`sales → pricing`** edge, even before any class implements `SalesDiscountPolicy`. The dependency lies right on **A's API definition**. Any type implementing `SalesDiscountPolicy` must also fulfill the inherited interface obligations from `DiscountPolicy`.

Distinguish:

- **Direct dependency:** A names a type belonging to B via `extends`/`implements`.
- **Transitive dependency relationship in the graph:** A → B and B → C form a path A → B → C. That does not mean A directly imported type C.
- **Transitive type inheritance:** `AImpl extends ABase`, while `ABase implements BInterface`. Class `AImpl` is a `BInterface` under Java typing rules, but inspect **where the relationship is declared** to evaluate the direct edges recorded by the analyzer.

In particular, do not reason that "`pricing` can call the implementation in `sales`, so `pricing → sales`". Only when `pricing`'s code actually references a type owned by `sales` is there a basis for a static Java edge `pricing → sales`.

## 6. When Does Inheritance/Implementation Violate Dependency Rules?

An edge A → B is **not automatically an error**. Spring Modulith simultaneously evaluates cycles, permission to use other modules, and the exposed API surface.

### 6.1. Crossing Internal Package Boundaries

Suppose module `pricing` has:

```java
// com/example/shop/pricing/internal/BaseJpaDiscountCalculator.java
package com.example.shop.pricing.internal;

public abstract class BaseJpaDiscountCalculator {
    protected abstract String discountGroup();
}
```

And module `sales` declares:

```java
// com/example/shop/sales/internal/SalesJpaDiscountCalculator.java
package com.example.shop.sales.internal;

import com.example.shop.pricing.internal.BaseJpaDiscountCalculator;

class SalesJpaDiscountCalculator extends BaseJpaDiscountCalculator {
    @Override
    protected String discountGroup() {
        return "WEB";
    }
}
```

Even though `BaseJpaDiscountCalculator` is `public`, it resides in `pricing.internal`. Under the closed-module model, `sales` **cannot inherit from that internal type** unless the corresponding package is properly exposed. Doing so also couples `sales` to `pricing`'s persistence details.

The fix is to expose a small interface in `pricing`'s API (such as `DiscountPolicy`) and have A implement it, keeping JPA handling internal to B. Do not move B's entire repository/entity into the API package just to legitimize an inheritance relationship.

### 6.2. Violating the Allowed-Dependencies List

If the root package of the `sales` module has:

```java
// com/example/shop/sales/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "pricing"
)
package com.example.shop.sales;
```

then `sales` is allowed to depend on `pricing`'s **exposed API**. The string `"pricing"` itself only expresses the **allow policy**, and does not generate an edge by itself. `WebCampaignDiscount implements DiscountPolicy` creates a valid actual edge if other conditions are met.

Conversely:

```java
// Assuming AuditedDiscount belongs to module audit, not pricing
class SalesDiscount implements com.example.shop.audit.AuditedDiscount {
    // Must implement methods according to the corresponding contract.
}
```

If `sales` only permits depending on `pricing`, the `implements` clause produces **`sales → audit`** and can cause `verify()` to fail. The fact that the class has not yet been Spring-scanned or does not appear in a business flow does not legitimize the dependency.

### 6.3. Cycle Created When Module B References Module A Back

Example:

1. `sales.WebCampaignDiscount implements pricing.DiscountPolicy` creates **`sales → pricing`**.
2. A class in `pricing` writes `@Import(sales.WebCampaignDiscount.class)` or declares a field of type `sales.WebCampaignDiscount`, creating **`pricing → sales`**.

```mermaid
flowchart LR
    S[sales] -->|"implements DiscountPolicy"| P[pricing]
    P -->|"imports WebCampaignDiscount.class"| S
```

That is a **dependency cycle between application modules**. It exists at the Java code level even if runtime dependency injection can still succeed. In an interface-based extension model, `pricing` should normally only know `DiscountPolicy` and let Spring discover implementations, rather than having `pricing` import concrete classes in `sales`.

## 7. Named Interface: Exposing Only a Group of Contracts to A

If `pricing` wants to dedicate a separate package to extension contracts, it can place `DiscountPolicy` in `pricing.spi` and expose that package as a named interface:

```java
// com/example/shop/pricing/spi/package-info.java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.pricing.spi;
```

```java
// com/example/shop/pricing/spi/DiscountPolicy.java
package com.example.shop.pricing.spi;

import java.math.BigDecimal;

public interface DiscountPolicy {
    BigDecimal discount(BigDecimal subtotal);
}
```

And in `sales`:

```java
// com/example/shop/sales/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "pricing::spi"
)
package com.example.shop.sales;
```

When `sales` writes `class WebDiscount implements pricing.spi.DiscountPolicy`, the **`sales → pricing`** edge is an allowed dependency on the `spi` named interface. Replacing it with `extends pricing.internal.AbstractDiscountPolicy` causes a violation because the internal type does not belong to `pricing::spi`.

**Two separate layers of control:** `@NamedInterface("spi")` states *which part of pricing is exposed*, whereas `allowedDependencies = "pricing::spi"` states *which part sales is allowed to use*. Only an actual `implements`/`extends` clause (or other real Java reference) shows that A actually depends on B.

## 8. Interfaces, Dependency Inversion, and Contract Ownership

The phrase "using an interface to invert dependencies" is easily misunderstood. With an interface owned by **B**:

```text
sales.WebCampaignDiscount implements pricing.DiscountPolicy
```

the source-code dependency direction is still **`sales → pricing`**. What is inverted is **knowledge of concrete implementations** or runtime control flow: `pricing` calls the object injected via the interface without needing a compile-time dependency on `sales` classes.

If the architectural goal is **A must not depend on B**, merely replacing `new ConcreteB()` with a `BInterface` located inside B **does not remove A → B**. You must consider **moving interface ownership** to an appropriate contract module or changing how the modules interact. Choosing which module owns a contract depends on business responsibilities, not merely wanting tests to pass.

Some design guidelines:

| Choice | When appropriate | Risk to control |
| --- | --- | --- |
| A `implements` B's API interface | B defines an extension point, A is a plugin | B must not reach back to depend on concrete classes in A |
| A `extends` B's API abstract class | B intentionally supports behavior reuse and keeps base class stable | Changes to `protected` methods, constructors, or base behavior can break A |
| A `extends` a class in `B.internal` | Usually a design that needs fixing | Crosses boundaries, pulls implementation details into A |
| A `implements` an interface owned by A | No cross-module edge from this `implements` clause itself | Internal fields/constructors/calls may still create other edges |

## 9. Verifying with `ApplicationModules.verify()`

Declare a JUnit test in the application's root package:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void checksModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When executed, `verify()` checks the constraints applied to the application module model, including **no cycles**, **no accessing internals outside published APIs**, and **adherence to `allowedDependencies` if specified**.

Structural analysis based on compiled code can observe superclass/interface relationships without starting a Spring context. Therefore, it is well suited to catching regressions like "just adding `implements`/`extends`" that corrupt the dependency graph.

| Change | Expected result under example rules |
| --- | --- |
| `sales.WebCampaignDiscount implements pricing.DiscountPolicy`; `sales` is allowed to use `pricing` | Valid |
| `sales.SalesJpaDiscountCalculator extends pricing.internal.BaseJpaDiscountCalculator`, unexposed package | Internal API violation |
| `sales.SalesDiscount implements audit.AuditedDiscount` when `allowedDependencies = "pricing"` | Allowed-module violation |
| `sales implements pricing.DiscountPolicy` and `pricing` imports a class in `sales` | Violation due to cycle |

**Note:** class names, package layout, module detection mode, and Spring Modulith version must match the specific application. The test above is illustrative code; test dependencies and project configuration may need to be added. There is no verification result for a real application until the test has been run in that project itself.

## 10. Complementary Integration Testing with `@ApplicationModuleTest`

`ApplicationModules.verify()` answers **whether the architecture is valid**; it does not confirm that `WebCampaignDiscount`'s bean is scanned, injected, or actually computes prices accurately in the runtime environment.

To test the runtime behavior of the `sales` module, you can add a test in its package:

```java
// src/test/java/com/example/shop/sales/SalesModuleTests.java
package com.example.shop.sales;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class SalesModuleTests {

    @Test
    void startsWithModulesSalesDirectlyDependsOn() {
        // Add assertions on beans, contracts, and business logic depending on the test.
    }
}
```

`DIRECT_DEPENDENCIES` brings direct dependency modules into the test's bootstrap scope, making it suitable for testing wiring when A uses B's API. In the `sales → pricing` example, the test may require beans and configuration from `pricing`; concrete assertions must be based on real business logic.

Furthermore, if an interface is implemented to handle events or process data, you must test the event publication/consumption flow, transaction boundaries, repositories, and related databases as well. **Validity of `implements` in the graph does not prove that a listener ran or data was saved correctly**; conversely, passing runtime tests does not substitute for architectural rules.

To establish a CI quality gate, include `ModularityTests` in the regular test task and run it alongside or prior to key integration tests. The pipeline should fail when `verify()` detects an invalid edge caused by `extends`/`implements`. There is no need to write a custom script scanning `extends` strings in source code, because structural checks inspect the compiled code's type model far more reliably.

## 11. Self-Check Scenarios

Suppose modules `sales`, `pricing`, and `audit` are properly recognized; `sales` only has `allowedDependencies = "pricing"`; and `pricing` is a closed module exposing only its default API in the root package.

Analyze the following declarations, given that all reside in the `sales` module:

| Declaration | Edge created? | Assessment |
| --- | --- | --- |
| `class WebDiscount implements pricing.DiscountPolicy` | `sales → pricing` | Valid if `DiscountPolicy` belongs to the default API |
| `class WebDiscount extends pricing.internal.BaseDiscount` | `sales → pricing` | Violation because it extends an internal class |
| `interface SalesPolicy extends pricing.DiscountPolicy` | `sales → pricing` | Even without an implementation yet, a type dependency exists |
| `class SalesAuditor implements audit.Auditable` | `sales → audit` | Violates `allowedDependencies` |
| `class SalesError extends RuntimeException` | No edge to `pricing` from this `extends` alone | Superclass belongs to standard Java |
| `class SalesPolicy implements sales.SalesContract` | No cross-module edge from this `implements` alone | Both types belong to `sales` |

**Question 1:** If `pricing.PricingService` only injects `List<DiscountPolicy>`, while `sales` has `WebDiscount implements DiscountPolicy`, does `pricing` have a direct type dependency on `sales.WebDiscount`?

**Answer:** No, given those declarations. `pricing` names the interface it owns itself; `sales` names `pricing`'s interface. Spring can wire the `WebDiscount` bean into the list at runtime, but you must not reverse the static dependency arrow because of the injection mechanism.

**Question 2:** If `WebDiscount implements DiscountPolicy` is changed to `WebDiscount extends pricing.internal.AbstractDiscountPolicy`, what should be checked first?

**Answer:** Check whether `AbstractDiscountPolicy` lies in `pricing`'s exposed API. With an unexposed `internal` package, that change violates boundaries even though Java allows extending a `public` class. Next, check whether the change creates a cycle or violates another `allowedDependencies` rule.

**Question 3:** If `@Component` is removed from `WebDiscount`, does `sales → pricing` disappear?

**Answer:** No. The bean may no longer be automatically registered by Spring, but the `implements DiscountPolicy` clause still preserves the type dependency. This is the clearest illustration of the difference between static architecture verification and runtime wiring testing.

When reviewing a new `extends` or `implements`, ask: **Which module owns the superclass/interface? Does that module expose this type? Is the current module allowed to depend on it? Is there any reverse reference creating a cycle?** Then run `ApplicationModules.verify()` and appropriate `@ApplicationModuleTest`/integration tests. This keeps Spring Modulith boundaries clear even when inheritance and dependency injection make runtime control flow appear to go the opposite direction.

## References

- [Spring Modulith — Fundamentals: Application Modules, Named Interfaces, Allowed Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Java Language Specification — Classes and Interfaces](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html)
- [ArchUnit User Guide](https://www.archunit.org/userguide/html/000_Index.html)
