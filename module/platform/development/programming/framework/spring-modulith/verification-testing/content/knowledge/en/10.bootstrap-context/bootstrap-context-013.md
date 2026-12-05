# Keeping the Context Small While Preserving the Behavior Under Test

## 1. Goal: “Small” Must Go Hand in Hand with “Right”

An `@ApplicationModuleTest` in Spring Modulith does not need to start every module of the application. That is a major advantage: when testing the `orders` module, you can isolate it from `inventory`'s real adapter, HTTP connections, message brokers, or unrelated modules. Yet a context with few beans is **not automatically a good test**.

Consider three ways to test an order-placement rule:

- **Too broad:** start the entire application, PostgreSQL, Kafka, and every listener just to check “quantity must be greater than 0.”
- **Too narrow:** mock `OrderPlacementService` itself and assert the stubbed return value. The test runs fast yet never executes the order-placement rule.
- **Just right:** keep `OrderPlacementService` and `OrderPolicy` real, replace only the external inventory API with a mock/fake, and assert both business outcomes and published events.

The third option illustrates the **minimum sufficient context** principle: use the smallest set of beans and infrastructure that **still executes the full behavioral path your assertions intend to prove**.

In the `SPRING_MODULITH_VERIFICATION_TESTING` learning module, the broader goal is verifying architectural boundaries with `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest` for events, data, and integration, and combining those tests into a CI quality gate preventing invalid dependencies and regressions.

**Desired outcome:** choose test boundaries based on behavior, spot over-optimization that strips tests of value, and organize complementary test levels instead of forcing everything into one context.

## 2. Three Questions to Answer Before Choosing a Context

Before adding annotations, answer:

1. **Which behavior must run for real?** For example: quantity validation, price calculation, order acceptance decision, publishing `OrderPlaced`, database writes, or message sending.
2. **Which collaborators merely supply inputs?** For example: another module's inventory API, system clock, HTTP payment provider, or SMTP gateway.
3. **Which output proves the requirement?** Return values, exceptions, database state, domain events, HTTP responses, or messages consumed by a subscriber.

If the answer is “order-placement rules,” keep the beans containing those rules real. If the answer is “SQL queries on PostgreSQL,” keep the repository, database, and mappings real. If the answer is “HTTP mapping,” actually traverse the web layer. If the answer is “Kafka producer sends messages,” mocking `KafkaTemplate` is not enough.

| Goal | What must run for real | What can be replaced | What you must NOT conclude |
| --- | --- | --- | --- |
| Testing `orders` rules | Domain policy and application service | Out-of-module inventory API | Inventory SQL is correct |
| Testing events from `orders` | Service and event publisher | External gateways outside the use case | Another module's listener ran |
| Testing `orders` REST API | Controller, binding/serialization, and selected logic | Out-of-module APIs, sometimes service if testing web slice only | Real HTTP sockets work |
| Testing `orders` JPA | Repository, entity, transactions, and test database | Unrelated external APIs | Brokers or listeners ran |
| Testing a Kafka adapter | Producer/serializer with test broker at integration level | Unrelated business modules | Entire module architecture is valid |
| Checking architectural boundaries | `ApplicationModules` model and code dependencies | No Spring Boot context bootstrap needed | Every runtime bean starts cleanly |

**Shrinking a context is a scoping decision, never a substitute for assertions.**

## 3. Three Scopes That Are Commonly Confused

In a modulith application, separate:

- **Module boundary:** which module a class belongs to and which modules are permitted to depend on another module's public API.
- **Module test bootstrap scope:** `@ApplicationModuleTest` selects the target module plus dependencies according to `BootstrapMode`.
- **Spring bean/runtime scope:** beans actually present from component scanning, `@Bean`, auto-configuration, mock overrides, or test configuration.

```mermaid
flowchart TB
    A["Testing requirement"] --> B{"Which behavior must be proved?"}
    B -->|orders rules| C["orders module: STANDALONE"]
    B -->|Real inventory collaboration| D["orders module + dependencies"]
    B -->|Real JPA| E["Repository + test database"]
    B -->|Real web / messaging| F["Adapter + matching infrastructure"]
    C --> G["Mock/fake out-of-module API"]
    D --> H["Run real dependent beans"]
    E --> I["Assert reads/writes and transactions"]
    F --> J["Assert HTTP or broker"]
    G --> K["Business and event assertions"]
    H --> K
```

`BootstrapMode.STANDALONE` does not mean Spring lacks a `DataSource`, `ApplicationEventPublisher`, or `ObjectMapper`. Those infrastructure beans can be created by Spring Framework/Boot. Conversely, having `InventoryAvailability` on the classpath does not mean `inventory`'s business implementation is registered in the test context.

**Practical caveat:** even in `STANDALONE`, a module housing a JPA repository, controller, and listener directly in its packages can produce a heavier context than a module containing only pure services. Mode names alone do not dictate bean counts or startup time.

## 4. Sample Architecture: Modular E-Commerce Shop

Suppose the `com.example.shop` application includes:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── OrderPlacementService.java
│   ├── OrderPlaced.java
│   └── internal/
│       └── OrderPolicy.java
├── inventory/
│   ├── InventoryAvailability.java       // public API
│   └── internal/
│       └── JdbcInventoryAvailability.java
└── notifications/
    └── OrderPlacedListener.java

