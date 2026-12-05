# Measuring Which Modules Have Module Tests

In Spring Modulith, asking **“which modules have module tests?”** cannot be answered accurately by counting files with the `*Test.java` suffix or looking at JaCoCo line coverage percentages. What needs to be measured is an evidence-backed mapping:

**The set of application modules actually discovered by `ApplicationModules`** ↔ **the set of tests using `@ApplicationModuleTest`, placed in the right module, and actually executed by JUnit**.

A module with a declared test class that is `@Disabled`, excluded from CI, or only contains `contextLoads()` should not be reported on the same level as a module whose behavior, events, and transactions have been verified. Therefore, the measurement table needs **multiple evidence states** instead of collapsing everything into a single “coverage = 100%” number.

This lesson belongs to the **Module Coverage** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The focus is on methods to inventory and automatically verify test coverage **per module**, combining `ApplicationModules.verify()`, `@ApplicationModuleTest`, event/database testing, and CI quality gates. Examples use Java 17+, JUnit 5, Spring Modulith Test, and Spring Test appropriate to the version; it does not assume the examples were executed against a specific repository.

## 1. Precisely Defining “Has Module Tests”

Simply having a module name appear in a report is not enough to call it verified. Record at least five states **per module**:

| Level | State Name | Minimum Evidence | Must Not Be Inferred |
|---|---|---|---|
| D | **Discovered** | `ApplicationModules` recognizes the module | Has tests |
| R | **Registered** | Has an inventoried test class, in the right package/module, using `@ApplicationModuleTest` | JUnit executed the tests |
| E | **Executed** | Has JUnit execution results for tests belonging to the module in the current CI run | Tests succeeded |
| P | **Passed** | Executed tests passed without errors/failures per policy | Assertions are sufficiently deep |
| Q | **Qualified** | Required behavioral/negative path/contract cases are asserted and reviewed | All integration risks have been tested |

**A useful answer** must be a D/R/E/P/Q status table per module. If a single operational metric is needed, choose **R = has a valid module test** as declared coverage, but always display **E and P** alongside it.

### 1.1. Example of Why a Single Number Misleads

Suppose Spring Modulith discovers three modules: `catalog`, `orders`, and `shipping`:

| Module | Has `@ApplicationModuleTest` | Has Current CI JUnit Result | Result | Significance Level |
|---|---|---|---|---|
| catalog | Yes | Yes | Pass | Verifies product lookup |
| orders | Yes | Yes | Pass | Verifies event publishing |
| shipping | Yes | No, test excluded | No result | **No execution evidence yet** |

The **registered** rate is 3/3, but **executed** is only 2/3. Reporting “module test coverage 100%” without clarifying the state hides the fact that `shipping` never ran.

### 1.2. Do Not Mix Module Tests with Other Test Types

A module may have dozens of unit tests yet **no `@ApplicationModuleTest`**. Conversely, an `@ApplicationModuleTest` class containing only `contextLoads()` may exist without proving any use case.

| Test Type | Count Toward “Has Module Test”? | Notes |
|---|---|---|
| Pure JUnit/Mockito unit test | No, in column R | Track unit coverage separately |
| `@ApplicationModuleTest` placed in the right module | Yes, if it satisfies registry conventions | Still needs E/P evidence |
| Full-context `@SpringBootTest` | Not automatically | This is integration/wiring evidence |
| `ApplicationModules.verify()` | Not automatically | This is application-wide architecture verification |
| Skipped `@ApplicationModuleTest` | R may be yes; E/P no | Must expose skipped/excluded status |
| Standalone event consumer test with `@ApplicationModuleTest` | Yes | Needs consumer outcome assertions |

## 2. Take the Denominator from ApplicationModules, Not Directory Names

**The biggest mistake when measuring coverage is the wrong denominator.** If you only count modules that already have a test class, the result is always “100%” because untested modules disappear from the measurement.

Suppose the root package is:

```text
com.acme.shop
├── ShopApplication.java
├── catalog
├── orders
└── shipping
```

With default module detection, direct subpackages usually form application modules. However, custom module detection configurations, nested modules, named modules, or a different root package can change the result. **You must use the real model.**

### 2.1. Test to Verify the Denominator

