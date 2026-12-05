# Verifying Named Interfaces in the Model

## Learning Objectives

After this lesson, you will be able to:

1. Explain what a **named interface** is and why Spring Modulith distinguishes between the default API and additional APIs exposed from sub-packages.
2. Declare a named interface using `@NamedInterface` in `package-info.java`.
3. Read detected named interfaces from `ApplicationModule.getNamedInterfaces()`, look them up by name, and determine which Java types are exposed.
4. Write tests confirming that an API is present in the expected named interface while catching cases where an API is accidentally exposed or hidden.
5. Connect named interfaces with `@ApplicationModule(allowedDependencies = ...)` and `ApplicationModules.verify()` to enforce module boundaries in CI.

This lesson belongs to the **ApplicationModules** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. When verifying Spring Modulith architecture, knowing that a module exists is not enough: you also need to know **which types of the module are permitted to serve as contracts for other modules**. Named interfaces are the tool for describing and verifying those contracts at the source code level.

## 1. Why Are Named Interfaces Needed?

Consider a sales system with `orders` and `billing` modules. The `orders` module contains three groups of types:

- `orders.OrderManagement`: public API in the module's root package.
- `orders.spi.OrderLookup`: an order lookup contract for certain other modules to use.
- `orders.internal.OrderRepository`: storage details meant only for `orders`.

Under the default **closed** module structure, public types placed directly in the root package (`orders`) form the **default API**. Types located in sub-packages (`orders.spi`, `orders.internal`) are not accessible from other modules by default, even when declared `public` in Java.

We want `billing` to use `OrderLookup` while still preventing `billing` from accessing `OrderRepository`. Putting every interface into the root package can make the contract overly broad. With `@NamedInterface("spi")`, we separately expose the contract group inside the `orders.spi` package.

| Source Code Part | Role | Accessible by Other Modules Under Default Config? |
| --- | --- | --- |
| `orders.OrderManagement` | Default API (unnamed interface) | Yes, for public types |
| `orders.spi.OrderLookup` without annotation | Sub-package, internal by default | No |
| `orders.spi.OrderLookup` when `orders.spi` has `@NamedInterface("spi")` | Additional API named `spi` | Yes, unless restricted by stricter dependency rules |
| `orders.internal.OrderRepository` | Implementation detail | No |

**A named interface is not necessarily a Java `interface`.** It is an **exposed group of types** in the Spring Modulith model: that group may contain Java interfaces, classes, records, or other suitable types. Marking a type `public` only controls Java visibility; it does not automatically make that type a valid application module API.

## 2. Sample Source Code Organization

We use a `com.example.shop` application with two sibling modules:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/                          <- orders module
│   ├── OrderManagement.java        <- default API
│   ├── spi/
│   │   ├── package-info.java       <- @NamedInterface("spi")
│   │   └── OrderLookup.java        <- additional API
│   └── internal/
│       ├── OrderRepository.java    <- internal
│       └── InMemoryOrderLookup.java
└── billing/                         <- billing module
    ├── package-info.java           <- allowedDependencies
    └── internal/
        └── BillingService.java
```

```mermaid
flowchart LR
    B["billing"] -->|"may only use orders::spi"| S["orders.spi<br/>OrderLookup"]
    subgraph O["orders"]
        A["Default API<br/>OrderManagement"]
        S
        I["internal<br/>OrderRepository"]
    end
```

In this model, `orders.spi` **does not become a new application module**. It is a **named interface of the `orders` module**, meaning a named exposed API surface. `orders.internal` remains internal and does not belong to `spi`.

The application class resides in the root package:

```java
// src/main/java/com/example/shop/ShopApplication.java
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

With default module detection, Spring Modulith recognizes `orders` and `billing` from the direct sub-packages of `com.example.shop`.

## 3. Exposing `orders.spi` with `@NamedInterface`

Place `package-info.java` **inside the package to expose**, namely `com.example.shop.orders.spi`:

```java
// src/main/java/com/example/shop/orders/spi/package-info.java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.orders.spi;
```