src/test/java/com/example/shop/orders/
└── OrdersBehaviorModuleTest.java
```

With common default module detection, `orders`, `inventory`, and `notifications` are application modules; `orders.internal` belongs to `orders` itself. A class inside an `internal` package **can still be a real bean owned by its module**. “Internal” is an inter-module access boundary, not an instruction excluding components from the context.

```mermaid
flowchart LR
    subgraph ORD["orders module"]
        S["OrderPlacementService"]
        P["OrderPolicy · real"]
        E["OrderPlaced"]
        S --> P
        S -.-> E
    end
    subgraph INV["inventory module"]
        I["InventoryAvailability API"]
        J["JdbcInventoryAvailability"]
        J --> I
    end
    subgraph NOT["notifications module"]
        L["OrderPlacedListener"]
    end
    S -->|contract| I
    E -.->|event in full app| L
    T["STANDALONE test"] --> S
    M["Mock InventoryAvailability"] --> S
```

In `STANDALONE`, we want `OrderPlacementService` and `OrderPolicy` to run for real, replacing only `inventory`'s `InventoryAvailability` implementation. Publishing the event does not require out-of-module listeners to be present.

### 4.1. API Belonging to the External Module

```java
// src/main/java/com/example/shop/inventory/InventoryAvailability.java
package com.example.shop.inventory;

public interface InventoryAvailability {
    boolean isAvailable(String sku, int quantity);
}
```

This interface is `inventory`'s API in the sample layout. The interface itself **does not become a Spring bean** merely by being imported in Java; the context needs a real implementation, mock, or fake registered.

### 4.2. Internal Policy That Must Stay Real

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
        if (quantity <= 0 || quantity > 10) {
            throw new IllegalArgumentException(
                "Quantity must be between 1 and 10");
        }
    }
}
```

`OrderPolicy` is part of `orders`'s business responsibility. Mocking this bean blinds the test to regressions such as changing the limit `10` to `0` or dropping the blank-SKU check.

### 4.3. Event Owned by the Source Module

```java
// src/main/java/com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

public record OrderPlaced(
    String orderId, String sku, int quantity) {
}
```

The event record is a Java payload, not necessarily a Spring singleton bean.

### 4.4. Application Service in the Target Module

```java
// src/main/java/com/example/shop/orders/OrderPlacementService.java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryAvailability;
import com.example.shop.orders.internal.OrderPolicy;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacementService {

    private final OrderPolicy policy;
    private final InventoryAvailability inventory;
    private final ApplicationEventPublisher events;

    public OrderPlacementService(
            OrderPolicy policy,
            InventoryAvailability inventory,
            ApplicationEventPublisher events) {
        this.policy = policy;
        this.inventory = inventory;
        this.events = events;
    }

    public String place(
            String orderId, String sku, int quantity) {

        policy.validate(sku, quantity);

        if (!inventory.isAvailable(sku, quantity)) {
            throw new IllegalStateException(
                "Insufficient stock: " + sku);
        }

        events.publishEvent(new OrderPlaced(
            orderId, sku, quantity));

        return "PLACED:" + orderId;
    }
}
```

Here, the subject under test is **`OrderPlacementService` together with `OrderPolicy`**, not `inventory`'s JDBC implementation. We can trim external dependencies while preserving the required behavioral path.

## 5. Minimum Meaningful Test: Real Service, Real Policy, Mocked Boundary

With Spring Framework 6.2+ and compatible Spring Boot/Spring Modulith libraries:

```java
// src/test/java/com/example/shop/orders/OrdersBehaviorModuleTest.java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@ApplicationModuleTest // Default STANDALONE
class OrdersBehaviorModuleTest {

    @Autowired
    OrderPlacementService orders;

    @MockitoBean
    InventoryAvailability inventory;

    @Test
    void acceptsValidOrderAndPublishesEvent(
            PublishedEvents events) {

        given(inventory.isAvailable("SKU-1", 2))
            .willReturn(true);

        String result = orders.place(
            "ORD-1", "SKU-1", 2);

        assertThat(result).isEqualTo("PLACED:ORD-1");
        assertThat(events.ofType(OrderPlaced.class))
            .anySatisfy(event -> {
                assertThat(event.orderId())
                    .isEqualTo("ORD-1");
                assertThat(event.sku())
                    .isEqualTo("SKU-1");
                assertThat(event.quantity())
                    .isEqualTo(2);
            });

        verify(inventory).isAvailable("SKU-1", 2);
    }

    @Test
    void rejectsInvalidQuantityBeforeCheckingInventory() {

        assertThatThrownBy(() ->
            orders.place("ORD-2", "SKU-1", 0))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("Quantity");

        verifyNoInteractions(inventory);
    }

    @Test
    void rejectsUnavailableProductWithoutPublishing(
            PublishedEvents events) {

        given(inventory.isAvailable("SKU-X", 3))
            .willReturn(false);

        assertThatThrownBy(() ->
            orders.place("ORD-3", "SKU-X", 3))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("SKU-X");

        assertThat(events.ofType(OrderPlaced.class))
            .isEmpty();
    }
}
```

**Why is this context both small and valuable?**

1. `@ApplicationModuleTest` in `STANDALONE` selects the `orders` business module.
2. `OrderPlacementService` and `OrderPolicy` beans are real production code.
3. `@MockitoBean InventoryAvailability` supplies a test bean for `inventory`'s API without needing the real JDBC adapter.
4. Spring's `ApplicationEventPublisher` continues to publish events.
5. `PublishedEvents` lets the test assert published events without booting `notifications`'s listener bean.
6. Tests verify return values/exceptions **and** event flows instead of merely checking that Spring instantiates beans.

