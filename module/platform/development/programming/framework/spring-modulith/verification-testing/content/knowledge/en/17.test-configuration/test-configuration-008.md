# MockBean and the Limits of Mocking in Module Tests

When testing an application module in isolation with Spring Modulith, we frequently encounter a scenario: code in the `orders` module needs to call the `StockAvailability` port of `inventory` and the `PaymentAuthorizer` port of `payments`, yet the test only wants to verify **order placement logic** without booting the inventory database or calling a real payment gateway.

Mocking is a useful solution: Spring Test can supply a Mockito mock as a **Spring bean** so the real `orders` service gets its dependencies injected and runs inside a limited `ApplicationContext`. However, **a test passing when dependencies are mocked does not mean the real collaborating modules work together properly**. Over-mocking can miss wiring bugs, HTTP contract mismatches, database mapping errors, transaction issues, event consumer bugs, and even misunderstandings of architectural boundaries.

This lesson belongs to the **Test configuration** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. We will clarify how `@MockBean` works in older Spring Boot versions, how `@MockitoBean` works in modern Spring Framework, how they pair with `@ApplicationModuleTest`, the limits of mocking, real testing alternatives, and CI quality gates with `ApplicationModules.verify()`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **plain Mockito mocks**, `@MockBean`, `@MockitoBean`, and fake beans via `@TestConfiguration`.
2. Explain why a mock must be **registered in the Spring `ApplicationContext`** for a production bean to inject it.
3. Write an `@ApplicationModuleTest` in `STANDALONE` mode, mock external module ports, and test the real logic of the module under test.
4. Understand the difference between **creating a new mock when no bean exists** and **replacing an actually existing bean**.
5. Avoid bugs from multiple beans of the same type, mismatched qualifiers, mocks defaulting to `false`/`null`, and over-specified Mockito verifications tied to implementation details.
6. Recognize what mocks **cannot verify**: SQL, transactions, HTTP, JSON serialization, listeners, post-commit events, retries, and concurrency.
7. Use `PublishedEvents` and `ApplicationModules.verify()` to verify two distinct kinds of contracts.
8. Design a multi-layered test suite and CI quality gate to prevent regressions during module refactoring.

## 2. Easily Confused Keywords: @Mock, @MockBean, and @MockitoBean

`Mockito` can create plain Java mocks, yet Spring does not automatically know to use those mocks as bean dependencies.

| Tool | Belongs to | Primary effect |
| --- | --- | --- |
| `Mockito.mock(StockAvailability.class)` | Mockito API | Creates a mock object, **does not register a Spring bean** |
| `@Mock` | Mockito/JUnit extension | Creates a mock field for plain tests, **does not replace Spring beans** |
| `@InjectMocks` | Mockito | Instantiates/injects dependencies into the object under test via Mockito, without bootstrapping a Spring context |
| `@MockBean` | Spring Boot 3.x, package `org.springframework.boot.test.mock.mockito` | Adds or replaces a bean with a Mockito mock in the Spring Test context; **legacy** |
| `@MockitoBean` | Spring Framework TestContext 6.2+, package `org.springframework.test.context.bean.override.mockito` | Adds or replaces a bean with a Mockito mock via the new bean override mechanism |
| `@MockitoSpyBean` | Spring Framework TestContext 6.2+ | Wraps an existing bean with a Mockito spy; real code can still execute |
| `@TestConfiguration` + `@Bean` | Spring Boot | Registers test-declared beans/fakes; **does not automatically override** existing beans |

### Why is the lesson titled "MockBean" while the examples use @MockitoBean?

`@MockBean` is a familiar annotation across many Spring Boot 2.x/3.x codebases. Starting in **Spring Boot 3.4**, this API was marked **deprecated, slated for removal in Boot 4.0**, replaced by Spring Framework's `@MockitoBean` and `@MockitoSpyBean`. Therefore, when reading older codebases you must understand `@MockBean`, while when writing tests for modern stacks supporting Spring Framework 6.2+, prefer `@MockitoBean`.

Do not mix imports:

```java
// Older Spring Boot (legacy):
import org.springframework.boot.test.mock.mockito.MockBean;

// Modern Spring Framework:
import org.springframework.test.context.bean.override.mockito.MockitoBean;
```

**Important:** the two annotations do not differ solely in name. They differ in attributes, declaration scope, and bean override mechanics. When upgrading versions, do not blindly find-and-replace names; re-run tests and inspect how candidates are resolved.

## 3. Why Is Plain @Mock Not Enough in Module Tests?

Consider a snippet inside `@ApplicationModuleTest`:

```java
@ApplicationModuleTest
class OrdersModuleTest {

    @Mock
    StockAvailability stock;

    @Autowired
    OrderOperations orders;
}
```

This illustrates a **common misconception**, not a complete test class. `@Mock` (when processed by the Mockito extension) only creates a mock field for the test. It **does not place that field into Spring's bean factory**. If `OrderOperations` needs `StockAvailability` and the test context has no matching bean, Spring may fail with `NoSuchBeanDefinitionException` even though Mockito created the `stock` field.

For Spring module integration tests, choose one of these approaches:

- Use `@MockitoBean` or `@MockBean` (matching your version) to register the mock in the Spring context.
- Use `@TestConfiguration` to create a fake bean, properly `@Import`ed or nested.
- Expand `@ApplicationModuleTest`'s scope to load the module supplying the real implementation.

Conversely, in **pure unit tests** without a Spring context, `@Mock` + `@InjectMocks` or manual constructor injection is completely valid and usually faster.

## 4. Running Model: orders, inventory, payments, notifications

Suppose a retail application has:

```text
src/main/java/
└── com/acme/shop/
    ├── ShopApplication.java
    ├── orders/
    │   ├── OrderId.java
    │   ├── OrderReceipt.java
    │   ├── OrderOperations.java
    │   ├── events/
    │   │   ├── OrderPlaced.java
    │   │   └── package-info.java
    │   └── internal/
    │       └── DefaultOrderOperations.java
    ├── inventory/
    │   ├── StockAvailability.java
    │   └── internal/
    │       └── DatabaseStockAvailability.java
    ├── payments/
    │   ├── PaymentAuthorizer.java
    │   └── internal/
    │       └── HttpPaymentAuthorizer.java
    └── notifications/
        └── internal/
            └── OrderPlacedListener.java

src/test/java/
└── com/acme/shop/
    ├── ArchitectureVerificationTest.java
    └── orders/
        ├── OrdersModuleTest.java
        ├── OrdersLegacyMockBeanTest.java
        └── OrdersWithRealDependenciesTest.java
```

