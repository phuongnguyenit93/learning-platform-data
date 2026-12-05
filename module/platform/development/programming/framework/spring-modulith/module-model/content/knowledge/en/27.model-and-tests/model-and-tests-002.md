# Choosing Module Tests and Context Scope

A module test needs to clearly define which parts of the application are bootstrapped in the Spring `ApplicationContext`. If you only want to test the logic of a single module, loading the entire application can slow down tests and allow failures in unrelated modules to affect the outcome. Conversely, if a use case requires multiple real modules to collaborate, loading only one module and mocking every collaborator can miss integration bugs.

Spring Modulith provides `@ApplicationModuleTest` to create a context focused on a single application module. The `mode` attribute determines whether the context includes only the module under test or also its dependent modules. Choosing the right scope keeps the test aligned with its goal while maintaining reasonable startup time and complexity.

## 1. Identifying the module under test

Suppose an e-commerce application has `orders`, `inventory`, and `customers` modules:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   └── OrderRepository.java
├── inventory
│   └── Inventory.java
└── customers
    └── CustomerLookup.java
```

Each module package may contain services, domain logic, and internal adapters. `orders` may depend on the APIs of `inventory` and `customers`. When writing a module test for `orders`, place the test class in that module's package or a sub-package so Spring Modulith identifies the right module under test.

For example, place the test in `src/test/java/com/acme/shop/orders/OrderModuleTests.java`:

```java
package com.acme.shop.orders;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderModuleTests {
    // Tests here belong to the orders module.
}
```

`@ApplicationModuleTest` uses the test class's package to determine which module to bootstrap. The application still needs a Spring Boot configuration class in an appropriate root package, such as `ShopApplication` in `com.acme.shop`. Placing the test in the proper package makes the scope explicit and prevents accidentally testing the wrong module.

## 2. Choosing `BootstrapMode` based on the goal

`@ApplicationModuleTest` provides three common bootstrap modes:

| Mode | Context includes | Suitable when |
|---|---|---|
| `STANDALONE` | Only the module under test | You want to test module behavior in isolation and replace external dependencies with test doubles |
| `DIRECT_DEPENDENCIES` | The module under test and the modules it directly depends on | You want to verify real interactions with direct dependencies |
| `ALL_DEPENDENCIES` | The module under test and all of its direct and transitive dependencies | A use case requires multiple modules in the dependency graph to work together |

Declaring the mode explicitly helps readers understand which context scope the test requires:

```java
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(mode = ApplicationModuleTest.BootstrapMode.STANDALONE)
class OrderModuleTests {
}
```

When using `STANDALONE`, beans from other modules are not loaded as real dependencies in the module test context. Provide mocks or test doubles for collaborators required by beans in the module under test. With the other two modes, Spring Modulith adds dependent modules to the context according to the chosen scope.

Not every test needs `ALL_DEPENDENCIES`. That mode can pull in many beans, configurations, and infrastructure components, making the context nearly as large as the full application. Choose it only when the behavior under test genuinely traverses those transitive dependencies.

## 3. STANDALONE: testing a module with mocked dependencies

Suppose `OrderService` requires the `Inventory` API to check stock availability:

```java
package com.acme.shop.inventory;

public interface Inventory {

    boolean isAvailable(String productId, int quantity);
}
```

Service belonging to the `orders` module:

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.Inventory;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final Inventory inventory;

    public OrderService(Inventory inventory) {
        this.inventory = inventory;
    }

    public boolean canPlaceOrder(String productId, int quantity) {
        return inventory.isAvailable(productId, quantity);
    }
}
```

In a standalone module test, use `@MockitoBean` to supply a mocked collaborator:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

import com.acme.shop.inventory.Inventory;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest(mode = ApplicationModuleTest.BootstrapMode.STANDALONE)
class OrderModuleTests {

    @Autowired OrderService orders;

    @MockitoBean Inventory inventory;