`@MockitoBean` belongs to Spring Test's bean-override mechanism (Spring Framework 6.2+). On older Spring Boot projects, use the version-compatible `@MockBean`. Never use plain Mockito `@Mock` if you expect it to register automatically as a bean injected into Spring-managed services.

### 5.1. What This Test Intentionally Does NOT Prove

- That `JdbcInventoryAvailability` actually queries stock accurately.
- That the database has valid schemas and data.
- That `notifications.OrderPlacedListener` handled the event.
- That an external message broker or email provider received a message.
- That all relationships between application modules obey architectural rules.

Those questions belong to other verification layers. Never label the test suite above an “end-to-end integration test.”

### 5.2. Why Business Assertions Matter

A test containing only `verify(inventory).isAvailable(...)` can pass even while the service returns the wrong value or emits an event with the wrong payload. Place assertions where **business contracts** live: return values, exceptions, state, events, or responses; add `verify(...)` when calling the collaborator correctly is also a requirement.

## 6. Smaller Can Mean More Broken: Three Anti-Patterns

### Anti-Pattern A — Mocking the Very Subject Under Test

```java
@ApplicationModuleTest
class TooSmallOrderTest {

    @MockitoBean
    OrderPlacementService orders;

    @Test
    void appearsToPass() {
        given(orders.place("ORD-1", "SKU-1", 2))
            .willReturn("PLACED:ORD-1");

        assertThat(
            orders.place("ORD-1", "SKU-1", 2))
            .isEqualTo("PLACED:ORD-1");
    }
}
```

This snippet illustrates an anti-pattern, omitting imports. It tests Mockito returning a stubbed value; the real `OrderPlacementService` and `OrderPolicy` never execute. Though super fast, it provides virtually zero protection for business behavior.

### Anti-Pattern B — Mocking `ApplicationEventPublisher` When Testing Events

If you mock the event publisher and only verify `publishEvent(...)` was called, you prove the service invoked a method on a mock. That differs from using `PublishedEvents` to observe a real event published through Spring's event mechanism.

Mocking the publisher can be useful in a pure interaction unit test, yet it is not equivalent to a module test verifying event publication.

### Anti-Pattern C — Mocking the Repository When Testing SQL Queries

If a test needs to verify JPA mappings, transactions, constraints, or queries, replacing `OrderJpaRepository` with a Mockito mock prevents the persistence adapter from executing. That may be a **valid module behavior test**, yet it is no longer a **database integration test**.

**Principle:** never shrink a context by replacing the very component inside the verification requirement.

## 7. Mock vs. Fake: Choose by Behavior Type

A fake is a lightweight implementation of the same contract, often fitting multiple scenarios with stable data.

Example creating an `InventoryAvailability` fake directly inside the module test:

```java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrdersWithFakeInventoryTest {

    @Autowired
    OrderPlacementService orders;

    @Test
    void acceptsKnownSku() {
        assertThat(orders.place("ORD-4", "SKU-1", 2))
            .isEqualTo("PLACED:ORD-4");
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class FakeInventoryConfiguration {

        @Bean
        InventoryAvailability inventoryAvailability() {
            return (sku, quantity) ->
                "SKU-1".equals(sku) && quantity <= 5;
        }
    }
}
```

Spring Boot Test typically recognizes `static nested @TestConfiguration` to add beans to the test class context. If placed as a top-level class in `src/test/java` for sharing, import it explicitly with `@Import(...)`.

| Criterion | Mockito mock | In-memory fake |
| --- | --- | --- |
| Controlling a single response | `given(...).willReturn(...)` is very convenient | Must populate data/behavior |
| Checking arguments and call counts | Direct `verify(...)` | Needs custom observation API if truly required |
| Simulating consistent behavior across many calls | Possible, though repetitive stubs hurt readability | Usually a natural fit |
| Cross-test state hazard | Mocks are typically reset by Spring Test per default policy | Mutable fakes can leak state if not reset |
| Testing the production implementation | No | Also no |
| Complexity | Low for single scenarios | Can be lower across many scenarios |

Either way, keep **the real `orders` logic**. A fake being simpler than a production adapter does not mean the fake proves the production adapter is right.

## 8. Knowing When to Pick a Wider `BootstrapMode`

Three primary modes:

| Mode | Selected application module scope | Appropriate use |
| --- | --- | --- |
| `STANDALONE` | Target module | Internal behavior with out-of-module APIs mocked/faked |
| `DIRECT_DEPENDENCIES` | Target module plus directly dependent modules | Testing wiring/collaboration with real implementations of immediate dependencies |
| `ALL_DEPENDENCIES` | Target module and direct/transitive dependencies | Multi-tier collaboration flows that must run for real |

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithRealInventoryTest {
    // Add setup and assertions testing real collaboration.
}
```

In this sample layout, if `orders` directly depends on `inventory`'s API, `DIRECT_DEPENDENCIES` can include `inventory` as well. However, it **does not automatically create databases, HTTP servers, or message brokers** required by the dependent module's adapters.

**Never use a wider mode merely to clear `UnsatisfiedDependencyException`.** Better to read why the bean is missing, confirm it belongs to an external module, and decide between a mock/fake and real integration based on what needs proving.

Notably, a `notifications` module listening for `OrderPlaced` may **depend on `orders`**, not the reverse. Thus `ALL_DEPENDENCIES` on `orders` does not load `notifications` if it is not in the dependency set selected by the mode.

## 9. “Small” Is Not Just Module Count: In-Module Beans Have a Cost Too

Suppose `orders` is no longer simple and contains:

```text
orders/
├── OrderPlacementService.java
├── internal/OrderPolicy.java
├── web/OrderRestController.java
├── persistence/OrderJpaRepository.java
├── persistence/OrderRow.java
└── messaging/OrderKafkaPublisher.java
```

All of these components sit **inside the `orders` module itself**. A `STANDALONE` module test does not automatically drop the target module's controller, repository, or messaging adapter just because a test case doesn't call them.

Which beans get registered still depends on stereotypes, JPA repository scanning, profiles, properties, and auto-configurations. Adding a mock `InventoryAvailability` does not guarantee databases or Kafka vanish: they may be required by other beans Spring creates inside the same module.

### Context Breadth Diagnostic Table

| Part making context heavy | Question to ask | Targeted resolution |
| --- | --- | --- |
| `orders`'s JPA repository | Does the current test need real SQL? | Split behavior and persistence tests; scope collaborator replacement properly; check auto-configurations |
| REST controller / Security | Is HTTP mapping under test? | Use a module web test or appropriate MVC slice |
| Kafka producer / listener | Is a real broker needed? | Gate via profile/property or mock port at boundary for logic tests |
| Scheduled job | Does this test need the job running? | Conditionally gate job activation; avoid unrelated side effects |
| HTTP client | Are real requests/responses under test? | Fake/mock client port for logic; stub HTTP server for adapter integration |
| Out-of-module event listener | Is the listener in the selected dependency set? | Test event publication at source; test listener separately in receiver module |

Separating **areas of responsibility under test** does not mean splitting extra application modules solely to shrink bean counts. Where architecture warrants modules or technical sub-packages, clean structure can make narrower tests easier; still, module boundaries should reflect business responsibilities first.

## 10. Proactively Controlling Adapter Registration Conditions

You can control whether production adapters create beans using Spring conditions explicitly designed into the project.

For instance, an adapter making external HTTP calls only activates when its feature flag is enabled:

```java
package com.example.shop.orders.integration;

import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Bean;

@Configuration(proxyBeanMethods = false)
class ExternalSyncConfiguration {

    @Bean
    @ConditionalOnProperty(
        prefix = "orders.external-sync",
        name = "enabled",
        havingValue = "true")
    ExternalSyncClient externalSyncClient() {
        return new ExternalSyncClient();
    }
}
```

`ExternalSyncClient` is an illustrative type, not required by the `OrderPlacementService` example above. If the property mismatches, the `@Bean` method skips registering the client. Yet **a bean requiring `ExternalSyncClient` via constructor can still fail with a missing dependency**; disabling an adapter is not a complete cure for all bootstrap errors.

A module test can specify:

```java
@ApplicationModuleTest
@TestPropertySource(properties = {
    "orders.external-sync.enabled=false"
})
class OrdersWithoutExternalSyncTest {
}
```

This is an abbreviated test configuration needing test methods and module dependencies. Projects should define clear defaults for production and tests to avoid unintentionally disabling critical features.

**Never use `@Profile("test")` to silently strip out every adapter just to turn tests green.** If a test needs to prove an adapter works, conditions that make it disappear leave the test missing the very code it should exercise.

## 11. `@TestConfiguration` and `@Import`: Add Little, Add Right

Some test helper beans do not belong to business modules: fixed `Clock` instances, fake HTTP gateways, or simple serializers. `@TestConfiguration` is the right tool to register them.

Example of a reusable time configuration:

```java
package com.example.shop.testsupport;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
public class FixedClockTestConfiguration {