File `src/test/java/com/acme/shop/ModuleDiscoveryTests.java`:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.TreeSet;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDiscoveryTests {

    @Test
    void discoveryIncludesTheModulesWeIntendToCover() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        var discovered = new TreeSet<String>();

        modules.forEach(module ->
            discovered.add(module.getIdentifier().toString()));

        assertThat(discovered)
            .contains("catalog", "orders", "shipping");
    }
}
```

`getIdentifier()` is used per the Spring Modulith API that provides `ApplicationModuleIdentifier`; if the project uses a version with a different API, adjust identifier access to match the managed version. **Do not replace the discovered module set with a handwritten list just to make the report look good.**

`contains(...)` verifies that the three expected modules are present without assuming the app has only three modules. If `billing` is added, it must also enter the denominator when it is a real application module. The API `modules.getModuleByName("orders")` is useful when checking a specific module, but **must not replace enumerating all modules** used as the denominator.

### 2.2. Architecture Test Alongside Module Coverage

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void dependenciesRespectModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

These are two distinct checks:

- **Module discovery**: “Which exact modules am I measuring?”
- **`verify()`**: “Do dependencies between those modules satisfy architectural rules?”

Passing `verify()` does **not** make the `shipping` module count as “having a module test.” Likewise, passing a coverage test does **not** prove dependency cycles, internal API access, or `allowedDependencies` are valid.

### 2.3. When to Exclude a Module from the Denominator?

If a module is purely configuration/bootstrap with no module-level behavior to test, you may define an **approved exception** and report two numbers:

- `discoveredModules`: total modules according to the model.
- `eligibleModules`: modules required by policy to have module tests.

Exceptions require a **module ID, reason, owner, and review date**. Do not delete a module from the denominator after noticing it lacks tests, and do not mark it “covered” because of a test in another module.

## 3. Conventions for Attributing a Test to the Right Module

A class is only attributed to module X when the following conventions are met:

1. The class has `@ApplicationModuleTest` per team policy.
2. The test class belongs to X's package, preferably **X's root package**: `com.acme.shop.orders`.
3. There is at least one test case actually discovered/executed by JUnit; not merely an annotation on an empty class.
4. The test subject belongs to module X, typically accessed through X's public API.
5. External collaborators outside the module are mocked/faked or brought into the bootstrap mode **intentionally**.
6. There are appropriate output/contract assertions; not merely verifying that the context starts.
7. CI enforces running the test and retains the report from the exact revision under verification.

### 3.1. Convention to Keep Inventory Simple

```text
src/test/java/com/acme/shop
├── catalog/CatalogModuleTests.java
├── orders/OrdersModuleTests.java
├── shipping/ShippingModuleTests.java
├── ModuleDiscoveryTests.java
├── ModuleArchitectureTests.java
└── ModuleTestInventoryTests.java
```

Placing orders' `@ApplicationModuleTest` under `com.acme.shop.orders` lets Spring Modulith Test identify the module to bootstrap from the class package. A test under `com.acme.shop.test` named `OrdersModuleTests` should not automatically be attributed to `orders` just because its name contains “Orders”.

A module can have **multiple** module test classes. Reports should list all test classes, but the coverage ratio **counts unique modules**, not class count. For example, if `orders` has 12 test classes, it still contributes **one module** to the numerator.

### 3.2. Why an Annotation Does Not Equal Successful Execution?

Placing `@ApplicationModuleTest` on a class helps set up the Spring TestContext. It does not guarantee:

- The class is discovered by Maven Surefire or the Gradle Test task.
- The test is not `@Disabled` or filtered out.
- The context can instantiate all beans.
- At least one method actually ran without failing.
- Meaningful business assertions exist.

Therefore, **R must be cross-checked against JUnit execution reports**, not replaced by filename scanning.

## 4. Example of Three Module Tests Worth Inventorying

To make inventorying meaningful, use a small application that has **behavior** in all three modules. The code below is split by file; it is a standard Spring Boot example and does not replace production database/payment integrations.

### 4.1. Catalog Contract and Logic

File `catalog/ProductLookup.java`:

```java
package com.acme.shop.catalog;

import java.util.UUID;

public interface ProductLookup {
    boolean exists(UUID productId);
}
```

File `catalog/internal/DemoProductLookup.java`:

```java
package com.acme.shop.catalog.internal;