    @Test
    void checksAvailabilityBeforePlacingOrder() {
        given(inventory.isAvailable("sku-1", 2)).willReturn(true);

        assertThat(orders.canPlaceOrder("sku-1", 2)).isTrue();
    }
}
```

This test bootstraps beans belonging to `orders` and replaces the `Inventory` collaborator with a Mockito mock. It focuses on verifying how `OrderService` uses the inventory contract without depending on a database or the real `inventory` implementation.

`@MockitoBean` belongs to Spring Test and is available in newer Spring Framework versions. For older Spring Boot projects without this annotation, you can use Spring Boot Test's `@MockBean` instead. Choose the annotation matching your project's framework version.

Standalone does not mean testing only a single Java class. The context can still bootstrap multiple beans, repositories, or configurations belonging to the `orders` module itself. The goal is to confine the module context to that module and control external collaborators.

## 4. DIRECT_DEPENDENCIES: loading directly dependent modules

When you need to test real interactions between `orders` and `inventory`, you can also load direct dependencies:

```java
package com.acme.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrderWithInventoryTests {

    // Beans belonging to orders and its direct module dependencies are loaded.
}
```

In this mode, if `orders` directly depends on `inventory`, beans from both modules participate in the context together. The test can verify the real API call flow between `OrderService` and the `Inventory` implementation instead of replacing `Inventory` with a mock.

Suppose `orders` also directly depends on `customers`; both of those direct dependencies fall within the bootstrap scope. Transitive dependencies needed by `inventory` or `customers` are not necessarily loaded just because those modules depend on them. If the context is missing a transitive bean, evaluate whether the test needs `ALL_DEPENDENCIES`, needs a test double, or is pulling in an undesirable dependency relationship.

## 5. ALL_DEPENDENCIES: loading all transitive dependencies

A use case may require several modules to work together. For example, placing an order may involve `orders`, checking `inventory`, looking up `customers`, and another module that those dependencies use. When you need to test an integration flow across the target module's entire dependency graph, use `ALL_DEPENDENCIES`:

```java
package com.acme.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.ALL_DEPENDENCIES
)
class OrderWorkflowTests {

