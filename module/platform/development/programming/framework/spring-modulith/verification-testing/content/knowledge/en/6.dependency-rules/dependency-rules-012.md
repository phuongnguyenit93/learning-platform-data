# Recording Allowed Dependencies in the Module Model

In Spring Modulith, module A using module B's API is **not a violation by default**. An e-commerce application may need `orders` to use `inventory` to check stock and `payments` to process payments. The problem to solve is: **how to explicitly record which dependency directions are intentionally allowed by design**, and make any new, undesigned reference get caught during architectural verification?

Spring Modulith provides `@ApplicationModule(allowedDependencies = ...)` to restrict **which application modules or named interfaces a module is allowed to depend on**. When paired with `ApplicationModules.verify()`, this policy becomes an **automatically checkable rule**, rather than existing only on diagrams or design docs.

This lesson belongs to the **Dependency rules** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. The course aims at verifying architectural boundaries with `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, event testing, database testing, and integration testing, combined with CI quality gates to prevent invalid dependencies and regressions. This lesson focuses on **how to record allowed dependencies in the module model**: syntax, meaning, restriction scope, verification, and maintenance workflows as business requirements evolve.

## 1. Two Distinct Sets of Relationships: Actual vs. Allowed

Suppose there are three application modules:

- `orders`: accepts and processes orders.
- `inventory`: checks and manages stock.
- `payments`: authorizes and records payments.

In Java code, `orders.OrderCheckoutService` may use `inventory.StockLookup` and `payments.PaymentGateway`. Then the **actual dependency** graph has two edges:

```mermaid
flowchart LR
    O["orders"] -->|"StockLookup"| I["inventory"]
    O -->|"PaymentGateway"| P["payments"]
```

We need another concept: **the allowed-dependencies policy**. For instance, the architecture team decides that `orders` may only use public APIs from `inventory` and `payments`, and must not directly call `notifications` or `shipping`.

```text
Observed dependencies:
  orders -> inventory
  orders -> payments

Allowed dependencies:
  orders -> inventory
  orders -> payments

Not permitted to add:
  orders -> notifications
  orders -> shipping
```

Core points:

1. **An actual edge** appears when code in A references a type or member owned by B.
2. **An allowed edge** is a boundary declared by architectural policy.
3. An edge present in the allowlist **does not necessarily exist in code yet**.
4. An edge present in code yet **outside the allowlist** violates the established rule.

In set terms, we want **the set of actual edges originating from A to lie within the set of targets A is permitted to use**, while all edges must also satisfy API rules and acyclicity.

**Scope note:** These are relationships **between application modules recognized by the Spring Modulith model**. `java.util.List`, `java.math.BigDecimal`, or Spring Framework annotations do not become business application modules of the application merely because Java code uses them.

## 2. Application Module Structure in the Example

Consider a Spring Boot application:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── package-info.java
│   ├── OrderCheckoutService.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── availability
│   │   ├── package-info.java
│   │   └── StockLookup.java
│   └── internal
│       ├── DefaultStockLookup.java
│       └── InventoryRepository.java
├── payments
│   ├── PaymentGateway.java
│   ├── PaymentResult.java
│   └── internal
│       └── DefaultPaymentGateway.java
└── notifications
    ├── NotificationPublisher.java
    └── internal
        └── EmailNotificationPublisher.java
```

Under default detection conventions, `orders`, `inventory`, `payments`, and `notifications` are four direct sub-package application modules beneath the application package.

In a typical closed module:

- Types in the module's **root package**, such as `payments.PaymentGateway`, belong to its default API.
- Types in **sub-packages**, such as `inventory.internal.InventoryRepository`, do not automatically become an API for other modules.
- Sub-packages can be **exposed via named interfaces**, such as `inventory.availability`.

Example application class:

