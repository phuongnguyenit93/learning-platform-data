# Checking Named Interfaces and Allowed Dependencies in Spring Modulith

## 1. Two Questions to Verify at Module Boundaries

When structuring a Spring Boot application with Spring Modulith, simply splitting code into packages like `catalog`, `ordering`, and `payment` is not enough to ensure modules depend on each other as designed. A type in `ordering` can call a `public` interface in `payment` and compile cleanly, yet still violate architectural rules: either that interface has not been **exposed by the `payment` module**, or `ordering` has not been permitted to depend on that part of the API.

To protect boundaries, **two distinct questions** must be answered:

1. **Which APIs does the target module publish?** Types in the module's root package belong to the default API; subpackages can be selectively exposed via `@NamedInterface`. Unpublished types are internal.
2. **Which modules' APIs may the source module use?** `@ApplicationModule(allowedDependencies = ...)` restricts allowed dependencies, optionally specifying a module or named interface with the `module::interface` syntax.

`ApplicationModules.verify()` checks static dependency relationships against those boundaries. The check also detects dependency cycles between application modules, because even an API-valid edge can contribute to a cycle.

This lesson is part of `SPRING_MODULITH_VERIFICATION_TESTING`, focusing on building skills in architecture verification using `ApplicationModules`. After boundary checking, you need to combine `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to detect both structural and behavioral regressions.

**Learning objectives:**

- Explain the difference between default APIs, named interfaces, and internal types.
- Declare `@NamedInterface` in `package-info.java` to publish a subpackage's contract.
- Restrict dependencies with `@ApplicationModule(allowedDependencies = ...)` and the `module::interface` syntax.
- Predict which relationships are allowed and which will cause `ApplicationModules.verify()` to fail.
- Set up JUnit tests and CI to detect boundary-violating changes early.

## 2. From Java Packages to Application Module Interfaces

Suppose the application has root class `com.acme.shop.ShopApplication`. Under the default module detection strategy, direct subpackages of `com.acme.shop` are application modules:

```text
com.acme.shop
├── ShopApplication.java
├── catalog
│   ├── ProductCatalog.java
│   └── internal
│       ├── JpaProductCatalog.java
│       └── ProductJpaRepository.java
├── payment
│   ├── PaymentFacade.java
│   ├── spi
│   │   ├── package-info.java
│   │   └── PaymentPort.java
│   └── internal
│       ├── PaymentPortAdapter.java
│       └── JpaPaymentRepository.java
└── ordering
    ├── OrderPlacement.java
    ├── package-info.java
    └── internal
        └── OrderRepository.java
```

Here there are three modules: `catalog`, `payment`, and `ordering`. Real projects can customize the detection strategy; this example assumes default conventions to focus on the rules.

| Type or package | Role in the module model |
| --- | --- |
| `catalog.ProductCatalog` | Default API of `catalog`, as it resides directly in the module root package |
| `catalog.internal.ProductJpaRepository` | Internal type of `catalog`; other modules must not use it arbitrarily |
| `payment.PaymentFacade` | Default API of `payment` |
| `payment.spi.PaymentPort` | Type in a subpackage; published only when a corresponding named interface is declared |
| `payment.internal.PaymentPortAdapter` | Implementation belonging to `payment`, should not be exposed to other modules |
| `ordering.OrderPlacement` | Type belonging to the default API of `ordering` |

Key point to remember: `public` in Java is **language-level access control**, whereas "usable by other modules" is a **Spring Modulith API rule**. A `public` type in `payment.internal` can still be treated as internal by architecture verification. Conversely, a type in the module API that does not satisfy Java visibility cannot be arbitrarily used by Java either.

## 3. Declaring and Using a Named Interface

### 3.1. Publishing a Subpackage with `@NamedInterface`

Suppose `payment` wants to provide a contract for handling payment requests to other modules, while keeping its adapter and repository private. Create `payment/spi/package-info.java`:

```java
// src/main/java/com/acme/shop/payment/spi/package-info.java
@NamedInterface("spi")
package com.acme.shop.payment.spi;

import org.springframework.modulith.NamedInterface;
```

Next, declare the contract inside the published package:

```java
// src/main/java/com/acme/shop/payment/spi/PaymentPort.java
package com.acme.shop.payment.spi;