    @Bean
    Clock fixedClock() {
        return Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC);
    }
}
```

In a test with a bean actually needing `Clock`:

```java
@ApplicationModuleTest
@Import(FixedClockTestConfiguration.class)
class OrdersWithFixedClockTest {
    // Add tests matching the service that uses Clock.
}
```

`@Import` can bring configuration into the test context even when its source resides outside the target module package. Yet it does not change module API access rights in production code.

**Avoid importing a production configuration with an application-wide `@ComponentScan`** just to “have enough beans”: doing so can pull in databases, listeners, HTTP clients, schedulers, or duplicate-type beans, destroying intentional isolation.

If both a fake and a production implementation of an API appear, inspect bean names, qualifiers/`@Primary`, or override mechanisms. Enabling `spring.main.allow-bean-definition-overriding=true` across all tests typically just hides configuration conflicts.

## 12. Database Testing: Keep Real Repositories When SQL Is the Requirement

An order-rule test does not necessarily need PostgreSQL. Yet if the requirement is:

> “`OrderRow` persists matching the schema, and `findById` reads back accurate details after flush.”

Then mocking the repository eliminates the exact path under test. Design a dedicated test for persistence.

### 12.1. Illustrative Entity and Repository in `orders`

```java
// src/main/java/com/example/shop/orders/persistence/OrderRow.java
package com.example.shop.orders.persistence;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class OrderRow {

    @Id
    private String id;

    private String sku;
    private int quantity;

    protected OrderRow() {
    }

    public OrderRow(String id, String sku, int quantity) {
        this.id = id;
        this.sku = sku;
        this.quantity = quantity;
    }

    public String getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }
}
```

```java
// src/main/java/com/example/shop/orders/persistence/OrderJpaRepository.java
package com.example.shop.orders.persistence;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderJpaRepository
        extends JpaRepository<OrderRow, String> {
}
```

`@Entity` does not turn `OrderRow` into a singleton Spring bean. Spring Data creates repository proxies when repository registration and JPA infrastructure match.

### 12.2. Integration Test with a Real Database

```java
// src/test/java/com/example/shop/orders/OrdersPersistenceTest.java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryAvailability;
import com.example.shop.orders.persistence.OrderJpaRepository;
import com.example.shop.orders.persistence.OrderRow;
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.transaction.annotation.Transactional;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@ApplicationModuleTest
@Transactional
class OrdersPersistenceTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @MockitoBean
    InventoryAvailability inventory;

    @Autowired
    OrderJpaRepository repository;

    @Autowired
    EntityManager entityManager;

    @Test
    void persistsAndReadsAnOrderRow() {
        repository.saveAndFlush(
            new OrderRow("ORD-DB-1", "SKU-DB", 4));

        entityManager.clear();

        OrderRow restored = repository
            .findById("ORD-DB-1").orElseThrow();

        assertThat(restored.getSku()).isEqualTo("SKU-DB");
        assertThat(restored.getQuantity()).isEqualTo(4);
    }
}
```

**Prerequisites for this example:** Spring Data JPA, PostgreSQL driver, Testcontainers, and Docker are compatibly configured; entities/repositories are detected; and the `orders` table exists via migrations or test-environment schema setup. This code does not generate schemas itself.

Why is `@MockitoBean InventoryAvailability` still present in the database test? Because Spring also instantiates `OrderPlacementService` inside `orders`, which requires the interface from `inventory`. The mock merely **satisfies an out-of-scope dependency**; `OrderJpaRepository`, JPA, and PostgreSQL remain real, matching the persistence test goal.

`@Transactional` on tests normally rolls back changes participating in the Spring Test-managed transaction. Yet `REQUIRES_NEW` transactions, async work, or external side effects do not automatically roll back with the test method. Maintain matching fixture/cleanup strategies.

**Never conclude this test verifies the full order-placement use case:** it only tests persistence write/read for the shown entity. To verify the real service saves orders, production service code must invoke the repository and the test must exercise that path.

## 13. Use Test Slices for Their Intended Purpose—Never Misuse Them to Replace Module Tests

`@DataJpaTest` is a fitting test slice when needing only entities, repositories, and JPA infrastructure; `@WebMvcTest` targets MVC controllers and selected web components. They can produce smaller contexts than module tests when the goal sits strictly inside that adapter.

| Annotation | Use when | Does NOT replace |
| --- | --- | --- |
| `@ApplicationModuleTest` | Testing a module executing use cases with real business beans | Verifying external out-of-JVM integrations on its own |
| `@DataJpaTest` | Testing entity mappings and repository queries | Verifying the full module and architectural dependencies |
| `@WebMvcTest` | Testing routing, binding, validation, JSON, and web security | Proving real module services work when mocked |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` | Networked HTTP/integration through a live server | Verifying module architectural rules |
| Mockito unit test | Testing pure algorithms without Spring | Proving wiring or Spring behavior |

Avoid piling bootstrap annotations with conflicting purposes onto one class. **Pick one test tier per clear responsibility**, and combine test groups for complete coverage.

## 14. Web Layer: Keep the HTTP Path When HTTP Is What You Need to Prove

If `orders` includes a REST controller, a `STANDALONE` module test can pair with `@AutoConfigureMockMvc` in Spring MVC apps.

Example:

```java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@ApplicationModuleTest
@AutoConfigureMockMvc
class OrdersWebModuleTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    InventoryAvailability inventory;

    @Test
    void acceptsValidHttpRequest() throws Exception {
        given(inventory.isAvailable("SKU-1", 2))
            .willReturn(true);

        mvc.perform(post("/orders")
            .contentType("application/json")
            .content("""
                {"orderId":"ORD-HTTP-1","sku":"SKU-1","quantity":2}
                """))
            .andExpect(status().isCreated());
    }
}
```

This example assumes the application already has a `@RestController` in `orders` with a `POST /orders` endpoint, request DTO, and matching `201 Created` policy. It is a **directional web-adapter test example**—incomplete without your project's real controller, response body assertions, and validation checks.

`MockMvc` dispatches requests through the in-JVM MVC infrastructure without **opening a real HTTP port**. With Spring Security active, filter chains/CSRF may return `401` or `403`; use contract-compliant test authentication and CSRF rather than disabling all security just to achieve the expected status.

If the goal is purely order rules, omit `@AutoConfigureMockMvc`. Yet if the goal is checking HTTP mapping, bypassing the controller to call the service directly makes the test **too small for the requirement**.

## 15. Event Testing: Don't Confuse “Published” with “Handled”

In the `OrderPlacementService` example, a `PublishedEvents` test suffices to prove `OrderPlaced` is published from `orders` with the right payload.

Yet the event may be consumed by `notifications.OrderPlacedListener` in another module. Under `STANDALONE` for `orders`, listeners from external modules do not appear automatically simply because an event is published.

Split goals:

| Goal | Context/objects to keep real | Appropriate assertion |
| --- | --- | --- |
| `orders` publishes `OrderPlaced` | `OrderPlacementService`, `ApplicationEventPublisher` | `PublishedEvents` contains the expected event |
| `notifications` receives and handles event | Real listener in selected context | Notification state/port reflects event |
| Event publication persisted durably | Real registry/persistence backend if required | Matching publication record/transaction |
| Message externalized to broker | Externalization adapter and test broker | Message observed by broker/consumer |

For `@ApplicationModuleListener` or async/transactional listeners, assertions must await completion with bounded conditions—such as Spring Modulith Test's `Scenario` utility matching your version. Hardcoded `Thread.sleep(...)` makes tests flaky.