```java
// com/example/shop/ShopApplication.java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

The examples below emphasize **architectural contracts**, so implementations use stubbed data for illustration. When building a real product, the inventory/payment components need repositories, transactions, idempotency, and appropriate integration tests.

## 3. Recording Allowed Dependencies with `@ApplicationModule`

`@ApplicationModule` can be placed in `package-info.java` at the module's root package. For `orders`:

```java
// com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "inventory::availability", "payments" }
)
package com.example.shop.orders;
```

This declaration has two entries:

| Value | Meaning |
| --- | --- |
| `"inventory::availability"` | `orders` is allowed to depend on the exposed **`availability` named interface** of `inventory` |
| `"payments"` | `orders` is allowed to depend on the exposed default API of the `payments` application module |

This is the **list of allowed dependencies** for `orders`, not a list of beans Spring will inject or a module initialization order.

Identifier strings in `allowedDependencies` must match **application module/named interface names in the Spring Modulith model**. Do not use a full Java package name like `com.example.shop.inventory` or an arbitrary file path in place of the module identifier when the model names the module `inventory`.

**Note:** if no restriction list is declared, Spring Modulith can still check for cycles and module API violations; that does not mean **zero dependencies are allowed by default**. `allowedDependencies` is a way to add an explicit restriction, distinct from having no allowlist configured. To strictly enforce a rule that "a module may not depend on any other module," verify the specific policy or add an appropriate ArchUnit rule rather than assuming an empty default array forbids all dependencies.

## 4. Expose a Named Interface Before Permitting Its Use

The declaration `"inventory::availability"` is only meaningful if the `inventory` module actually exposes a named interface named `availability`.

Create `package-info.java`:

```java
// com/example/shop/inventory/availability/package-info.java
@org.springframework.modulith.NamedInterface("availability")
package com.example.shop.inventory.availability;
```

And place the public contract in the same package:

```java
// com/example/shop/inventory/availability/StockLookup.java
package com.example.shop.inventory.availability;

public interface StockLookup {
    boolean available(String sku, int quantity);
}
```

The implementation stays internal to `inventory`:

```java
// com/example/shop/inventory/internal/DefaultStockLookup.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.availability.StockLookup;
import org.springframework.stereotype.Component;

@Component
class DefaultStockLookup implements StockLookup {

    @Override
    public boolean available(String sku, int quantity) {
        // Simple example, not representative of production inventory logic.
        return "SKU-001".equals(sku) && quantity > 0 && quantity <= 10;
    }
}
```

The `StockLookup` type belongs to **`inventory::availability`**, exposed externally by `inventory`. Meanwhile, `DefaultStockLookup` is an implementation detail and does not need to appear in `orders` code.

**Crucial distinction:**

- **A Java interface** is `interface StockLookup`, a Java type used for method calls or bean injection.
- **A Spring Modulith named interface** is **a group of types exposed** at a module boundary, marked with `@NamedInterface("availability")`.

Both contain the word *interface*, yet they are **not the same concept**. One named interface can hold multiple classes, records, enums, or Java interfaces; `StockLookup` is just one type residing inside that named interface.

## 5. Another Module's Default API: `payments`

The `payments` module provides types in its root package:

```java
// com/example/shop/payments/PaymentResult.java
package com.example.shop.payments;

public record PaymentResult(boolean authorized, String reference) {}
```

```java
// com/example/shop/payments/PaymentGateway.java
package com.example.shop.payments;

import java.math.BigDecimal;

public interface PaymentGateway {
    PaymentResult authorize(String orderId, BigDecimal amount);
}
```

And its internal implementation:

```java
// com/example/shop/payments/internal/DefaultPaymentGateway.java
package com.example.shop.payments.internal;

import com.example.shop.payments.PaymentGateway;
import com.example.shop.payments.PaymentResult;
import java.math.BigDecimal;
import org.springframework.stereotype.Component;

@Component
class DefaultPaymentGateway implements PaymentGateway {

    @Override
    public PaymentResult authorize(String orderId, BigDecimal amount) {
        boolean authorized = amount.signum() > 0;
        return new PaymentResult(authorized,
                authorized ? "PAY-" + orderId : null);
    }
}
```

`orders` is permitted to use `payments`'s default API by the declared `allowedDependencies = { "inventory::availability", "payments" }` policy. However, **permission to use the API does not grant access to any internal package of `payments`**.

In a closed module, `payments.internal.DefaultPaymentGateway` remains an implementation detail; the `"payments"` policy does not mean "freely import any Java class in payments".

## 6. Cross-Checking Actual Dependencies Against Policy

The `orders` module has a service:

```java
// com/example/shop/orders/OrderCheckoutService.java
package com.example.shop.orders;

