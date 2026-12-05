# Missing Bean Errors Due to Module Boundaries

## 1. Real-World Problem: A Bean Exists in the Project Yet Disappears in a Module Test

A common situation when starting with Spring Modulith:

- Running the full application with `@SpringBootApplication`: succeeds.
- Running `@SpringBootTest` with the full application configuration: succeeds.
- Switching to `@ApplicationModuleTest` to test the `orders` module alone: fails right during context startup.

The message typically looks like:

```text
org.springframework.beans.factory.UnsatisfiedDependencyException:
  Error creating bean with name 'orderPlacementService':
  Unsatisfied dependency expressed through constructor parameter 0

Caused by: org.springframework.beans.factory.NoSuchBeanDefinitionException:
  No qualifying bean of type
  'com.example.shop.inventory.StockAvailability' available
```

This is an illustrative log excerpt, not output from an actual run. The notable point is that **the interface exists in code and has a production implementation**, yet the module test's `ApplicationContext` cannot find a matching bean.

The reason can be straightforward: Spring Modulith Test is bootstrapping the `orders` module in `STANDALONE` mode, whereas the `StockAvailability` implementation belongs to the `inventory` module, outside the selected business bean scope.

This lesson **“Missing Bean Errors Due to Module Boundaries”** belongs to the **Bootstrap context** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. The goal is not finding tricks to turn every context green by throwing in arbitrary beans. We need to distinguish:

1. An **architecturally valid** module dependency where the test simply has not supplied a runtime collaborator yet.
2. An **architecturally invalid** dependency, such as directly accessing another module's internal class.
3. A missing-bean failure **unrelated to module boundaries**, stemming instead from component scanning, profiles, properties, auto-configuration, or data infrastructure.

Making this distinction leads to meaningful `@ApplicationModuleTest` tests, right-sized event and integration testing, and CI quality gates that prevent bad dependencies and regressions.

## 2. Concepts That Must Be Kept Separate

| Concept | Question it answers | Typical tool/mechanism |
| --- | --- | --- |
| **Application module** | Which module does a business component belong to? | Spring Modulith's `ApplicationModules` model |
| **Module API / internal** | Which types or packages may other modules use? | Package conventions, named interfaces, allowed dependencies |
| **Module bootstrap scope** | Which modules does the test ask to start? | `@ApplicationModuleTest` and `BootstrapMode` |
| **Spring bean registration** | Which concrete beans are registered in the context? | Component scan, `@Bean`, `@Import`, auto-configuration, mock overrides |
| **Dependency injection** | Is there a matching candidate bean for constructor/field injection? | Bean type, bean name, `@Qualifier`, `@Primary` |
| **Architecture verification** | Are inter-module dependencies valid? | `ApplicationModules.verify()` |

A `NoSuchBeanDefinitionException` is a **runtime bean resolution failure**. It is not automatically a module rule violation. Conversely, `ApplicationModules.verify()` can catch a dependency from `orders` into `inventory.internal` even when the test's Spring context gets a mock and boots cleanly.

### Distinguishing Two Kinds of “Boundary”

**Architectural boundary** is the limit on what source code is allowed to depend on. For instance, `orders` only calls `inventory.StockAvailability`, a publicly exposed API.

**Bootstrap boundary** is the limit on which application modules a test instructs Spring to start. In `STANDALONE`, the `inventory.internal.DatabaseStockAvailability` implementation can be excluded from the selected business beans even though `orders` uses `inventory`'s API completely legitimately.

The two boundaries are related, yet neither can substitute for verifying the other.

## 3. Sample Context: `orders` Needs an API from `inventory`

Suppose the shop application has root package `com.example.shop` and layout:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── OrderPlacementService.java
│   ├── OrderPlaced.java
│   └── internal/
│       └── OrderPolicy.java
├── inventory/
│   ├── StockAvailability.java
│   └── internal/
│       └── InMemoryStockAvailability.java
└── notifications/
    └── OrderPlacedListener.java

src/test/java/com/example/shop/
└── orders/
    └── OrdersModuleTest.java
```

With Spring Modulith's standard module detection, direct sub-packages `orders`, `inventory`, and `notifications` are application modules.

The valid dependency relationships in this example are:

```mermaid
flowchart LR
    subgraph O["orders module"]
        S["OrderPlacementService"]
        P["orders.internal.OrderPolicy"]
        S --> P
    end
    subgraph I["inventory module"]
        A["StockAvailability · public API"]
        B["inventory.internal.InMemoryStockAvailability"]
        B -->|implements| A
    end
    subgraph N["notifications module"]
        L["OrderPlacedListener"]
    end
    S -->|calls contract| A
    S -.->|publishes OrderPlaced| L
```

The arrow from `orders` to the `StockAvailability` interface denotes a code dependency; it **does not guarantee** `inventory`'s implementation bean will be bootstrapped when a test selects only `orders`.

### 3.1. Application Class in the Root Package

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

In the full application, Spring Boot component-scans all eligible sub-packages. `@ApplicationModuleTest` adds a module-scope selection step. Therefore, running the full application cleanly does not prove `orders` can bootstrap in `STANDALONE` without a test double.

### 3.2. API Published by the `inventory` Module

```java
// src/main/java/com/example/shop/inventory/StockAvailability.java
package com.example.shop.inventory;