import com.acme.shop.catalog.ProductLookup;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class DemoProductLookup implements ProductLookup {

    private static final UUID KNOWN_ID = UUID.fromString(
        "00000000-0000-0000-0000-000000000001"
    );

    @Override
    public boolean exists(UUID productId) {
        return KNOWN_ID.equals(productId);
    }
}
```

File `src/test/java/com/acme/shop/catalog/CatalogModuleTests.java`:

```java
package com.acme.shop.catalog;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class CatalogModuleTests {

    @Autowired ProductLookup products;

    @Test
    void findsKnownProduct() {
        UUID known = UUID.fromString(
            "00000000-0000-0000-0000-000000000001"
        );

        assertThat(products.exists(known)).isTrue();
    }

    @Test
    void rejectsUnknownProduct() {
        assertThat(products.exists(UUID.randomUUID())).isFalse();
    }
}
```

This test has **two real behavioral cases** for the demo lookup. However, the adapter uses an in-memory constant, so it must not be interpreted as a database integration test.

### 4.2. Orders Checks Catalog via Public API and Publishes an Event

File `orders/PlaceOrder.java`:

```java
package com.acme.shop.orders;

import java.util.UUID;

public interface PlaceOrder {
    UUID place(UUID productId, int quantity);
}
```

File `orders/events/OrderSubmitted.java`:

```java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(
    UUID orderId,
    UUID productId,
    int quantity
) {}
```

File `orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

File `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.acme.shop.orders;
```

File `orders/internal/DefaultPlaceOrder.java`:

```java
package com.acme.shop.orders.internal;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.PlaceOrder;
import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class DefaultPlaceOrder implements PlaceOrder {

    private final ProductLookup products;
    private final ApplicationEventPublisher publisher;

    DefaultPlaceOrder(
            ProductLookup products,
            ApplicationEventPublisher publisher) {
        this.products = products;
        this.publisher = publisher;
    }

    @Override
    public UUID place(UUID productId, int quantity) {
        if (productId == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order item");
        }

        if (!products.exists(productId)) {
            throw new IllegalArgumentException("Unknown product");
        }

        UUID orderId = UUID.randomUUID();
        publisher.publishEvent(
            new OrderSubmitted(orderId, productId, quantity)
        );
        return orderId;
    }
}
```

Test at `orders/OrdersModuleTests.java`:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.when;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OrdersModuleTests {

    @Autowired PlaceOrder orders;

    @MockitoBean ProductLookup catalog;

    @Test
    void publishesEventForKnownProduct(PublishedEvents events) {
        UUID productId = UUID.randomUUID();
        when(catalog.exists(productId)).thenReturn(true);

        UUID orderId = orders.place(productId, 2);

        assertThat(events.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity()).isEqualTo(2);
            });
    }

    @Test
    void rejectsUnknownProductWithoutEvent(
            PublishedEvents events) {
        UUID productId = UUID.randomUUID();
        when(catalog.exists(productId)).thenReturn(false);

        assertThatThrownBy(() -> orders.place(productId, 2))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessage("Unknown product");

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
    }

    @Test
    void rejectsInvalidQuantityWithoutEvent(
            PublishedEvents events) {
        assertThatThrownBy(() ->
            orders.place(UUID.randomUUID(), 0)
        ).isInstanceOf(IllegalArgumentException.class)
         .hasMessage("Invalid order item");

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
    }
}
```

In the default `STANDALONE` mode of `@ApplicationModuleTest`, `@MockitoBean ProductLookup` provides the collaborator from `catalog` via its **public interface**, without starting the real `catalog` adapter. `PublishedEvents` proves `orders` publishes the event according to the assertions, not that `shipping` has processed it.

**Version note:** `@MockitoBean` requires Spring Framework 6.2 or later; older Spring Boot projects may need `@MockBean`. Do not replace it with plain Mockito `@Mock` if Spring must inject that bean.

### 4.3. Shipping Consumes the Event Contract

File `shipping/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.shipping;
```

File `shipping/ShippingStatus.java`:

```java
package com.acme.shop.shipping;

import java.util.UUID;

public interface ShippingStatus {
    boolean received(UUID orderId);
}
```

File `shipping/internal/ShippingProjection.java`:

```java
package com.acme.shop.shipping.internal;

import com.acme.shop.shipping.ShippingStatus;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
class ShippingProjection implements ShippingStatus {

    private final Set<UUID> ids =
        ConcurrentHashMap.newKeySet();

    void record(UUID orderId) {
        ids.add(orderId);
    }

    @Override
    public boolean received(UUID orderId) {
        return ids.contains(orderId);
    }
}
```

File `shipping/internal/OnOrderSubmitted.java`:

```java
package com.acme.shop.shipping.internal;