import com.example.shop.inventory.availability.StockLookup;
import com.example.shop.payments.PaymentGateway;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
public class OrderCheckoutService {

    private final StockLookup stockLookup;
    private final PaymentGateway payments;

    public OrderCheckoutService(
            StockLookup stockLookup, PaymentGateway payments) {
        this.stockLookup = stockLookup;
        this.payments = payments;
    }

    public boolean checkout(
            String orderId, String sku, int quantity, BigDecimal amount) {

        if (orderId == null || orderId.isBlank()
                || quantity <= 0 || amount == null || amount.signum() <= 0) {
            return false;
        }
        if (!stockLookup.available(sku, quantity)) {
            return false;
        }
        return payments.authorize(orderId, amount).authorized();
    }
}
```

From the constructor and calls, the model has two edges:

```mermaid
flowchart LR
    O["orders"] --> I["inventory::availability"]
    O --> P["payments (default API)"]
```

Each edge can be checked:

1. `orders → inventory::availability`: **complies** with the allowed list and exposed API surface.
2. `orders → payments`: **complies** with the allowed list, with `PaymentGateway` as the default API.
3. There is no `orders → notifications` reference from this example class.

**Important:** in this illustration, `checkout()` calls two systems sequentially, yet this code does not guarantee a safe distributed business transaction. If payment succeeds while persisting the order fails, a real application needs compensation, idempotency, or an appropriate consistency strategy. Architectural dependency policies **do not replace** business transaction testing.

## 7. Three Common Violations Even When Java Still Compiles

### 7.1. Using a Module Not in the Allowed List

Suppose `orders` begins importing:

```java
// Anti-pattern code in orders:
import com.example.shop.notifications.NotificationPublisher;

class CheckoutNotifier {
    private NotificationPublisher publisher;
}
```

This is an **`orders → notifications`** edge, yet `orders`'s policy only lists `inventory::availability` and `payments`. Therefore it **violates `allowedDependencies`**.

Do not "fix" it by adding `"notifications"` to the list just to get a green test. Ask whether `orders` truly must call notifications directly, or whether sending notifications can be handled by an event-listening module.

### 7.2. Calling Internals of an Already-Permitted Module

Example:

```java
// Anti-pattern code in orders:
import com.example.shop.payments.internal.DefaultPaymentGateway;
```

The `payments` module is in the allowed list, yet `DefaultPaymentGateway` lives in `payments.internal`, **not the exposed default API**. With a standard closed module, this is a boundary violation even if the class has the `public` Java modifier (in this example the class is also package-private, so the Java compiler already blocks cross-package imports).

To illustrate a case where **the Java compiler passes while the architecture forbids it**, suppose `payments.internal.PaymentDebugTools` is declared `public`. `orders` still must not reference it merely because the module name `payments` appears in `allowedDependencies`.

### 7.3. Using a Sub-Package Other Than the Permitted Named Interface

Suppose `inventory` also exposes a `reporting` named interface containing `inventory.reporting.StockReportReader`. `orders` writes:

```java
// Anti-pattern code in orders:
import com.example.shop.inventory.reporting.StockReportReader;
```

If `orders` is only permitted `inventory::availability`, it **cannot use `inventory::reporting`**. The fact that both packages belong to the `inventory` application module does not automatically broaden the allowlist.

To gain additional access, evaluate the requirement and update the architectural policy **intentionally**; never blindly switch to `allowedDependencies = "inventory"` without assessing the API surface impact.

### Quick Verification Table

| Reference in `orders` | Example policy | Verdict |
| --- | --- | --- |
| `inventory.availability.StockLookup` | `inventory::availability` | Allowed |
| `payments.PaymentGateway` | `payments` | Allowed |
| `payments.internal.PaymentDebugTools` | `payments`, but internal type | Closed-module API violation |
| `inventory.reporting.StockReportReader` | `inventory::availability` only | Named interface / allowlist violation |
| `notifications.NotificationPublisher` | `notifications` not listed | Allowed-dependencies violation |
| `java.util.UUID` or `BigDecimal` | Not an application module of the app | Does not create an edge between business application modules |

## 8. Allowed Dependencies Must Still Be Acyclic

Suppose the development team permits:

```text
orders -> payments
payments -> orders
```

Even when both modules list the other in `allowedDependencies`, **the `orders ↔ payments` dependency cycle still exists**.

```mermaid
flowchart LR
    O[orders] --> P[payments]
    P --> O