public interface StockAvailability {
    boolean hasStock(String sku, int quantity);
}
```

Placing the interface in the module's root package is the simplest way to express a module API in the default model. Projects may configure named interfaces or other API exposure rules; when they do, follow the actual configuration.

### 3.3. Implementation Belonging to the External Module

```java
// src/main/java/com/example/shop/inventory/internal/InMemoryStockAvailability.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.StockAvailability;
import java.util.Set;
import org.springframework.stereotype.Service;

@Service
class InMemoryStockAvailability implements StockAvailability {

    private static final Set<String> IN_STOCK =
        Set.of("SKU-1", "SKU-2");

    @Override
    public boolean hasStock(String sku, int quantity) {
        return quantity > 0 && IN_STOCK.contains(sku);
    }
}
```

This implementation is intentionally simple to focus on **module boundaries**, without JPA or a database yet. It is a `@Service` owned by `inventory`, **not** a bean belonging to `orders`.

### 3.4. Real Logic Belonging to the Target Module

```java
// src/main/java/com/example/shop/orders/internal/OrderPolicy.java
package com.example.shop.orders.internal;

import org.springframework.stereotype.Component;

@Component
public class OrderPolicy {

    public void validate(String sku, int quantity) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                "SKU must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }
    }
}
```

```java
// src/main/java/com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

public record OrderPlaced(
    String orderId, String sku, int quantity) {
}
```

```java
// src/main/java/com/example/shop/orders/OrderPlacementService.java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import com.example.shop.orders.internal.OrderPolicy;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacementService {

    private final StockAvailability stock;
    private final OrderPolicy policy;
    private final ApplicationEventPublisher events;

    public OrderPlacementService(
            StockAvailability stock,
            OrderPolicy policy,
            ApplicationEventPublisher events) {
        this.stock = stock;
        this.policy = policy;
        this.events = events;
    }

    public String place(String orderId, String sku, int quantity) {
        policy.validate(sku, quantity);

        if (!stock.hasStock(sku, quantity)) {
            throw new IllegalStateException(
                "Stock unavailable: " + sku);
        }

        events.publishEvent(new OrderPlaced(
            orderId, sku, quantity));

        return "PLACED:" + orderId;
    }
}
```

`OrderPolicy` in `orders.internal` is still a component of **the `orders` module itself**. It is not an out-of-module bean. The dependency needing handling during `STANDALONE` bootstrap is `StockAvailability`.

## 4. Reproducing the Error: Default `@ApplicationModuleTest`

Module test class inside `com.example.shop.orders`:

```java
// Example intentionally omitting collaborator to reproduce the failure.
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrdersMissingStockBeanTest {

    @Autowired
    OrderPlacementService service;

    @Test
    void shouldBootstrapOrders() {
        // Context may fail before reaching here.
    }
}
```

`@ApplicationModuleTest` defaults to `BootstrapMode.STANDALONE`. Because `OrderPlacementService` requires `StockAvailability`, while `inventory`'s implementation is not auto-loaded, Spring has no matching bean and the test can fail **during context creation**.

Failure flow:

```mermaid
flowchart TD
    T["@ApplicationModuleTest in orders"] --> M["Bootstrap STANDALONE: orders"]
    M --> S["Register OrderPlacementService"]
    M --> P["Register OrderPolicy"]
    S --> C{"StockAvailability bean present?"}
    C -->|No| E["UnsatisfiedDependencyException"]
    C -->|Yes| OK["Create service and run @Test"]