import com.acme.shop.orders.events.OrderSubmitted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderSubmitted {

    private final ShippingProjection projection;

    OnOrderSubmitted(ShippingProjection projection) {
        this.projection = projection;
    }

    @EventListener
    void on(OrderSubmitted event) {
        projection.record(event.orderId());
    }
}
```

File `shipping/ShippingModuleTests.java`:

```java
package com.acme.shop.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class ShippingModuleTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired ShippingStatus shipping;

    @Test
    void handlesThePublicOrderEvent() {
        UUID orderId = UUID.randomUUID();

        publisher.publishEvent(new OrderSubmitted(
            orderId, UUID.randomUUID(), 2
        ));

        assertThat(shipping.received(orderId)).isTrue();
    }
}
```

The `shipping` test constructs the **public event contract** input itself without importing `orders.internal`. With `@EventListener` and the default synchronous multicaster, the assertion can run immediately after `publishEvent`.

**Limitation:** the projection only stores state in the JVM. This test is enough to mark the `shipping` module as **having a module behavior test** in the demo, but it does not prove database commit, idempotency, or async processing.

## 5. Java/JUnit Inventory Gate: Detecting Modules Missing Module Tests

An auditable approach is to maintain an **explicit registry** from `module identifier` to `fully qualified module test class name`. Then use `ApplicationModules` as the source of module IDs instead of inferring modules from the test list.

Advantages of a registry: simple, reviewable in PRs, and does not depend on custom classpath scanning. Disadvantage: it must be updated when adding/renaming a module or test; therefore, **the registry needs a self-verifying JUnit gate**.

### 5.1. Inventory Test Runnable with JUnit 5

File `src/test/java/com/acme/shop/ModuleTestInventoryTests.java`:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;
import java.util.TreeSet;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.test.ApplicationModuleTest;

class ModuleTestInventoryTests {

    // This is the manifest reviewed by the team.
    // A new module missing a registry entry will fail the test.
    private static final Map<String, String> MODULE_TESTS = Map.of(
        "catalog",
        "com.acme.shop.catalog.CatalogModuleTests",
        "orders",
        "com.acme.shop.orders.OrdersModuleTests",
        "shipping",
        "com.acme.shop.shipping.ShippingModuleTests"
    );

    @Test
    void everyDiscoveredModuleHasRegisteredModuleTest()
            throws ClassNotFoundException {

        var discovered = new TreeSet<String>();

        ApplicationModules.of(ShopApplication.class)
            .forEach(module -> discovered.add(
                module.getIdentifier().toString()));

        // Do not count only modules listed in the manifest.
        // In this demo, all modules must have tests.
        assertThat(MODULE_TESTS.keySet())
            .containsExactlyInAnyOrderElementsOf(discovered);

        for (var entry : MODULE_TESTS.entrySet()) {
            String moduleId = entry.getKey();
            String testClassName = entry.getValue();

            Class<?> testClass = Class.forName(
                testClassName,
                false,
                getClass().getClassLoader()
            );

            assertThat(testClass.getPackageName())
                .as("Test package of module %s", moduleId)
                .isEqualTo("com.acme.shop." + moduleId);

            assertThat(testClass.isAnnotationPresent(
                ApplicationModuleTest.class
            )).as("%s must have @ApplicationModuleTest",
                testClassName)
              .isTrue();
        }
    }
}
```

This gate test verifies **R — registered coverage**:

- Matches every discovered module against the manifest.
- Detects a missing new module if not yet registered.
- Detects a manifest pointing to a class that no longer exists.
- Detects an incorrect package when team convention places module tests in the root package.
- Detects a class lacking the **direct annotation** `@ApplicationModuleTest`.

If the team uses a composed/meta-annotation for module tests, the annotation check must be updated to support meta-annotations (for example, Spring annotation utilities) instead of falsely reporting missing tests. If a module has multiple test classes, replace `Map<String, String>` with `Map<String, List<String>>` and check all classes.

### 5.2. Why the Registry Gate Alone Is Not Enough?

It **does not execute the test classes in the registry** and does not prove there are `@Test` methods. An `@ApplicationModuleTest` class can be empty or `@Disabled`; reflection still sees the annotation. Therefore, the report may only record **Registered = yes**, while **Executed/Passed** must come from JUnit runtime reports.

A module test with 50 methods must not be counted as 50 modules. The module coverage ratio is always the **number of unique modules**.

### 5.3. Avoiding “Silent Exceptions”

