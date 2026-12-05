# Testing Module Dependencies in Tests

A modular monolith needs to verify dependencies between Application Modules as part of its test suite. If you only test the business outcomes of individual services, the codebase can gradually develop module cycles, import internal types from other modules, or introduce dependencies outside the allowed list.

Spring Modulith provides the **ApplicationModules** model and the **verify()** method to enforce those boundaries. Verification can be invoked directly in JUnit without starting a Spring ApplicationContext. When you need to verify bean wiring and integration behavior for a single module, add **@ApplicationModuleTest** to bootstrap the module within a restricted scope.

This lesson focuses on writing tests for the dependency graph: verifying the entire model, asserting a specific dependency, reading violations, distinguishing structural tests from integration tests, and integrating checks into CI.

## 1. Why test dependencies between modules?

Suppose the application has these modules:

~~~text
com.acme.shop
├── orders
├── inventory
├── payments
└── shipping
~~~

Each module owns a slice of business logic and exposes only its default API package or Named Interfaces designed for other modules to use.

During development, a seemingly minor change can break the architecture:

- A developer imports a repository or entity from another module's internal package.
- A module starts depending on a third module not yet permitted by the allowlist.
- Two modules call each other's APIs, creating a dependency cycle.
- A Named Interface is renamed or loses metadata while consumers still reference it.
- A package refactor accidentally alters module detection.

Unit tests may still pass because the called method returns the expected value. Structural tests inspect type and module relationships to catch these changes.

## 2. What does `ApplicationModules.verify()` check?

Spring Modulith checks three core groups of rules:

| Rule | Meaning |
|---|---|
| Acyclic dependency graph | Application Modules form a directed acyclic graph (DAG) |
| Access through exposed APIs | Modules do not reference types in another module's internal packages; Open Modules have separate rules |
| `allowedDependencies` | If a consumer declares an allowlist, actual dependencies must appear in the permitted modules or Named Interfaces |

If jMolecules ArchUnit integration is on the classpath, corresponding additional DDD and architectural rules can also be enforced.

Verification analyzes type and dependency structure in the application model. It does not start Spring, execute HTTP requests, check transactions, or prove that a use case returns the right data. Those behaviors require appropriate unit or integration tests.

## 3. Writing an architecture test with JUnit

Create a test class in the test source set, for example:

~~~text
src/test/java/com/acme/shop/ApplicationModuleStructureTests.java
~~~

Contents:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleStructureTests {

    @Test
    void verifiesApplicationModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

When JUnit runs the test, Spring Modulith discovers modules from the application class and verifies the dependency graph. If there is a cycle, internal package access, or a dependency outside the allowlist, **verify()** throws an exception and the test fails.

This is a focused architecture test for the entire application model. There is no need for **@SpringBootTest** or **@ApplicationModuleTest** because the goal here is to inspect module structure, not create a Spring ApplicationContext.

## 4. Example of a verified dependency structure

Suppose the **orders** module needs two public APIs:

~~~java
package com.acme.shop.inventory;

public interface InventoryReservation {

    boolean reserve(String orderId);
}
~~~

~~~java
package com.acme.shop.payments;

public interface PaymentAuthorization {

    boolean authorize(String orderId);
}
~~~

The `orders` module declares allowed dependencies on its root package:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "inventory", "payments" }
)
package com.acme.shop.orders;
~~~

A service in `orders` can use those contracts:

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.inventory.InventoryReservation;
import com.acme.shop.payments.PaymentAuthorization;

class OrderPlacementService {

    private final InventoryReservation inventory;
    private final PaymentAuthorization payment;

    OrderPlacementService(
            InventoryReservation inventory,
            PaymentAuthorization payment) {
        this.inventory = inventory;
        this.payment = payment;
    }
}
~~~

When **ApplicationModules.of(ShopApplication.class).verify()** runs, Spring Modulith checks whether actual dependencies from `orders` to `inventory` and `payments` adhere to the API boundaries and allowlist.

If the service starts importing a type in **com.acme.shop.inventory.internal**, the test detects access to an unexposed type. If `orders` also depends on `shipping` without listing it in the allowlist, the test fails as well.

## 5. Checking a specific dependency with `ApplicationModule`

Beyond calling `verify()`, you can query the model to verify that a module has an expected direct dependency.

For example, a test asserting that `orders` directly depends on both `inventory` and `payments`:

~~~java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleDependencyTests {

    @Test
    void ordersDependsDirectlyOnInventoryAndPayments() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule orders = modules.getModuleByName("orders")
            .orElseThrow();

        var dependencies = orders.getDirectDependencies(modules);

        assertThat(dependencies.containsModuleNamed("inventory")).isTrue();
        assertThat(dependencies.containsModuleNamed("payments")).isTrue();
    }
}
~~~

APIs used:

- **getModuleByName("orders")** looks up a module by logical identifier and returns an `Optional`.
- **getDirectDependencies(modules)** retrieves that module's direct dependencies.
- **containsModuleNamed("inventory")** checks whether the dependency collection contains a module with that name.

This test captures a specific architectural expectation. If the direct dependency on `payments` is later removed from `orders`, the assertion fails and prompts the team to review the decision.

Note that direct dependencies differ from transitive dependencies. If `orders` depends on `inventory` and `inventory` depends on `catalog`, `catalog` is a transitive dependency of `orders`. When you want to check the entire dependency tree, use **getAllDependencies(modules)** instead of **getDirectDependencies(modules)**.

## 6. Inspecting the violation list when a test fails

Usually, an architecture test only needs **verify()**. When diagnosing multiple issues at once, use **detectViolations()** to obtain a `Violations` object:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDependencyDiagnostics {

    @Test
    void printsAllDetectedViolations() {
        var violations = ApplicationModules.of(ShopApplication.class)
            .detectViolations();

        violations.getMessages().forEach(System.out::println);
    }
}
~~~

Messages typically identify:

- The consumer module creating the dependency.
- The provider module being referenced.
- The type or package causing the violation.
- Whether the dependency is outside the allowlist.
- Which module cycle exists.

**detectViolations()** collects results for further inspection. In tests guarding architecture, ensure the test fails when violations remain—for example by calling **verify()** or **throwIfPresent()** on the result after inspecting it.

Do not merely print errors and let the test pass. When a violation is unintended, the build must fail so errors are not overlooked.

## 7. Distinguishing structural tests from `@ApplicationModuleTest`

These two test types are commonly used together but answer two different questions:

| Test type | Question answered | Starts Spring context? |
|---|---|---|
| **ApplicationModules.verify()** in JUnit | Are the dependency graph and module boundaries valid? | No |
| **@ApplicationModuleTest** | Do beans and use cases within a module integrate properly when bootstrapping the module? | Yes, within the selected module scope only |

Structural tests catch invalid dependencies at the architectural level. Module integration tests catch issues such as missing beans, unsatisfied constructor injection, or broken configuration or persistence inside a module.

By default, **@ApplicationModuleTest** also automatically verifies module structure on bootstrap. The **verifyAutomatically** attribute defaults to `true`. Even so, a dedicated architecture test remains valuable because it protects the entire application model independently of whether individual module integration tests run.

## 8. Setting up module integration tests

To use **@ApplicationModuleTest**, add the Spring Modulith test starter in the test scope:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

Place the test class in the module's package or a sub-package of the module:

~~~java
package com.acme.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderModuleIntegrationTests {

    @Test
    void startsOrdersModuleInIsolation() {
        // Test beans and integration behavior of the orders module.
    }
}
~~~

Spring Modulith limits component scanning, auto-configuration, and entity scanning to the module under test. By default, the test bootstraps the current module in **STANDALONE** mode.

## 9. Choosing a bootstrap mode by required dependencies

**@ApplicationModuleTest** supports three modes:

| Mode | Bootstrap scope |
|---|---|
| **STANDALONE** | Only the current module |
| **DIRECT_DEPENDENCIES** | The current module and modules it directly depends on |
| **ALL_DEPENDENCIES** | The current module along with the entire transitive dependency tree |

For example, if an `orders` test needs to start modules that `orders` directly depends on:

~~~java
package com.acme.shop.orders;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrderModuleIntegrationTests {
}
~~~

Start with `STANDALONE` to confirm the module can run on its own with external collaborators replaced appropriately. Only expand to `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES` when the scenario genuinely requires those modules.

If a module depends on too many beans from other modules, expanding the bootstrap can hide coupling. Consider mocking collaborators through exposed APIs or moving appropriate interactions to application events.

## 10. Mocking dependencies outside the module

In a standalone module test, a bean in `orders` might inject an API from `inventory`. If `inventory` is not bootstrapped, the Spring context cannot find a real implementation. You can replace that bean with a mock:

~~~java
package com.acme.shop.orders;

import com.acme.shop.inventory.InventoryReservation;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OrderModuleIntegrationTests {

    @MockitoBean
    InventoryReservation inventoryReservation;

    @Test
    void usesInventoryContractWhenPlacingOrder() {
        // Stub mock behavior and invoke the orders use case.
    }
}
~~~

Mocking via a public contract ensures the test depends only on the behavior `orders` needs. It does not replace architecture verification: the dependency on `inventory` must still be declared and permitted in the module model.

If you have to mock many beans from another module, reconsider the number of collaborators and API boundaries. `orders` may know too much about `inventory`'s implementation.

## 11. Integrating module dependency tests into CI

A pipeline should run architecture tests alongside other unit tests on every change:

~~~text
Developer change
       |
       v
Compile production and test code
       |
       v
Run ApplicationModuleStructureTests
       |
       +---- FAIL: cycle / internal access / disallowed dependency
       |
       v
Run module integration tests
       |
       +---- FAIL: bean wiring / persistence / module behavior
       |
       v
Build can proceed
~~~

Architecture tests are usually faster than starting multiple Spring contexts because they analyze the dependency model. Keep them in a stable test class so CI always runs them, even when some module integration tests are selectively filtered by change scope.

Do not rely on developers remembering to run a command manually. Whenever dependency rules change, the pipeline must run the tests to detect violations before merging.

## 12. Common pitfalls when testing dependencies

**Testing only business outcomes.** Passing unit tests do not prove module dependencies are valid. Add a structural test using **ApplicationModules.verify()**.

**Confusing module integration tests with architecture tests.** **@ApplicationModuleTest** verifies module bootstrap and behavior; use a separate architecture test to verify the entire application model.

**Checking only direct dependencies.** If a rule must apply across the dependency tree, use transitive dependency APIs or call `verify()` on the whole model.

**Using `ALL_DEPENDENCIES` for every test.** Overly broad bootstraps make tests harder to isolate and can mask coupling. Pick the smallest mode that satisfies the scenario.

**Mocking internal beans of another module.** A consumer should mock the public contract it depends on. Accessing internal implementations signals a boundary violation.

**Ignoring violations to keep builds green.** Filter exceptions only intentionally, with clear architectural justification and review. Never suppress an access violation or cycle merely because it makes a test fail.

**Reusing an `ApplicationModules` instance for multiple `verify` calls with different options.** **verify()** executes verification only if it has not already run on that instance. When re-evaluating with different settings, create a new instance or use **detectViolations(options)** to run again.

## 13. Workflow for building a dependency test suite

1. Identify the application class serving as the entry point for the application model.
2. Create a JUnit test calling **ApplicationModules.of(ShopApplication.class).verify()**.
3. Run the test and fix any detected cycles, internal accesses, or disallowed dependencies.
4. For critical dependencies, use **getModuleByName()** and **getDirectDependencies()** to write assertions expressing expected relationships.
5. Use **detectViolations()** when you need to inspect and categorize multiple errors.
6. Create **@ApplicationModuleTest** classes in each module to verify Spring bean wiring and integration behavior.
7. Pick the smallest bootstrap mode; mock cross-module collaborators through exposed APIs where appropriate.
8. Add architecture tests and necessary module integration tests to CI.

A solid test suite both protects the dependency graph and verifies module behavior within clear boundaries. **ApplicationModules.verify()** keeps the module graph compliant with boundaries; **@ApplicationModuleTest** confirms a module can bootstrap and perform its job. Combining both layers lets a modular monolith keep evolving without cross-module dependencies becoming hard to control.

## References

- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): dependency rules, **verify()**, **detectViolations()**, and **VerificationOptions**.
- [Spring Modulith Javadoc — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html): creating the application model, **getModuleByName()**, **verify()**, and **detectViolations()**.
- [Spring Modulith Javadoc — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html): **getDirectDependencies()** and **getAllDependencies()**.
- [Spring Modulith Javadoc — ApplicationModuleDependencies](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependencies.html): **containsModuleNamed()**, **uniqueModules()**, and **withType()**.
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): **@ApplicationModuleTest**, bootstrap modes, and mocking cross-module dependencies.
- [Spring Modulith Javadoc — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html): bootstrap configuration and **verifyAutomatically**.
