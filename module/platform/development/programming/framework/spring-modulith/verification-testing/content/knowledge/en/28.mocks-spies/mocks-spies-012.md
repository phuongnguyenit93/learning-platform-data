# Never Use Mocks to Mask Bootstrap Failures

## 1. A Context That Boots After Adding a Mock Is Not Necessarily the Right Context

Suppose `@ApplicationModuleTest` fails to start:

~~~text
UnsatisfiedDependencyException: Error creating bean 'orderService'
  NoSuchBeanDefinitionException:
    No qualifying bean of type '...catalog.api.StockAvailability'
~~~

A developer adds:

~~~java
@MockitoBean StockAvailability stock;
~~~

and the test turns green. There are **two very different interpretations**:

- **Proper isolation:** `orders` is running in `STANDALONE`, and `StockAvailability` is a **public API** of the `catalog` module intentionally excluded from the test context. The mock lets you test `orders` independently; a separate test must verify real `catalog` and integration wiring.
- **Masking a real failure:** the bean ought to exist in the context under verification, yet its implementation was not scanned, `@ConditionalOnProperty` failed, qualifiers are wrong, configuration is missing, or a dependency is broken. `@MockitoBean` fabricates a bean and silences that signal.

The difference lies in **the test's bootstrap objective**, not whether a Mockito annotation happens to make the `ApplicationContext` start.

This lesson belongs to the **Mocks and Spies** chapter in the **SPRING_MODULITH_VERIFICATION_TESTING** course: verifying architectural boundaries with `ApplicationModules` and module dependency rules; practicing `@ApplicationModuleTest`, event, database, and integration testing; and combining CI quality gates to prevent invalid dependencies and regressions. The direct focus here is **never using mocks to mask bootstrap failures** — not revisiting basic Mockito stubbing.

**Decision rule:** Add a mock only when you can complete the following sentence accurately:

> "In this test, bean **X** belonging to boundary **Y** is intentionally not bootstrapped; I am replacing **only X's public contract** to verify behavior **Z**, while another test verifies that X's real bean exists and wires properly."

If you cannot identify Y, Z, and the companion control test, **leave the bootstrap failure visible** and diagnose the root cause before mocking.

### Evidence Levels to Separate

| Passing test | What you can conclude | What you CANNOT conclude yet |
| --- | --- | --- |
| `@ApplicationModuleTest(STANDALONE)` + mock cross-module public API | Internal module behavior under mock-supplied inputs | That the external module implementation bean exists/wires properly at runtime |
| `@ApplicationModuleTest(DIRECT_DEPENDENCIES)` **without mocking** the tested public API | Direct dependency beans load and corresponding wiring works | That the entire application, brokers, or external providers are healthy |
| `@SpringBootTest` **without mocking** the collaborator under verification | Full Spring context bootstrap and autowiring work under the test profile | That all production profile conditions/external infrastructure are verified |
| `ApplicationModules.verify()` | Dependencies and public module boundaries are valid per Modulith | That runtime beans exist or DB/transactions/events execute properly |

The first thing to know is **which context you are asking to bootstrap**.

## 2. Classifying Errors: Intentional Missing Beans vs. Real Configuration Failures

Spring Modulith provides three bootstrap modes for module tests:

| Mode | Loaded modules | Which missing beans can be valid? |
| --- | --- | --- |
| `STANDALONE` (default) | Only the module under test | Public collaborators of **other modules**, when those modules are intentionally excluded |
| `DIRECT_DEPENDENCIES` | Current module and modules it depends on **directly** | Beans from modules outside the loaded scope |
| `ALL_DEPENDENCIES` | Current module and its transitive dependency tree | Beans outside the loaded dependency tree |

Modes govern **bootstrap scope**; they do not fix the code dependency graph. If `orders` calls an internal class of `catalog`, mocking that class does not make the dependency valid.

### Diagnostic Decision Tree

~~~mermaid
flowchart TD
    F["ApplicationContext bootstrap fails"] --> R["Read deepest root cause"]
    R --> Q{"Is it really NoSuchBeanDefinitionException?"}
    Q -->|"No"| O["Fix real cause: DB, config, qualifier, migration, bean creation..."]
    Q -->|"Yes"| M{"Which module owns the bean?"}
    M -->|"External module, excluded by STANDALONE"| P{"Is it a valid public contract?"}
    P -->|"Yes"| A["Mock boundary in isolated module test"]
    P -->|"No"| V["Fix module boundary; verify architecture"]
    M -->|"Module under test / required infrastructure"| B["Fix bean/config/scan; DO NOT mock to patch"]
    A --> I["Add non-mocked wiring test"]
    B --> I
~~~

An `UnsatisfiedDependencyException` at the top of a stack trace merely states Spring **could not create a bean**. Underlying causes include `NoSuchBeanDefinitionException`, `NoUniqueBeanDefinitionException`, nested bean creation failures, unreachable datasources, missing configuration properties, or failed migrations. Seeing the word "dependency" and slapping on `@MockitoBean` can treat the wrong disease.

### Root-Cause Classes to Keep Distinct