If not all modules are required to have module tests, design a transparent exception manifest:

```text
module-id | eligible | reason | owner | review-date
catalog   | yes      |        | ...   |
orders    | yes      |        | ...   |
shipping  | yes      |        | ...   |
bootstrap | no       | configuration-only, covered by wiring test | ... | ...
```

Do not use `discovered.retainAll(MODULE_TESTS.keySet())` or filter out untested modules so the numerator equals the denominator. That is a form of **false-green coverage**.

## 6. Execution Evidence: Read JUnit Results, Not Just Source Code

Once the registry passes, the decisive step is knowing **which tests actually ran in the current CI run**.

### 6.1. Common Report Sources

- **Maven Surefire**: typically generates `target/surefire-reports/TEST-*.xml` files.
- **Maven Failsafe**: if integration tests are configured separately, corresponding reports live under `target/failsafe-reports`.
- **Gradle Test**: typically generates `build/test-results/test/TEST-*.xml`.
- **Gradle integrationTest**: if a custom test task/source set exists, the report location depends on the task.

These locations are conventions, not guarantees for every build. If custom report paths exist, pull the exact paths from the project configuration.

### 6.2. Correlating Class Name → Module ID

After running JUnit, inspect each XML `<testcase>` and read `classname`. Using the registry from section 5, map directly:

```text
com.acme.shop.catalog.CatalogModuleTests   -> catalog
com.acme.shop.orders.OrdersModuleTests     -> orders
com.acme.shop.shipping.ShippingModuleTests -> shipping
```

Abbreviated JUnit XML example:

```xml
<testsuite tests="2" failures="0" errors="0" skipped="0">
  <testcase
      classname="com.acme.shop.catalog.CatalogModuleTests"
      name="findsKnownProduct"/>
  <testcase
      classname="com.acme.shop.catalog.CatalogModuleTests"
      name="rejectsUnknownProduct"/>
</testsuite>
```

For each module:

- **Executed** when at least one matching testcase actually started/was reported and was not completely skipped.
- **Passed** when the module's required tests all succeeded per policy, with no failures/errors and no unplanned skips.
- **Missing** when the class is in the registry but has no execution results in the run's test reports.
- **Failed** when there is an assertion failure, context bootstrap error, or test execution error.

### 6.3. Pseudocode for the Report Correlator

```text
modules = ApplicationModules.of(ShopApplication).identifiers
registry = { moduleId -> set<TestClassFQCN> }
reports = JUnit_XML_of_CURRENT_CI_RUN_only

for each moduleId in modules:
    configuredClasses = registry[moduleId] or emptySet
    testcases = XML testcases whose classname matches configuredClasses

    registered = configuredClasses not empty
    executed   = any testcase with actual non-skipped result
    failed     = any testcase has <failure> or <error>
    skipped    = any testcase has <skipped>
    passed     = executed AND NOT failed
                 AND required testcases are not skipped

    emit(moduleId, registered, executed, passed, skipped, testcases.size)

fail CI if required module:
    has no registered test, no executed test, or failed required tests
```

This is **illustrative pseudocode**, not an executed parser. For `@Nested`, parameterized, or dynamic tests, JUnit reports may format `classname` or method names differently; define a mapping policy for inner classes/engines accordingly. Do not “auto-assign” unmatched testcases to a module to inflate coverage.

### 6.4. Protecting Report Freshness

Before measuring:

1. Execute the test suite on the **commit/revision under verification**.
2. Use clean test outputs or a fresh workspace to avoid reading stale reports.
3. Verify the test task is not skipped or excluding `*ModuleTests`.
4. Collect all report directories from required test tasks.
5. Match registry classnames against report testcase classnames.
6. Distinguish **missing report** from **test failed** and **test skipped**; none of the three is PASS.

**A `BUILD SUCCESS` is not sufficient proof** if module test classes were never executed.

## 7. Coverage Formulas and Useful Reporting Matrix

Let:

- `M` = set of modules discovered by `ApplicationModules`.
- `E` = set of modules required by policy to have module tests (usually `E = M`).
- `R` = set of modules with a valid test class in the registry.
- `X` = set of modules with test cases actually executed in CI.
- `P` = set of modules whose required tests executed and passed.
- `Q` = set of modules with behavior/contract evidence meeting the review checklist.

The metrics:

\[
\text{Registered coverage} = \frac{|E\cap R|}{|E|}\times 100\%
\]