```

Never “fix” this by moving `InMemoryStockAvailability` into `orders` just so it gets scanned. Doing so alters the implementation's **module ownership**. An API belonging to `inventory` should either be mocked/faked in an `orders` test, or the real `inventory` module should be loaded if testing integration.

### Signs of a True Boundary-Related Bootstrap Error

- The failure happens before any `@Test` assertion runs.
- The exception chain shows `UnsatisfiedDependencyException` with root cause `NoSuchBeanDefinitionException` for an out-of-module interface.
- The bean being instantiated belongs to the target module; the missing dependency is owned by another module.
- In the full application, the implementation exists and works.
- Switching `STANDALONE` to a suitable mode or providing a test double lets the context create the bean.

These are strong clues, **not absolute proof**: profiles, `@ConditionalOnProperty`, or misconfigured component scanning can cause similar symptoms. Always verify bean origins.

## 5. Diagnostic Workflow: From Spring Error to Module Model

Do not start by adding every module. Trace in order:

### Step 1 — Find the Root Cause

In the stack trace, identify:

- Which bean is being created? E.g., `orderPlacementService`.
- Which constructor parameter or field has no candidate? E.g., `StockAvailability`.
- Is the root exception **missing**, **multiple candidates**, or **bean present yet instantiation failed**?

`UnsatisfiedDependencyException` is a wrapper exception. If the real cause is a `BeanCreationException` on a JPA adapter, adding a mock may not be the right fix. Read the entire `Caused by` chain.

### Step 2 — Identify the Target Module

Check the test class's package. Because `OrdersMissingStockBeanTest` lives in `com.example.shop.orders`, Spring Modulith Test typically detects `orders` as the target module.

If a test was accidentally placed in another package, bootstrap scope will miss the mark. Never move test packages arbitrarily; stay consistent with the module structure.

### Step 3 — Identify the Module Owning the Dependency

Ask:

1. Is `StockAvailability` a public contract of `inventory`, or inside `inventory.internal`?
2. Is any implementation bean of this interface inside `orders`?
3. Does a production implementation exist in `inventory`?
4. Does the test already provide a fake/mock or `@Bean` configuration for that interface?

Separate **the dependency's Java type** from **the bean registration source**. A test-created `StockAvailability` mock does not prove `inventory` was bootstrapped.

### Step 4 — Check `BootstrapMode`

| Mode | Business modules selected when testing `orders` | When needed |
| --- | --- | --- |
| `STANDALONE` (default) | `orders` | Testing module logic independently of other modules' implementations |
| `DIRECT_DEPENDENCIES` | `orders` and direct module dependencies, e.g., `inventory` | Testing collaboration with immediate dependencies using real beans |
| `ALL_DEPENDENCIES` | `orders` and direct/transitive dependencies | Deliberately integration-testing a multi-tier dependency chain |

`DIRECT_DEPENDENCIES` uses dependency relationships **recognized by Spring Modulith**, not an arbitrary mechanism scavenging missing beans from the classpath. `ALL_DEPENDENCIES` does not mean loading every independent module in the application.

### Step 5 — Check Other Bean Registration Conditions

Even when `inventory` is selected, `InMemoryStockAvailability` can still be absent because:

- It lacks `@Service`/`@Component` or a matching `@Bean` configuration.
- It is excluded by `@Profile`, `@ConditionalOnProperty`, or exclude filters.
- `@Import` / test configurations override, alter, or narrow bean sources.
- Multiple `StockAvailability` beans exist, causing ambiguous injection.
- A downstream dependency of the adapter failed to instantiate, such as `DataSource` or an HTTP client.

Good diagnostics separate **no bean definition exists** from **bean definition exists yet instantiation failed**.

## 6. Solution 1: Mock the Out-of-Module API to Keep `STANDALONE`

This is a clean choice when checking how `orders` behaves given “in-stock / out-of-stock” responses from `inventory`.

With Spring Framework 6.2+:

```java
// src/test/java/com/example/shop/orders/OrdersIsolatedTest.java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@ApplicationModuleTest
class OrdersIsolatedTest {

    @Autowired
    OrderPlacementService orders;

    @MockitoBean
    StockAvailability stock;

    @Test
    void acceptsOrderWhenStockIsAvailable() {
        given(stock.hasStock("SKU-1", 2))
            .willReturn(true);

        String result = orders.place(
            "ORD-1", "SKU-1", 2);

        assertThat(result).isEqualTo("PLACED:ORD-1");
        verify(stock).hasStock("SKU-1", 2);
    }

    @Test
    void rejectsOrderWhenOutOfStock() {
        given(stock.hasStock("SKU-X", 2))
            .willReturn(false);

        assertThatThrownBy(() ->
            orders.place("ORD-2", "SKU-X", 2))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("SKU-X");
    }