| Symptom | Likely error source | Should you add a mock? |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` for `catalog.api.StockAvailability` in `orders` running `STANDALONE` | `catalog` module was excluded from bootstrap **by design** | Can mock the **public boundary** for isolation |
| `NoSuchBeanDefinitionException` for `orders.internal.OrderRepository` | Repository/entity scan, JPA starter, or config is wrong | **No** if the test needs real JPA |
| `NoUniqueBeanDefinitionException` | Multiple candidates, missing qualifier/`@Primary` | Fix bean selection; mocks can hide ambiguity |
| `BeanCreationException` wrapping a DB error | Invalid datasource/schema/migration/SQL | Fix test infrastructure; mocking repositories does not verify DB |
| `ConfigurationPropertiesBindException` or validation failure | Missing/wrong-typed property or wrong profile | Fix profile/fixture/config; do not fake config beans |
| `NoSuchBeanDefinitionException` for gateway in a full-context wiring test | Broken auto-configuration, component scan, or `@Conditional` | **No**; missing real beans must be visible |
| Test uses `@MockitoBean` on the SUT itself | Real service never runs | Invalid for claiming module behavior/wiring was verified |

**Note:** A real runtime error may appear only under a specific `@Profile` or property. An `@SpringBootTest` running under a `test` profile does not automatically prove the `production` profile boots identically. Wiring tests need config/profiles representative of the protected contract.

## 3. Running Example: orders Depends on catalog via a Public API

We use a Spring Boot app with root package `com.example.shop` and two application modules `orders` and `catalog`:

~~~text
com.example.shop
├── ShopApplication.java
├── catalog
│   ├── api
│   │   ├── StockAvailability.java
│   │   └── package-info.java
│   └── internal
│       ├── DatabaseStockAvailability.java
│       ├── StockEntity.java
│       └── StockRepository.java
└── orders
    ├── OrderService.java
    ├── OutOfStockException.java
    ├── package-info.java
    ├── events
    │   ├── OrderPlaced.java
    │   └── package-info.java
    └── internal
        ├── OrderEntity.java
        └── OrderRepository.java
~~~

### Intentional Contract Between Modules

File `catalog/api/StockAvailability.java`:

~~~java
package com.example.shop.catalog.api;

import java.util.UUID;

public interface StockAvailability {
    boolean isAvailable(UUID skuId, int quantity);
}
~~~

File `catalog/api/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.catalog.api;
~~~