Declare a type in this package:

```java
// src/main/java/com/example/shop/orders/spi/OrderLookup.java
package com.example.shop.orders.spi;

public interface OrderLookup {
    boolean exists(String orderId);
}
```

At the same time, the module still has its default API in the root package:

```java
// src/main/java/com/example/shop/orders/OrderManagement.java
package com.example.shop.orders;

public interface OrderManagement {
    void placeOrder(String orderId);
}
```

And the internal implementation:

```java
// src/main/java/com/example/shop/orders/internal/OrderRepository.java
package com.example.shop.orders.internal;

public interface OrderRepository {
    boolean contains(String orderId);
}
```

```java
// src/main/java/com/example/shop/orders/internal/InMemoryOrderLookup.java
package com.example.shop.orders.internal;

import com.example.shop.orders.spi.OrderLookup;
import org.springframework.stereotype.Service;

@Service
class InMemoryOrderLookup implements OrderLookup {

    @Override
    public boolean exists(String orderId) {
        // Merely a mock implementation for the example.
        return orderId != null && !orderId.isBlank();
    }
}
```

`@NamedInterface("spi")` includes the types in `orders.spi` in the `spi` named interface of `orders`. The annotation does not create beans or implement `OrderLookup` on Spring's behalf. Whether `InMemoryOrderLookup` can be injected at runtime comes from `@Service` and standard Spring mechanisms.

**Why not place the annotation on `orders/package-info.java`?** Because we want to expose **a separate sub-package**, not use the annotation to give a new name to the entire default API. The location of `package-info.java` determines the scope of the exposed type group.

## 4. Retrieving Named Interfaces from the `ApplicationModules` Model

This is the core of the lesson. We do not need to read annotation files manually in tests; `ApplicationModules` provides the model detected by Spring Modulith:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

var orders = modules.getModuleByName("orders").orElseThrow();
var interfaces = orders.getNamedInterfaces();
```

`getNamedInterfaces()` returns **`org.springframework.modulith.core.NamedInterfaces`**, not a `List<String>`. This object holds both the default API (*unnamed interface*) and explicitly exposed named interfaces.

Useful APIs:

| Object | API | Meaning |
| --- | --- | --- |
| `ApplicationModule` | `getNamedInterfaces()` | Retrieve the model of interfaces exposed by the module |
| `NamedInterfaces` | `hasExplicitInterfaces()` | Is there at least one explicitly declared named interface? |
| `NamedInterfaces` | `getByName("spi")` | Find a named interface, returning `Optional<NamedInterface>` |
| `NamedInterfaces` | `getUnnamedInterface()` | Retrieve the default API in the base package |
| `NamedInterfaces` | `stream()` | Iterate over the interfaces detected by the model |
| `NamedInterface` | `getName()` | Read the interface name |
| `NamedInterface` | `isNamed()` / `isUnnamed()` | Distinguish named APIs from the default API |
| `NamedInterface` | `contains(SomeType.class)` | Check whether a Java type belongs to this interface |
| `NamedInterface` | `asJavaClasses()` | List the ArchUnit types contained in the interface |

In Spring Modulith, **the unnamed interface is always the module's default API**; `hasExplicitInterfaces()` checks whether the module exposes additional named interfaces beyond it. Do not use `hasExplicitInterfaces() == false` to conclude that a module has no API.

### Printing the Interface List of `orders`

```java
package com.example.shop;