    @Test
    void rejectsInvalidQuantityBeforeConsultingStock() {
        assertThatThrownBy(() ->
            orders.place("ORD-3", "SKU-1", 0))
            .isInstanceOf(IllegalArgumentException.class);

        verifyNoInteractions(stock);
    }
}
```

This test keeps **the real `OrderPlacementService` and `OrderPolicy`**. Only the out-of-module collaborator is mocked. Spring Test registers the `StockAvailability` mock in the same test context, satisfying the service's dependency injection.

On older Spring Boot projects, you can use `@MockBean` (`org.springframework.boot.test.mock.mockito` package) per compatible version. `@MockBean` is deprecated since Spring Boot 3.4; do not switch annotations if your current dependencies lack `@MockitoBean`.

**What this test proves:** `orders` reacts properly to stock contract responses. It **does not execute** `InMemoryStockAvailability` or `inventory`'s real repository/adapter.

### Why Not Plain `@Mock`?

Mockito's `@Mock` or `Mockito.mock(...)` creates a mock object in Java code; it **does not register itself as a Spring bean** in `ApplicationContext`. When Spring instantiates the service, Spring still needs a registered bean to inject.

In pure unit tests that do not boot Spring, you can instantiate `OrderPlacementService` via its constructor with a Mockito mock. When using `@ApplicationModuleTest`, use a matching bean override / test configuration or explicitly register the mock as a bean.

### When Must You Not Mock?

Never mock `OrderPlacementService` itself and assert only stubbed return values; then none of the target module's logic runs. Likewise, if the goal is verifying real stock queries, mocking `StockAvailability` skips the integration path under test.

## 7. Solution 2: Fake with `@TestConfiguration` and `@Import`

If many tests share predictable stock behavior, a small fake can be cleaner and more reusable than repeated `given(...)` calls.

### Static Nested Test Configuration

```java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrdersWithLocalFakeTest {

    @Autowired
    OrderPlacementService orders;

    @Test
    void authorizesKnownSku() {
        assertThat(orders.place(
            "ORD-4", "SKU-1", 1))
            .isEqualTo("PLACED:ORD-4");
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class StockFakeConfiguration {

        @Bean
        StockAvailability stockAvailability() {
            return (sku, quantity) ->
                "SKU-1".equals(sku) && quantity <= 5;
        }
    }
}
```

Spring Boot Test typically recognizes `static nested @TestConfiguration` and adds its declared beans to the test class's context. The fake only models the contract; the real `inventory` module is unnecessary.

### Shared Top-Level Test Configuration

If multiple test classes need the same fake, put the configuration in `src/test/java/com/example/shop/testsupport/StockFakeConfiguration.java`:

```java
package com.example.shop.testsupport;

import com.example.shop.inventory.StockAvailability;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
public class StockFakeConfiguration {

    @Bean
    StockAvailability stockAvailability() {
        return (sku, quantity) ->
            "SKU-1".equals(sku) && quantity > 0;
    }
}
```

And import it explicitly in the test:

```java
package com.example.shop.orders;

import com.example.shop.testsupport.StockFakeConfiguration;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
@Import(StockFakeConfiguration.class)
class OrdersWithSharedFakeTest {
    // Add appropriate @Test methods and business assertions.
}
```

With top-level `@TestConfiguration`, **putting it in `src/test/java` does not guarantee Spring Boot scans and registers it**. `@Import` explicitly states which configuration is added. Never import an `inventory` production configuration with a broad `@ComponentScan` just to satisfy one missing bean, as that pulls in repositories, listeners, scheduled jobs, and clients outside the test goal.

**State warning:** if a fake holds mutable data, the singleton bean may persist in Spring TestContext's cache across test methods/classes. Reset the fake in `@BeforeEach` or keep it immutable; avoid order-dependent tests.

## 8. Solution 3: Bootstrap the Real Dependent Module

When verifying integration between `orders` and `inventory`, loading the real implementation makes sense:

```java
// src/test/java/com/example/shop/orders/OrdersInventoryIntegrationTest.java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersInventoryIntegrationTest {

    @Autowired
    OrderPlacementService orders;

    @Test
    void usesRealInventoryModule() {
        assertThat(orders.place(
            "ORD-5", "SKU-1", 1))
            .isEqualTo("PLACED:ORD-5");
    }
}
```

Here, `orders` directly depends on `inventory`'s `StockAvailability` API; `DIRECT_DEPENDENCIES` brings the `inventory` module and its real `InMemoryStockAvailability` implementation into the context. Assertions now exercise the sample stock logic too, not a mock.

**Prerequisites for this test to work:** the module relationship is properly recognized by Spring Modulith; `InMemoryStockAvailability` is registered and not excluded by profiles/conditions; and no selected beans have missing dependencies. If the real implementation uses JDBC or HTTP, provision a database/test server and matching configuration.

Never switch to `ALL_DEPENDENCIES` by reflex. It expands to direct and transitive dependencies of the target module, **without loading unrelated independent modules**.

### Choosing a Test Double vs. Real Dependency?

| Test goal | Suitable approach | What remains unproven |
| --- | --- | --- |
| `orders` handles out-of-stock properly | `STANDALONE` + mock `StockAvailability` | Production stock adapter works |
| `orders` runs against stable fake rules | `STANDALONE` + test fake | Real SQL/HTTP in `inventory` |
| `orders–inventory` wiring and collaboration | `DIRECT_DEPENDENCIES` if `inventory` is a direct dependency | Modules outside the dependency graph |
| Multi-tier transitive dependency chain | `ALL_DEPENDENCIES` as needed | Every module in the application |
| JPA queries in `inventory` | `inventory` module test with real repository + test DB | End-to-end system flow beyond DB |
| Catching dependency on `inventory.internal` | `ApplicationModules.verify()` | Runtime context/JPA/bootstrap health |

## 9. Don't Mask a Real Architecture Error with a Mock

Consider this **boundary-violating** code in the `orders` module:

```java
package com.example.shop.orders;

import com.example.shop.inventory.internal.InMemoryStockAvailability;

// Anti-pattern example: orders depends on an internal implementation.
class ForbiddenInventoryAccess {

    private final InMemoryStockAvailability adapter;