Application class:

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

Under default module detection, the four direct subpackages under `com.acme.shop` are treated as four application modules. `orders` imports two public interfaces from `inventory` and `payments`. `notifications`'s listener references an event from `orders`.

```mermaid
flowchart LR
    O["orders"] -->|"StockAvailability"| I["inventory"]
    O -->|"PaymentAuthorizer"| P["payments"]
    N["notifications"] -->|"OrderPlaced"| O
```

**This is the Java type dependency graph**, not a diagram of which beans are present in a Spring Test context. Mocks only change **how beans are supplied**; they do not change package access rights or production dependency directions.

## 5. Production Contracts to Be Tested

### 5.1. Public API of inventory

```java
// src/main/java/com/acme/shop/inventory/StockAvailability.java
package com.acme.shop.inventory;

public interface StockAvailability {
    boolean available(String sku, int quantity);
}
```

The real database implementation may live at `inventory.internal.DatabaseStockAvailability`. The `orders` module uses only the interface in `inventory`'s **base package**, without importing internal repositories.

### 5.2. Public API of payments

```java
// src/main/java/com/acme/shop/payments/PaymentAuthorizer.java
package com.acme.shop.payments;

public interface PaymentAuthorizer {

    Authorization authorize(String sku, int quantity);

    record Authorization(boolean approved, String reference) {
    }
}
```

`payments.internal.HttpPaymentAuthorizer` may make real HTTP calls and handle JSON, timeouts, and retries. `orders` knows only the `PaymentAuthorizer` contract; that is a convenient boundary to mock when testing order placement logic.

### 5.3. Public API of orders

```java
// src/main/java/com/acme/shop/orders/OrderId.java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderId(UUID value) {
}
```

```java
// src/main/java/com/acme/shop/orders/OrderReceipt.java
package com.acme.shop.orders;

public record OrderReceipt(
        OrderId orderId,
        String authorizationReference
) {
}
```

```java
// src/main/java/com/acme/shop/orders/OrderOperations.java
package com.acme.shop.orders;

public interface OrderOperations {
    OrderReceipt place(String sku, int quantity);
}
```

### 5.4. Event published by orders

```java
// src/main/java/com/acme/shop/orders/events/OrderPlaced.java
package com.acme.shop.orders.events;

import com.acme.shop.orders.OrderId;

public record OrderPlaced(
        OrderId orderId,
        String sku,
        int quantity,
        String authorizationReference
) {
}
```

If `notifications` must import `OrderPlaced`, the `orders` module exposes the event package via a named interface:

```java
// src/main/java/com/acme/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

### 5.5. Real implementation of orders

```java
// src/main/java/com/acme/shop/orders/internal/DefaultOrderOperations.java
package com.acme.shop.orders.internal;