File `orders/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "catalog :: api")
package com.example.shop.orders;
~~~

The `orders` module may use only the public API `catalog :: api`; it must not call `catalog.internal.StockRepository`. In `STANDALONE`, the `StockAvailability` implementation bean in `catalog` is **left out of component scanning by the test scope**. That is a potentially valid missing dependency.

### Internal Producer Components to Keep Real

File `orders/internal/OrderEntity.java`:

~~~java
package com.example.shop.orders.internal;

import jakarta.persistence.*;
import java.util.UUID;

@Entity
@Table(name = "shop_orders")
public class OrderEntity {
    @Id private UUID id;
    @Column(name = "sku_id", nullable = false)
    private UUID skuId;
    @Column(nullable = false)
    private int quantity;

    protected OrderEntity() {}
    public OrderEntity(UUID id, UUID skuId, int quantity) {
        this.id = id;
        this.skuId = skuId;
        this.quantity = quantity;
    }
    public UUID getId() { return id; }
    public UUID getSkuId() { return skuId; }
    public int getQuantity() { return quantity; }
}
~~~

File `orders/internal/OrderRepository.java`:

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {}
~~~

File `orders/events/OrderPlaced.java`:

~~~java
package com.example.shop.orders.events;

import java.util.UUID;

public record OrderPlaced(
        UUID orderId, UUID skuId, int quantity) {}
~~~

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

File `orders/OutOfStockException.java`:

~~~java
package com.example.shop.orders;

public class OutOfStockException extends RuntimeException {
    public OutOfStockException() {
        super("Not enough stock");
    }
}
~~~

File `orders/OrderService.java`:

~~~java
package com.example.shop.orders;

import com.example.shop.catalog.api.StockAvailability;
import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderEntity;
import com.example.shop.orders.internal.OrderRepository;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.Objects;
import java.util.UUID;

@Service
public class OrderService {

    private final StockAvailability stock;
    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    public OrderService(StockAvailability stock,
                        OrderRepository orders,
                        ApplicationEventPublisher publisher) {
        this.stock = stock;
        this.orders = orders;
        this.publisher = publisher;
    }

    @Transactional
    public void place(UUID orderId, UUID skuId, int quantity) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(skuId, "skuId");
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be positive");
        }
        if (!stock.isAvailable(skuId, quantity)) {
            throw new OutOfStockException();
        }
        orders.save(new OrderEntity(orderId, skuId, quantity));
        publisher.publishEvent(
                new OrderPlaced(orderId, skuId, quantity));
    }
}
~~~

**Business scope note:** `isAvailable` is only a stock query, **not an atomic stock reservation** when concurrent orders buy the same SKU. This example uses it to examine bootstrap and bean boundaries; reservation/concurrency rules require dedicated contracts and integration tests in production systems.

### Real Bean in the catalog Module

File `catalog/internal/StockEntity.java`:

~~~java
package com.example.shop.catalog.internal;

import jakarta.persistence.*;
import java.util.UUID;

@Entity
@Table(name = "catalog_stock")
public class StockEntity {
    @Id private UUID id;
    @Column(nullable = false)
    private int available;

    protected StockEntity() {}
    public UUID getId() { return id; }
    public int getAvailable() { return available; }
}
~~~

File `catalog/internal/StockRepository.java`:

~~~java
package com.example.shop.catalog.internal;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface StockRepository
        extends JpaRepository<StockEntity, UUID> {}
~~~

File `catalog/internal/DatabaseStockAvailability.java`:

~~~java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.api.StockAvailability;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
public class DatabaseStockAvailability
        implements StockAvailability {

    private final StockRepository stocks;

    public DatabaseStockAvailability(StockRepository stocks) {
        this.stocks = stocks;
    }

    @Override
    public boolean isAvailable(UUID skuId, int quantity) {
        if (quantity <= 0) return false;
        return stocks.findById(skuId)
                .map(row -> row.getAvailable() >= quantity)
                .orElse(false);
    }
}
~~~

These three `catalog.internal` classes **must never be imported directly into `orders` services**. They are loaded when running `catalog` tests, `DIRECT_DEPENDENCIES` for `orders`, or the full context. If `@Service` is deleted from `DatabaseStockAvailability`, it moves to the wrong package, or JPA infrastructure is missing, **non-mocked** wiring tests must catch it.

## 4. STANDALONE Tests: When Mocking Is a Valid Isolation Boundary

Place the test class in `com.example.shop.orders` so Spring Modulith identifies the owning module. In `STANDALONE`, Spring loads `OrderService` and `orders`'s repository, **not** `DatabaseStockAvailability` from `catalog`.

The test's objective is **not** proving `catalog` bootstraps; the objective is: when public `StockAvailability` returns **in stock / out of stock**, does `orders` save orders and publish events properly?

~~~java
package com.example.shop.orders;

import com.example.shop.catalog.api.StockAvailability;
import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ApplicationModuleTest
class OrdersIsolatedModuleTests {

    @Autowired OrderService orders;
    @Autowired OrderRepository repository;

    // Right: public dependency from catalog intentionally excluded from bootstrap.
    @MockitoBean StockAvailability stock;

    @Test
    void enoughStockPersistsOrderAndPublishesEvent(
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        UUID skuId = UUID.randomUUID();
        when(stock.isAvailable(skuId, 2)).thenReturn(true);

        orders.place(orderId, skuId, 2);

        verify(stock).isAvailable(skuId, 2);
        assertThat(repository.findById(orderId))
                .get()
                .satisfies(row -> {
                    assertThat(row.getSkuId()).isEqualTo(skuId);
                    assertThat(row.getQuantity()).isEqualTo(2);
                });
        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .singleElement()
                .satisfies(event ->
                        assertThat(event.quantity()).isEqualTo(2));
    }

    @Test
    void missingStockCreatesNoOrderOrEvent(
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        UUID skuId = UUID.randomUUID();
        when(stock.isAvailable(skuId, 2)).thenReturn(false);

        assertThatThrownBy(() ->
                orders.place(orderId, skuId, 2))
                .isInstanceOf(OutOfStockException.class);

        verify(stock).isAvailable(skuId, 2);
        assertThat(repository.existsById(orderId)).isFalse();
        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .isEmpty();
    }
}
~~~

**Exact evidence scope:**

- `OrderService`, JPA `OrderRepository`, and Spring `ApplicationEventPublisher` all execute **for real** inside the module.
- Public `StockAvailability` from the external module is **intentionally provided by Mockito**; the test checks internal outcomes for two known responses.
- `PublishedEvents` confirms only that the event was emitted; it does not prove another module's listener finished.
- The test **does not prove** a valid `DatabaseStockAvailability` bean exists in the full app or that real stock rows exist in `catalog`.

Config note: needs Spring Modulith test starter, Spring Data JPA, transaction manager, and test schema for `shop_orders`. Omit outer `@Transactional` on the test class if you need to prove the service completed committing before read-back queries; Spring Test's default-rollback transaction changes assertion timing and meaning.

### Things That Must Not Enter This Test

~~~java
// Anti-pattern: mocking the orders module's internal repository.
@MockitoBean OrderRepository repository;

// Anti-pattern: mocking the system under test itself.
@MockitoBean OrderService orders;

// Anti-pattern: mocking publisher when expecting real PublishedEvents.
@MockitoBean ApplicationEventPublisher publisher;
~~~

These three declarations are **counterexamples**. They can make a context start by replacing the exact components the test aims to verify: service wiring, JPA persistence, or event publication. Never declare "the module is verified" solely because `verify(mock)` passed.

### Not Every Cross-Module Dependency Should Be Mocked

If `orders` pulls in many dependencies across `catalog`, `customers`, and `pricing` just to set up one case, review the architecture:

- Is the dependency truly synchronous needing an immediate decision? Mock only the public port in isolated tests and ensure the producer's contract is tested separately.
- Only notifying another module after commit? Consider domain events instead of adding synchronous dependencies.
- Multiple public ports from many modules making test bootstrap heavy? That may signal high coupling, not an invitation to pile on endless mocks.

## 5. Non-Mocked Wiring Tests: Mandatory Companion to STANDALONE Tests

The isolated test in Section 4 **can keep passing even if `@Service` is removed from `catalog`'s implementation**. That does not make the isolated test wrong — it merely has a narrow evidence scope. A blind spot opens if the pipeline **runs only isolated tests** and claims the full application wires cleanly.

Create a separate test **without `@MockitoBean StockAvailability`**:

~~~java
package com.example.shop.orders;

import com.example.shop.catalog.api.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mockingDetails;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersCatalogWiringTests {

    @Autowired ApplicationContext context;
    @Autowired OrderService orders;
    @Autowired StockAvailability stock;

    @Test
    void realCatalogImplementationIsPresentAndNotMocked() {
        assertThat(orders).isNotNull();
        assertThat(context.getBeansOfType(
                StockAvailability.class)).hasSize(1);
        assertThat(mockingDetails(stock).isMock()).isFalse();
    }
}
~~~

Here:

1. `DIRECT_DEPENDENCIES` loads `orders` and its declared direct dependency module `catalog`.
2. In our example, `DatabaseStockAvailability` is annotated `@Service`, so it is a real bean.
3. If `@Service` disappears or a bean condition fails, injecting `StockAvailability` fails; **the test must fail**, never "fixed" with a mock.
4. For beans with normal Spring AOP proxies, `mockingDetails(stock).isMock()` typically still returns `false`; if a project uses test-specific spies/overrides, check its own context policy.

**Test prerequisite:** `catalog` needs its JPA repository and matching datasource. If the context fails because migrations lack the `catalog_stock` table, that is an infrastructure bug in the wiring test; **do not add `@MockitoBean StockRepository` to fake a healthy catalog runtime**.

### When to Use ALL_DEPENDENCIES or @SpringBootTest?

| Goal | Suitable test | Should StockAvailability be mocked? |
| --- | --- | --- |
| Verify `orders` module behavior alone under controlled inputs | Default `@ApplicationModuleTest` | **Yes**, when external module's public API is excluded |
| Verify real `orders` ↔ `catalog` wiring | `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)` | **No** |
| Need transitive dependencies of `catalog` | `ALL_DEPENDENCIES` | Do not mock beans along the integration path under test |
| Verify full Spring runtime bean graph under test profile | `@SpringBootTest` smoke with matching infrastructure | Do not mock beans forming the runtime condition under test |

A full-application smoke test:

~~~java
package com.example.shop;

import com.example.shop.catalog.api.StockAvailability;
import com.example.shop.orders.OrderService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class ShopRealWiringSmokeTests {

    @Autowired OrderService orders;
    @Autowired StockAvailability stock;

    @Test
    void bootsWithRealDomainBeans() {
        assertThat(orders).isNotNull();
        assertThat(stock).isNotNull();
    }
}
~~~

If `StockAvailability` loses its implementation under the smoke test's profile, the context refuses to start. That is the **desired signal**, not a test to be "rescued" with `@MockitoBean`.

**Caveat:** A full `@SpringBootTest` still verifies only the **active test context/configuration**. Never infer that production credentials, DNS, TLS, or external brokers are valid just because a local test profile boots. Covering those requires corresponding environment/integration checks.

### Verify Behavior Too, Not Only Bean Presence

A bean existing does not prove its implementation meets every contract. Inside `catalog`, write an `@ApplicationModuleTest` with a **real `StockRepository`**: set up a fixture with `available=3`, assert `isAvailable(skuId, 2)` is `true` and `isAvailable(skuId, 4)` is `false`. That is the producer's contract test. Keep fixtures **in `catalog`'s test package**; never let `orders` module tests import `catalog.internal.StockRepository`.

## 6. @MockitoBean REPLACE_OR_CREATE: The Mechanism Most Likely to Mask Missing Beans

Spring Framework 6.2+ uses the **`REPLACE_OR_CREATE`** strategy by default for `@MockitoBean`. When no matching target bean is found, Spring Test can **create a brand-new mock bean**. That feature is essential for `STANDALONE`, yet it is also why a full-context test can pass when the real implementation is absent.

### Full-Context Mocks Make Wiring Checks Meaningless

~~~java
// ANTI-PATTERN if test name/goal is "real app bootstrap."
@SpringBootTest
class MisleadingApplicationBootstrapTests {

    @MockitoBean StockAvailability stock;
    @Autowired OrderService orders;

    @Test
    void boots() {
        assertThat(orders).isNotNull();
    }
}
~~~

If `DatabaseStockAvailability` is deleted or excluded at runtime by a condition, the mock can be **created in its place**. The test stays green, yet no longer proves the adapter/catalog implementation exists.

This is a **goal-based anti-pattern**. In a full-context test whose explicit goal is isolating an expensive external I/O provider, mocking an outbound gateway can make sense; that test must state "behavior with gateway mocked" and **must never replace real-wiring smoke tests**.

### enforceOverride = true Is a Diagnostic Tool, Not a Recipe for Every Module Test

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@SpringBootTest
class ExistingStockBeanOverrideTests {

    // In a full context, require the target bean to already exist
    // to be replaced, rather than creating a fresh mock.
    @MockitoBean(enforceOverride = true)
    StockAvailability stock;

    @Test
    void usesExplicitlyOverriddenBean() {
        // When context boots, an existing target bean was overridden.
    }
}
~~~

`enforceOverride = true` switches the strategy to **`REPLACE`**: if no matching bean exists to replace, the context **fails** instead of creating a new mock. It is helpful when a test **intentionally mocks a bean that the runtime context must have** (such as an HTTP gateway mocked in a contract test). Still:

- It checks only that the target bean definition exists, **not that the target implementation actually initialized or runs properly**; the bean is swapped before normal post-processors finish.
- The replacement mock is a bare object; if the original bean carried AOP proxies for `@Transactional`, `@Cacheable`, or `@Retryable`, the mock **does not retain that real AOP semantics**.
- When the goal is **real wiring**, the strongest proof remains **not overriding** the bean under verification.
- In **`STANDALONE`**, cross-module `StockAvailability` **has no bean to replace**. Using `enforceOverride=true` there fails by design, which is **not evidence of broken architecture**. In isolated tests, default `REPLACE_OR_CREATE` is right.

### @MockitoSpyBean Cannot Rescue Nonexistent Beans

`@MockitoSpyBean` uses the `WRAP` strategy, requiring **an exact existing bean** to wrap. If bootstrap fails for a missing bean, switching `@MockitoBean` to a spy **does not restore the implementation**. Even when a spy is created, real methods still execute, risking unintended SQL/I/O.

### Bean Names, Qualifiers, and Context Cache Are Also Part of Diagnostics

When multiple beans share a type, Spring uses `@Qualifier`, field name, or bean name to locate the override target. For example:

~~~java
@MockitoBean(name = "primaryStockAvailability",
             enforceOverride = true)
StockAvailability stock;
~~~

Use this snippet only if the production context actually defines a bean named `primaryStockAvailability`; Section 3's example does **not** declare that name. Picking the wrong name without enforcing can create a brand-new mock while the real bean remains untouched — confusing wiring semantics and context caching.

Verify the **exact bean name/type/qualifier** before overriding, and follow consistent field/qualifier conventions across test classes so Spring does not spawn unnecessary cached contexts.

## 7. Never Mock Infrastructure to Make Bootstrap Errors "Disappear"

When a dependency is missing, the quick shortcut is mocking the next bean until the context goes green. In module tests using JPA and events, that can **strip away the entire execution path under verification**.

### Repositories, Transactions, and Entity Scanning

Suppose after mocking `StockAvailability`, the test fails again:

~~~text
NoSuchBeanDefinitionException:
  No qualifying bean of type '...orders.internal.OrderRepository'
~~~

**Do not do this:**

~~~java
@MockitoBean OrderRepository orders;
~~~

If the goal is checking `orders.place()` **writes to the database**, mocking the repository turns the check into `verify(orders).save(...)` — just a Java call. Likely real causes:

- Missing `spring-boot-starter-data-jpa` or appropriate test starters.
- Module test failing to scan `orders.internal.OrderEntity` or the repository.
- Missing datasource/driver/schema; JPA auto-configuration did not activate as expected.
- Repository bean placed in a package/scan location outside bootstrap scope.
- Profiles or test configurations unintentionally altering `@EnableJpaRepositories`/`@EntityScan`.

**Fix:** ensure Spring Data JPA/repositories and test datasources are properly configured, then assert **read-back state** through the real repository. If a pure business-rule test genuinely needs no JPA, make it a clear Spring-less unit test rather than claiming it is a persistence module test.

### Event Publishers and Listeners

Another anti-pattern:

~~~java
@MockitoBean ApplicationEventPublisher publisher;
~~~

If the test intends to use `PublishedEvents`, mocking the publisher destroys the real emission path and shrinks evidence. If another module's listener is absent in `STANDALONE`, that may be **completely intentional**: producer tests do not need listeners to emit events. To confirm an `@ApplicationModuleListener` runs after commit, write receiver/integration tests loading the real listener; **never mock listeners to claim delivery is verified**.

Keep milestones separate:

| Milestone | Must be verified with |
| --- | --- |
| `OrderService` requested publish | Mockito publisher mock fits pure unit tests only |
| Real Spring publisher emitted event | `@ApplicationModuleTest` + `PublishedEvents` |
| Source transaction committed | Real JPA transactions and database read-back |
| `AFTER_COMMIT` listener ran | Real listener, commit/rollback positive-negative controls |
| Event Publication Registry completed | Registry store/targets and dedicated integration tests |
| Broker/HTTP provider received | Adapter/transport integration tests |

**Mocks must never create the illusion that "downstream layers worked"** merely because `publishEvent` or `save` was called.

### AOP/Proxies and Annotations Lose Effect When Beans Are Replaced with Mocks

`OrderService` carries `@Transactional`. If you declare:

~~~java
@MockitoBean OrderService orders;
~~~

the real `OrderService` is replaced by a Mockito mock and executes zero business code; the mock replaces it directly and **is not wrapped by Spring AOP like the original bean**. A test injecting that mock service and running `verify(orders).place(...)` proves neither transactions, persistence, nor events. Similarly, replacing `@Cacheable`/`@Retryable` services with mocks skips real cache/retry advice.

**Be especially alert** with `REPLACE_OR_CREATE`: beyond hiding missing beans, it can **alter the exact runtime semantics** under test. Such tests have value only as unit/orchestration tests when named honestly and never extrapolated beyond their scope.

### ConfigurationProperties and ConditionalOnProperty

Suppose a production variant of `DatabaseStockAvailability` is enabled conditionally:

~~~java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.api.StockAvailability;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Service;
import java.util.UUID;

// Illustrates a configuration variant only; do not register alongside
// the unconditional @Service from Section 3.
@Service
@ConditionalOnProperty(
        prefix = "catalog.stock",
        name = "enabled",
        havingValue = "true")
class ConditionalDatabaseStockAvailability
        implements StockAvailability {

    private final StockRepository stocks;

    ConditionalDatabaseStockAvailability(StockRepository stocks) {
        this.stocks = stocks;
    }

    @Override
    public boolean isAvailable(UUID skuId, int quantity) {
        if (quantity <= 0) return false;
        return stocks.findById(skuId)
                .map(row -> row.getAvailable() >= quantity)
                .orElse(false);
    }
}
~~~

If a `DIRECT_DEPENDENCIES` test fails to configure `catalog.stock.enabled=true`, the bean may be absent **strictly per its condition**. The fix is:

1. Identify the intended profile/properties for the wiring test.
2. If the contract requires the bean under this config, supply the right test property and let the **real implementation** initialize.
3. If the contract requires the bean to be absent when the feature is disabled, test that context/consumer behavior changes **intentionally** (fallback, disabled feature, or controlled startup failure).
4. Never add `@MockitoBean StockAvailability` to the wiring test itself just to make it boot.

Likewise, if `@ConfigurationProperties` fails to bind URLs/credentials/timeouts or fails validation, supply **valid test configuration** and matching assertions; mocking configuration beans hides those validation and runtime wiring bugs.

**Note:** Do not test real production provider credentials in every unit/module test. Use a fake HTTP server and test properties for adapters, while keeping a smoke/contract test **with the real adapter bean** so Spring config binding, bean creation, and transport connection to the fake server are proven.

## 8. Diagnosing Bootstrap with Evidence Instead of Mocking Stack Traces

When a module test fails to bootstrap, follow this procedure and **keep mocks out** while diagnosing:

### Step 1 — Read the Deepest Cause, Not Just the First Line

Separate the exception chains:

~~~text
UnsatisfiedDependencyException
  └─ NoSuchBeanDefinitionException

UnsatisfiedDependencyException
  └─ BeanCreationException
       └─ PSQLException / SQLSyntaxErrorException

UnsatisfiedDependencyException
  └─ NoUniqueBeanDefinitionException

BeanCreationException
  └─ BindException / ConfigurationPropertiesBindException
~~~

No single mock answers all four branches. For DB failures, inspect datasources/schemas/migrations; for multiple beans, inspect `@Qualifier`/`@Primary`; for property errors, inspect profiles and binding/validation; for `NoSuchBean`, check **module scope** before choosing a mock.

### Step 2 — Confirm the Test Lives in the Right Module

`@ApplicationModuleTest` infers the module from the test class's package. Placed in `com.example.shop.orders` or a subpackage, the target is `orders`. Moving the class into `com.example.shop.integration` without considering module discovery can alter or break bootstrap. Never use `@MockitoBean` to "fix" targeting the wrong test module.

### Step 3 — Inspect Which Modules Actually Loaded

In Spring Modulith, raising logging to `DEBUG` for `org.springframework.modulith` shows exactly how the module test scopes component/entity scanning. For example in test config:

~~~properties
logging.level.org.springframework.modulith=DEBUG
~~~

Observe whether `catalog` was bootstrapped. Under `STANDALONE`, `catalog` being absent from the context is **expected**; under `DIRECT_DEPENDENCIES`, a missing `catalog` in the direct dependency graph requires investigation.

### Step 4 — Inspect Condition Reports and Bean Candidates

In Spring Boot, the condition evaluation report distinguishes:

- Which auto-configurations matched or failed to match.
- Which `@ConditionalOnClass`, `@ConditionalOnBean`, `@ConditionalOnMissingBean`, or `@ConditionalOnProperty` excluded a bean.
- Whether a bean definition was overridden or never registered.

Enable Spring Boot's debug report in diagnostics (per test runner) or inspect `ConditionEvaluationReport` in a suitable test setup. **Never treat a bean injected via `@MockitoBean` as proof the real bean's conditions were satisfied.**

### Step 5 — Check Profile Variants and Bean Names

For instance, a real bean has:

~~~java
@Profile("production")
@Component
class ProductionStockAvailability
        implements StockAvailability {
    // ...
}
~~~

If the test runs the `test` profile, `ProductionStockAvailability` may be absent due to profile filtering; that **proves neither presence nor absence of bugs in production**. Select profiles/fixtures matching the gate under verification. When a type has multiple candidates, specify qualifiers/names instead of mocking one candidate blindly.

### Step 6 — After Fixing, Add a Negative Guard Test for That Root Cause

If the bug was "`StockAvailability` vanished from real wiring," keep a **non-mocked** test as in Section 5. If a migration lacked `catalog_stock`, keep a JPA/integration test running the real schema. If `allowedDependencies` was wrong, keep `ApplicationModules.verify()`.

Do not merely tweak configuration to turn a context green once; turn **past failures** into named quality gates with exact assertions so CI catches regressions.

### Step 7 — Never Widen Module Tests Indiscriminately to Cure Missing Beans

Switching from `STANDALONE` to `ALL_DEPENDENCIES` can make a test bootstrap because new beans appear. Yet wider scope can:

- Force a simple business test to depend on databases of many other modules.
- Mask high coupling or unintended dependencies.
- Increase context startup time, slowing the suite.
- Blur internal `orders` bugs with integration bugs.

Maintain **two separate tests with clear goals**: isolated behavior in `STANDALONE` and real wiring in `DIRECT_DEPENDENCIES`/full context. Use `ALL_DEPENDENCIES` only when the test genuinely needs the full dependency tree.

## 9. CI Quality Gates: Proving Both Isolation and Real Wiring

A pipeline containing only `@ApplicationModuleTest` with heavy `@MockitoBean` usage cannot protect **real application startup**. Conversely, full-context smoke tests alone cannot cleanly verify `orders` boundaries and DB/event behavior across business edge cases.

### Goal-Oriented Verification Matrix

| Gate | How it runs | Acceptable mocks | Bugs caught |
| --- | --- | --- | --- |
| **Module architecture** | `ApplicationModules.verify()` | Not applicable | Dependency cycles, internal package imports, bad `allowedDependencies` |
| **`orders` isolated behavior** | `@ApplicationModuleTest(STANDALONE)` + real JPA + `PublishedEvents` | `@MockitoBean StockAvailability` at `catalog` public API | Broken order rules, `orders` persistence/event bugs |
| **`catalog` implementation contract** | `@ApplicationModuleTest` inside `catalog` package | Only out-of-scope outbound dependencies if needed | `DatabaseStockAvailability` misreading stock; repository/JPA bugs |
| **`orders` ↔ `catalog` wiring** | `@ApplicationModuleTest(DIRECT_DEPENDENCIES)` | **Do not mock `StockAvailability`** | Missing implementation beans, bad auto-scan/conditions, broken direct wiring |
| **Full application smoke** | `@SpringBootTest` with representative profile/infra | Do not mock the beans being verified | Autowiring/bean graph errors in full config |
| **Schema/transactions** | JPA/Testcontainers/migration integration | Do not mock repositories/transaction managers | Bad tables/schemas, SQL/constraint/commit/rollback bugs |
| **Event receiver** | Listener/module integration, committing transactions | May mock external I/O ports | Missing listeners or wrong `AFTER_COMMIT` phase |
| **Outbound adapter contract** | Fake HTTP server or provider sandbox | Fake server **outside Spring ports** | Wrong request/response/transport mappings |

### Concrete Architecture Gate

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Valid architecture **does not mean** Spring will definitely instantiate `DatabaseStockAvailability`. `verify()` checks dependency structure and public APIs per Modulith **without bootstrapping a Spring `ApplicationContext`**. That is why architecture gates and wiring gates must run independently.

### Controlled Regression Testing

To evaluate suite protection, imagine mutations and ask **which test must turn red**:

| Mutation | `STANDALONE` with mocked catalog | `DIRECT_DEPENDENCIES`/full without mock | Gate that must fail |
| --- | --- | --- | --- |
| Delete `@Service` on `DatabaseStockAvailability` | **May still pass** | Fails on missing `StockAvailability` | Wiring |
| Set `catalog.stock.enabled=false` when real bean is required | **May still pass** | Fails if bean is unregistered | Wiring/profile |
| Break `@Entity`/`OrderRepository` in `orders` | Fails when real JPA is kept | Usually fails | Module persistence/JPA |
| `OrderService` drops `publisher.publishEvent` | Fails because `PublishedEvents` lacks event | May fail if event assertions exist | Producer event |
| `orders` imports `catalog.internal.StockRepository` | May bootstrap if mock fills missing bean | May bootstrap depending on context | **Architecture** |
| Wiring bug from two `StockAvailability` beans lacking qualifier | Mocked test can alter candidate set and hide bug | Fails with `NoUniqueBeanDefinitionException` | Wiring/qualifier |
| Missing `notifications` listener while `OrderPlaced` emits | Isolated producer may pass | Full smoke may pass if listener is optional | Receiver integration |
| Missing `catalog_stock` migration | `STANDALONE` may not need `catalog` | `DIRECT_DEPENDENCIES` hitting DB can fail | Catalog/JPA/wiring |

A protective test suite does not need every test to fail on every mutation. It needs **at least one suitable gate** to turn red for every meaningful regression. Knowing upfront "which gate must turn red" is the hallmark of intentional mock scoping and test architecture.

### When Should Each Run in CI?

- **Pull requests:** architecture + isolated module tests + fast wiring tests. Strongly keep these mandatory.
- **Integration stage:** production-like migrations/DB, real module dependency graphs, listener phases/registry, and adapter tests.
- **Pre-release/deployment:** smoke tests under representative profiles/envs, external service contracts, secret/config readiness — never reusing mocks to claim real connections work.

Not every test needs to call production providers. **The essential rule is never replacing the real bean with Mockito right at the boundary you claim to verify.**

### Checking Errors Caused by Test Configuration Itself

Sometimes tests inherit `@Import(TestConfiguration.class)`, `@Primary`, `@TestBean`, or `@MockitoBean` from shared base classes or meta-annotations. When a wiring gate passes suspiciously, inspect **inherited test configuration** and context hierarchy:

1. Does a shared base class auto-mock `StockAvailability`?
2. Does a test profile or conditional config swap the real implementation for a fake?
3. Which exact bean was actually injected into the SUT (type, name, and qualifier)?
4. Was that context scoped to `STANDALONE` or did it load `DIRECT_DEPENDENCIES`?
5. Was a *test-only* bean of the same type picked via `@Primary` over the production implementation?

In real-wiring tests, avoid inheriting a "mock all external dependencies" base class, as it neutralizes the exact check you need.

## 10. Exercise: Five Bootstrap Failures, One Right Decision Each

Suppose a team builds a Spring Modulith app with modules `orders`, `catalog`, `payments`, and `notifications`. A pull request breaks `OrdersIntegrationTests` at startup; a developer proposes adding `@MockitoBean` fields until the context goes green.

### Scenario A — Isolated orders Missing Public Stock API

~~~text
@ApplicationModuleTest // STANDALONE
NoSuchBeanDefinitionException: catalog.api.StockAvailability
~~~

**Question:** Should you mock it? Once the test passes, which gate is still missing?

**Answer:** Using `@MockitoBean StockAvailability` is appropriate because it is an external module's public API **intentionally excluded from bootstrap**. Keep `OrderService`, `OrderRepository`, and the publisher real; assert DB/event outcomes. Also maintain separate `catalog` tests and `DIRECT_DEPENDENCIES` or full smoke tests **without mocking stock** to catch runtime implementation/wiring bugs.

### Scenario B — orders Missing Its Own Repository

~~~text
@ApplicationModuleTest
NoSuchBeanDefinitionException: orders.internal.OrderRepository
~~~

**Question:** Is adding `@MockitoBean OrderRepository` the solution?

**Answer:** No, if `orders` module persistence is the goal. Diagnose JPA starters, repository scanning, entity scanning, datasource, or transaction configuration. If the goal is pure business rules needing no DB, rewrite it as an explicit unit test; never pretend a mocked-repository test exercised JPA.

### Scenario C — Full-Context Smoke Missing Payment Gateway

~~~text
@SpringBootTest
NoSuchBeanDefinitionException: payments.api.PaymentGateway
~~~

Developer proposes:

~~~java
@MockitoBean PaymentGateway gateway;
~~~

**Question:** Does the test "application boots with real payment integration" still mean anything?

**Answer:** No. Default `REPLACE_OR_CREATE` can fabricate a mock gateway and hide that the real bean was never registered. Verify profiles, `@ConditionalOnProperty`, component scanning, `@ConfigurationProperties`, and factory beans, then fix configuration. A **separate behavior test** may mock external providers to avoid network calls, yet must never replace the real-wiring smoke test.

### Scenario D — orders Calls catalog's Internal Repository

~~~java
// Inside OrderService in orders: wrong boundary.
import com.example.shop.catalog.internal.StockRepository;
~~~

**Question:** If adding `@MockitoBean StockRepository` lets `STANDALONE` start, is the test valid?

**Answer:** No. The dependency violates public/named interfaces. Switch to `catalog.api.StockAvailability` and run `ApplicationModules.of(ShopApplication.class).verify()`. A green Mockito test does not fix broken architecture.

### Scenario E — Mocking Publisher to "Fix" Missing Listener

~~~text
OrderPlaced appears in orders's PublishedEvents
yet the notifications listener is absent from the STANDALONE context
~~~

**Question:** Should you create a mock `NotificationListener` or mock `ApplicationEventPublisher`?

**Answer:** Unnecessary for testing the producer. `STANDALONE` intentionally omits `notifications`; `PublishedEvents` already observed the real publisher. To prove the receiver runs, write `notifications` module tests or integration tests with real listeners, committing transactions, `Scenario`/Awaitility, and matching side effects. Never mock the publisher as a substitute for delivery verification.

### Decision Checklist Before Adding @MockitoBean

- [ ] Read the **deepest cause**, not only the top-level `UnsatisfiedDependencyException`.
- [ ] Identified whether `@ApplicationModuleTest` uses `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES`.
- [ ] Placed the test class in the right module package without distorting module discovery.
- [ ] Confirmed the missing bean belongs to an **intentionally excluded external module**, not the tested module's own repository/service/infrastructure.
- [ ] Mock target is a permitted **public API or I/O boundary**, not another module's internal class.
- [ ] Can clearly state: "mock X to verify behavior Y"; never name a test "real bootstrap/wiring" when X is mocked.
- [ ] Never use `@MockitoBean` to replace the SUT, JPA repository, transaction manager, or event publisher when they belong to the required evidence.
- [ ] Understand `REPLACE_OR_CREATE` can fabricate nonexistent beans; `enforceOverride=true` applies only when the target bean **must exist** in that context.
- [ ] Never set `enforceOverride=true` for public collaborators absent by design in `STANDALONE`.
- [ ] With multiple candidates, checked bean names/`@Qualifier` and profile/conditional config.
- [ ] Understand `@MockitoSpyBean` requires a real bean and can execute side effects.
- [ ] When failures stem from DB/schema/property binding/auto-config, fix the **real infrastructure** instead of mocking.
- [ ] Have `DIRECT_DEPENDENCIES` or `@SpringBootTest` tests **not mocking** the protected wiring path.
- [ ] Have contract tests on the module providing the public API, not solely consumer-mocked responses.
- [ ] Run `ApplicationModules.verify()` in CI to catch cross-boundary imports and cycles.
- [ ] Have DB read-back and `PublishedEvents` when real persistence and event evidence are needed.
- [ ] Place `AFTER_COMMIT`/registry/broker listener tests at the right integration layer rather than inferring from producer tests.
- [ ] Never widen bootstrap modes or pile on mocks wholesale just to make a context turn green.
- [ ] CI has at least one gate guaranteed to **fail if a collaborator's real implementation disappears**.

**Conclusion:** A bootstrap failure is a **test signal** that must be interpreted before patching. In `@ApplicationModuleTest(STANDALONE)`, a missing cross-module public collaborator can be valid isolation, making a deliberate `@MockitoBean` appropriate. Because default `@MockitoBean` **can create new beans when real ones are absent**, however, it easily masks wiring and configuration bugs if placed in tests meant to bootstrap real implementations. Keep both checks running side by side — **isolated behavior with targeted boundary mocks** and **non-mocked real wiring** — backed by `ApplicationModules.verify()` and JPA/event/receiver tests matched to the evidence you need. A context is trustworthy only when it boots **the exact beans the test committed to verify**, not merely because the log printed "Started."

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): bootstrap modes, module isolation, and public collaborator mocks.
- [Spring Framework — @MockitoBean and @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): `REPLACE_OR_CREATE`, `enforceOverride`, qualifiers, context caching, and AOP.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()`, public/named interfaces, and `allowedDependencies`.
- [Spring Boot — Auto-configuration](https://docs.spring.io/spring-boot/reference/using/auto-configuration.html): conditional configuration and condition evaluation reports.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@SpringBootTest`, test profiles, and integration contexts.
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html): context lifecycle, test configuration, and bean overrides.

> Compatibility note: examples use Spring Framework 6.2+ for `@MockitoBean`, Spring Modulith with `@ApplicationModuleTest`, and Spring Boot/JPA/JUnit 5. Older Spring Boot versions may differ in mock annotations and package imports. Examples assume a working test datasource, migrations/schema, and transaction manager; they have **not yet been compiled or run with Gradle** per STEP_4. Specialist Content QA belongs to a subsequent step outside this authoring task.