\[
\text{Executed coverage} = \frac{|E\cap X|}{|E|}\times 100\%
\]

\[
\text{Passed coverage} = \frac{|E\cap P|}{|E|}\times 100\%
\]

If `E` is empty, **do not display 100%** per undefined division rules; report “N/A — check configuration/scope”.

### 7.1. Sample Report

| Module | Registered | Executed | Passed | Cases Actually Run | Gap |
|---|---|---|---|---:|---|
| catalog | Yes | Yes | Yes | 2 | None |
| orders | Yes | Yes | Yes | 3 | Missing DB integration if production uses persistence |
| shipping | Yes | No | No data | 0 | Test excluded from CI |

A summary can read:

```text
Discovered modules: 3
Eligible modules:   3
Registered:         3/3
Executed:           2/3
Passed:             2/3

Missing execution evidence: shipping
Build gate: FAIL
```

In this example, do not report “shipping failed test” if no testcase ran; the accurate status is **NO EXECUTION EVIDENCE**. This prioritizes fixing the CI task/filter rather than investigating a nonexistent business logic bug.

### 7.2. Do Not Miscompare Metrics

**JaCoCo line/branch coverage** is very useful to know which code was executed, but it **does not replace module test coverage**:

- 95% lines covered in `orders` might come from an end-to-end `@SpringBootTest`, with no `@ApplicationModuleTest` dedicated to `orders`.
- An executed `@ApplicationModuleTest` might have low line coverage if it only checks one use case.
- Both numbers have value, but **their definitions and denominators differ**.

Display them side by side; do not arbitrarily add or multiply them into an uninterpretable “coverage score.”

### 7.3. Distinguishing “Has Tests” from “Sufficient Tests”

In real work, supplement with a **per-module contract/risk table**:

| Module | Contract Test | Negative Path | Event/Integration | Database/Transaction |
|---|---|---|---|---|
| catalog | Valid lookup | Nonexistent product | Optional in demo | Needed when using a real DB |
| orders | Place order | Invalid quantity/product | `PublishedEvents` | Needed if persisting orders |
| shipping | Receive event | Payload/error handling | Consumer test | Needed if persisting shipments |

This table answers **“which module needs what tests added?”**, rather than just “which module has a class.” If a module uses a real database, integration tests with **Testcontainers** can be added to verify migrations, constraints, and post-commit state; keep those results in a separate integration column rather than making them the sole condition for calling a module “covered by `@ApplicationModuleTest`.”

## 8. False-Green Coverage Patterns to Catch During Verification

### 8.1. Module Test Class Exists Without Test Methods

```java
@ApplicationModuleTest
class EmptyOrdersModuleTests {
    // No @Test, @ParameterizedTest, or dynamic test cases.
}
```

The registry shows `R = yes`, but not `E = yes`. Block this by checking **JUnit XML runtime reports**, not reflection alone.

### 8.2. Test Is @Disabled or Filtered by Tag

```java
@ApplicationModuleTest
@org.junit.jupiter.api.Disabled("Waiting for refactor")
class ShippingModuleTests {
    @org.junit.jupiter.api.Test
    void handlesEvent() {}
}
```

`@Disabled` is a formal status, **not PASS**. If a test uses `@Tag("slow")` while CI only runs the `fast` tag, the report may omit the class altogether. Record **EXCLUDED/NOT EXECUTED** instead of covered.

### 8.3. contextLoads() Test Without Behavior Assertions

```java
@ApplicationModuleTest
class OrdersModuleTests {
    @org.junit.jupiter.api.Test
    void contextLoads() {}
}
```

This can serve as **bootstrap evidence**, but it does not prove placing an order emits the right event, handles invalid input, or obeys transaction and repository semantics. You may count R/E/P depending on policy, but **Q = not met** without contract assertions.

### 8.4. Module Test Runs with the Subject Mocked

If `@MockitoBean PlaceOrder` replaces the real `orders` implementation, the test can pass via stubbing without testing the use case. Code review must require running the **real subject** and mocking only external collaborators.

### 8.5. Test Package Does Not Match the Module

Placing an `@ApplicationModuleTest` in `com.acme.shop.testing` and attributing it to `orders` by filename is risky. The registry gate in section 5 checks the package against the module ID. For nested modules or alternative layouts, maintain and separately verify explicit mapping rules.

### 8.6. One Integration Test Counted for Every Involved Module