import com.acme.shop.inventory.StockAvailability;
import com.acme.shop.orders.OrderId;
import com.acme.shop.orders.OrderOperations;
import com.acme.shop.orders.OrderReceipt;
import com.acme.shop.orders.events.OrderPlaced;
import com.acme.shop.payments.PaymentAuthorizer;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderOperations implements OrderOperations {

    private final StockAvailability stock;
    private final PaymentAuthorizer payments;
    private final ApplicationEventPublisher events;

    DefaultOrderOperations(
            StockAvailability stock,
            PaymentAuthorizer payments,
            ApplicationEventPublisher events
    ) {
        this.stock = stock;
        this.payments = payments;
        this.events = events;
    }

    @Override
    public OrderReceipt place(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        if (!stock.available(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }

        PaymentAuthorizer.Authorization authorization =
                payments.authorize(sku, quantity);

        if (!authorization.approved()) {
            throw new IllegalStateException("Payment rejected");
        }

        OrderId id = new OrderId(UUID.randomUUID());
        OrderReceipt receipt = new OrderReceipt(
                id, authorization.reference());

        events.publishEvent(new OrderPlaced(
                id, sku, quantity, authorization.reference()));

        return receipt;
    }
}
```

This service is a **real production bean**. It validates input, calls the stock port, requests payment authorization, creates a receipt, and publishes an event. To stay focused on mocking, the example does not yet persist orders to a database or manage distributed transactions; therefore **you must not infer data consistency** from test results on this service.

## 6. Which Beans Does @ApplicationModuleTest Restrict?

Spring Modulith's `@ApplicationModuleTest` bootstraps the Spring Boot context along the boundaries of the module containing the test package.

| Bootstrap mode | Module scope loaded | Meaning for `orders` |
| --- | --- | --- |
| `STANDALONE` (default) | Only the module under test | Has real `DefaultOrderOperations`, without automatically loading `inventory`/`payments` implementations |
| `DIRECT_DEPENDENCIES` | The module under test and its direct dependency modules | Can include real `DatabaseStockAvailability` and `HttpPaymentAuthorizer` |
| `ALL_DEPENDENCIES` | The module under test and its full dependency tree | Broad scope, may require multiple DBs/brokers/external clients |

In `STANDALONE` mode, Spring instantiates `DefaultOrderOperations` and sees its constructor requires two interfaces from external modules. Without beans for those interfaces, the context will fail due to **unsatisfied dependencies**.

```mermaid
flowchart TD
    subgraph PROD["Production code"]
        O["orders service"] --> I["inventory API"]
        O --> P["payments API"]
    end
    subgraph TEST["@ApplicationModuleTest STANDALONE"]
        S["REAL orders service"]
        MI["StockAvailability Mockito mock"]
        MP["PaymentAuthorizer Mockito mock"]
        S --> MI
        S --> MP
    end
```

**Note:** Mockito mocks do not cause the `inventory` or `payments` application modules to be "bootstrapped." Only **mock objects implementing those modules' interfaces** are registered in the test's `ApplicationContext`.

## 7. Complete Test with Modern @MockitoBean

Place the test in `src/test/java/com/acme/shop/orders`:

```java
// src/test/java/com/acme/shop/orders/OrdersModuleTest.java
package com.acme.shop.orders;

import com.acme.shop.inventory.StockAvailability;
import com.acme.shop.orders.events.OrderPlaced;
import com.acme.shop.payments.PaymentAuthorizer;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ApplicationModuleTest
class OrdersModuleTest {

    @Autowired
    OrderOperations orders;

    @MockitoBean
    StockAvailability stock;

    @MockitoBean
    PaymentAuthorizer payments;

    @Test
    void createsOrderAndPublishesEvent(PublishedEvents events) {
        when(stock.available("SKU-1", 2)).thenReturn(true);
        when(payments.authorize("SKU-1", 2))
                .thenReturn(new PaymentAuthorizer.Authorization(
                        true, "PAY-001"));

        OrderReceipt receipt = orders.place("SKU-1", 2);

        assertThat(receipt.orderId()).isNotNull();
        assertThat(receipt.authorizationReference())
                .isEqualTo("PAY-001");
        verify(stock).available("SKU-1", 2);
        verify(payments).authorize("SKU-1", 2);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, receipt.orderId()))
                .hasSize(1);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::authorizationReference, "PAY-001"))
                .hasSize(1);
    }

    @Test
    void rejectsUnavailableStockWithoutCallingPayment(
            PublishedEvents events) {
        when(stock.available("SKU-1", 9)).thenReturn(false);

        assertThrows(IllegalStateException.class,
                () -> orders.place("SKU-1", 9));

        verify(stock).available("SKU-1", 9);
        verifyNoInteractions(payments);
        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }

    @Test
    void rejectsDeclinedPaymentWithoutPublishingOrder(
            PublishedEvents events) {
        when(stock.available("SKU-1", 2)).thenReturn(true);
        when(payments.authorize("SKU-1", 2))
                .thenReturn(new PaymentAuthorizer.Authorization(
                        false, "DECLINED"));

        assertThrows(IllegalStateException.class,
                () -> orders.place("SKU-1", 2));

        verify(payments).authorize("SKU-1", 2);
        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }
}
```

### What does the test actually run?

1. `@ApplicationModuleTest` bootstraps the `orders` module in `STANDALONE`.
2. `@MockitoBean StockAvailability` creates a **Spring mock bean** for the `inventory` module dependency absent from the context.
3. `@MockitoBean PaymentAuthorizer` does the same for the `payments` dependency.
4. Spring injects both mocks into the **real service** `DefaultOrderOperations`.
5. The test configures outcomes via `when(...).thenReturn(...)` and calls `orders.place(...)`.
6. Business assertions verify the receipt, success/failure branches, and outbound port calls.
7. Spring Modulith's `PublishedEvents` confirms the event was **published by producer `orders`**.

**What the test does NOT do:** it does not call the inventory database, send HTTP payment requests, start `notifications`'s listener, run order-persistence transactions, or prove retries. Those parts require dedicated tests.

### Why check both outcomes and interactions?

Calling `verify(payments).authorize(...)` ensures the payment port was invoked with the right inputs. Yet `verify` alone could pass even if business outputs were miscalculated. Conversely, asserting only the receipt could miss a bug where the service calls payment multiple times.

Therefore, in an **important module test**, combine:

- Assertions on **outputs** and error scenarios.
- Assertions on **event payloads** when event publication is a contract.
- Mockito verifications at **essential communication boundaries** such as payment or inventory.

Avoid verifying every getter or unnecessary internal calls: the more coupled a test is to implementation details, the more brittle it becomes during valid refactorings.

## 8. Legacy @MockBean: How to Read and Migrate

In older Spring Boot 3.x projects, many teams wrote:

```java
// Legacy pattern, used with Spring Boot versions that still support @MockBean.
import org.springframework.boot.test.mock.mockito.MockBean;

@ApplicationModuleTest
class OrdersLegacyMockBeanTest {

    @MockBean
    StockAvailability stock;

    @MockBean
    PaymentAuthorizer payments;

    // @Autowired OrderOperations orders;
    // @Test ... stub mock ... then assert ...
}
```

The two `@MockBean` fields integrate with Spring Boot Test to create or replace Spring beans in the test context. In such a codebase, **the architectural idea is unchanged**: mock external module ports so the real `orders` runs in `STANDALONE`.

When migrating to a Spring Framework version supporting `@MockitoBean`:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@MockitoBean
StockAvailability stock;

@MockitoBean
PaymentAuthorizer payments;
```

Check additionally:

1. Whether your Spring Boot/Spring Framework version already supports the new API.
2. Whether the new annotation is placed at field or class level per framework syntax; do not assume all legacy attributes carry over unchanged.
3. Whether multiple beans of the same type or special qualifiers/names exist.
4. Whether tests rely on reset policies, AOP proxies, or test context caching.
5. Re-run module tests, event tests, and architecture tests after migrating.

**Recommended choice:** projects on newer stacks should use `@MockitoBean`; older projects lacking the new API should keep the version-compatible `@MockBean`, avoiding copying new imports into stacks that lack them.

## 9. Important: Creating a New Mock Differs from Overriding a Real Bean

By default, `@MockitoBean` uses a **replace-or-create** strategy:

- If the test context has a **matching bean**, the mock can **replace that bean**.
- If the test context has **no matching bean**, the framework can **create a new mock bean**.

In `OrdersModuleTest` under `STANDALONE`, production implementations from `inventory` and `payments` are not bootstrapped. Hence the two annotations in section 7 **create new mock beans to satisfy dependencies**, rather than replacing `DatabaseStockAvailability` or `HttpPaymentAuthorizer` already present in the context.

### enforceOverride = true is not always appropriate

Spring Framework allows:

```java
@MockitoBean(enforceOverride = true)
StockAvailability stock;
```

With `enforceOverride = true`, the test **requires a matching bean to replace**. If bootstrapping only `orders` in `STANDALONE` with no `StockAvailability` bean in the context, the test will **fail during context creation**.