public interface PaymentPort {
    void requestPayment(Long orderId);
}
```

With `@NamedInterface("spi")`, the published API portion of `payment.spi` carries the name **`spi`** in the Spring Modulith model. Other modules can depend on this named interface when corresponding dependency rules permit.

This is the step where **the target module publishes its contract**. It does not create a dependency relationship on its own; a dependency relationship only appears when a type in another module actually references that contract.

### 3.2. Keeping the Implementation in the Owning Module

In `payment.internal`, implement the contract using an internal adapter:

```java
// src/main/java/com/acme/shop/payment/internal/PaymentPortAdapter.java
package com.acme.shop.payment.internal;

import com.acme.shop.payment.spi.PaymentPort;
import org.springframework.stereotype.Component;

@Component
class PaymentPortAdapter implements PaymentPort {

    private final PaymentProcessor processor;

    PaymentPortAdapter(PaymentProcessor processor) {
        this.processor = processor;
    }

    @Override
    public void requestPayment(Long orderId) {
        processor.process(orderId);
    }
}
```

In the example, `PaymentProcessor` is another internal component belonging to `payment.internal` that executes the actual payment logic. `ordering` does not need to know `PaymentPortAdapter`, `PaymentProcessor`, or `JpaPaymentRepository`.

The design clearly separates:

- **External-facing API:** `payment.spi.PaymentPort`.
- **Implementation owned by `payment`:** `payment.internal.PaymentPortAdapter` and technical components.
- **Runtime connection point:** Spring can inject the bean implementing `PaymentPort` where needed; module verification evaluates **Java type relationships**, not merely whether injection works at runtime.

### 3.3. When Should You Create a Named Interface?

Named interfaces are useful when a module wants to provide multiple **stable contract groups** for different consumers. For example, `payment.spi` is dedicated to payment requests, while JPA components stay hidden. Publishing a dedicated API group helps reviewers see the exact interaction surface designed.

Do not create a named interface to "unlock" an entire `internal` package, as doing so turns repositories, entities, and adapters into inter-module contracts, defeating encapsulation.

## 4. Using `allowedDependencies` to Restrict the Source Module

A module having a published API still does not mean **every consuming module should use that API**. A project may stipulate that `ordering` only uses `catalog` and the `spi` named interface of `payment`.

Place this in `ordering/package-info.java`:

```java
// src/main/java/com/acme/shop/ordering/package-info.java
@ApplicationModule(
    allowedDependencies = {"catalog", "payment::spi"}
)
package com.acme.shop.ordering;

import org.springframework.modulith.ApplicationModule;
```

Meaning:

- `catalog`: `ordering` is permitted to depend on the `catalog` module through its published API.
- `payment::spi`: `ordering` is permitted to depend on the **named interface `spi` of the `payment` module**.
- The fact that `payment` has another default API such as `payment.PaymentFacade` does not automatically make that API allowed by the `payment::spi` declaration.

The `module::interface` syntax uses the **application module name** and **named interface name**, not a package path or class name. In the example, `payment::spi` corresponds to the named interface `spi` registered in the `payment` module.

A class using both allowed contracts:

```java
// src/main/java/com/acme/shop/ordering/OrderPlacement.java
package com.acme.shop.ordering;

import com.acme.shop.catalog.ProductCatalog;
import com.acme.shop.payment.spi.PaymentPort;

public class OrderPlacement {

    private final ProductCatalog products;
    private final PaymentPort payments;

    public OrderPlacement(ProductCatalog products, PaymentPort payments) {
        this.products = products;
        this.payments = payments;
    }

    public void place(Long productId, Long orderId) {
        if (!products.existsById(productId)) {
            throw new IllegalArgumentException("Unknown product");
        }
        payments.requestPayment(orderId);
    }
}
```

Here `ProductCatalog` is assumed to be a public interface in `catalog` with the method `boolean existsById(Long productId)`. The snippet focuses on dependency validity; order creation, transactions, payment guarantees, and business outcomes must be implemented/tested separately.

```mermaid
flowchart LR
    O["ordering.OrderPlacement"] -->|"catalog: allowed API"| C["catalog.ProductCatalog"]
    O -->|"payment::spi: allowed API"| P["payment.spi.PaymentPort"]
    A["payment.internal.PaymentPortAdapter"] -->|"implements"| P
    A --> R["payment.internal.PaymentProcessor"]