Forcing `notifications`'s listener into an `orders` test just to see listener calls can turn a small behavior test into an unintended integration test. Better to maintain **dedicated listener tests** plus risk-selected cross-module integration tests.

## 16. Messaging: Mock Business Ports, Verify Brokers in Separate Tests

Suppose `orders` talks to a Kafka or RabbitMQ adapter. When checking only whether a notification should be created, a port interface like `OrderNotificationPort` and a mock/fake suffice.

Conversely, if the goal is “the Kafka producer sends messages to the right topic/key and the consumer reads them,” test the adapter, serializer, and a real or controlled test broker.

| Test style | Needs broker? | Proves |
| --- | --- | --- |
| Module behavior with `@MockitoBean OrderNotificationPort` | No | Service calls the right port and builds the right payload |
| Adapter test with mocked `KafkaTemplate` | No | Adapter code selects topic/key/payload on producer calls |
| Integration test with Kafka Testcontainers | Yes | Producer/broker/consumer interact over real infrastructure in test env |

If a `@KafkaListener` sits in the target module and is registered by component/auto-configuration, it may pull in container factories or broker connections even when the current test case doesn't call it. Define listener activation conditions, test profiles, and required infrastructure explicitly instead of stripping out all messaging arbitrarily.

**Warning:** disabling auto-configuration or listeners fits only tests that do not verify listeners. An integration test passing while its listener was disabled signals a missing critical assertion.

## 17. Removing What Isn't Needed: Profiles, Properties, and Auto-Configuration

To constrain the context, Spring provides mechanisms with distinct responsibilities:

| Mechanism | Suitable for controlling | Cannot do by itself |
| --- | --- | --- |
| `@ActiveProfiles` | Beans/configurations marked `@Profile` | Does not change `BootstrapMode` |
| `@TestPropertySource` | Property values used by bean conditions | Does not exclude a business module |
| `@TestConfiguration` | Adding test-support fakes/beans | Does not delete all production adapters of the same type |
| `@MockitoBean` | Mocking/overriding a collaborator in Spring context | Does not turn a real repository into a database integration test |
| `spring.autoconfigure.exclude` | Excluding a candidate Boot auto-configuration | Does not remove manually registered application beans |
| `@ApplicationModuleTest(mode = ...)` | Set of bootstrapped application modules | Does not provision a database/broker |

Example disabling JDBC auto-configuration in a **pure behavior test**:

```java
@ApplicationModuleTest
@TestPropertySource(properties = {
    "spring.autoconfigure.exclude=" +
        "org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration"
})
class OrdersPureBehaviorTest {
    // Add mocks/fakes and concrete assertions.
}
```

This is a **conditional** choice: safe only when the context genuinely needs no `DataSource` and no required dependent auto-configuration. If `orders` holds a real `JpaRepository` needing an entity manager, excluding it breaks test startup. Revisit bean layering or supply a test database rather than excluding more and more configurations until the context “barely starts.”

**Never put exclude properties in application-wide config** just because one small test skips JDBC; that can break production or other integration tests.

## 18. Reviewing Actual Beans: Small by Evidence, Not Guesswork

Inject `ApplicationContext` to inspect critical beans:

```java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mockingDetails;

@ApplicationModuleTest
class OrdersContextFootprintTest {

    @Autowired
    ApplicationContext context;

    @MockitoBean
    InventoryAvailability inventory;

    @Test
    void keepsCoreBehaviorRealAndExternalPortMocked() {
        assertThat(context.getBeanNamesForType(
            OrderPlacementService.class)).hasSize(1);

        assertThat(context.getBeanNamesForType(
            com.example.shop.orders.internal.OrderPolicy.class))
            .hasSize(1);

        assertThat(mockingDetails(
            context.getBean(InventoryAvailability.class))
                .isMock()).isTrue();
    }
}
```

These assertions guard key **core-component invariants**: service and policy exist; the external port is mocked. However, they do not prove databases/brokers are absent or that module architecture is valid.

To trace a bean's origin, use `ConfigurableApplicationContext`/`BeanDefinition`; for Spring Boot auto-configurations, inspect the Conditions Evaluation Report. Avoid asserting “total bean count must equal 123”: infrastructure bean counts shift across Spring Boot upgrades even while module behavior remains sound.

### Distinguishing “Small” from “Fast Startup”

A context with few beans can still be slow due to migrations, connection timeouts, or classpath scanning. A context with many simple singleton beans can boot faster. Measure:

- First context bootstrap duration.
- Individual test-case runtime.
- Number of distinct contexts created.
- Context cache hit/miss ratio.
- Database/broker container startup and migration counts.
- Flaky failures when running the full suite versus isolated tests.

The goal is **correct, stable, and fast enough**, not minimizing bean count at any cost.

## 19. Context Caching: Avoid Optimizations That Introduce Order Dependencies

Spring TestContext caches `ApplicationContext` instances across compatible configurations. Two `@ApplicationModuleTest` classes sharing the module, mode, profiles, property sources, and bean overrides can reuse a context. This saves bootstrap time while retaining singletons and their mutable state.

For example, a fake inventory holding a `Set<String>` can retain SKUs from an earlier test. Without resetting, running a test alone versus running the full suite can diverge.

Guidelines:

1. For Mockito mocks, stub within each test; Spring Test usually resets mocks per default policy, yet never rely on stubbing from an earlier method.
2. For mutable fakes, reset explicitly in `@BeforeEach` or use immutable data.
3. For databases, use isolated fixtures and matching rollbacks/cleanup; context caching does not wipe external data.
4. For async events, await completion before ending the test.
5. For Testcontainers, keep containers alive while cached contexts still reference their JDBC/broker URLs.
6. Use `@DirtiesContext` only when the context genuinely cannot be reused safely, not to cure every dirty-data issue.