| Situation | Default `@MockitoBean` | `@MockitoBean(enforceOverride = true)` |
| --- | --- | --- |
| `STANDALONE`, external module interface has no bean | Creates a mock so the module can boot | **Fails** because there is no bean to replace |
| `DIRECT_DEPENDENCIES`, matching real bean exists | Replaces the real bean | Replaces the real bean and ensures the target exists |
| Multiple matching beans, unspecified | May report ambiguity | Also requires specifying the exact bean |
| Goal is guaranteeing a production bean is present | Might accidentally mask a missing bean | Provides stricter verification |

**Conclusion:** `enforceOverride = true` is great for catching a missing or renamed production bean in tests **that load that bean**. Do not apply it mechanically to mocked dependencies from **unbootstrapped modules**.

## 10. Bean Names, @Qualifier, and Multiple Implementations

In a real application, there may be multiple `PaymentAuthorizer` implementations:

```java
@Component("primaryPaymentAuthorizer")
class PrimaryPaymentAuthorizer implements PaymentAuthorizer {
    // ...
}

@Component("fallbackPaymentAuthorizer")
class FallbackPaymentAuthorizer implements PaymentAuthorizer {
    // ...
}
```

This snippet illustrates **two beans sharing an interface**, not complete classes. If a test context contains both, a bare `@MockitoBean PaymentAuthorizer payments` cannot tell by default which bean to replace.

Spring Test supports selecting by name or qualifier when needed:

```java
@MockitoBean(name = "primaryPaymentAuthorizer")
PaymentAuthorizer primaryPayment;
```

Or:

```java
@MockitoBean
@Qualifier("primaryPaymentAuthorizer")
PaymentAuthorizer primaryPayment;
```

In a real test, import `Qualifier` and ensure the production service injects the intended candidate. Do not invent arbitrary qualifiers just to get the context to start; **bean names in tests must reflect the runtime contract**.

### What is the risk of relying on field names by default?

When resolving by type with multiple candidates, Spring Test may inspect qualifiers and **the field name as a fallback qualifier**. Two test classes naming the same mock field differently can also produce differing metadata affecting the **context cache key**.

Therefore, for tests reusing fixtures:

- Use consistent field names.
- Prefer bean names/`@Qualifier` when targeting a specific implementation.
- Do not use `@Primary` as a "band-aid" for an improperly scoped mock.
- When production genuinely has two coexisting implementations, make clear **which bean is actually the service's dependency**.

## 11. Dangerous Pitfall: Mocks Default to Returning false, null, or 0

Mockito has no built-in knowledge of "in stock" or "payment approved."

For methods returning primitive `boolean`, an unstubbed mock typically returns `false`:

```java
@MockitoBean
StockAvailability stock;

// Without when(stock.available(...)),
// stock.available("SKU-1", 1) typically returns false.
```

This creates the **false-green negative test** trap:

```java
// RISK: the test can pass simply because the mock was not configured.
assertThrows(IllegalStateException.class,
        () -> orders.place("SKU-1", 1));
```

Why is this dangerous? The test intends "payment declined," yet it may fail **earlier due to stock defaulting to false**. It throws the exact same exception type and passes, even though the payment branch never executed.

### Preventing it with stubbing and interaction assertions

```java
when(stock.available("SKU-1", 1)).thenReturn(true);
when(payments.authorize("SKU-1", 1))
        .thenReturn(new PaymentAuthorizer.Authorization(
                false, "DECLINED"));

assertThrows(IllegalStateException.class,
        () -> orders.place("SKU-1", 1));

verify(stock).available("SKU-1", 1);
verify(payments).authorize("SKU-1", 1);
```

Each test must **explicitly set up the conditions for the branch under test**, rather than relying on default return values. If multiple branches throw the same exception type, also assert **exception messages/error codes** or distinctive business side effects to avoid false positives.

### Mockito strictness cannot fix everything

Mockito strict stubbing catches some unused stubs or argument mismatches, but cannot automatically verify that a test exercised the intended **business branch**. Output and interaction assertions remain necessary. Conversely, avoid verifying every single call just to make tests "look strict"; that creates tight coupling to implementation details.

## 12. Do Not Mock the Service Under Test

Suppose the goal is testing `DefaultOrderOperations`, yet the test writes:

```java
@MockitoBean
OrderOperations orders;

@Test
void createsOrder() {
    when(orders.place("SKU-1", 2))
            .thenReturn(new OrderReceipt(
                    new OrderId(UUID.randomUUID()), "PAY-001"));

    assertThat(orders.place("SKU-1", 2)).isNotNull();
}
```

This test essentially verifies only that **Mockito returned the data configured by the test itself**. It executes no validation, makes no inventory check, requests no payment, and publishes no event from the production service. Breaking changes in `DefaultOrderOperations` may not cause this test to fail.

**Principle:** keep **business beans belonging to the module under test real**; mock only **ports beyond the boundary under verification**. If you have to mock the business bean itself because the test cannot boot, revisit the test's objective and check whether the module is overly coupled.

## 13. Mocks Do Not Prove Real Wiring and Startup

A `STANDALONE` module test with two mocks knows nothing about which beans `inventory` and `payments` actually provide to implement those interfaces in production. For example:

- A developer deletes `@Service` from `DatabaseStockAvailability`.
- An `HttpPaymentAuthorizer` bean requires a new property missing in production.
- Two `PaymentAuthorizer` implementations exist and runtime injection becomes ambiguous.
- A production `@Configuration` moves packages and stops being scanned.

`OrdersModuleTest` with `@MockitoBean` can still **boot cleanly**, because Spring has mocks to inject without instantiating real beans from other modules.

Therefore, you need startup/integration tests **that load real dependent modules** at an appropriate level:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithRealDependenciesTest {
    // Requires datasource, test payment endpoint, and real fixtures.
    // Write integration assertions when implementing.
}
```

This is a **skeleton**, not runnable standalone without infrastructure. Not every test should use `DIRECT_DEPENDENCIES`; widening the scope raises cost and may pull in unrelated dependencies.

A strong test suite **combines focused tests and integration tests**, rather than forcing every scenario into a single test style.

## 14. When Mocks Strip Away AOP, Transactions, or Caching

`@MockitoBean` replaces a bean with a Mockito mock via the bean override mechanism. The mock is registered directly; it is **not automatically a Spring AOP proxy** carrying the production bean's advice.

Example production service:

```java
@Service
class PaymentSettlementService {