```

Dependency paths from `ordering` only reach authorized public contracts. `payment`'s implementation remains behind the module boundary.

## 5. How Does `verify()` Cross-Check Both Layers of Rules?

You can picture a dependency `A → B` being evaluated through these questions:

1. **Which module does the source type belong to?** For example, `ordering.OrderPlacement` belongs to `ordering`.
2. **Which module does the target type belong to, and where is it located?** For example, `payment.spi.PaymentPort` belongs to `payment` and resides in the `spi` named interface.
3. **Does the target type belong to a published API?** If it sits in an unpublished subpackage, that is an encapsulation violation.
4. **Is the source module allowed to depend on the target API?** If `allowedDependencies` is declared, the relationship must match the allowed modules/named interfaces list.
5. **Does it violate other architectural rules?** For instance, this otherwise valid dependency might contribute to a cycle between modules.

```mermaid
flowchart TD
    S["Static type reference from module A to B"] --> P{"Is target type a published API?"}
    P -->|"No"| F["Module boundary violation"]
    P -->|"Yes"| A{"Satisfies A's allowedDependencies?"}
    A -->|"No"| F
    A -->|"Yes"| C{"Does module graph have a cycle?"}
    C -->|"Yes"| F
    C -->|"No"| OK["Passes the rules under evaluation"]
```

The diagram is an **explanatory model**, not a guarantee of Spring Modulith's internal execution order. Verification operates on the module model and static dependencies detected in compiled code, using an architecture checking engine such as ArchUnit.

### How Does Omitting `allowedDependencies` Differ from Declaring It?

If no restriction list is declared, Spring Modulith does not by default forbid a module from depending on **any** other module. Relationships to published APIs can be accepted as long as they do not violate remaining rules. When adding `allowedDependencies`, the development team actively **narrows the dependency directions** the source module is permitted to have.

Therefore, switching from unrestricted to `allowedDependencies = {"catalog", "payment::spi"}` is an **architectural decision**: direct references to other modules not on the list will be checked and can be blocked. Adding a new entry to the list should only be done when it is an intentional architectural dependency direction.

## 6. Classification Table of Valid and Violating Dependencies

Suppose:

- `ordering` declares `allowedDependencies = {"catalog", "payment::spi"}`.
- `catalog.ProductCatalog` is the default API of `catalog`.
- `payment.spi.PaymentPort` belongs to the `spi` named interface.
- `payment.PaymentFacade` is another default API of `payment`.
- `payment.internal.JpaPaymentRepository` and `catalog.internal.ProductJpaRepository` are internal, unpublished types.

The relationships below are evaluated **individually**, assuming no other dependency cycles are created:

| Reference from `ordering` | Public API? | Within dependency permissions? | Expected result |
| --- | --- | --- | --- |
| `catalog.ProductCatalog` | Yes | Yes, via `catalog` | **Valid** |
| `payment.spi.PaymentPort` | Yes, via `spi` | Yes, via `payment::spi` | **Valid** |
| `payment.PaymentFacade` | Yes, via default API | Does not belong to listed `spi` named interface | **Allowed dependencies violation** |
| `payment.internal.JpaPaymentRepository` | No | No | **API boundary violation**, and fails allowed scope |
| `catalog.internal.ProductJpaRepository` | No | Module `catalog` is on the list | **API boundary violation** |
| `ordering.internal.OrderRepository` | Internal type of `ordering` itself | Not an inter-module dependency | Does not violate inter-module rules for this edge |
| `shipping.ShippingService` | May be `shipping`'s API | `shipping` is not listed | **Allowed dependencies violation** |

Note: a single relationship can **violate more than one constraint**. Actual messages depend on the tool version, so do not assume there will always be one or multiple error messages in a fixed order.

### Why Can `payment.PaymentFacade` Be Blocked Even Though It Is `public`?

`@NamedInterface("spi")` publishes the `spi` API group, while declaring `allowedDependencies = "payment::spi"` only permits `ordering` to depend on **that portion** of `payment`'s API. If `ordering` calls `PaymentFacade` in the default API outside the permitted scope, the `payment::spi` declaration does not cover that new relationship.

To let `ordering` use `PaymentFacade`, the team must re-evaluate responsibilities and update the dependency scope when appropriate. Do not automatically open full access just to stop a test from failing.

### Why Is `catalog.internal.ProductJpaRepository` Still Blocked?

`catalog` is listed in `allowedDependencies`, yet the repository lies in an unpublished internal package. **Being allowed to depend on a module does not mean being allowed to access all of its classes.**

This is a common mistake when developers look only at the source module's allowed-modules list and overlook the target module's API boundary.

## 7. Verifying with `ApplicationModules.verify()` in JUnit

Create an architecture test:

```java
// src/test/java/com/acme/shop/ModuleArchitectureTests.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void respectsNamedInterfacesAndAllowedDependencies() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify();
    }
}
```

Steps during execution:

1. `ApplicationModules.of(ShopApplication.class)` builds the application module model from the application.
2. `verify()` analyzes static type dependencies, checks against published APIs and `allowedDependencies`, and checks other architectural rules such as module cycles.
3. If there is a boundary- or list-violating reference, the test fails; if no violations are found, the test passes.

`verify()` is **static architecture verification**, so it typically does not need to start a full Spring application context or connect to a database just to run this test. The project still needs the appropriate Spring Modulith and JUnit configuration.

**Illustration of message meaning**, not verbatim output from a specific Spring Modulith version:

```text
Module dependency violation:
  Source: ordering.OrderPlacement
  Target: payment.PaymentFacade
  Rule: ordering only allows catalog and payment::spi