    ForbiddenInventoryAccess(InMemoryStockAvailability adapter) {
        this.adapter = adapter;
    }
}
```

This illustrates an **architecturally forbidden** dependency. In Section 3's code, `InMemoryStockAvailability` is package-private, so importing it like this doesn't even compile—Java itself blocks access. In real applications, an internal implementation might be declared `public` for internal configuration or that module's own tests, yet `orders` still **must not** reference it directly.

Simply widening class visibility so Java compiles leaves the cross-module dependency violating Spring Modulith. The proper fix is depending on `StockAvailability` at the module API and verifying rules:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` checks the application module model and dependency rules without needing a full Spring Boot context to resolve beans. Its result is **independent** of whether `@ApplicationModuleTest` uses mocks/fakes or real adapters.

### Classifying Outcomes into Four Cases

| Architecture | `STANDALONE` context | Interpretation |
| --- | --- | --- |
| Valid | Missing `StockAvailability` | Typically missing test collaborator; pick mock/fake or another mode |
| Valid | Boots cleanly | Test runtime config fits; still needs business assertions |
| Violating | Boots cleanly thanks to mock/import | Mock does not legitimize invalid code dependencies |
| Violating | Bootstrap fails | May have both an architectural violation and a wiring error; fix both separately |

**Never use `@SpringBootTest`'s success to “dismiss” a module boundary issue.** A full application context holds implementations that `STANDALONE` intentionally omits.

## 10. Why Directly `@Import`-ing External Implementations Is Usually a Bad Shortcut

Technically, Spring Framework allows `@Import`-ing an extra class or configuration into the context. For example:

```java
@ApplicationModuleTest
@Import(InventoryProductionConfiguration.class)
class OrdersWithImportedProductionConfig {
}
```

This is an illustrative annotation sketch: `InventoryProductionConfiguration` must be a real configuration defined in the project and placed in source with matching Java imports.

If that production configuration triggers component scanning across `inventory`, Spring can register many unintended beans. Behavior depends on Spring/Spring Modulith versions, bean conditions, and how the test context processes configurations. Watch out for these consequences:

- Loading extra adapters that hit databases, networks, or message brokers.
- Ending up with two beans of the same type when a fake is also imported.
- Running listeners or scheduled jobs outside the test's focus.
- Turning a `STANDALONE` test into an implicit integration test that is hard to debug.
- Hiding a design issue where `orders` only needed **one** contract from `inventory`.

When you only need a test collaborator, import **a small test configuration**. When you need to run a real dependent module, use the right `BootstrapMode` and document the integration infrastructure clearly. Keep those two intents distinct in test names and assertions.

## 11. Not a Boundary Error: Profiles and Conditional Beans

Just because a bean sits in another module does not mean Spring Modulith excluded it. The module may have been selected while the bean is absent due to conditions.

For example, a real implementation active only under the `database` profile:

```java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.StockAvailability;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;

@Service
@Profile("database")
class DatabaseStockAvailability implements StockAvailability {

    @Override
    public boolean hasStock(String sku, int quantity) {
        // Illustrative behavior; a real production adapter
        // must query data and handle errors properly.
        return true;
    }
}
```

When running `DIRECT_DEPENDENCIES` without activating the `database` profile, this bean is still excluded by `@Profile`. To use that implementation, activate the matching profile:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.test.context.ActiveProfiles;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES)
@ActiveProfiles("database")
class OrdersWithDatabaseProfileTest {
}
```

`@ActiveProfiles` **does not widen module scope by itself**. Likewise, `@ConditionalOnProperty` evaluates properties only when the configuration is processed. If an out-of-module bean is excluded by `STANDALONE`, setting its property alone won't make it appear.

Always check:

- Which modules are selected?
- Where does the bean live and how is it registered?
- Do active profiles/properties satisfy its conditions?
- Was the bean registered yet failed to instantiate due to a downstream dependency?

## 12. Not a Boundary Error: Spring Boot Infrastructure

Beans like `DataSource`, `EntityManagerFactory`, `ObjectMapper`, or `ApplicationEventPublisher` cannot be treated identically to `inventory`'s business services.

Infrastructure beans are created by Spring Framework/Boot auto-configuration or application config independently of whether other business modules are bootstrapped.

| Missing bean | Possible cause | Appropriate resolution |
| --- | --- | --- |
| `StockAvailability` | `inventory` module outside `STANDALONE` | Mock/fake or widen module mode |
| `DataSource` | Missing driver/URL or auto-configuration did not create bean | Provision test DB, adjust properties/conditions, or decouple persistence from test |
| `EntityManagerFactory` | JPA config, entity/repository scan, or DataSource failure | Check JPA setup and schema/migrations |
| `ObjectMapper` | Jackson/auto-configuration missing or excluded | Check web/serialization dependencies and bean registration |
| `KafkaTemplate` | Messaging auto-configuration unmatched or unconfigured | Mock port for logic tests; configure broker for integration tests |
| `ApplicationEventPublisher` | Unusual context/configuration error | Inspect Spring context setup; avoid mocking if real events are needed |

Having a `DataSource` in an `orders` module test **does not prove** `inventory` was loaded. A test using a fake `StockAvailability` while still having `orders`'s own repository may legitimately require real JDBC/JPA.

### A Commonly Misread Error

```text
Error creating bean with name 'inventoryAdapter':
  Failed to configure a DataSource ...