    @Transactional
    public void settlePayment() {
        // Database operations inside a real transaction.
    }
}
```

If you mock `PaymentSettlementService` and verify `settlePayment()` was called, the test **does not prove a transaction began, DB commits/rollbacks worked, or `@Transactional` advice executed**.

Similarly, mocking a bean annotated with:

- `@Cacheable`: does not measure real cache hits/misses.
- `@Retryable`: does not run production retry logic/advice.
- `@Async`: does not verify async runtime scheduling or exception handling.
- Security method interceptors: may bypass authorization enforced in production.

**Watch mock scope carefully:** when testing transactions, retries, caching, or security, keep the aspect-annotated bean **real**, and mock only appropriate downstream dependencies (or use real test infrastructure as needed).

### Is @MockitoSpyBean a perfect substitute?

`@MockitoSpyBean` uses a strategy of **wrapping an existing bean with a spy**, letting you observe calls while real code executes. It requires a matching bean to exist and can retain unwanted side effects.

Do not default to spies for every test. Spies complicate things around AOP proxies, self-invocation, `final` methods, and bean state. When verifying real behavior, **asserting state/outputs while mocking dependencies at the boundary** is usually clearer.

## 15. Mocks Do Not Test Databases, Schemas, or Concurrency

If the goal is testing `inventory.internal.DatabaseStockAvailability` using repositories/JPA, then:

```java
@MockitoBean
StockAvailability stock;
```

cannot verify:

- Whether SQL queries are right or wrong.
- Entity mappings, foreign keys, and unique constraints.
- Whether migrations/schemas run cleanly.
- Transaction isolation and optimistic/pessimistic locking.
- Deadlocks/concurrency or contended inventory data.
- Real connectivity to PostgreSQL/MySQL or JDBC drivers.

A suitable persistence test bootstraps **the module owning the repository** and provides an appropriate **test database**, such as Testcontainers.

### Mocking boundaries in a database test

Suppose `orders` has its own `OrderRepository` and `inventory` provides `StockAvailability`:

| Goal | Keep real | Can mock |
| --- | --- | --- |
| Order placement rules without persistence | `OrderOperations` | `StockAvailability`, `PaymentAuthorizer` |
| Persisting orders into `orders`'s database | `OrderOperations`, `OrderRepository`, DB | External payment/inventory ports |
| Inventory SQL queries of `inventory` | `DatabaseStockAvailability`, repository, DB | External APIs outside target scope |
| `orders → inventory` integration | Both modules and required DBs | Some out-of-scope external systems |
| Uniqueness/locking/transactions | Real repository and DB | Never mock the part under verification |

**A mock returning `true` does not guarantee real inventory has stock.** It is a deliberate decision to test *caller module logic*, not a guarantee about the integrated system.

## 16. Mocks Do Not Test HTTP Contracts, Serialization, or Timeouts

Mocking `PaymentAuthorizer` in section 7 bypasses the `HttpPaymentAuthorizer` implementation entirely. Thus the following bugs can slip through:

- Wrong HTTP method (`GET` instead of `POST`) or wrong path.
- Missing field or wrong field name in JSON requests.
- Response mapping errors, 4xx/5xx handling, decoding failures.
- Authentication headers and content types.
- Timeouts, retries, circuit breakers, or idempotency.
- DNS/TLS, connection pooling, and network limits.

To protect the HTTP adapter, write a **contract/integration test** keeping the real `HttpPaymentAuthorizer` and using a mock HTTP server with a predictable endpoint:

```mermaid
flowchart LR
    TEST["Adapter integration test"] --> ADAPTER["REAL HttpPaymentAuthorizer"]
    ADAPTER -->|"real HTTP POST"| STUB["HTTP mock server<br/>test port"]
    STUB -->|"Stubbed status + JSON"| ADAPTER
```

### Registering a dynamic URL if the mock server uses a random port

```java
// Illustrative snippet; mockServer must be started before the URL is resolved.
@DynamicPropertySource
static void paymentProperties(DynamicPropertyRegistry registry) {
    registry.add("shop.payment.base-url",
            () -> mockServer.baseUrl());
}
```

`mockServer` is an illustrative abstraction, **not a built-in Spring class**. You need WireMock or an actual mock web server with proper lifecycle management, plus `DynamicPropertySource`/`DynamicPropertyRegistry` imports.

`@DynamicPropertySource` only supplies the property; **it does not start the server** or stub HTTP responses. HTTP tests must also assert request bodies and response handling.

## 17. Mocks Do Not Prove Event Consumers Executed

`DefaultOrderOperations` publishes `OrderPlaced`. `OrdersModuleTest` in `STANDALONE` checks it using `PublishedEvents`:

```java
assertThat(events.ofType(OrderPlaced.class)
        .matching(OrderPlaced::orderId, receipt.orderId()))
        .hasSize(1);
