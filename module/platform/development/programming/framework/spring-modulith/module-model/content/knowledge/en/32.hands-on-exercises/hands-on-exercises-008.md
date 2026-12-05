# Running `ApplicationModules.verify()` in Tests

## Objectives

In a modular monolith Spring Boot application, business modules typically live in different packages within the same application. Package organization alone creates only a convention-based boundary; Java still allows one module to directly reference many classes in another module. As a result, a seemingly small change can introduce a cyclic dependency or expose internal implementation classes.

Spring Modulith provides `ApplicationModules` to read the module structure from the application's packages. Its `verify()` method checks that structure against Spring Modulith's architectural rules. Placing this call inside a JUnit test allows every test run or build to catch boundary-breaking dependencies early.

After completing this exercise, you will be able to:

- Add the Spring Modulith test dependency to your project.
- Create an architecture test using `ApplicationModules.of(...).verify()`.
- Run the architecture test individually or alongside the entire test suite.
- Read verification errors and fix inter-module dependencies.
- Integrate architecture verification into the continuous build pipeline.

## 1. Preparing the Application Structure

Assume a shop application with root package `com.acme.shop` and three business modules: `orders`, `inventory`, and `payments`:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── package-info.java
│   ├── OrderService.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── package-info.java
│   ├── InventoryReservation.java
│   └── internal
│       └── StockRepository.java
└── payments
    ├── package-info.java
    └── PaymentAuthorization.java
```

The startup class sits in the root package:

```java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Under the default module detection strategy, direct subpackages of the root package such as `orders`, `inventory`, and `payments` are recognized as modules. Deeper subpackages can contain internal implementation details of their corresponding module.

For example, `com.acme.shop.inventory.InventoryReservation` sits in the root package of the `inventory` module and can serve as the module's API. Meanwhile, `com.acme.shop.inventory.internal.StockRepository` belongs to an internal package. Other modules should not depend directly on this internal class.

## 2. Adding the Test Dependency

Add the Spring Modulith test starter to your build configuration. This dependency is declared in test scope because we only need to inspect the module model during test execution.

With Maven, add to `pom.xml`:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

With Gradle:

```groovy
dependencies {
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
}
```

Use a Spring Modulith version compatible with your project's Spring Boot version. If your project manages versions using the Spring Modulith BOM or Spring Boot dependency management, omit the version so the configured dependency management selects the right version.

After adding the dependency, reload Maven or Gradle so the test class can import `ApplicationModules`.

## 3. Creating the Architecture Test

Create the `ApplicationModuleVerificationTests` class in the test source set. Place the test class in the root package or explicitly import the root application class.

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleVerificationTests {

    private final ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

    @Test
    void verifiesApplicationModuleStructure() {
        modules.verify();
    }
}
```

The core of the test lies in two calls:

1. `ApplicationModules.of(ShopApplication.class)` creates the module model based on the package of the passed application class. Pass the class annotated with `@SpringBootApplication` in the root package so Spring Modulith scans the proper scope.
2. `modules.verify()` instructs Spring Modulith to check the model against active architectural rules. If any violation is found, the method fails the test and reports the violation details in the test output.

This test does not need `@SpringBootTest`: its purpose is verifying module structure, not booting a Spring ApplicationContext to test business flow behavior. Integration tests still serve their own role and can be written alongside this architecture test.

## 4. Running the Test

You can run the test class on its own for fast feedback while designing packages.

With Maven:

```bash
./mvnw -Dtest=ApplicationModuleVerificationTests test
```

On Windows, use `mvnw.cmd` instead of `./mvnw`.

With Gradle:

```bash
./gradlew test --tests "com.acme.shop.ApplicationModuleVerificationTests"
```

On Windows, use `gradlew.bat` instead of `./gradlew`.

When the structure is valid, `verifiesApplicationModuleStructure` passes and the build proceeds. When the structure violates rules, the test fails; inspect the test failure output or the test report generated by Maven/Gradle to see which module has an invalid dependency.

Once the standalone test runs reliably, execute the full test suite with `./mvnw test` or `./gradlew test`. That makes architecture verification part of the same verification workflow the team already runs before integrating changes.

## 5. Observing a Module API Violation

Suppose `OrderService` needs to reserve stock. The proper dependency is calling an API exposed by the `inventory` module, such as `InventoryReservation`:

```java
package com.acme.shop.inventory;