import java.util.Comparator;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class NamedInterfaceInspectionTests {

    @Test
    void printNamedInterfaces() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        var orders = modules.getModuleByName("orders").orElseThrow();

        System.out.println("module=" + orders.getIdentifier());
        System.out.println("hasExplicit="
                + orders.getNamedInterfaces().hasExplicitInterfaces());

        orders.getNamedInterfaces().stream()
                .sorted(Comparator.comparing(
                        namedInterface -> namedInterface.getName()))
                .forEach(namedInterface -> {
                    System.out.printf("name=%s | explicit=%s%n",
                            namedInterface.getName(),
                            namedInterface.isNamed());

                    namedInterface.asJavaClasses()
                            .map(type -> type.getName())
                            .sorted()
                            .forEach(name -> System.out.println("  " + name));
                });
    }
}
```

In the example model, the list includes the default API containing `OrderManagement` and the `spi` named interface containing `OrderLookup`. **Do not hardcode the display string name of the unnamed interface** in assertions; use `isUnnamed()` or `getUnnamedInterface()` to check clearly. Log formatting is also not a framework contract.

## 5. Checking Named Interfaces by Name and Type

Once the team agrees that `OrderLookup` is the public contract of `orders::spi`, you can turn that into assertions rather than just printing logs:

```java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.example.shop.orders.OrderManagement;
import com.example.shop.orders.spi.OrderLookup;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class NamedInterfaceContractTests {

    @Test
    void ordersMustExposeSpiAndKeepApisSeparate() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        var orders = modules.getModuleByName("orders").orElseThrow();
        var named = orders.getNamedInterfaces();

        assertTrue(named.hasExplicitInterfaces());

        var spi = named.getByName("spi").orElseThrow();
        assertTrue(spi.isNamed());
        assertTrue(spi.contains(OrderLookup.class));
        assertFalse(spi.contains(OrderManagement.class));

        var defaultApi = named.getUnnamedInterface();
        assertTrue(defaultApi.isUnnamed());
        assertTrue(defaultApi.contains(OrderManagement.class));
        assertFalse(defaultApi.contains(OrderLookup.class));
    }
}
```

Meaning of each condition:

- `hasExplicitInterfaces()` confirms that `orders` has at least one explicitly named API.
- `getByName("spi").orElseThrow()` guards that the group still exists with the right name.
- `spi.contains(OrderLookup.class)` guards that the public type is placed in the right location.
- `spi.contains(OrderManagement.class) == false` shows that the default API was not accidentally grouped into `spi`.
- Checking the unnamed interface detects cases where refactoring accidentally moved `OrderManagement` to another package.

The model may vary when a project configures a custom named interface discovery strategy. The assertions above are based on **the example's default package design**.

### Verifying an Internal Type Is Not Exposed

You can add a check in the same test class:

```java
import com.example.shop.orders.internal.OrderRepository;

var spi = modules.getModuleByName("orders")
        .orElseThrow()
        .getNamedInterfaces()
        .getByName("spi")
        .orElseThrow();

assertFalse(spi.contains(OrderRepository.class));
```

A negative check is useful when the team wants to **ensure a specific internal type does not become a named API** after refactoring. If `OrderRepository` is ever moved into `orders.spi`, this test fails and forces the author to explain why.

Note: this example references `OrderRepository` from **architecture verification test code**, not from `billing` business code. Do not add a direct dependency from the `billing` module to the repository just to run an assertion.

## 6. Distinguishing Presence Checks from Membership Checks

Checking only:

```java
assertTrue(orders.getNamedInterfaces()
        .getByName("spi").isPresent());
```

proves that a named interface called `spi` exists. It **does not prove** that the group contains the expected types.

By contrast:

```java
var spi = orders.getNamedInterfaces()
        .getByName("spi").orElseThrow();

assertTrue(spi.contains(OrderLookup.class));
```

additionally proves that `OrderLookup` belongs to the exposed group. If you need to verify the full set of types, you can collect their names:

```java
import java.util.Set;
import java.util.stream.Collectors;

Set<String> exposedTypes = spi.asJavaClasses()
        .map(type -> type.getName())
        .collect(Collectors.toSet());

System.out.println(exposedTypes);
```

`asJavaClasses()` provides the ArchUnit types scanned by Spring Modulith. Comparing the **entire** set of types is only appropriate when the named interface's contents are a stable contract, since adding a valid API class will also affect that assertion. In many projects, checking mandatory types with `contains(...)` is less brittle.

### Inspecting Multiple Modules at Once

If you want an overview table of exposed APIs, you can iterate:

```java
ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