Cache optimization only pays off when preserving independence. **Never turn behavior tests into an order-dependent chain just to boost cache hits.**

## 20. Architectural Boundaries Still Need Their Own Quality Gate

An `orders` test mocking `InventoryAvailability` can pass even if `orders` production code directly imports a class in `inventory.internal`. Spring can boot a context with test-supplied beans without making the code dependency legitimate.

Verify with Spring Modulith:

```java
// src/test/java/com/example/shop/ModuleArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void dependenciesFollowModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` evaluates the application module model and dependency rules without needing a full Spring Boot `ApplicationContext`. Consequently, it is typically fast and independent of databases or brokers.

A small module test should pair with **architecture verification**:

- Verify `orders` uses only `inventory`'s API per module model rules.
- Verify no circular dependencies or cross-package/named-interface violations exist.
- Verify `orders` use cases with mocked/faked out-of-module APIs.
- Verify `inventory`'s real implementation in `inventory` module tests or integration tests.
- Verify event publication and listener handling at separate levels.

Never use `ApplicationModules.verify()` as a substitute for behavioral testing, and never use passing module tests as a substitute for `verify()`.

## 21. “Minimum Sufficient” Matrix for a CI Quality Gate

Example risk-layered pipeline:

| Verification tier | Tests run | Required infrastructure | Primary catches |
| --- | --- | --- | --- |
| **Architecture** | `ApplicationModules.verify()` | No Spring Boot context needed | Inverted dependencies, module boundary breaches |
| **Core behavior** | `@ApplicationModuleTest(STANDALONE)` | Mocked/faked external APIs | Business bugs, missing required beans |
| **Event publication** | Module test + `PublishedEvents` | Event publisher in context | Missing or malformed event payloads |
| **Web contract** | `MockMvc` or MVC slice | Selected MVC/security setup | Bad HTTP status, binding, JSON, validation |
| **Persistence** | JPA tests + Testcontainers | Database/schema/transactions | Mapping, query, or transaction bugs |
| **Messaging/consumer** | Broker integration tests | Test Kafka/RabbitMQ | Wrong topic, serialization, message handling |
| **Selected end-to-end** | Critical cross-module flows | Test infra for that path | Multi-adapter wiring and integration regressions |

Run tiers according to risk and cost. For example, architecture and core behavior can run on every pull request; key integration tests must still run in an appropriate quality gate rather than disappearing simply because they take longer.

### Rule for Expanding Scope When Failures Occur

When behavior tests pass yet integration tests fail, **do not automatically convert every behavior test into an integration test**. Locate the gap:

1. Did the mock/fake contract diverge from the collaborator's real response?
2. Does a specific adapter need an additional assertion?
3. Is there a transaction/event timing mismatch?
4. Did profiles/auto-configurations make production beans differ from test beans?
5. Is there a module dependency violation that `ApplicationModules.verify()` should block?

One failed integration test should lead to adding **one** targeted adapter test, not bloating every context.

## 22. Practice Exercise: Shrinking an Overly Broad Test

Suppose an existing test looks like:

```java
@SpringBootTest
class OrderServiceIntegrationEverythingTest {

    @Autowired
    OrderPlacementService orders;

    @Test
    void rejectsNegativeQuantity() {
        assertThatThrownBy(() ->
            orders.place("ORD-1", "SKU-1", -1))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
```

This is an abbreviated example, omitting imports. The project uses PostgreSQL, Kafka, and several external clients. The test only checks negative quantities.

**Task:** convert it into a smaller module behavior test without bypassing business logic.

Solution steps:

1. Place the test in `com.example.shop.orders`.
2. Use default `@ApplicationModuleTest` (`STANDALONE`).
3. Keep `OrderPlacementService` and `OrderPolicy` real.
4. Provide `@MockitoBean InventoryAvailability` for the out-of-module collaborator if the service needs it at bootstrap.
5. Assert `IllegalArgumentException` on negative quantities.
6. Use `verifyNoInteractions(inventory)` to prove validation stops before making external calls.
7. Skip starting PostgreSQL/Kafka if no registered component in the context still requires them.
8. Keep a separate DB/Kafka integration test for behaviors that genuinely require infrastructure.
9. Run `ApplicationModules.verify()` to enforce module boundaries.

**Key insight:** if `orders` itself still contains a repository or producer created by Spring, replacing `@SpringBootTest` with `@ApplicationModuleTest` alone may **not be enough** to shed all infrastructure. Inspect which beans drive startup, check configuration conditions, and split tests appropriately.

## 23. Decision Tree: What to Keep, What to Replace?

```mermaid
flowchart TD
    A["Start from business requirement"] --> B{"What does the assertion prove?"}
    B -->|Internal rule| C["Keep real service + policy"]
    B -->|Query/transaction| D["Keep real repository + DB"]
    B -->|HTTP mapping| E["Keep controller + MVC"]
    B -->|Broker delivery| F["Keep real adapter + broker"]
    C --> G{"Has out-of-module dependency?"}
    G -->|Yes, out of target scope| H["Mock/fake contract"]
    G -->|Must run real implementation| I["Expand BootstrapMode"]
    H --> J["Assert business/events"]
    I --> K["Add required infrastructure/fixtures"]
    D --> K
    F --> K
    E --> L["Assert status/JSON/security"]
    J --> V["ApplicationModules.verify() in a separate test"]
    K --> V
    L --> V
```