```

This proves **producer `orders` published the expected event in the test context**. It does not prove:

1. Whether the `notifications` module was bootstrapped.
2. Whether the listener registered for the right event type.
3. Whether the listener succeeded in writing to the DB or sending emails.
4. Whether asynchronous events completed and handled errors/retries properly.
5. Whether an `AFTER_COMMIT` listener ran after a real transaction commit.

When targeting the consumer side, use `@ApplicationModuleTest` on `notifications` with event-testing/`Scenario` utilities, or multi-module integration tests. Do not mock a listener and infer the real listener processed the event.

### Why not mock ApplicationEventPublisher as well?

If you replace `ApplicationEventPublisher` with a mock, `verify(publisher).publishEvent(...)` may show the service called the API, yet Spring's real event pipeline never runs as in production. When checking `PublishedEvents`, **keep the real publisher**.

## 18. Post-Commit Events and Database Transactions

In a real application, order placement may run inside `@Transactional`, while the consumer uses `@TransactionalEventListener(phase = AFTER_COMMIT)` or `@ApplicationModuleListener`. Mocking a repository or listener can skip the exact behavior needing verification.

Specifically:

- `@Transactional` test methods usually roll back automatically; listeners waiting for **commit** may not execute.
- Mocked repositories do not persist real rows or enforce unique constraints.
- `PublishedEvents` counts **published** events, not post-commit processing.
- With brokers or the event publication registry, test delivery, retries, and idempotency at the appropriate level.

### Multi-tier testing strategy

| Tier | Purpose | Real components |
| --- | --- | --- |
| Module producer test | `orders` emits the right payload | `OrderOperations`, Spring publisher |
| Module consumer test | `notifications` handles the event properly | Listener, core dependencies |
| Transaction integration test | Transactions and `AFTER_COMMIT` | Repository/DB/transaction manager |
| Event reliability test | Retries and post-failure delivery | Matching event infrastructure/broker/registry |

**Docker is not needed in every module test**, yet runtime requirements involving real transactions or brokers must have tests proving them at an appropriate level.

## 19. Mocks Can Mask Architectural Coupling

Spring Modulith focuses on verifying **architectural boundaries**. Suppose an `orders` service mistakenly references `inventory.internal.InventoryRepository` directly. A mock for `InventoryRepository` can let the context boot if Java visibility allows the reference, yet does not make that relationship valid.

### Declaring dependency restrictions

In the `orders` module:

```java
// src/main/java/com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {"inventory", "payments"}
)
package com.acme.shop.orders;
```

In `notifications`, if only `orders`'s public event group is needed:

```java
// src/main/java/com/acme/shop/notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders :: events"
)
package com.acme.shop.notifications;
```

The `allowedDependencies` annotation restricts **which target module APIs the source module's code is allowed to reference**. It does not create beans itself, nor does it confirm that runtime APIs are always available.

### verify() test independent of mocks

```java
// src/test/java/com/acme/shop/ArchitectureVerificationTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ArchitectureVerificationTest {

    @Test
    void discoversRequiredModules() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertTrue(modules.getModuleByName("orders").isPresent());
        assertTrue(modules.getModuleByName("inventory").isPresent());
        assertTrue(modules.getModuleByName("payments").isPresent());
        assertTrue(modules.getModuleByName("notifications").isPresent());
    }

    @Test
    void verifiesAllModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` enforces structural rules such as:

1. No **cyclic dependencies** between modules.
2. No references to **internal types** of another application module under the closed module model.
3. Compliance with `allowedDependencies` when declared.

**Limits of `verify()`:** it does not check SQL/HTTP, Mockito stubbing, or whether consumers process events. **Limits of mock tests:** they do not prove all production Java imports and module dependencies are valid.

In modern Spring Modulith versions, `@ApplicationModuleTest` supports configurable automatic module structure verification, yet a dedicated `ArchitectureVerificationTest` covering **the entire module set** remains valuable as an independent quality gate.

## 20. Signs a Module Is Being Over-Mocked

Spring Modulith encourages clean dependencies between modules. If an `orders` test needs to mock a dozen beans from other modules just to start the context, that may signal **high coupling**, not merely missing test configuration.

Symptoms:

- An `orders` service injects multiple repositories/implementations from `inventory.internal` or `payments.internal`.
- Mocks exist for deep internal layers in the dependency graph instead of a single stable public API port.
- An internal change in `inventory` forces edits to stubbing across many other module tests.
- Tests require `@MockBean`/`@MockitoBean` for transaction managers, event buses, repositories, mappers, HTTP clients, and schedulers alike.
- Testing one simple behavior requires configuring dozens of mock returns and call sequences.

### How to improve the design

1. Re-examine the public API boundaries of target modules.
2. Consolidate technical dependencies behind **one clear use-case interface** where appropriate.
3. Consider using **domain events** to reduce unnecessary synchronous coupling.
4. Keep internal packages closed; never let external modules depend directly on repositories.
5. Categorize tests: mock ports for logic tests; keep real implementations for integration tests.
6. Run `verify()` and review dependency directions rather than piling on mocks to make contexts boot.

Not all mocking is bad. Mocking **at the right contracts** makes tests short, fast, and focused. Problems arise when mocking leaves the team **unsure which components are actually being verified**.

## 21. Mock Reset, Context Caching, and Parallel Tests

Spring TestContext caches `ApplicationContext` instances to avoid repeated bootstrapping. Thus a Mockito mock can live as a **singleton inside the context** across multiple test methods.

Spring Test provides lifecycle-managed mock resets; with `@MockitoBean`, mocks reset after each test method by default under framework management. However:

- Compatible versions and `TestExecutionListener`s are required.
- Changing the reset policy can leave stale state from earlier tests.
- When contexts are shared across classes, field names, qualifiers, and mock settings can affect the **context cache key**.
- Tests running in parallel against the same context/mock easily interfere if stubbing changes concurrently.
- Stateful fake dependencies created via `@TestConfiguration` do not automatically benefit from Mockito's reset mechanism.

### Do not overuse @DirtiesContext

`@DirtiesContext` forces Spring to rebuild the context, slowing down test runs. Usually you should:

1. Have each test method explicitly configure the stubbing it needs.
2. Avoid static/shared mutable fixtures.
3. Let Spring Test reset Mockito mocks via the standard lifecycle.
4. Separate classes when different bean configurations are required.
5. Use `@DirtiesContext` only when the context is genuinely mutated and cannot be safely reset.

### Mocking and concurrency

Mockito mocks can be called from multiple threads in certain scenarios, yet **changing stubbing or verifying while other threads still call the mock** makes tests flaky. For async events, use proper waiting/`Scenario` mechanisms and avoid premature assertions.

## 22. Choosing the Right Test Kind Instead of Mocking Everything

| Level | Suggested tools | Contract safeguarded | What remains unverified |
| --- | --- | --- | --- |
| **Unit test** | Mockito `@Mock`/`@InjectMocks` or constructors | Pure algorithms/functions, very fast | Spring bean wiring, event infrastructure |
| **Isolated module test** | `@ApplicationModuleTest` `STANDALONE` + `@MockitoBean` | Real service within module boundaries, producer events | Real beans in dependent modules, SQL/HTTP |
| **Module + direct deps** | `DIRECT_DEPENDENCIES` | Bean wiring and collaboration with direct dependencies | Full dependency/production tree |
| **HTTP adapter test** | Mock server + real adapter | Serialization, routes, response/error handling | Real partner systems |
| **Database integration** | Testcontainers + real repository | SQL, schema, transactions, constraints | Full production load/concurrency conditions |
| **Event consumer/integration** | `Scenario`, appropriate DB/broker | Listeners, delivery, and side effects | Full distributed system if not end-to-end |
| **Architecture verification** | `ApplicationModules.verify()` | Dependency graph, module APIs, and allowlists | Runtime behavior |

This is not a rigid "pyramid" forcing every project to keep exact proportions at every tier. **Choose tests based on risk type** and infrastructure cost. Module boundaries are one axis; level of real dependencies is another.

## 23. Troubleshooting Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` in `STANDALONE` | Dependency lives in another module with no mock/fake | Add `@MockitoBean` or `@TestConfiguration` for the required port |
| Used `@Mock` yet Spring still lacks the bean | Mock field is not registered in the context | Use version-appropriate `@MockitoBean`/`@MockBean` |
| `@MockitoBean(enforceOverride=true)` fails | Target bean is absent from context, often due to `STANDALONE` | Remove `enforceOverride` when intentionally creating, or load real module |
| Mocked bean targets wrong implementation | Multiple beans of same type or wrong qualifier | Specify `name`/`@Qualifier` and check injection |
| Context starts yet test makes real network calls | Wrong interface/bean mocked or service injects another client | Check the actually injected bean |
| Negative test passes even though payment never ran | Stock mock defaults to `false` | Stub the valid-stock branch; verify payment call |
| `NullPointerException` from payment result | Mock method returns `null` because unstubbed | Stub completely or check returned objects |
| Test only `verify`s while real logic is broken | Assertions overly tied to interactions, missing output checks | Assert receipts/events/errors per contract |
| Real startup test fails while module test passes | Mocks masked missing production beans or bad config | Run `DIRECT_DEPENDENCIES`/integration tests without mocks |
| `PublishedEvents` sees event yet consumer does not run | `STANDALONE` tests only the producer | Write separate consumer/listener tests |
| Transaction test passes yet rollback is wrong | Repository/service was mocked | Use a real DB and real transactional beans |
| HTTP adapter sends wrong JSON while module test passes | Interface mock skipped serialization | Add an HTTP contract test |
| Test passes alone, flakes in suite | Caching, mock resets, fixture state, or async timing | Check lifecycle and test parallelism |
| `verify()` fails while module test passes | Wrong dependency/internal API/cycle | Fix architectural boundaries; do not add mocks to hide it |