An end-to-end test `CreateOrderAndShipTests` may call `catalog`, `orders`, and `shipping`. That does not mean all three modules have **module tests**. It is system/integration evidence; module test coverage still requires per-module test classes when policy mandates it.

### 8.7. Green Architecture with Empty Module Coverage

`ApplicationModules.verify()` can pass even if no `@ApplicationModuleTest` has been written yet. Keep **architecture and module-test coverage** as two independent gates; neither substitutes for the other.

### 8.8. Stale CI Reports or Build Tasks Missing Module Tests

JUnit XML reports leftover from a previous run can create **false executed coverage**. CI must clean the workspace/outputs and bind artifacts to the specific run/commit. When both Maven Surefire and Failsafe or Gradle `test` and `integrationTest` exist, collect reports from every task that actually executes.

## 9. CI Quality Gate: From Module List to Merge Blocking Conditions

The gate model should separate **declarative evidence** from **execution evidence**.

```mermaid
flowchart TD
    PR["PR / commit"] --> DISC["ApplicationModules discovery"]
    DISC --> ARCH["ApplicationModules.verify()"]
    DISC --> REG["ModuleTestInventoryTests: registry/annotation/package"]
    ARCH --> R{"Structure + registry PASS?"}
    REG --> R
    R -->|No| FIX["Block merge, add module test or fix graph"]
    R -->|Yes| EXEC["Run JUnit @ApplicationModuleTest suite"]
    EXEC --> XML["Collect JUnit XML from current run"]
    XML --> MATCH["Join test classname with module ID"]
    MATCH --> E{"Module test executed/passed per policy?"}
    E -->|No| FIX
    E -->|Yes| DEPTH["Event/DB/integration gates when applicable"]
    DEPTH --> FINAL{"All required checks pass?"}
    FINAL -->|Yes| REVIEW["Ready for review/merge"]
    FINAL -->|No| FIX
```

### 9.1. Illustrative Command with Maven Wrapper

```bash
# Clean build to avoid reading XML reports from a previous run.
./mvnw -B clean verify
```

Depending on the actual Maven configuration, `verify` triggers the declared plugins and test phases. If the project uses Failsafe or a dedicated profile, confirm the required integration tests ran. Afterward, CI reads `target/surefire-reports` and (if present) `target/failsafe-reports`, applies the algorithm from section 6, and outputs the per-module table.

You can run `ModuleArchitectureTests` or `ModuleTestInventoryTests` as a **fail-fast job** before an expensive suite, but an isolated job does not replace the execution report gate.

### 9.2. Illustrative Command with Gradle Wrapper

```bash
# Run the configured clean test task.
./gradlew clean test
```

If an `integrationTest` task exists, configure CI to invoke it and collect its XML reports. Some applications have custom test suites or tag filtering: inspect task discovery carefully so `@ApplicationModuleTest` classes are not dropped.

### 9.3. Minimum Merge Policy to Enforce

- **Architecture check PASS**: `verify()` and module discovery.
- **Registration check PASS**: modules in policy must have valid test classes.
- **Execution check PASS**: each required module has at least one non-skipped testcase in that run.
- **Result check PASS**: required module tests have no failures/errors and no policy-violating skips.
- **Contract/integration check PASS**: mandatory event/DB/transaction risks are covered by their respective suites.
- **Traceability**: coverage table includes commit SHA, test task, environment, and artifacts.

Do not force every module to have a DB test if it owns no data. However, if a module has after-commit event listeners or critical persistence, **module test existence** alone is not enough to waive integration evidence.

### 9.4. Red–Green Testing the Inventory Gate

Perform controlled checks on a separate branch:

1. Remove the `shipping` entry from the registry → the registry JUnit test must turn red.
2. Restore it, change the class name to a nonexistent one → test must turn red with `ClassNotFoundException`.
3. Restore it, change the module test's package → policy check turns red.
4. Restore it, `@Disabled` the shipping test → JUnit execution gate must fail or report no execution.
5. Restore it, assert the wrong `OrderSubmitted.quantity` → producer test turns red.
6. Restore it, remove the shipping listener → consumer test turns red.
7. Re-run on the clean revision, emit the table, and save the report.

If the gate stays green during a negative test case, **do not trust the coverage metric** until the detector is fixed.

## 10. Measurement Checklist and Hands-On Exercise

### 10.1. Implementer Checklist