```

Spring Modulith checks **acyclicity** among application modules as an independent architectural rule. `allowedDependencies` only restricts **which edges are allowed**; it does not legitimize arbitrary graph shapes.

Example where `payments` consumes an event type owned by `orders`:

```java
// com/example/shop/orders/OrderSubmitted.java
package com.example.shop.orders;

public record OrderSubmitted(String orderId) {}
```

```java
// com/example/shop/payments/internal/OrderSubmittedListener.java
package com.example.shop.payments.internal;

import com.example.shop.orders.OrderSubmitted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderSubmittedListener {

    @EventListener
    void on(OrderSubmitted event) {
        // Illustrative listener only, no real payment processing yet.
    }
}
```

The listener creates **`payments → orders`** because the `OrderSubmitted` parameter is a type belonging to `orders`. Meanwhile, `OrderCheckoutService` still uses `payments.PaymentGateway`, so **`orders → payments`** still exists. This is a cycle.

**Events do not automatically remove Java type dependencies.** If organizing around events, choose event ownership and reference directions so no cycle remains, rather than merely swapping synchronous calls for `@EventListener`.

## 9. Recording a Policy Does Not Create Spring Bean Dependencies

Declaring:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "inventory::availability", "payments" }
)
package com.example.shop.orders;
```

only describes an **architectural rule**; it does not mean:

- Spring automatically injects `StockLookup` or `PaymentGateway` into every class in `orders`.
- Spring automatically registers beans of `inventory`/`payments` merely because both names are listed.
- Modules are bootstrapped in a specific order based on the policy strings.
- Spring Modulith automatically tests SQL, REST, brokers, or data in other modules from this declaration alone.
- Every listed module is definitely already used in code.

In the example, it is `OrderCheckoutService`'s `StockLookup` and `PaymentGateway` fields/constructors that create the actual Java edges. Spring DI locates matching beans when building the context; that is a separate runtime mechanism from **verifying the module graph**.

### Read from the Model Rather Than Guessing from Package Names

In verification tests, `ApplicationModules.of(ShopApplication.class)` builds the model of detected application modules. When a project customizes how modules or module names are determined, use **the exact names recognized by the model** when declaring `allowedDependencies`. Do not assume any arbitrary directory, sub-package, or Maven module is a Spring Modulith application module.

For modules with multiple API surfaces, proactively define what constitutes the **default API**, what constitutes a **named interface**, and what stays internal forever. This is a design step before writing allowlists.

## 10. Verifying the Policy with `ApplicationModules.verify()`

A small JUnit test can turn that policy into an enforced constraint in the project:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesDeclaredModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

According to the applied rules, `verify()` checks:

1. **No dependency cycles** between application modules.
2. **No accessing internals** of other modules outside published APIs.
3. **No referencing application modules/named interfaces outside `allowedDependencies`** when that list is constrained.

In the valid example state, `orders` only uses `StockLookup` from `inventory::availability` and `PaymentGateway` from `payments`, so these edges **comply with the policy**. If a developer adds `notifications.NotificationPublisher` into `orders`, the architecture test should be expected to report an allowlist violation, provided the module/edge is recognized and no exception configuration alters the rule.

**`verify()` does not need to boot the full Spring application context** just to analyze boundaries; it operates on the application's structural model. A context booting cleanly does not prove the allowlist is valid. Similarly, passing architecture tests does not mean payment business logic, transactions, and inventory data are accurate.

## 11. Observing Policy and Verification Results Across Scenarios