```

If `inventoryAdapter` was already selected yet failed while configuring a `DataSource`, this is **no longer just “`inventory` wasn't bootstrapped.”** The adapter bean is already being instantiated; resolve the infrastructure it needs or step down to a test level that doesn't require the real adapter.

## 13. Data Testing: Missing Repository Beans Can Come from Other Mechanisms

A Spring Data repository is not a `@Service` created by simple component scanning. Spring Data requires repository/JPA configuration alongside entity scanning and persistence infrastructure.

Suppose we have:

```java
package com.example.shop.inventory.persistence;

import org.springframework.data.jpa.repository.JpaRepository;

public interface StockJpaRepository
        extends JpaRepository<StockEntity, Long> {
}
```

`StockEntity` here is an illustrative entity carrying `@Entity` and a `Long` key. A test using the real `StockJpaRepository` needs:

1. The module owning the repository within test scope as required.
2. The repository interface discovered by Spring Data.
3. The entity included in the persistence unit.
4. `DataSource` / `EntityManagerFactory` / transaction manager present.
5. Proper schema/migrations and fixture data.
6. Assertions verifying real queries/data mutations.

Missing any one of these can look like a boundary-related missing-bean failure. Yet adding `@MockitoBean StockJpaRepository` makes sense only when **you do not need to run the real repository**. In a JPA integration test, mocking the repository destroys its data-verification value.

### Integration Test Skeleton with PostgreSQL Testcontainers

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersInventoryDatabaseTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Test
    void checksRealInventoryPersistence() {
        // Seed real data; call real service/repository.
        // Assert data and business outcomes.
    }
}
```

This is a **configuration skeleton**, not a full integration test yet: it needs your project's data model, migrations, fixtures, Testcontainers dependencies, and concrete assertions. `@DynamicPropertySource` supplies dynamic JDBC properties **without creating repositories or schemas**, and `DIRECT_DEPENDENCIES` selects modules **without starting PostgreSQL by itself**.

If a `STANDALONE` test only needs `orders` logic, avoid standing up `inventory` JPA infrastructure unnecessarily. When real SQL is needed, keep the real implementation and a test database.

## 14. Events: Missing Out-of-Module Listeners Is Not a Failing Missing Bean

`OrderPlacementService` publishes `OrderPlaced`. `notifications`'s listener consumes that event in the full application, yet a `STANDALONE` `orders` test does not automatically bootstrap listeners belonging to `notifications`.

Thus there are two separate objectives:

- **Verifying event publication:** can be done right inside the `orders` test with `PublishedEvents`.
- **Verifying listener event handling:** requires a test containing the real listener, transaction/async configuration, and the listener's collaborators.

Event-publication test example:

```java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

@ApplicationModuleTest
class OrdersPublishedEventsTest {

    @Autowired
    OrderPlacementService orders;

    @MockitoBean
    StockAvailability stock;

    @Test
    void publishesEventAfterSuccessfulOrder(
            PublishedEvents publishedEvents) {
        given(stock.hasStock("SKU-1", 1))
            .willReturn(true);

        orders.place("ORD-6", "SKU-1", 1);

        assertThat(publishedEvents.ofType(OrderPlaced.class))
            .anySatisfy(event -> {
                assertThat(event.orderId()).isEqualTo("ORD-6");
                assertThat(event.sku()).isEqualTo("SKU-1");
                assertThat(event.quantity()).isEqualTo(1);
            });
    }
}
```

**What this test proves:** `orders` published the event with the right payload. **What it does NOT prove:** that `notifications`'s listener handled it, an email was sent, or a message broker received it.

If a `notifications` test lacks `OrderPlacedListener`, check the test's module, mode, profiles, listener annotations, and registration conditions. If the listener is present yet doesn't execute, inspect transaction completion, async executors, event publication infrastructure, and assertion timing—not just module boundaries.

## 15. Inspect Actual Beans Instead of Guessing

Once the context starts, inspect beans by type:

```java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mockingDetails;

@ApplicationModuleTest
class OrdersBeanInspectionTest {

    @Autowired
    ApplicationContext context;

    @MockitoBean
    StockAvailability stock;

    @Test
    void usesTestDoubleAtInventoryBoundary() {
        String[] beanNames =
            context.getBeanNamesForType(StockAvailability.class);

        assertThat(beanNames).hasSize(1);
        assertThat(mockingDetails(
            context.getBean(StockAvailability.class)).isMock())
            .isTrue();
    }
}
```

This assumes no other `StockAvailability` bean was added by custom configuration; if the bean count differs, check bean names and registration sources before changing the assertion.

To trace where a bean came from, use `ConfigurableApplicationContext` and `BeanDefinition`:

```java
// Illustrative snippet inside a @Test method with context injected.
ConfigurableApplicationContext configurable =
    (ConfigurableApplicationContext) context;

for (String name :
        context.getBeanNamesForType(StockAvailability.class)) {
    var definition = configurable
        .getBeanFactory()
        .getBeanDefinition(name);

    System.out.println(
        name + ": " + definition.getResourceDescription());
}
```