| # | Item to Verify | Evidence to Retain |
|---|---|---|
| 1 | Is the root package of `ShopApplication` correct? | Module discovery result |
| 2 | Does `ApplicationModules` detect all modules? | List of module IDs |
| 3 | Are there approved coverage exceptions? | Module ID, reason, owner |
| 4 | Does each eligible module have a registry entry? | `ModuleTestInventoryTests` |
| 5 | Does the test class have `@ApplicationModuleTest`? | Annotation check |
| 6 | Is the test class in the right module package? | Package check |
| 7 | Is a module with multiple test classes counted once? | Aggregation by ID |
| 8 | Does the test actually have JUnit testcases in the current run? | XML report/classname |
| 9 | Are skipped/excluded/failed tests prevented from counting as pass? | Status map |
| 10 | Is the module subject a real bean with deliberate collaborator mocks? | Test source review |
| 11 | Are required behavioral, negative-path, or contract assertions present? | JUnit methods and assertions |
| 12 | Are event producer and consumer evidence separated? | `PublishedEvents`/consumer tests |
| 13 | Is DB/transaction integration measured separately when needed? | DB test reports |
| 14 | Does `ApplicationModules.verify()` run independently? | Architecture report |
| 15 | Are artifacts tagged with commit SHA and test task? | CI metadata |
| 16 | Does the gate fail on missing module tests or skipped tests? | Red–green proof |

### 10.2. Step-by-Step Hands-On Exercise

**Context:** the application has `catalog`, `orders`, and `shipping`. Initially only `CatalogModuleTests` and `OrdersModuleTests` exist.

**Part A — Create the baseline.** Run `ApplicationModules.of(ShopApplication.class)` to get the module list. Record total modules and in-scope modules; run `verify()` separately. Do not derive the denominator from test files.

**Part B — Create the registry.** Add `ModuleTestInventoryTests` with the two entries for `catalog`/`orders`. Run it and observe the failure for `shipping`. Do not relax the rule to make the gate green; add the `shipping` module test using the public event contract.

**Part C — Verify execution evidence.** Run the JUnit suite, collect JUnit XML, and match `classname` against the registry. If `shipping` is filtered/`@Disabled`, report **registered yes / executed no**. After enabling the test and re-running, report **executed yes / passed yes** if assertions pass.

**Part D — Verify depth.** For `orders`, assert `PublishedEvents` with the right type/payload and negative cases; for `shipping`, publish `OrderSubmitted` and assert the consumer effect. Clearly note that the database is not tested in the in-memory example. If replaced with real persistence, add an independent transaction/DB integration test.

**Part E — Attach the CI quality gate.** Require `ModuleArchitectureTests`, `ModuleTestInventoryTests`, the module test suite, and the XML execution verifier to pass before merge. Intentionally introduce a missing registry entry, a disabled test, and an incorrect payload one by one; each error must be caught by its corresponding gate.

### 10.3. Self-Check Questions

**There are 12 unit tests in the `catalog` module but no `@ApplicationModuleTest`. Does `catalog` “have module tests”?** Not by the R definition in this lesson; unit coverage is a separate column.

**The registry has `ShippingModuleTests`, but CI filters the class out. Is `shipping` covered?** It is declared, **has no execution evidence**; do not report passed.

**Does one end-to-end test running the whole application count for all three modules?** No, unless policy measures a different coverage type. It does not replace the presence of module-level tests.

**Does a green `verify()` allow reporting 100% module-test coverage?** No. Architecture verification and test existence/actual execution are separate checks.

**Should a passing `contextLoads()` be considered sufficient verification for a module?** It only provides bootstrap evidence; behavioral assertions and relevant risk checks are needed to reach qualified evidence.

**What if CI only ran the suite on an older commit?** The report is invalid for the new commit; all execution rates must be bound to the exact run/revision.

## Conclusion

To **measure which modules have module tests**, obtain the module list from **`ApplicationModules`**, cross-check it against a registry or discovery mechanism for **`@ApplicationModuleTest`**, and **verify actual execution using JUnit reports**. At minimum, the report must separate **Discovered, Registered, Executed, and Passed**; supplement with behavioral/contract evaluations for modules carrying event, database, or transaction risks.

`ApplicationModules.verify()` keeps **module boundaries** valid; `@ApplicationModuleTest` provides per-module behavioral evidence; producer/consumer and database integration tests provide deeper verification. When the registry, JUnit XML, and required checks are wired into a **CI quality gate**, a new module missing tests, a skipped class, or a failing test surfaces as a **clear gap**, rather than being hidden behind an unsubstantiated “100% coverage” figure.