public interface InventoryReservation {

    void reserve(String productId, int quantity);
}
```

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.InventoryReservation;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final InventoryReservation inventoryReservation;

    public OrderService(InventoryReservation inventoryReservation) {
        this.inventoryReservation = inventoryReservation;
    }

    public void reserveInventory(String productId, int quantity) {
        inventoryReservation.reserve(productId, quantity);
    }
}
```

The method names in the example illustrate a business API; in a real project, method signatures should match the API class provided by the `inventory` module.

Now try replacing the API import with the internal repository class:

```java
import com.acme.shop.inventory.internal.StockRepository;
```

Suppose `StockRepository` is a `public` class in the `inventory.internal` package, so Java code compiles when another module imports it. If `OrderService` uses this class directly, the `orders` module has crossed `inventory`'s boundary to access implementation details. Re-run `ApplicationModuleVerificationTests`. Spring Modulith will report that the `orders` module is accessing a type belonging to an internal package of `inventory`.

To fix this, expose the needed operation as a business API in `inventory`'s public package, and let `inventory` itself call `StockRepository` internally. `orders` depends solely on that API. Re-run the test to confirm the violation is resolved.

This rule grants the module owning data and implementation details the freedom to evolve internally without forcing callers to know how storage or processing works under the hood.

## 6. Observing Cyclic Dependencies Between Modules

Another kind of violation arises when two modules depend directly on one another. For example:

```text
orders ───────► payments
   ▲               │
   └───────────────┘
```

Suppose `OrderService` calls `PaymentAuthorization`, while a class in `payments` also imports `Order` or `OrderService` from `orders`. The two dependency directions form a cycle. Cycles obscure module boundaries and cause changes in one module to ripple into the other.

Re-run `ApplicationModuleVerificationTests` after introducing this scenario in your experimental code. `verify()` will detect the module dependency cycle and fail the test.

To resolve it, decide which module should orchestrate the workflow and maintain one clear dependency direction. For example, `orders` can call `payments`'s payment API; when payment completes, `payments` publishes a domain event such as `PaymentAuthorized`, and `orders` listens to that event. The `payments` module does not need to import classes from `orders` in return. After removing the reverse dependency, re-run the test to verify the module graph is acyclic.

Events are only one design option when they fit the business flow. Do not convert every synchronous call into an event just to make the test pass; choose boundaries and dependency directions that accurately reflect business ownership.

## 7. Declaring Allowed Dependencies

In some applications, teams want to explicitly restrict which modules may depend on which other modules. You can declare `allowedDependencies` on a module's package using `@ApplicationModule`.

For instance, if `orders` is only permitted to depend on `inventory` and `payments`, create or update `com.acme.shop.orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {"inventory", "payments"}
)
package com.acme.shop.orders;
```

When this rule is declared, if a class in `orders` starts depending on another module outside the list, `modules.verify()` reports a violation. This turns the allowed dependencies list into an automatically verifiable architectural contract.

If your project uses Named Interfaces to expose a subpackage, declare the Named Interface on the API package with `@NamedInterface` and reference the exact interface name in the dependency rule. This lets a module deliberately expose part of its API while keeping other subpackages internal. The module name and Named Interface name in configuration must match the actual names detected by Spring Modulith.

For example, if the `inventory` module exposes `com.acme.shop.inventory.api` under the Named Interface `api`, that package can declare:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.inventory.api;
```

When `orders` is only permitted to use this Named Interface, the value in `allowedDependencies` can be narrowed to `inventory::api`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory::api"
)
package com.acme.shop.orders;
```