Suppose `orders` previously has:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "inventory::availability", "payments" }
)
package com.example.shop.orders;
```

A series of changes can lead to:

| Change | Architectural expectation |
| --- | --- |
| `orders` adds a call to `inventory.availability.StockLookup.available(...)` | Allowed because it matches the named interface |
| `orders` removes all usage of `payments` while keeping `"payments"` in the allowlist | Does not create an edge; the allow policy may be broader than current usage |
| `orders` adds `shipping.ShippingCalculator` from another application module | Violates `allowedDependencies` because `shipping` is not allowlisted |
| `orders` uses `inventory.internal.InventoryRepository` | Violates internal API boundary even though `inventory` is partially allowed |
| `payments` starts using `orders.OrderSubmitted` | Risks creating a cycle because `orders` still depends on `payments` |
| `orders` only stores `String topic = "notifications.send"` | Does not infer a Java edge `orders → notifications` from the string alone |

Looking at the table, it is clear that **allowed ≠ currently used** and **allowed at the module-name level ≠ free to use internal implementations**.

If an organization wants policies to stay tight around actual usage, review allowlist entries that no longer have any consumers. Still, keeping a permission intentionally reserved for an upcoming extension remains a valid architectural choice; `verify()` does not by default require every entry in `allowedDependencies` to correspond to an active edge.

## 12. Updating Policy When Developing New Features

Example new requirement: after checkout succeeds, `orders` needs the shipping cost from the `shipping` module. There are three lines of analysis:

### Option A: Add an Allowed Dependency

If the business flow truly needs a synchronous result:

```java
// com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory::availability",
        "payments",
        "shipping"
    }
)
package com.example.shop.orders;
```

Before updating, confirm `shipping` exposes an appropriate API, no reverse edge forms a cycle, and module/integration tests verify the business logic.

### Option B: Restrict to One Named Interface of `shipping`

If `shipping` has multiple APIs, only a slice should be opened to `orders`. `shipping` can place the contract in `shipping.quotes` and expose `@NamedInterface("quotes")`. Then the policy can use `"shipping::quotes"` instead of `"shipping"`.

The prerequisite is that both `@NamedInterface` and the needed types reside in the right package; editing the string in `allowedDependencies` without exposing the matching API is insufficient.

### Option C: Add No Java Edge from `orders`, Use an Event Contract Instead

If `orders` only needs to announce "order confirmed" so `shipping` creates a shipment task itself, you can use an `orders.OrderConfirmed` event and a listener in `shipping`. Yet once `shipping` imports `orders`'s event type, the Java dependency direction becomes **`shipping → orders`**, not zero edges.

Choose according to **communication requirements**: whether an immediate result is needed, which transaction owns state, and how errors and retries behave. Do not choose events merely to avoid adding one name to an allowlist.

### Policy Change Evaluation Workflow

1. Identify **the genuine business need** and which module owns the required capability.
2. Identify **the desired dependency direction**, checking existing edges that might form cycles.
3. Define **the minimal API**: root package or a named interface to expose.
4. Update `allowedDependencies` with exact module/named-interface names.
5. Add or modify calling code to **use only public APIs**, never internal entities/repositories.
6. Run `ApplicationModules.verify()`, module tests, and necessary integration tests.
7. Review policy updates as **architectural changes**, not as a "test fix" tweak.

## 13. Accounting for Dependencies from Events, Databases, and Configuration

`allowedDependencies` is a mechanism controlling **architectural dependencies between recognized application modules**. In a Spring Modulith application, other relationships must also be documented even though they **do not necessarily appear as Java-type edges**:

| Mechanism | Example | Can create a Java edge? | Additional checks needed |
| --- | --- | --- | --- |
| Constructor injection of B's interface | `private final PaymentGateway gateway;` | Yes, due to B's type | Module boundary and Spring wiring |
| Event listener receiving B's event type | `void on(PaymentAuthorized event)` | Yes, if type belongs to B | Payload, event timing, retries |
| Storing an ID only | `String paymentId` | Not inferred from value alone | Validity, ID lifecycle |
| SQL strings | `"select ... from inventory_stock"` | Does not itself name a type in B | Table/schema ownership, migrations |
| Bean names | `getBean("paymentGateway")` | Does not infer B's type from string alone | Context tests, profile/bean resolution |
| Reflection by class name | `Class.forName(configuredType)` | Does not itself infer target type B from string | Config tests, implementation allowlists |
| External broker topics | `"payment.authorized"` | Does not itself name a type in B | Schema/versioning, consumer integration |

**Accurate conclusion:** `verify()` passing confirms the rules it executes found no violations within the scope of analyzed relationships; it **does not** prove all SQL, topics, resources, bean names, or business workflows are free of hidden coupling.

Therefore, "recording allowed dependencies" has two complementary layers of practice:

- **Module/code model:** `@ApplicationModule(allowedDependencies=...)`, `@NamedInterface`, and architecture tests.
- **Runtime/data contracts:** ownership docs, event/API/database schema contracts, and corresponding integration/contract tests.

Never mask an internal Java dependency behind reflection strings or SQL just to turn architecture tests green; doing so only delays catching bugs.

## 14. What Does `@ApplicationModuleTest` Verify?

Once policy permits `orders` to use `inventory::availability` and `payments`, you can test how the beans collaborate:

```java
// src/test/java/com/example/shop/orders/OrdersModuleTests.java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersModuleTests {

    @Autowired
    OrderCheckoutService checkout;

    @Test
    void usesOnlyItsModeledDirectDependencies() {
        assertTrue(checkout.checkout(
                "ORDER-1", "SKU-001", 2, new BigDecimal("250.00")));

        assertFalse(checkout.checkout(
                "ORDER-2", "MISSING", 2, new BigDecimal("250.00")));
    }
}
```

With the stub implementations in this lesson, this test exercises Spring wiring from `orders` to `inventory` and `payments`, along with simple business outcomes. `DIRECT_DEPENDENCIES` adds the model's direct dependency modules to the test context.

**This is not a standalone allowlist verification.** `@ApplicationModuleTest` is for testing Spring contexts and module-scoped behavior; `ApplicationModules.verify()` is the direct quality gate for boundary rules. Run **both**.

In a real system, tests need database fixtures and assertions on reservations/payments, transactions, and idempotency. If integrating events, test publication, consumption, and handling; if using after-commit listeners, ensure the test scenario actually commits the transaction so listeners trigger as designed.

## 15. Overly Broad Policies Are Also a Risk

Suppose a development team writes:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory",
        "payments",
        "customers",
        "shipping",
        "notifications",
        "reporting"
    }
)
package com.example.shop.orders;
```