Import `org.springframework.context.ConfigurableApplicationContext` when using this snippet. `getResourceDescription()` may omit details for beans created via factories, proxies, or registrars; inspect bean definitions, test annotations, profiles, and configuration sources alongside it. Avoid dumping all beans or secrets in CI logs.

**Limitation of this technique:** if bootstrap fails, `@Test` methods cannot run to inspect the context. In that case, read the root stack trace, startup logs, Spring Boot Conditions Evaluation Report, and module bootstrap info first.

## 16. Commonly Confused Failures

| Symptom | Definitely due to module boundary? | Check and resolve |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` for another module's API in `STANDALONE` | Highly likely | Mock/fake the API or pick integration mode |
| `UnsatisfiedDependencyException` where dependency is `DataSource` | No | JDBC/Boot auto-configuration, properties, and test DB |
| `NoUniqueBeanDefinitionException` when importing a fake while loading dependent module | Not a missing bean | Remove duplicate, use qualifier/primary, or keep one collaborator |
| Implementation has `@Profile("integration")` yet profile is inactive | Not solely boundary | `@ActiveProfiles` or registration conditions |
| Bean declared with `@Bean` in an un-imported configuration | Not solely boundary | Bring the right configuration into the context |
| Bean exists yet throws `BeanCreationException` due to network/SQL | No | Configure infrastructure or isolate logic test |
| Out-of-module listener doesn't run even though event published | Likely expected scope | Separate event-publication test from listener-handling test |
| `@SpringBootTest` passes while `@ApplicationModuleTest` fails | Possible | Check module scope and actual dependencies |
| Tests pass yet `ApplicationModules.verify()` fails | Not a wiring error | Fix illegal code dependency relationships |
| First run prints long error, later tests report failure threshold | Not a new error | Find first context load failure; check cache keys |

A single failure can have **multiple simultaneous causes**. For instance, `orders` references `inventory`'s valid API, yet the implementation selected under `DIRECT_DEPENDENCIES` fails to instantiate due to a missing database. Address each layer independently without dismissing module boundaries.

### “Quick Fixes” to Avoid

- Converting every module test into `@SpringBootTest` just to pull in all beans.
- Switching every test to `ALL_DEPENDENCIES` without an integration goal.
- Importing a production configuration with application-wide component scanning to silence errors.
- Moving another module's implementation into the target module's package.
- Mocking the business service of the very module you want to test.
- Enabling global bean overriding to hide type/name collisions.
- Using `@DirtiesContext` to fix missing dependencies; that annotation only controls context caching/lifecycle.
- Skipping `ApplicationModules.verify()` because “runtime tests are green.”

These shortcuts can turn local tests green while crippling regression detection.

## 17. Decision Tree When Facing a Missing Bean Error

```mermaid
flowchart TD
    A["Module test missing bean"] --> B{"What is the missing bean?"}
    B -->|Another module's API| C{"Test goal?"}
    C -->|Target module logic| D["STANDALONE + mock/fake API"]
    C -->|Real collaboration| E["DIRECT_DEPENDENCIES or ALL_DEPENDENCIES"]
    B -->|Bean in target module| F["Check stereotypes, scan, profile, and conditions"]
    B -->|Infrastructure bean| G["Check auto-configuration, properties, driver/container"]
    E --> H["Provision real infrastructure and fixtures"]
    D --> I["Assert module behavior"]
    F --> I
    G --> I
    H --> I
    I --> J["Run ApplicationModules.verify() separately"]