Module boundary violation:
  Source: ordering.OrderPlacement
  Target: payment.internal.JpaPaymentRepository
  Rule: target type is not part of the published API
```

When investigating real errors, focus on the **source module**, **target module**, **referencing type**, and **violated rule**. Use that information to fix the boundary or dependency direction intentionally.

## 8. Common Configuration Mistakes

### Mistake A — Placing `@NamedInterface` on the Wrong Package

Suppose you need to publish `payment.spi.PaymentPort`, yet place `@NamedInterface("spi")` on `payment.internal/package-info.java`. Then the `spi` interface name points to a **different** group of types than the intended contract. Place the annotation on the exact package containing the API to publish and re-check the interface name.

Similarly, creating `payment.spi.PaymentPort` without declaring the appropriate named interface does not automatically make the `payment.spi` subpackage a published API under the default configuration.

### Mistake B — Confusing `payment::spi` with a Package Path

`payment::spi` is syntax referencing a **module and a named interface**. It is not a Java classpath, `payment.spi`, or an arbitrary package. The name `payment` must match the module name detected by Spring Modulith; `spi` must match the declared interface name.

### Mistake C — Exposing Implementation Details to Make Tests Pass

For example, marking `payment.internal` as a named interface so `ordering` can access repositories and adapters. The test may stop failing on API exposure once configuration is widened, yet `payment`'s boundary is weakened. Publish **business contracts**, keeping repositories, entities, adapters, and technical configuration in the internal area.

### Mistake D — Opening `allowedDependencies` Too Broadly

When `ordering` acquires a new dependency on `shipping`, immediately adding `shipping` to the list without reviewing the design can mask a wrong-direction change. Determine whether the business flow should call another module directly, use a port, or communicate via events.

### Mistake E — Assuming Named Interfaces Eliminate Cycle Rules

If `ordering` uses `payment::spi`, while `payment` has a type referencing back to `ordering`'s API, the cycle `ordering → payment → ordering` can still form. Named interfaces protect the **API surface**; `allowedDependencies` protects **allowed dependency directions**; cycle checks protect the **overall graph structure**.

## 9. Fixing an Invalid Dependency Step by Step

Suppose a developer adds the following field to `ordering.OrderPlacement`:

```java
// Invalid with allowedDependencies = {"catalog", "payment::spi"}
private final com.acme.shop.payment.internal.JpaPaymentRepository repository;
```

To resolve it:

1. **Identify the business need:** does `ordering` need to request a payment, or does it actually need to operate on the payment table?
2. **Inspect published APIs:** does `payment.spi.PaymentPort` already satisfy that need?
3. **Fix the reference in the source module:** inject `PaymentPort` instead of `JpaPaymentRepository`.
4. **Keep processing in the owning module:** adapters/repositories in `payment.internal` handle calling infrastructure.
5. **Re-run `verify()`:** confirm no invalid API/list dependencies remain and no cycles were introduced.
6. **Run behavioral tests:** test order creation, payment requests, business errors, data, and events according to the design.

Example after fixing:

```java
package com.acme.shop.ordering;

import com.acme.shop.payment.spi.PaymentPort;

public class PaymentRequest {

    private final PaymentPort payments;

    public PaymentRequest(PaymentPort payments) {
        this.payments = payments;
    }