This policy may still be technically compliant if the names are valid, yet it **loses its restrictive value** when nearly every module sits on the allowlist. A developer accidentally adding a reference to `reporting` will be hard to flag as misdirected if that name is already broadly allowed.

Review warning signs:

- Every test failure is "resolved" by adding a module name to `allowedDependencies` without evaluating domain responsibility.
- Instead of small named interfaces, every consumer gets broader access to B's root API than needed.
- A module accumulates too many direct dependencies; a minor change in B ripples everywhere.
- A reverse edge forms a cycle while reviewers only glance at per-module allowlists.
- Documentation claims "module A is independent of B" while code already references B's API.

A sufficiently tight policy should start from **capabilities a module truly needs**, not a pre-populated list of modules added to avoid future test failures.

## 16. CI Quality Gates for Allowed Dependencies

An illustrative pipeline:

```text
Pull request
    |
    v
Compile Java source and test classes
    |
    v
JUnit ModularityTests
    '-- ApplicationModules.of(...).verify()
          |-- No application module used outside allowedDependencies?
          |-- Only public API / named interfaces accessed?
          '-- No dependency cycles created?
    |
    v
JUnit unit tests
    '-- Order logic, input data, return values
    |
    v
@ApplicationModuleTest
    '-- Spring bean wiring and module-scoped business behavior
    |
    v
Integration tests
    '-- Databases, transactions, events, external systems
    |
    v
Merge when required quality gates PASS
```

In a standard Maven project, an illustrative test command is:

```bash
mvn test
```

With Gradle:

```bash
./gradlew test
```

These are **example commands**, not executed project results. Ensure `ModularityTests` is actually collected by the test runner and the CI job does not bypass it via `skipTests` or misconfigured test filters.

**PR review rule:** treat every `allowedDependencies` change as an architectural decision. Reviewers should see the newly permitted module name, business rationale, APIs used, architecture test results, and cycle risk. Avoid bundling allowlist expansions with unrelated implementation changes that obscure scope.

## 17. Workflow When `verify()` Reports a Violation

When CI reports an invalid dependency from `orders`:

1. **Read the exact failing path.** Identify the class and type/member creating the edge; do not look only at the module name in the exception.
2. **Classify the error:** missing from allowlist, using an internal package, wrong named interface, or cycle?
3. **Locate the right capability-owning module.** Should it use `inventory.availability.StockLookup` or call a different module's API?
4. **Check contract ownership.** If the type sits in `inventory.internal`, module B should expose an appropriate facade/named interface instead of A accessing the implementation directly.
5. **Inspect the current graph** before adding permissions. If B already depends on A, adding `A → B` immediately creates a cycle.
6. **Pick the fix:** redirect the reference to a permitted API, adjust dependency direction, translate DTOs at the boundary, use properly directed events, or make a justified allowlist update.
7. **Re-run `verify()`** and related module/integration tests; keep the check in CI to catch regressions.