### Investigation sequence

1. Identify **which module package the test class belongs to**.
2. Check whether `@ApplicationModuleTest` runs in `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES`.
3. Determine which dependencies have real beans versus need mocks or fakes.
4. Distinguish plain `@Mock` from mocks **registered in the Spring context**.
5. If the wrong bean is targeted, inspect `name`, qualifiers, candidate count, and `enforceOverride`.
6. Check stubbing to ensure the test hits **the intended logic branch**.
7. Assert business outcomes, events, and essential interactions.
8. When real HTTP/DB/consumer behavior is needed, use the appropriate test tier.
9. Run `ApplicationModules.verify()` to distinguish architectural bugs from runtime test bugs.

## 24. CI Quality Gate: Run Fast Mock Tests, But Don't Stop There

A useful pipeline can be tiered:

```mermaid
flowchart TD
    PR["Pull request"] --> BUILD["Compile + unit + architecture"]
    BUILD --> ARCH{"ApplicationModules.verify() passes?"}
    ARCH -->|"No"| FAIL["Block merge"]
    ARCH -->|"Yes"| MOD["STANDALONE module tests<br/>mock external module ports"]
    MOD --> OK1{"Behavior and PublishedEvents pass?"}
    OK1 -->|"No"| FAIL
    OK1 --> ADAPTER["HTTP contract + database tests"]
    ADAPTER --> CONSUMER["Event consumer and transaction tests"]
    CONSUMER --> GATE{"Quality gate passes?"}
    GATE -->|"No"| FAIL
    GATE -->|"Yes"| MERGE["Allow merge per workflow"]
```

### What to check on pull requests

- **Architecture:** `ApplicationModules.verify()` passes and critical modules remain detected.
- **Modules:** `@ApplicationModuleTest` includes assertions on logic, error branches, and event payloads.
- **Runtime coverage:** appropriate tests exist for critical real dependencies (payment HTTP, stock DB, event consumers).
- **Mocking:** never mock the service under test; never add mocks merely to paper over design flaws.
- **CI:** mandatory tests are not accidentally `@Disabled`/skipped; builds manage compatible versions of Spring Boot, Spring Modulith, and Mockito.
- **Infrastructure:** integration tests use test databases/HTTP stubs/brokers, never connecting to production.

Illustrative commands:

```bash
# Maven Wrapper: runs steps bound to the corresponding lifecycle.
./mvnw verify

# Gradle Wrapper: runs test suites wired to check.
./gradlew check
```

**Note:** these commands do not automatically include all integration tests if the project has not configured the required plugins/tasks. Authoring this lesson **does not execute Maven/Gradle or specialized STEP 6 QA**.

## 25. Practice Exercise: Mock the Right Ports, Choose the Right Confidence Level

A ticketing application has:

```text
com.example.ticket
├── TicketApplication.java
├── booking/
│   ├── BookingOperations.java
│   ├── events/BookingConfirmed.java
│   └── internal/DefaultBookingOperations.java
├── seats/
│   ├── SeatAvailability.java
│   └── internal/DatabaseSeatAvailability.java
├── payments/
│   ├── PaymentGateway.java
│   └── internal/HttpPaymentGateway.java
└── notifications/
    └── internal/BookingConfirmedListener.java
```

`DefaultBookingOperations` must check seat availability, call payment, persist the booking, and emit `BookingConfirmed`. The test class resides in package `com.example.ticket.booking`.

### Questions