modules.stream()
        .sorted(java.util.Comparator.comparing(
                module -> module.getIdentifier().toString()))
        .forEach(module -> {
            module.getNamedInterfaces().stream()
                    .filter(namedInterface -> namedInterface.isNamed())
                    .map(namedInterface -> namedInterface.getName())
                    .sorted()
                    .forEach(name -> System.out.printf("%s::%s%n",
                            module.getIdentifier(), name));
        });
```

The example output includes `orders::spi`. Filtering with `isNamed()` skips the unnamed interface and focuses on explicitly exposed APIs. This output is especially useful when reviewing which packages are currently permitted to serve as cross-module contracts.

## 7. Connecting with `allowedDependencies`: `orders :: spi`

A named interface both describes the **exposed API** of the target module and lets you restrict **which API the source module is allowed to use**. Suppose `billing` is only permitted to use `orders.spi`.

Place `package-info.java` in the `billing` module's base package:

```java
// src/main/java/com/example/shop/billing/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders :: spi"
)
package com.example.shop.billing;
```

Then `billing` code only uses this interface:

```java
// src/main/java/com/example/shop/billing/internal/BillingService.java
package com.example.shop.billing.internal;

import com.example.shop.orders.spi.OrderLookup;
import org.springframework.stereotype.Service;

@Service
class BillingService {

    private final OrderLookup orders;

    BillingService(OrderLookup orders) {
        this.orders = orders;
    }

    boolean canIssueInvoice(String orderId) {
        return orders.exists(orderId);
    }
}
```

The static dependency direction is **`billing → orders`**, specifically targeting the `spi` named interface. `billing` has no reason to depend on `orders.internal`, and the `allowedDependencies` declaration also intentionally prevents `billing` from using the default `OrderManagement` API.

Different dependency declarations carry different meanings:

| `allowedDependencies` Value on `billing` | Scope Allowed from the `orders` Module |
| --- | --- |
| `"orders"` | Default API in the `orders` base package; does not automatically include `orders.spi` |
| `"orders :: spi"` | Only the `spi` named interface; excludes `OrderManagement` in the base package |
| `"orders :: *"` | Explicitly declared named interfaces of `orders`; excludes the default API |
| `"orders :: **"` | Both the default API and all explicit named interfaces of `orders` |

**None of the values in the table automatically grant access to `orders.internal`** of a closed module. If the design only needs `OrderLookup`, explicitly declare `"orders :: spi"` so dependency permissions remain narrow and easy to verify.

The name `orders` in the declaration is the **module identifier**, while `spi` is the **named interface name**. Do not write `"com.example.shop.orders.spi"` instead of `"orders :: spi"` in `allowedDependencies`; they are two different kinds of identifiers.

## 8. Verifying Architecture with `verify()`

Spring Modulith separates **what API can be exposed** from **whether actual dependencies conform to rules**. `getNamedInterfaces()` lets you inspect the contract; `verify()` verifies source code compliance.

```java
// src/test/java/com/example/shop/ArchitectureVerificationTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void moduleBoundariesMustBeValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

With the model above, `verify()` checks architectural rules such as:

1. No **cyclic dependencies** between application modules.
2. No unauthorized references to types in an **internal package** of another closed module.
3. Compliance with `allowedDependencies` restrictions, including permission to use specific named interfaces when declared.

### First Violation Experiment: Accessing the Default API Outside the Allowed List

Suppose we add to `billing.internal.BillingService`:

```java
// Illustrates a change that violates the billing -> orders::spi contract
import com.example.shop.orders.OrderManagement;
```

If `billing` code actually uses `OrderManagement`, the new relationship targets the default `orders` API, which **does not belong to** `orders::spi`. With `allowedDependencies = "orders :: spi"`, `verify()` will report a dependency rule violation.

### Second Violation Experiment: Accessing Internal Details

```java
// Illustrates an invalid cross-boundary import; do not keep in production code
import com.example.shop.orders.internal.OrderRepository;
```