    // The context includes orders and all of its transitive dependencies.
}
```

This mode is useful when verifying real interactions across multiple modules, though the context can become noticeably larger. It is still derived from the dependency graph of the module under test; do not treat it by default as a way to load every module in the application regardless of dependency relationships.

If the goal is to test a whole-application use case, including modules outside the `orders` dependency graph, an integration test with `@SpringBootTest` may be more appropriate.

## 6. Comparing module tests with `SpringBootTest` and test slices

Different test types have different scopes and goals:

| Test type | Typical scope | Purpose |
|---|---|---|
| Plain unit test | A single class or small group of classes, without starting a Spring context | Fast logic verification by passing dependencies directly |
| `@ApplicationModuleTest` | One module and dependencies according to `BootstrapMode` | Verify behavior and integration at module boundaries |
| `@SpringBootTest` | Full-application `ApplicationContext` per test configuration | Verify cross-application integration or system-wide wiring |
| `@WebMvcTest`, `@DataJpaTest` | A single MVC or JPA slice | Test a single framework layer with a smaller context |

A project can combine these test types. Unit tests cover pure logic; module tests verify contracts and interactions at module scope; full integration tests verify cross-application flows. Test slices focus on the configuration of a specific technology.

Do not use `@SpringBootTest` for every scenario simply because it is easy to set up. A full-application context usually starts slower and makes tests depend on unrelated configurations. Conversely, do not force a test to use standalone mode if its goal is to verify real collaboration across multiple modules.

## 7. Choosing context scope by the question to answer

Before picking a mode, write down the question the test needs to answer:

| Test question | Suitable choice | Dependency handling |
|---|---|---|
| Does `orders`'s service handle `true` or `false` from `Inventory` properly? | `STANDALONE` | Mock `Inventory` and control return values |
| Does `orders` call `inventory`'s real API properly? | `DIRECT_DEPENDENCIES` | Load real beans of direct dependencies |
| Does `orders`'s use case work across transitive dependencies? | `ALL_DEPENDENCIES` | Load all dependencies in `orders`'s graph |
| Does a flow require modules outside `orders`'s dependency graph to work together? | `@SpringBootTest` | Bootstrap the full-application context and required test configuration |
| Is pricing calculation logic without Spring correct? | Unit test | Instantiate objects directly and pass fake collaborators |

A practical rule is to start with the smallest context capable of answering the question. Expand the mode only when the test requires real beans from another module or when a transitive dependency is part of the behavior under test.

## 8. Context caching and test execution time

Spring TestContext can cache `ApplicationContext` instances across tests with compatible configurations. However, each distinct bootstrap mode or set of bean overrides may create a separate context. As a result, a suite with many combinations of module tests, modes, and mocks may boot more contexts than expected.

To keep the suite maintainable:

1. Group tests sharing the same module, mode, and common configuration when that improves readability.
2. Use standalone mode for behaviors where external dependencies should be mocked, avoiding unnecessary loading of other modules.
3. Use `DIRECT_DEPENDENCIES` when verifying real integration contracts with direct dependencies.
4. Use `ALL_DEPENDENCIES` selectively because the context may contain many beans and configurations.
5. Avoid unnecessary differences in context configuration or mock beans across test classes.
6. If tests share mutable data or state, set up and clean up data explicitly to avoid test ordering dependencies.

Do not optimize caching by merging tests with different goals into one large context. Context scope should continue to reflect the test question.

## 9. Notes when module tests fail

**Dependency bean not found.** When using `STANDALONE`, check whether collaborators from other modules have been replaced with mocks or test doubles. If the test requires a real implementation, consider `DIRECT_DEPENDENCIES`.

**Missing transitive dependency.** If a direct module is loaded but one of its beans needs another module, evaluate `ALL_DEPENDENCIES` or replace the unrelated dependency with a test double. Do not expand the context just to silence a failure unrelated to the test goal.

**Multiple beans of the same type.** Use `@Qualifier`, `@Primary`, or explicit test configuration to select the implementation. If this reflects a real production wiring issue, keep the test close enough to production configuration to catch it.

**Tests pass while architecture is still wrong.** `@ApplicationModuleTest` verifies runtime behavior in the selected context; it does not replace `ApplicationModules.verify()`. Keep a separate architecture test to check the module graph, package APIs, and dependency rules.

**Context is too large or slow to start.** Review the mode, bean overrides, and test configuration. The test may be using `ALL_DEPENDENCIES` when it only needs a single direct dependency or a mock.

## 10. Self-check exercise

Given an `orders` module with direct dependencies on `inventory` and `customers`, where `inventory` also depends on another module, choose the mode for each goal:

| Goal | Mode or test type | Explanation |
|---|---|---|
| Verify `OrderService` handles `true` or `false` inventory responses correctly | `STANDALONE` | Mock the `Inventory` API and control each case |
| Verify `OrderService` collaborates with real beans of `inventory` | `DIRECT_DEPENDENCIES` | Load direct dependencies of `orders` |
| Verify a flow requiring dependencies used by `inventory` as well | `ALL_DEPENDENCIES` | Load transitive dependencies of `orders` |
| Verify a whole-application use case involving modules outside the dependency graph | `@SpringBootTest` | Requires the full-application context |

Write a standalone test for `OrderService`, replace `Inventory` with a mock, and assert results for both in-stock and out-of-stock cases. Then write a test using `DIRECT_DEPENDENCIES` to verify integration with the real `inventory` implementation. Compare startup time, number of loaded beans, and coupling level between the two tests. Finally, keep `ApplicationModules.verify()` in a separate architecture test to enforce the application's boundary rules.