```

This tree is solely a **guide for where to investigate first**. It cannot replace reading stack traces, the actual module model, and project configuration conditions.

## 18. Verification in CI: One Dependency Error, Multiple Responsibilities

A strong quality gate for `SPRING_MODULITH_VERIFICATION_TESTING` protects all of these simultaneously:

1. **Architectural validity:** `ApplicationModules.of(ShopApplication.class).verify()` catches inverted dependencies or internal module access.
2. **Target module independence:** `@ApplicationModuleTest` in `STANDALONE` with mocked/faked external APIs keeps internal module logic real.
3. **Cross-module collaboration correctness:** integration tests use real beans in appropriate modes without mocking the adapters under test.
4. **Event correctness:** source module tests verify event publication; target/integration tests verify real listeners.
5. **Data correctness:** JPA/SQL tests use real repositories, schemas/fixtures, and matching test databases.
6. **Reproducibility:** explicit test profiles and properties; bounded Testcontainers lifecycles, cleanup, and timeouts; no live production infrastructure calls.

A change that causes `OrderPlacementService` to depend on `inventory.internal.DatabaseStockAvailability` must be blocked by the architecture gate even if special test configuration lets module tests boot. A change whose `@Profile` drops a production bean must be caught by bootstrap/integration tests. No single test group replaces the others.

### Pull Request Review Checklist

- [ ] `@ApplicationModuleTest` class resides in the right target module.
- [ ] `BootstrapMode` is chosen intentionally and matches the test objective.
- [ ] Every external collaborator is clearly identifiable as a mock, fake, or real bean.
- [ ] Referenced APIs live in public packages / named interfaces, never another module's internals.
- [ ] Tests contain business assertions rather than merely proving context startup.
- [ ] Data/event/integration tests keep real adapters where required.
- [ ] Neither `@Import` nor broad `@ComponentScan` is used to mask scope errors.
- [ ] CI runs `ApplicationModules.verify()` independently of runtime tests.

## 19. Practice Exercise

Suppose a project has these modules:

- `orders` contains `OrderPlacementService` and `OrderPolicy`.
- `inventory` publishes `StockAvailability` and has `DatabaseStockAvailability` in `inventory.internal`.
- `notifications` holds the listener for `OrderPlaced`.
- A test in `com.example.shop.orders` uses default `@ApplicationModuleTest`.

Choose a sound solution for each case:

| Scenario | Recommended action |
| --- | --- |
| Only testing the “out of stock” branch | Keep `STANDALONE`, mock `StockAvailability` returning `false`, assert exception |
| Sharing a simulated catalog/stock across multiple tests | Use a fake via `@TestConfiguration`; reset state if mutable |
| Using real JPA-backed inventory | Bootstrap dependent module and prepare DB/schema/fixtures |
| Implementation selected yet excluded by `@Profile` | Check active profiles and properties, not just mode |
| Two `StockAvailability` beans exist after loading real dependency | Check duplicate-type fake/adapter, bean names, and injection selection |
| Verifying `OrderPlaced` is published accurately | `PublishedEvents` on the source module |
| Verifying `notifications` handles the event | Test with the real listener and outcome assertions |
| Preventing access to `inventory.internal` | Run `ApplicationModules.verify()` |

## 20. Self-Check Questions

1. Why can `@ApplicationModuleTest` in `STANDALONE` lack `StockAvailability` even though its implementation class exists in source code?
2. Does `NoSuchBeanDefinitionException` always prove an architecturally forbidden module dependency?
3. Does a `@MockitoBean StockAvailability` in an `orders` test mean the real `inventory` module was bootstrapped?
4. When should you use `DIRECT_DEPENDENCIES` instead of a mock?
5. Why is `@Import`-ing a production configuration with broad component scanning risky?
6. Is a missing `DataSource` bean definitely caused by the boundary between `orders` and `inventory`?
7. If `OrderPolicy` in `orders.internal` is not created, which causes should you check?
8. Why is `@ActiveProfiles("integration")` insufficient to load the `inventory` module when mode stays `STANDALONE`?
9. When does mocking `StockJpaRepository` strip an integration test of its value?
10. What does `PublishedEvents` prove, and what does it NOT prove about `notifications`'s listener?
11. If `@SpringBootTest` passes while `@ApplicationModuleTest` fails, should you immediately convert all tests to `@SpringBootTest`?
12. Which check catches `orders` directly importing an internal class of `inventory` even when runtime tests provide a fake?
13. When a stack trace shows `BeanCreationException` on `JpaCatalogLookup`, what should your next question be?
14. If a context fails once and subsequent tests report context failure threshold, which attempt contains the root failure?

**Suggested answers:** (1) `STANDALONE` selects only business beans of the target module; (2) no, it may just be wiring for a valid dependency; (3) no, the mock is provided by the test; (4) when verifying the real implementation of a direct dependency; (5) it can pull in extra infrastructure, duplicate beans, and side effects; (6) no, that is typically a JDBC/auto-configuration issue; (7) stereotypes/scanning, profiles, conditions, module configuration, and bean dependencies; (8) profiles do not change `BootstrapMode`; (9) when the primary goal is testing real SQL/mappings/repositories; (10) that the event was published with the right payload, not that the listener handled it; (11) no, diagnose boundaries and test intent; (12) `ApplicationModules.verify()`; (13) the adapter was already selected—inspect which JPA dependency/infrastructure caused bean instantiation to fail; (14) the stack trace of the first context load attempt.

## 21. Summary: Three Questions Before Fixing Any Error

When a bean does not appear in `@ApplicationModuleTest`, answer in this exact order:

1. **Where does the bean belong?** Target module, another module, Spring infrastructure, or test configuration?
2. **What is the test trying to prove?** Isolated module logic, wiring with real dependencies, SQL/JPA, or event/messaging flows?
3. **How should the bean be supplied?** A small mock/fake, `@Import` of a targeted test configuration, an appropriate `BootstrapMode`, or real integration infrastructure?

**Takeaway:** missing-bean errors due to module boundaries usually reflect **the intentional isolation of `@ApplicationModuleTest`**, not automatically an architectural flaw. Use mocks/fakes when testing the target module; widen bootstrapping and prepare infrastructure when testing real collaboration. Always run `ApplicationModules.verify()` alongside runtime tests to enforce inter-module dependency rules—something a successfully booting Spring `ApplicationContext` cannot replace.