If `billing` references `OrderRepository` in a field/constructor signature or method call, Java can compile because that type is declared `public`; however, it is still an **internal type** of the `orders` application module. For a normal closed module, `verify()` detects the boundary error.

Adding an unused `import` line alone may not produce a dependency in bytecode; to make the experiment meaningful, you must **actually use the type in code**. This is an important point when explaining why an architecture test sometimes passes even though a learner wrote an invalid import without using it.

### Third Violation Experiment: Missing Annotation

If you remove `@NamedInterface("spi")` from `orders.spi/package-info.java`, the `orders` module no longer exposes the `spi` group under default configuration. Consequently:

- The test `getByName("spi").orElseThrow()` fails, signaling that the API contract has disappeared.
- `billing` code that continues using `OrderLookup` may be rejected by `verify()` for referencing an unexposed sub-package.

These two test styles complement each other: one **locks in the expected API model**, while the other **locks in how modules consume APIs**.

## 9. Combining Contract Tests and CI

A practical quality gate for this lesson consists of:

```java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.example.shop.orders.OrderManagement;
import com.example.shop.orders.spi.OrderLookup;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleContractAndArchitectureTests {

    @Test
    void ordersPublishesOnlyIntendedInterfaces() {
        var modules = ApplicationModules.of(ShopApplication.class);
        var orders = modules.getModuleByName("orders").orElseThrow();
        var interfaces = orders.getNamedInterfaces();

        assertTrue(interfaces.hasExplicitInterfaces());

        var spi = interfaces.getByName("spi").orElseThrow();
        assertTrue(spi.contains(OrderLookup.class));
        assertFalse(spi.contains(OrderManagement.class));

        assertTrue(interfaces.getUnnamedInterface()
                .contains(OrderManagement.class));
    }

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The first test protects the **exposed API structure**. The second test protects the **dependency graph** between modules. They are unit/architecture tests on a static model; neither `@SpringBootTest` nor a running database is needed.

In a project with JUnit and Spring Modulith test dependencies already present, run:

```bash
./gradlew test
```

Or:

```bash
./mvnw test
```

Have this test suite run in a mandatory CI check step. When code review approves a new public API, update the contract test alongside the code change. When a change is rejected, the failing test sends the right signal: the module is exposing or consuming an API beyond the agreed contract.

| Test Layer | What Does It Protect? | What Does It Not Protect? |
| --- | --- | --- |
| `getNamedInterfaces()` + assertions | Named interfaces and required types are detected accurately | Does not prove business flows execute properly |
| `ApplicationModules.verify()` | Cyclic dependencies, internal access, `allowedDependencies` | Does not start a Spring context or database |
| `@ApplicationModuleTest` | Module behavior in a Spring test context with the intended scope | Does not replace full system integration testing |
| Event, database, and integration tests | Event publishing/consumption, transactions, and real connections | Does not replace locking down static architectural boundaries |

A named interface can contain an event type listened to by other modules. The fact that an event sits in the right named interface only proves **the event type is exposed**, not that the event is published at the right time, received by listeners, or that database transactions commit. Those must be verified with runtime tests.

## 10. Common Pitfalls

| Symptom | Possible Cause | How to Check/Fix |
| --- | --- | --- |
| `getByName("spi")` returns empty | Annotation placed in the wrong package, named differently, or classpath lacks `package-info.class` | Check `orders.spi/package-info.java`, compilation step, and scan scope |
| `hasExplicitInterfaces()` returns `false` | No explicit named interface exposed yet or a different detection strategy is active | Check `@NamedInterface` and module configuration |
| `getUnnamedInterface()` still exists when `spi` is absent | The unnamed interface is the module's default API | Do not treat it as evidence that `spi` is exposed |
| `spi.contains(OrderLookup.class)` returns `false` | The type was moved and no longer belongs to the annotated package/group | Check the actual package and annotation |
| `billing` using `OrderManagement` causes `verify()` to fail | `allowedDependencies = "orders :: spi"` disallows using the default API | Switch to the `spi` API or update the contract per design decision |
| A `public` type in `orders.internal` causes a violation | Java `public` does not equal an exposed module API | Keep external module code depending on the default API or an appropriate named interface |
| API test passes, but `verify()` fails | A module still references a disallowed part | Trace source → target dependencies and read the violation message |
| `verify()` passes, but runtime service calls fail | Static verification does not run databases/brokers or full injection | Add `@ApplicationModuleTest` and necessary integration tests |

**Especially for open modules:** `@ApplicationModule(type = ApplicationModule.Type.OPEN)` has broader exposure rules than a closed module: types in sub-packages can participate in the default API unless assigned otherwise. When investigating an unfamiliar named interface, check the module type before applying the lesson's default assumptions. For new designs, closed modules with intentional API exposure are generally preferred.

## 11. Hands-On Exercise

**Context:** The sales team wants `billing` only to look up order status, without depending on order creation logic or repositories.

**Steps:**

1. Create `orders` and `billing` following the package tree in section 2.
2. Declare `OrderManagement` in `orders`; `OrderLookup` in `orders.spi`; and `OrderRepository` in `orders.internal`.
3. Add `@NamedInterface("spi")` in `orders.spi/package-info.java`.
4. Use `ApplicationModules.of(ShopApplication.class)` and `orders.getNamedInterfaces()` to print the detected interface names.
5. Write assertions for `hasExplicitInterfaces()`, `getByName("spi")`, `spi.contains(OrderLookup.class)`, and `getUnnamedInterface().contains(OrderManagement.class)`.
6. Add `@ApplicationModule(allowedDependencies = "orders :: spi")` for `billing`; create a service depending on `OrderLookup`.
7. Run `verify()`. Then try **actually using** `OrderManagement` or `OrderRepository` from `billing` on a practice branch, read the error, and restore valid code.
8. Temporarily remove `@NamedInterface("spi")` to observe how the model changes, then restore it and re-run the tests.

**Completion Criteria:** You can distinguish a named interface from a single Java interface, know how to verify the exact members of `spi`, understand why `orders :: spi` permits only a narrow API surface, and explain the cases where `verify()` succeeds or fails.

## 12. Self-Check Questions

1. Why is `orders.spi.OrderLookup` a `public` type yet not guaranteed to be usable by the `billing` module when `orders.spi` has not declared a named interface?
2. Does `getNamedInterfaces().hasExplicitInterfaces()` returning `false` mean the module has no public API at all?
3. What is the difference between `getByName("spi").isPresent()` and `getByName("spi").orElseThrow().contains(OrderLookup.class)`?
4. With `allowedDependencies = "orders :: spi"`, is the `billing` module allowed to use `orders.OrderManagement`? Why or why not?
5. What is the difference between `"orders :: *"` and `"orders :: **"`?
6. If the named interface verification test succeeds but `verify()` fails, what step will you check next?
7. Why must `@ApplicationModuleTest` and event/database tests still be added even when all named interfaces and static dependencies are valid?

## Summary

To **verify named interfaces in the model**, retrieve the `ApplicationModule` from `ApplicationModules`, call `getNamedInterfaces()`, and use `getByName(...)`, `getUnnamedInterface()`, and `contains(Type.class)` to confirm the exact exposed APIs. `@NamedInterface` creates an explicit access surface from a sub-package, while `allowedDependencies = "module :: interface"` restricts other modules to using that surface. Combine model assertions with `ApplicationModules.verify()` in CI to prevent unintended API exposure and invalid dependencies. `@ApplicationModuleTest`, event tests, and database tests continue to protect behavior when the application actually runs.

### References

- [Spring Modulith — Fundamentals: Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html#fundamentals.named-interfaces)
- [Spring Modulith — ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith — NamedInterfaces API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/NamedInterfaces.html)
- [Spring Modulith — NamedInterface API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/NamedInterface.html)
- [Spring Modulith — Verification](https://docs.spring.io/spring-modulith/reference/verification.html)