1. Which module does `@ApplicationModuleTest` bootstrap by default?
2. If `SeatAvailability` and `PaymentGateway` are missing, what error can the test context report?
3. Why does `@Mock SeatAvailability seats` not supply a bean to Spring services?
4. On Spring Framework 6.2+, which annotation is appropriate for creating mock beans for the two external module ports?
5. In `STANDALONE`, is `@MockitoBean(enforceOverride = true)` a good default for these two ports?
6. If `seats.available(...)` is not stubbed, how can a "payment declined" test become a false green?
7. Why are all three of `assertThrows`, `verify(paymentGateway)`, and event assertions needed?
8. If you mock `BookingOperations` instead of `PaymentGateway`, does the test still verify real logic?
9. Does `PublishedEvents` in the `booking` module confirm that `notifications`'s listener sent an email?
10. Should testing `DatabaseSeatAvailability` use a mocked `SeatAvailability` or a real database?
11. What real implementation and what mock layer are needed to test HTTP mapping in `HttpPaymentGateway`?
12. If `booking` imports `seats.internal.SeatRepository`, does mocking the repository make that dependency valid?
13. If running `DIRECT_DEPENDENCIES` with real beans present, what does `enforceOverride = true` help detect?
14. The team plans to run all tests in parallel; what issues could arise with mock state or shared fixtures?
15. Propose a quality gate preventing both wrong dependencies and behavioral regressions.

### Suggested Answers

1. **`booking`**, because `STANDALONE` is the default mode.
2. `NoSuchBeanDefinitionException` or an unsatisfied dependency error when instantiating `DefaultBookingOperations`.
3. `@Mock` creates a Mockito object for the test without registering it in Spring's bean factory.
4. `@MockitoBean` on the corresponding fields, or `@MockBean` if the project uses an older Boot version lacking the new API.
5. **Not necessarily.** The two external modules have not been bootstrapped, so there are no real beans to replace. Use default `@MockitoBean` to create mocks, or bootstrap real modules if you want to enforce overrides.
6. Mockito defaults to `false`, so the service rejects for **no seats available** before ever calling payment; an assertion checking only the generic exception passes for the wrong reason.
7. Business assertions check the right outcome, `verify` ensures the payment port was actually called, and event assertions guard proper payload publication and non-publication on failure.
8. **No.** Mocking the service under test executes only stubbing code while skipping production logic.
9. **No.** That verifies the producer; the consumer needs its own module or integration test.
10. **A real database** (test DB/Testcontainers) if the goal covers SQL, mappings, transactions, and constraints.
11. Keep the real `HttpPaymentGateway`, run a mock HTTP server on a dynamic port, and assert request/response mappings and error cases.
12. **No.** Depending on an internal API remains invalid; fix code to go through public APIs and run `ApplicationModules.verify()`.
13. Ensures the target bean actually exists before replacement, preventing tests from accidentally creating mocks for deleted or renamed beans.
14. Concurrent stubbing/verifying of mocks or stateful singleton fixtures can cause order-dependent tests; use proper lifecycle resets, avoid shared mutable state, and separate contexts when needed.
15. Architecture `verify()` + isolated module tests with clear assertions + HTTP/DB integration tests + corresponding consumer/transaction event tests, all enforced as required CI jobs.

### Advanced Practice

Write three separate tests:

- **A — BookingModuleTest:** `STANDALONE`, `@MockitoBean SeatAvailability`, and `@MockitoBean PaymentGateway`; confirm successful booking publishes `BookingConfirmed`.
- **B — SeatRepositoryIntegrationTest:** run the `seats` module with PostgreSQL Testcontainers and the real repository; verify seat counts, unique constraints, and transactions.
- **C — PaymentHttpContractTest:** run the real `HttpPaymentGateway` against a mock server, verifying JSON, 4xx/5xx responses, and timeouts.

Then add `notifications`'s event consumer test and `ApplicationModules.verify()`. Explain **why all four provide distinct assurances and cannot be replaced by a single mocked test**.

## 26. Pre-Merge Checklist for Mocked Module Tests

- [ ] Know your Spring Boot/Spring Framework version and whether `@MockBean` or `@MockitoBean` applies.
- [ ] Do not confuse plain Mockito `@Mock` with mocks registered in Spring's bean factory.
- [ ] Test class sits in the package of the `@ApplicationModuleTest` module under test.
- [ ] Bootstrap mode (`STANDALONE`/`DIRECT_DEPENDENCIES`/`ALL_DEPENDENCIES`) and which real beans will be present are understood.
- [ ] Mocks replace only out-of-scope dependency ports; the business service of the module under test remains a real bean.
- [ ] Use `enforceOverride=true` only when guaranteeing an existing target bean; do not apply blindly to external module beans absent in `STANDALONE`.
- [ ] When multiple implementations share an interface, specify `name`/`@Qualifier`.
- [ ] Stubbing defines exact scenarios rather than relying on Mockito default return values.
- [ ] Tests assert outputs/errors alongside essential interactions and events.
- [ ] Do not verify every internal method, tightly coupling tests to implementation details.
- [ ] Do not mock transactions/AOP/repositories/HTTP adapters when they themselves are under verification.
- [ ] Event tests keep the real `ApplicationEventPublisher` when using `PublishedEvents`.
- [ ] Event consumers and post-commit transactions have dedicated tests when required.
- [ ] Startup/integration tests with real dependencies cover critical integration points.
- [ ] Mock resets, context caching, and parallel execution do not cause state leakage.
- [ ] `ApplicationModules.verify()` and module-set assertions are in CI.
- [ ] CI runs appropriate HTTP, DB, event, and integration tests — not just a single group of mocked tests.

**Key takeaway:** `@MockBean` (legacy Spring Boot) and `@MockitoBean` (modern Spring Framework) **provide Mockito mocks as Spring beans** inside `@ApplicationModuleTest`. Under `STANDALONE`, mocking external module dependencies typically **creates new beans**, rather than replacing already-loaded production beans. Mocks excel at isolating logic and controlling test conditions, yet **do not verify real integration contracts, transactions, databases, HTTP, or event consumers**. Combine intentional mocks with `PublishedEvents`, appropriate integration tests, and `ApplicationModules.verify()` to protect both behavior and architectural boundaries.

## References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework Reference — @MockitoBean and @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html)
- [Spring Framework Reference — Bean Overriding in Tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/bean-overriding.html)
- [Spring Framework Reference — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Boot 3.5 API — @MockBean (deprecated)](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/mock/mockito/MockBean.html)
- [Spring Boot Reference — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Mockito Documentation](https://site.mockito.org/)