Never fix an internal API error by moving an `internal` class into the root package merely to make importing easier. Exposing a type in the API means **committing a contract surface** to consumers; consider that type's stability and responsibility.

## 18. Practice Exercises

Suppose `orders` has:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "inventory::availability", "payments" }
)
package com.example.shop.orders;
```

`inventory.availability` is an exposed named interface, `payments` has its default API in the root package, and both are closed modules under standard conventions.

### Exercise 1 — Does Permitted Mean Already Used?

`orders` does not call any type in `payments` yet, while `"payments"` is in the allowlist.

**Question:** Does an actual `orders → payments` edge exist yet?

**Answer:** **Cannot conclude yes** from the policy alone. `"payments"` records **permission to depend**, creating no Java calls or fields. You must inspect actual code to confirm an edge exists.

### Exercise 2 — Right Module, Wrong Package

`orders` uses `inventory.internal.InventoryRepository`, which has a `public` modifier.

**Question:** Is this permitted because `inventory` appears in the allowlist?

**Answer:** **No.** `inventory::availability` only exposes the availability API group. `inventory.internal` is unexposed; a `public` Java class does not automatically become a Spring Modulith API.

### Exercise 3 — Default API and Named Interface

`orders` uses `payments.PaymentGateway` in the root package and `inventory.availability.StockLookup` in the named interface.

**Question:** Do these two edges match the allowlist?

**Answer:** **Yes**, under the lesson's assumptions. `"payments"` permits the payments module's default API; `"inventory::availability"` permits the availability named interface.

### Exercise 4 — Does Bidirectional Permission Eliminate Cycles?

`orders` uses `payments.PaymentGateway`; `payments` starts using `orders.OrderSubmitted`, and both modules list the other in `allowedDependencies`.

**Question:** Can the architecture be considered valid because both edges are allowlisted?

**Answer:** **No.** `orders → payments → orders` is a cycle. Per-edge allow policies do not override the acyclicity rule.

### Exercise 5 — String-Based Configuration

`orders` calls `applicationContext.getBean("notificationPublisher")` without importing any type from `notifications`. `verify()` passes.

**Question:** Can we say there is zero dependency on `notifications`?

**Answer:** **No.** Runtime coupling via bean name can exist that Java type analysis does not infer from the string. Test bean wiring, consider a typed public API, and review real architectural policies.

### Exercise 6 — How Should an Allowlist Change Be Reviewed?

The team wants to add `"shipping"` to `orders`'s allowlist to call `shipping.ShippingCalculator`.

**Question:** What steps should happen before adding the name to the policy annotation/config?

**Answer:** Verify whether the business requirement needs synchronous communication, whether `ShippingCalculator` is genuinely `shipping`'s published API, whether `shipping` currently depends back on `orders`, and whether to restrict to a named interface or permit the whole default API. Then update `package-info.java`, run `verify()`, and run required integration tests.

## 19. Summary

**Recording allowed dependencies** means modeling **the dependency directions your architecture accepts** and placing that policy in source code so it can be verified. In Spring Modulith, `@ApplicationModule(allowedDependencies = ...)` specifies which modules or named interfaces a module may use; `@NamedInterface` exposes a specific slice of an API; and `ApplicationModules.verify()` catches dependencies outside the allowlist, internal accesses, or cycles under the active rules.

The most important takeaways are that **permission to depend does not create an actual dependency**, and **a permitted dependency must still go through a valid API without creating cycles**. As the architecture evolves, update contracts and policies intentionally, then verify with `ApplicationModules.verify()`, `@ApplicationModuleTest`, and integration tests for events, databases, and transactions. Keeping these tests in CI quality gates preserves boundary decisions as the system grows.

## References

- [Spring Modulith — Fundamentals: Application Modules, Named Interfaces, Allowed Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [ArchUnit User Guide — Dependencies and Architecture Rules](https://www.archunit.org/userguide/html/000_Index.html)