After every change to `allowedDependencies` or Named Interfaces, re-run the architecture test. The test should confirm both sides: valid dependencies remain accepted and out-of-contract dependencies are rejected.

## 8. Reading Errors and Fixing Root Causes

When `verify()` fails, read the module names mentioned in the message along with the associated type or package paths. Then trace the dependency edge from the consuming module to the target module.

| Symptom in error | Common cause | Resolution direction |
|---|---|---|
| Module accesses a type in another module's internal package | A class directly imports an internal implementation or repository | Create or use a public API; keep internal calls inside the owning module |
| Modules form a dependency cycle | Two or more modules reference each other | Choose a single dependency direction; consider domain events or placing an API in the module that owns the concept |
| Module depends outside `allowedDependencies` | Code introduced an unpermitted dependency edge | Check whether the dependency is valid for the business; if valid, intentionally update the contract, otherwise redesign the call |
| Modules not detected as expected | Wrong root class passed or module packages sit outside scan scope | Pass the root-package application class and re-check package structure against the active detection strategy |

Do not fix errors by arbitrarily widening APIs or adding every module to `allowedDependencies`. First, determine why the module needs the dependency. If it is a legitimate business need, expose the smallest necessary contract; if it is an accidental internal detail access, fix the caller to preserve module ownership.

## 9. Integrating Architecture Verification into the Development Workflow

Once created, keep the test in the test source set and follow your project's test naming conventions so Maven or Gradle picks it up automatically. Every pull request or integration run executing the test suite will also run module verification.

A practical workflow might look like:

1. A developer modifies source code inside a module.
2. Runs `ApplicationModuleVerificationTests` during development for fast module-boundary feedback.
3. Runs the full test suite before opening or updating a pull request.
4. The CI pipeline re-runs the test suite and blocks the build if `verify()` detects any violation.

Keep architecture tests independent from business tests. Business tests verify behavioral outcomes; `ApplicationModules.verify()` tests verify dependency structure. The two test types complement each other.

## 10. Hands-On Tasks

Practice on the shop application with the three modules `orders`, `inventory`, and `payments`.

**Task A — Create automated verification**

1. Add `spring-modulith-starter-test` to your build configuration.
2. Create `ApplicationModuleVerificationTests` and call `ApplicationModules.of(ShopApplication.class).verify()` inside a `@Test` method.
3. Run the test on its own and record the result.

**Task B — Test API access rules**

1. Have `orders` use a public type in the `inventory` root package.
2. Run the test and confirm the structure is valid.
3. Try having `orders` import a type in `inventory.internal`.
4. Re-run the test, note the violation details, and fix it using the public API.

**Task C — Test cyclic dependencies**

1. Add a dependency from `orders` to `payments`.
2. Temporarily add a reverse dependency from `payments` to `orders`.
3. Run the test to observe the cycle error.
4. Remove the reverse dependency by adjusting the contract between the two modules; if appropriate for the domain, try using an event published by the payments module.
5. Re-run the test and confirm the cycle is eliminated.

**Task D — Protect the dependency contract**

1. Declare `allowedDependencies` for the `orders` module.
2. Add a dependency to a module not in the list and run the test.
3. Decide whether that dependency is valid for the business; update the design or contract accordingly.
4. Run the full test suite to confirm architecture verification runs alongside all other tests.

## 11. Completion Criteria

- The architecture test is discovered and executed by Maven or Gradle.
- The test passes when modules depend only according to the designed contracts.
- The test fails on unauthorized internal package accesses, cyclic dependencies, or dependencies outside the allowlist.
- After fixing each violation, the test passes again.
- The full test suite remains runnable and the architecture test is included in the project's CI pipeline.

Once these criteria are met, the team has an automated guardrail protecting module boundaries. Every package and dependency change is checked directly within the normal test lifecycle, helping the modular monolith preserve clean structure as the application grows.