    public void request(Long orderId) {
        payments.requestPayment(orderId);
    }
}
```

This fix still creates a static dependency `ordering → payment`, but it goes through a published and permitted named interface. That keeps `ordering` independent of `payment`'s entities, repositories, and adapters.

## 10. Architecture Testing and Behavioral Testing Complement Each Other

`ModuleArchitectureTests` answers **"does the structure comply with module boundaries?"**. It does not confirm that order creation, payment, transactions, or events work properly.

| Testing layer | Core question | Example tools |
| --- | --- | --- |
| Architecture | Are unpublished APIs used, `allowedDependencies` exceeded, or module cycles created? | `ApplicationModules.verify()` |
| Module | Do beans and logic inside one module work properly? | `@ApplicationModuleTest`, unit tests |
| Events | Are events published, handled, and integrated with transactions as required? | Spring Modulith event/scenario testing |
| Data | Are mappings, repositories, transactions, and rollbacks correct? | Integration tests with an appropriate database |
| Integration | Do payment gateways, external APIs, and brokers work according to contract? | Integration/contract tests, Testcontainers when appropriate |

For example, `verify()` can confirm that `ordering` only references `payment.spi.PaymentPort`; it **does not guarantee** that Spring finds the right bean implementing `PaymentPort`, that the payment system responds accurately, or that transactions are handled safely. That belongs to behavioral and integration testing.

Dynamic dependencies over HTTP, message brokers, reflection, or two modules updating the same database table also **do not necessarily appear** as Java type edges between source and target modules. Architectural conventions, code reviews, integration tests, and data-ownership checks are needed to complement `verify()`.

## 11. Integrating Rules into a CI Quality Gate

Place the architecture test in `src/test/java`, so it runs with the project's standard test suite:

```bash
# Project using Maven Wrapper
./mvnw test

# Or project using Gradle Wrapper
./gradlew test
```

For pull requests, CI can execute the verification flow:

```mermaid
flowchart LR
    PR["Pull request"] --> BUILD["Build and run tests"]
    BUILD --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"Named interface / dependency violation"| BLOCK["Cannot merge"]
    ARCH -->|"Pass"| OTHER["Module / event / DB / integration tests"]
    OTHER -->|"Pass"| READY["Eligible to merge"]
    OTHER -->|"Fail"| BLOCK
```

Configure the test job as a **required check** on the protected branch so architectural errors truly block merging. If a developer replaces `PaymentPort` with `JpaPaymentRepository` or starts calling `payment.PaymentFacade` against declared permissions, `verify()` will fail the test in CI.

Do not disable or loosen `allowedDependencies` when CI turns red without identifying the root cause. Review the contract design and dependency flow first, then re-run both architecture tests and related business tests.

## 12. Self-Check Exercises

Use the following configuration:

- `ordering`: `@ApplicationModule(allowedDependencies = {"catalog", "payment::spi"})`.
- `payment.spi` is published with `@NamedInterface("spi")`.
- `payment.PaymentFacade` is the default API, not part of the `spi` named interface.
- `payment.internal.JpaPaymentRepository` is unpublished.
- `catalog.ProductCatalog` is the default API; `catalog.internal.JpaProductCatalog` is an internal implementation.

**Question 1.** `ordering` injects `payment.spi.PaymentPort`. Is the relationship valid?

**Answer:** Yes, for this edge alone: the target type lies in a published named interface and `ordering` is allowed to use `payment::spi`. You still need to check the entire graph for cycles or other violations.

**Question 2.** `ordering` calls `payment.PaymentFacade`, a `public` type in the `payment` root package. Is this valid?

**Answer:** No, under the stated restriction configuration. `PaymentFacade` is a public API, yet `ordering` is only permitted the `payment::spi` portion of `payment`, not that default API.

**Question 3.** `ordering` injects `catalog.internal.JpaProductCatalog`, even though it is allowed to depend on `catalog`. Why can `verify()` fail?

**Answer:** Because `catalog.internal.JpaProductCatalog` is an unpublished internal implementation. Permission to depend on a module does not automatically open internal APIs.

**Question 4.** If `payment` depends back on a type in `ordering`, does using only public APIs for every reference guarantee `verify()` will pass?

**Answer:** No. If both edges `ordering → payment` and `payment → ordering` exist, the graph has a cycle and can fail on the acyclicity rule.

**Question 5.** The architecture verification test has passed. Can payment event and database tests be skipped?

**Answer:** No. `verify()` does not verify whether events are handled properly, repositories query correctly, or transactions succeed. `@ApplicationModuleTest` and appropriate event, database, and integration tests are required.

**Takeaway:** `@NamedInterface` determines **which portion of the target module's API is published**; `allowedDependencies` determines **which portion the source module is allowed to depend on**. The `module::interface` syntax lets you restrict to a specific named interface. `ApplicationModules.verify()` verifies static relationships along with the acyclicity rule; combine it with module, event, data, and integration tests and required CI checks to keep Spring Modulith boundaries aligned with design across every change.