If the subject under verification is a rule, take the **real service + real policy + boundary mock** path. If SQL/HTTP/broker behavior is needed, never disable the very adapter you need to observe. The essence of modular testing is sizing boundaries by responsibility, not merely optimizing runtime.

## 24. Diagnosing When a Test Remains Too Heavy or Misses Its Intent

| Symptom | Common issue | Resolution |
| --- | --- | --- |
| `STANDALONE` still requires `DataSource` | Repository/adapter inside the module itself is instantiated | Review JPA scope and test goal; split persistence tests or configure adapters deliberately |
| `NoSuchBeanDefinitionException` for external API | Implementation out of scope | Mock/fake the exact API or pick real integration mode |
| Test passes yet skips main logic | Mocked the service/policy under test | Keep real beans and add business assertions |
| Event test passes yet listener never runs | Listener in another module or async incomplete | Separate publishing from handling; test listener separately |
| Integration test never hits SQL | Repository was mocked | Use real repository and test database |
| Inventory mock called after validation fails | Rule or execution order changed | Assert `verifyNoInteractions` alongside exception |
| Kafka adapter opens connections in behavior test | Messaging beans/conditions still active | Check profiles/properties/auto-config; test port instead of adapter where appropriate |
| Context boots repeatedly | Differing profiles/mocks/properties/configs | Inspect TestContext cache; standardize configs where intentional |
| Passes alone yet fails in full suite | Mutable fake singleton, DB/broker data, or async leak | Reset/fixtures/cleanup; verify parallel execution safety |
| CI green while module dependencies violate rules | Missing architecture gate | Run `ApplicationModules.verify()` |
| Test only asserts “context loads” | Proves no business behavior | Add use-case assertions |

## 25. Self-Check Questions

1. Why is a 20-bean context not necessarily “better” than a 100-bean context?
2. When testing `orders`'s quantity rules, why shouldn't you mock `OrderPolicy`?
3. Does `@ApplicationModuleTest` in `STANDALONE` automatically disable a JPA repository inside `orders` itself?
4. With `@MockitoBean InventoryAvailability`, have you tested `inventory`'s real JDBC adapter?
5. Why is `PublishedEvents` suitable for confirming `orders` published an event without loading `notifications`'s listener?
6. To prove a listener sent a notification, what must run for real and what assertions are needed?
7. When the goal is PostgreSQL SQL mapping, should you use a mocked repository or a database test?
8. Do `@DataJpaTest` and `@WebMvcTest` replace `ApplicationModules.verify()`?
9. When is `DIRECT_DEPENDENCIES` a better choice than `STANDALONE`?
10. Why does disabling `DataSourceAutoConfiguration` not necessarily eliminate database-related startup errors?
11. If a test has a mutable singleton fake, does the Spring context cache automatically wipe the fake between every method?
12. Can a `MockMvc` test verify TLS, reverse proxies, or a real server port?
13. If a `@KafkaListener` is active in the context while the test needs no broker, which conditions should you review?
14. Why is checking `verify(inventory).isAvailable(...)` alone insufficient to protect order-placement logic?
15. To reduce CI runtime, should you drop critical integration tests or organize tiers with distinct goals?

**Suggested answers:** (1) size does not guarantee the right behavior ran; (2) mocking skips the very rule under test; (3) no, adapters owned by the module can still be registered; (4) no; (5) it verifies published events right inside the source module's context; (6) real listener/port or adapter as targeted, asserting post-completion processing outcomes; (7) database test with real repository; (8) no; (9) when verifying real collaborators in direct dependent modules; (10) manual beans or other JPA components may still need infrastructure; (11) no, reset explicitly; (12) no, `MockMvc` runs in-JVM; (13) listener/producer profiles, properties, and auto-configuration; (14) return values/exceptions/events remain unasserted; (15) layer tests by cost and risk while retaining essential checks.

## 26. Checklist for Designing a Small Yet Sufficient Context

- [ ] Identified **one concrete behavior** the test must prove.
- [ ] Beans holding that behavior **execute for real**, never mocked out of habit.
- [ ] `@ApplicationModuleTest` lives in the target module package; `BootstrapMode` has a clear justification.
- [ ] Out-of-module collaborators are mocked/faked when acting purely as response sources.
- [ ] Repositories, controllers, listeners, or brokers are kept real whenever they are part of the requirement.
- [ ] Assertions check business outcomes, exceptions, events, HTTP responses, data, or messages as appropriate.
- [ ] No application-wide scanning production configuration imported just to fix missing beans.
- [ ] Profiles, properties, and test configurations do not silently disable an adapter under test.
- [ ] Strategies exist for resetting fakes, database fixtures, async completion, and Testcontainers lifecycles.
- [ ] Inspected the actual context and measured runtime/stability if optimizing performance.
- [ ] `ApplicationModules.verify()` runs in CI to block invalid dependencies independently of runtime tests.
- [ ] Critical integration tests remain present even when module behavior tests run fast.

**Takeaway:** a good context is not the one with the fewest beans, but **the smallest context that still executes the behavior under verification for real**. In Spring Modulith, start with `@ApplicationModuleTest` on the right module and `STANDALONE` where appropriate, replace out-of-scope collaborators deliberately with mocks/fakes, and expand to database/web/messaging only when assertions demand it. Combine `ApplicationModules.verify()` with behavioral and integration tests so CI stays lean while protecting both architecture and functionality.
