# Replacing Clocks, ID Generators, and External Clients

When testing an application module, three sources that make the same scenario produce different results across runs are **current time**, **randomly generated identifiers**, and **responses from external systems**. For example, when the `orders` module creates an order, it needs to know the creation timestamp, assign an ID, and call a payment service. Using `Instant.now()`, `UUID.randomUUID()`, and a real HTTP client directly in every test makes assertions fragile, slow, or dependent on the network and environment.

For reliable testing, design these dependency points as **injectable ports**: `java.time.Clock` for time; `OrderIdGenerator` for IDs; `PaymentClient` for external services. Spring Test allows replacing those production beans with **fixed implementations** or **Mockito mocks** in the specific test `ApplicationContext`. Spring Modulith lets you load a module selectively with `@ApplicationModuleTest`, while `ApplicationModules.verify()` protects architectural boundaries independently of fake beans.

This lesson belongs to the **Test configuration** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**: practicing dependency and module boundary verification, event/database/integration testing, and CI quality gates to prevent invalid dependencies and regressions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **clocks**, **ID generators**, and **external clients** should be injected rather than called directly from business logic.
2. Distinguish **fixed values**, **stateful fakes**, **mocks**, and **HTTP stub servers** across different types of tests.
3. Use `Clock.fixed(...)` to verify exact timestamps and time-boundary conditions.
4. Use an `OrderIdGenerator` replaceable by a fake to control IDs without statically mocking `UUID.randomUUID()`.
5. Intentionally replace beans using `@TestBean` and `@MockitoBean` inside `@ApplicationModuleTest`.
6. Distinguish **adding beans via `@TestConfiguration`/`@Import`** from **replacing existing beans**; recognize name and type conflicts.
7. Verify `PublishedEvents`, HTTP adapters, databases/transactions, and ID uniqueness at the appropriate integration level.
8. Include both `ApplicationModules.verify()` and runtime tests in CI quality gates.

## 2. Where Does Non-Determinism Come From in Tests?

Consider a simple order creation method:

```java
// Illustrates hard-to-test code; NOT recommended for business logic.
OrderId placeOrder() {
    Instant createdAt = Instant.now();
    UUID id = UUID.randomUUID();
    PaymentResult payment = paymentHttpClient.authorize(id);
    // Persist order, publish event, return result...
}
```

These three calls introduce three forms of non-determinism:

| Dependency | Risk in tests | Improvement direction |
| --- | --- | --- |
| `Instant.now()` | Timestamps differ on every run; expiration boundary tests become flaky | Inject `Clock`; use `Clock.fixed(...)` in tests |
| `UUID.randomUUID()` | Unpredictable IDs; hard to assert payloads/events/database records | Inject `OrderIdGenerator`; use predetermined IDs or a deterministic sequence |
| Direct HTTP client | Network, timeouts, credentials, and responses vary | Inject `PaymentClient`; mock/fake in narrow tests; HTTP stub server when testing the adapter |

**The purpose is not to remove randomness or real connectivity in production.** The purpose is to **place volatile dependencies behind clear contracts**, then choose the implementation matching the assurance level under test.

### An easy misconception

`@ApplicationModuleTest` limits **which application modules are bootstrapped**, but **does not automatically freeze time, IDs, or the network**. Since the production beans of the `orders` module itself are still created, tests will continue using the real clock, random generator, and real HTTP adapter unless you intentionally configure replacements.

## 3. Example Architecture: orders and notifications

A Spring Boot application:

```text
src/main/java/com/acme/shop/
├── ShopApplication.java
├── orders/
│   ├── OrderId.java
│   ├── OrderReceipt.java
│   ├── OrderOperations.java
│   ├── events/
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal/
│       ├── OrderIdGenerator.java
│       ├── PaymentClient.java
│       ├── OrderInfrastructureConfiguration.java
│       ├── HttpPaymentClient.java
│       └── DefaultOrderOperations.java
└── notifications/
    └── internal/
        └── OrderPlacedListener.java

src/main/resources/application.yml

src/test/java/com/acme/shop/
├── ArchitectureVerificationTest.java
└── orders/
    ├── OrdersDeterministicModuleTest.java
    └── OrdersHttpContractTest.java
```

`orders` is the application module owning order placement, clock, ID generator, and payment port. `notifications` consumes the public `OrderPlaced` event. The remote payment service is **not** an application module in this codebase: it is an external system accessed through `PaymentClient`.

```mermaid
flowchart LR
    N["notifications module"] -->|"references OrderPlaced type"| O["orders module"]
    O -->|"internal PaymentClient port"| P["HTTP payment service<br/>(external to app)"]
```

**Two distinct boundaries:** Spring Modulith verifies **dependencies between modules in Java code**. An HTTP stub or mocked payment client verifies **how code interacts with an external service**. A passing HTTP test does not prove the module model is valid; a passing `verify()` does not prove HTTP requests are right.

## 4. Production Code: Public API of orders

### 4.1. Application class

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

### 4.2. Order ID and receipt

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

import java.time.Instant;

public record OrderReceipt(
        OrderId orderId,
        Instant createdAt,
        String paymentReference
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

Types placed in the `orders` base package form the default API of the closed module. Implementations, generators, and HTTP adapters stay inside `orders.internal` rather than interfaces other modules should import.

### 4.3. Public event

```java
// src/main/java/com/acme/shop/orders/events/OrderPlaced.java
package com.acme.shop.orders.events;

import com.acme.shop.orders.OrderId;
import java.time.Instant;

public record OrderPlaced(
        OrderId orderId,
        Instant createdAt,
        String paymentReference
) {
}
```

```java
// src/main/java/com/acme/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

If `notifications` needs to receive events, that module can restrict its dependencies to `orders :: events`. `@NamedInterface` exposes **a group of types in a subpackage**; it does not create clock beans or expand test infrastructure.

## 5. Production Code: Three Injectable Dependencies

### 5.1. Clock: using java.time.Clock

Instead of each service calling `Instant.now()` directly, inject `Clock` and call:

```java
Instant createdAt = clock.instant();
// Or: Instant.now(clock)
```

`Clock` belongs to the Java standard library, supporting `Clock.systemUTC()`, `Clock.fixed(...)`, and `Clock.offset(...)`. There is no need to define a custom `CurrentTimeProvider` interface just to read time if `Clock` meets your needs. A custom abstraction still makes sense when the domain requires specialized time semantics.

### 5.2. ID generator: defining a contract

```java
// src/main/java/com/acme/shop/orders/internal/OrderIdGenerator.java
package com.acme.shop.orders.internal;

import java.util.UUID;

public interface OrderIdGenerator {
    UUID nextId();
}
```

Placing the interface in `orders.internal` keeps it an **internal organizational detail of the `orders` module**. The interface is declared `public` so test classes in other subpackages can import it, yet that **does not turn it into a cross-module public API in Spring Modulith**.

The production implementation can be the `UUID::randomUUID` method reference. Later, if IDs come from Snowflake/ULID/database sequences, you can swap the adapter without changing order-creation logic.

### 5.3. External client: a contract instead of HTTP in the domain service

```java
// src/main/java/com/acme/shop/orders/internal/PaymentClient.java
package com.acme.shop.orders.internal;

import java.util.UUID;

public interface PaymentClient {

    Authorization authorize(UUID orderId, String sku, int quantity);

    record Authorization(boolean approved, String reference) {
    }
}
```

The business service depends only on `PaymentClient`, not on `RestClient`, URLs, JSON DTOs, or HTTP status codes. This lets you:

- Mock payment responses when testing order placement logic.
- Test the HTTP adapter separately using a mock server.
- Swap protocols or payment providers with minimal impact on business logic.
- Keep code boundaries readable and verifiable.

## 6. Real Bean Configuration in Production

Place the two default beans inside `orders`'s internal package:

```java
// src/main/java/com/acme/shop/orders/internal/OrderInfrastructureConfiguration.java
package com.acme.shop.orders.internal;

import java.time.Clock;
import java.util.UUID;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class OrderInfrastructureConfiguration {

    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }

    @Bean
    OrderIdGenerator orderIdGenerator() {
        return UUID::randomUUID;
    }
}
```

With this layout:

- Production gets a real-time `Clock` and a random `OrderIdGenerator`.
- Tests can override **existing beans** to prove replacement works properly.
- `@Bean` uses the method name as the default bean name: `clock` and `orderIdGenerator`.

### Production HTTP adapter

```java
// src/main/java/com/acme/shop/orders/internal/HttpPaymentClient.java
package com.acme.shop.orders.internal;

import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
class HttpPaymentClient implements PaymentClient {

    private final RestClient restClient;

    HttpPaymentClient(
            RestClient.Builder builder,
            @Value("${shop.payment.base-url}") String baseUrl
    ) {
        this.restClient = builder.baseUrl(baseUrl).build();
    }

    @Override
    public Authorization authorize(
            UUID orderId, String sku, int quantity
    ) {
        Authorization response = restClient.post()
                .uri("/authorizations")
                .body(new AuthorizationRequest(orderId, sku, quantity))
                .retrieve()
                .body(Authorization.class);

        if (response == null) {
            throw new IllegalStateException(
                    "Payment service returned an empty response");
        }
        return response;
    }

    private record AuthorizationRequest(
            UUID orderId, String sku, int quantity
    ) {
    }
}
```

The example uses Spring `RestClient` (Spring Framework 6.1+) and assumes the provider returns JSON mappable to the `Authorization` record, such as `{"approved":true,"reference":"PAY-42"}`. A real project must handle HTTP errors, timeouts, retries/idempotency, and safe logging; this snippet is intentionally minimal to focus on **ports replaceable in tests**.

Minimal configuration file for real deployment:

```yaml
# src/main/resources/application.yml
shop:
  payment:
    base-url: https://payments.example.invalid
```

The `example.invalid` domain is an **illustrative address not intended for real connections**. In deployment, the configuration must be supplied by the appropriate environment/provider. In module tests, the HTTP adapter is replaced by a mock, so no requests are sent to this URL.

## 7. Real Business Service Using All Three Dependencies

```java
// src/main/java/com/acme/shop/orders/internal/DefaultOrderOperations.java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.OrderId;
import com.acme.shop.orders.OrderOperations;
import com.acme.shop.orders.OrderReceipt;
import com.acme.shop.orders.events.OrderPlaced;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderOperations implements OrderOperations {

    private final Clock clock;
    private final OrderIdGenerator ids;
    private final PaymentClient payments;
    private final ApplicationEventPublisher publisher;

    DefaultOrderOperations(
            Clock clock,
            OrderIdGenerator ids,
            PaymentClient payments,
            ApplicationEventPublisher publisher
    ) {
        this.clock = clock;
        this.ids = ids;
        this.payments = payments;
        this.publisher = publisher;
    }

    @Override
    public OrderReceipt place(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        UUID generated = ids.nextId();
        Instant now = clock.instant();

        PaymentClient.Authorization authorization =
                payments.authorize(generated, sku, quantity);

        if (!authorization.approved()) {
            throw new IllegalStateException("Payment rejected");
        }

        OrderId orderId = new OrderId(generated);
        OrderReceipt result = new OrderReceipt(
                orderId, now, authorization.reference());

        publisher.publishEvent(new OrderPlaced(
                orderId, now, authorization.reference()));

        return result;
    }
}
```

This is the **real business service**, not a mock. Core logic includes validation, ID generation, timestamp capture, payment authorization, receipt construction, and event publication.

**Scope of the example:** the service does not yet persist orders to a database, create transactions, or handle the case where payment is approved but order persistence fails. In a real application, data consistency, idempotency, and post-commit events must be tested at the integration level.

## 8. Testing Strategy: What to Keep Real, What to Replace?

With `@ApplicationModuleTest` in package `com.acme.shop.orders`, default `STANDALONE` mode bootstraps **the `orders` module**. Both `OrderInfrastructureConfiguration` and `HttpPaymentClient` belong to this module, so running a narrow test **does not automatically exclude them**.

We want:

| Component | In production | In module test | Reason |
| --- | --- | --- | --- |
| `DefaultOrderOperations` | Real bean | **Keep real** | Testing the module's logic |
| `Clock` | `Clock.systemUTC()` | **Replace with `Clock.fixed(...)`** | Deterministic timestamps |
| `OrderIdGenerator` | `UUID::randomUUID` | **Replace with generator returning predetermined ID** | Assert exact IDs and events |
| `PaymentClient` | `HttpPaymentClient` making HTTP calls | **Replace with Mockito mock** | Avoid network calls when testing logic |
| `ApplicationEventPublisher` | Spring's publisher | **Keep real** | Allow `PublishedEvents` to observe |
| Repository/database (if added later) | Real infrastructure | Depends on test goal | Do not fake persistence you need to verify |

```mermaid
flowchart LR
    T["OrdersDeterministicModuleTest"] --> S["REAL DefaultOrderOperations"]
    S --> C["Clock.fixed()"]
    S --> ID["Fixed OrderIdGenerator"]
    S --> PAY["PaymentClient Mockito mock"]
    S --> PUB["REAL Spring event publisher"]
    PUB --> EVENTS["PublishedEvents"]
```

**"Replacing" here means replacing beans in the test `ApplicationContext`**, not editing `src/main/java` or production configuration. To truly replace beans, choose an appropriate **bean override** mechanism; `@Import`ing a new configuration is insufficient when the old bean still exists.

## 9. @TestBean: Replacing Clock with a Fixed Instant

Modern Spring Framework TestContext (Spring Framework 6.2+) supports the annotation:

```java
import org.springframework.test.context.bean.override.convention.TestBean;
```

`@TestBean` is placed on a **non-static field in the test class** and uses a **parameterless static factory method** to create the replacement bean. Notably, `enforceOverride = true` requires that **a matching bean already exists**; if none exists, the test fails rather than silently creating a new bean.

Usage snippet:

```java
@TestBean(
    name = "clock",
    methodName = "fixedClock",
    enforceOverride = true
)
Clock clock;

static Clock fixedClock() {
    return Clock.fixed(
            Instant.parse("2026-05-06T07:08:09Z"),
            ZoneOffset.UTC);
}
```

In the production example, `@Bean Clock clock()` is named `clock`, so we override **that exact bean**.

### Why is Clock.fixed better than Thread.sleep?

If the test wants to verify order creation time:

```java
Instant expected = Instant.parse("2026-05-06T07:08:09Z");
assertThat(receipt.createdAt()).isEqualTo(expected);
```

There is no need to wait on the system clock, round to seconds, or accept a tolerance window just because a test runs fast or slow. A fixed instant allows asserting **the exact value**.

### Clock.instant(), time zones, and date boundaries

`Clock.fixed(instant, zone)` keeps the **instant** constant. When business logic computes dates by time zone, choose `ZoneId` per business requirements rather than always taking the machine's default time zone:

```java
Clock fixedInTokyo = Clock.fixed(
        Instant.parse("2026-12-31T15:30:00Z"),
        ZoneId.of("Asia/Tokyo"));

LocalDate businessDate =
        LocalDate.now(fixedInTokyo);
// Date in Asia/Tokyo, independent of CI timezone.
```

This snippet illustrates testing business dates, assuming `Clock`, `Instant`, `ZoneId`, and `LocalDate` are imported.

**Do not call `TimeZone.setDefault(...)` or `System.setProperty("user.timezone", ...)` for the entire JVM just to test one service**: that is global state capable of affecting other tests, especially during parallel execution.

## 10. @TestBean: Replacing the ID Generator with a Deterministic Generator

For a scenario creating only **one** order, you can use a generator returning a predetermined ID:

```java
private static final UUID FIXED_ID =
        UUID.fromString("00000000-0000-0000-0000-000000000042");

@TestBean(
    name = "orderIdGenerator",
    methodName = "fixedIds",
    enforceOverride = true
)
OrderIdGenerator orderIdGenerator;

static OrderIdGenerator fixedIds() {
    return () -> FIXED_ID;
}
```

Then the test can assert:

```java
assertThat(receipt.orderId().value()).isEqualTo(FIXED_ID);
```

**Warning:** a generator that always returns the same ID is unsuitable for tests creating multiple orders persisted to a database, as it can cause artificial collisions. Distinguish:

- **Single-order logic test:** a fixed ID makes assertions easy to read.
- **Multi-order test:** a generator producing a deterministic sequence of **distinct** IDs.
- **System uniqueness/concurrency test:** must verify the production generator and database constraints at the appropriate level; a fake does not prove production ID uniqueness.

### Predictable sequential generator

```java
final class SequentialOrderIdGenerator implements OrderIdGenerator {

    private final AtomicLong sequence = new AtomicLong();

    @Override
    public UUID nextId() {
        return new UUID(0L, sequence.incrementAndGet());
    }

    void reset() {
        sequence.set(0L);
    }
}
```

This is a **test class snippet** requiring imports `java.util.UUID` and `java.util.concurrent.atomic.AtomicLong`. Atomic increments on `AtomicLong` are thread-safe per single operation, which does not guarantee **inter-thread call order** is identical. If the same generator is shared across parallel tests, do not write assertions relying on thread ordering.

With Spring TestContext caching, a stateful singleton fake can outlive a single test method. Reset it in `@BeforeEach`, isolate fixtures per test class, or avoid shared mutable state unless needed.

## 11. @MockitoBean: Replacing an External Client with a Mock

For an external client, business logic tests often need to deliberately set approval or rejection outcomes and verify the service passed the right arguments. `@MockitoBean` fits well:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@MockitoBean(enforceOverride = true)
PaymentClient paymentClient;
```

By default, `@MockitoBean` uses a **replace-or-create** strategy; here `enforceOverride = true` makes the test **fail if no matching bean exists to replace**, reducing the risk that a test starts with a newly added mock while the production adapter was never registered.

In the production example, `HttpPaymentClient` is the sole `@Component` implementing `PaymentClient`, so Spring Test can locate and replace it by type. If multiple `PaymentClient` beans exist, specify the **bean name or `@Qualifier`**; do not rely on arbitrary selection.

Stubbing an approved response:

```java
when(paymentClient.authorize(FIXED_ID, "SKU-42", 2))
        .thenReturn(new PaymentClient.Authorization(
                true, "PAY-100"));
```

Verifying the call:

```java
verify(paymentClient).authorize(FIXED_ID, "SKU-42", 2);
```

**A limitation to remember:** a mock does not run the real HTTP client, does not serialize JSON, does not handle HTTP status codes/timeouts, and does not verify TLS. To verify the adapter, write a dedicated **HTTP contract/integration test** using a mock server or a test server on a dynamic port.

## 12. Complete Test: Replacing All Three Beans

The following example assumes Spring Framework 6.2+, Spring Boot, and a compatible Spring Modulith test starter. The test resides in the `orders` package, where `@ApplicationModuleTest` determines the application module to bootstrap.

```java
// src/test/java/com/acme/shop/orders/OrdersDeterministicModuleTest.java
package com.acme.shop.orders;

import com.acme.shop.orders.events.OrderPlaced;
import com.acme.shop.orders.internal.OrderIdGenerator;
import com.acme.shop.orders.internal.PaymentClient;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.convention.TestBean;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ApplicationModuleTest
class OrdersDeterministicModuleTest {

    private static final UUID FIXED_ID = UUID.fromString(
            "00000000-0000-0000-0000-000000000042");

    private static final Instant FIXED_TIME =
            Instant.parse("2026-05-06T07:08:09Z");

    @Autowired
    OrderOperations orders;

    @TestBean(
        name = "clock",
        methodName = "fixedClock",
        enforceOverride = true
    )
    Clock clock;

    @TestBean(
        name = "orderIdGenerator",
        methodName = "fixedIds",
        enforceOverride = true
    )
    OrderIdGenerator orderIdGenerator;

    @MockitoBean(enforceOverride = true)
    PaymentClient paymentClient;

    static Clock fixedClock() {
        return Clock.fixed(FIXED_TIME, ZoneOffset.UTC);
    }

    static OrderIdGenerator fixedIds() {
        return () -> FIXED_ID;
    }

    @Test
    void createsPredictableReceiptAndEvent(
            PublishedEvents events) {

        when(paymentClient.authorize(FIXED_ID, "SKU-42", 2))
                .thenReturn(new PaymentClient.Authorization(
                        true, "PAY-100"));

        OrderReceipt receipt = orders.place("SKU-42", 2);

        assertThat(receipt.orderId().value()).isEqualTo(FIXED_ID);
        assertThat(receipt.createdAt()).isEqualTo(FIXED_TIME);
        assertThat(receipt.paymentReference()).isEqualTo("PAY-100");

        verify(paymentClient).authorize(FIXED_ID, "SKU-42", 2);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, receipt.orderId()))
                .hasSize(1);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::createdAt, FIXED_TIME))
                .hasSize(1);
    }

    @Test
    void doesNotPublishOrderPlacedWhenPaymentRejected(
            PublishedEvents events) {

        when(paymentClient.authorize(FIXED_ID, "SKU-42", 2))
                .thenReturn(new PaymentClient.Authorization(
                        false, "PAY-REJECTED"));

        assertThrows(IllegalStateException.class,
                () -> orders.place("SKU-42", 2));

        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }
}
```

### Reading the test step by step

1. `@ApplicationModuleTest` bootstraps the `orders` module in the default `STANDALONE` mode.
2. `@TestBean(name = "clock", ...)` replaces the **production clock bean** with `Clock.fixed`.
3. `@TestBean(name = "orderIdGenerator", ...)` replaces the production generator with a generator returning `FIXED_ID`.
4. `@MockitoBean(enforceOverride = true)` replaces the `HttpPaymentClient` bean with a mock for the `PaymentClient` interface.
5. `DefaultOrderOperations` remains a **real bean**, so the test actually executes validation logic, payment calls, receipt creation, and event publication.
6. Spring Modulith's `PublishedEvents` observes events published through Spring's real publisher.
7. Both test methods share the fixed clock/ID, while each method's Mockito stubbing is managed independently per Spring TestContext mock lifecycle — no global clock mutation or network calls required.

**Expected outcome:** a valid order produces a receipt with the **exact ID and timestamp**, calls payment with the expected arguments, and publishes one `OrderPlaced`; when payment is rejected, it throws an exception and **publishes no** order-placed event.

### Boundaries of the example

The example does not test the HTTP adapter, persistence, transactions, or the production ID generator's collision resistance. Those responsibilities belong to separate tests. Using a fixed ID is an **intentional choice for testing a single use case**, not a design recommendation for production generators.

## 13. Why @Import(@TestConfiguration) Is Not Always Bean Replacement?

Suppose a test declares:

```java
@TestConfiguration(proxyBeanMethods = false)
class FixedClockFixture {

    @Bean
    Clock fixedClock() {
        return Clock.fixed(
                Instant.parse("2026-05-06T07:08:09Z"),
                ZoneOffset.UTC);
    }
}
```

And imports it:

```java
@ApplicationModuleTest
@Import(FixedClockFixture.class)
class OrdersClockOnlyTest {
}
```

If production already has `@Bean Clock clock()`, the context may contain **two beans of type `Clock`**: `clock` and `fixedClock`. When injecting an unqualified `Clock`, Spring can throw `NoUniqueBeanDefinitionException`.

| Mechanism | Adds a bean | Replaces existing bean | What to note |
| --- | --- | --- | --- |
| `@TestConfiguration` + `@Import` + `@Bean` | **Yes** | Not by default | Easily creates two candidates of the same type |
| `@Primary` | Both beans still coexist | **No** | Only prioritizes during injection selection |
| `@Qualifier` | Does not alter beans | **No** | Explicitly specifies which candidate to inject |
| `@TestBean` | Can create if missing by default | **Yes**, via bean override | Supports `enforceOverride = true` |
| `@MockitoBean` | Can create if missing by default | **Yes**, with Mockito mock | Does not execute real implementation |
| `@MockitoSpyBean` | Not a pure fake bean | **Wraps** real bean with a spy | Still executes real code unless stubbed |

### Can @Primary be used instead of @TestBean?

`@Primary` can be used when you **intentionally keep two Clock beans** and want one chosen by default. Yet the production bean remains present, can still be instantiated, and its dependencies/transformations can still occur. This is not an equivalent replacement.

In particular, for a **production HTTP client**, merely putting `@Primary` on a fake without preventing the production adapter from initializing may still force tests to configure URLs, TLS, credentials, or other infrastructure beans. In isolated module tests, an **explicit override** is usually much cleaner.

### When does @TestConfiguration still make sense?

`@TestConfiguration` fits very well when:

- Production **has no bean** of that type within test scope, such as `STANDALONE` not loading a module providing an external API.
- You want to add **test helpers**, fake clocks, or new fixtures in a controlled way.
- You want `@Bean` methods containing complex fixture-building logic, combined with `@Import` on specific test classes.
- You intentionally configure beans using `@ConditionalOnMissingBean` or profiles **and understand registration order/conditions**.

When the requirement is **guaranteed replacement of an existing bean**, `@TestBean` or `@MockitoBean` with `enforceOverride=true` expresses intent more clearly.

## 14. Framework Versions and Tool Selection

The main example uses **Spring Framework 6.2+** for `@TestBean` and `@MockitoBean`. Corresponding Spring Boot 3.4+ projects normally include these APIs, though you should verify your project's exact dependency management.

| Environment line | Tools to check |
| --- | --- |
| Spring Framework 6.2+ | `@TestBean`, `@MockitoBean`, `@MockitoSpyBean` |
| Older Spring Boot with `@MockBean` | May use Boot's `@MockBean` annotation; that API is deprecated in newer Boot lines |
| Projects using only fakes with Spring Boot test config | Nested/top-level `@TestConfiguration` + `@Import`, paired with proper bean conflict handling |
| Tests without a Spring context | Instantiate the service via constructor manually, passing `Clock.fixed`, generator, and mocks — pure unit tests needing no annotations |

**Do not mix up packages:** `@MockitoBean` lives in `org.springframework.test.context.bean.override.mockito`, while `@TestBean` lives in `org.springframework.test.context.bean.override.convention`. On older projects, verify the actual annotations and equivalent behaviors supported.

### Bean overrides and AOP proxies

`@TestBean` and `@MockitoBean` use the bean override mechanism. The replacement instance is registered directly, so it **does not automatically retain Spring AOP advice** like `@Transactional`, `@Cacheable`, or `@Retryable` that wrapped the production bean.

Therefore, **do not replace a `@Transactional` business service itself** if the test intends to verify transactions. Keep the real service and replace only appropriate ports like clocks, generators, or external clients.

`@MockitoSpyBean` is another option for observing a real bean, but you must understand how it interacts with AOP proxies, self-invocation, and side effects; do not default to spies to avoid writing properly targeted tests.

## 15. Testing a Clock with Boundary Conditions

A fixed clock becomes even more important when business rules involve order deadlines, payment expirations, promotion cutoffs, or SLAs.

### Checking expiration at an exact instant

Suppose:

```java
static boolean expired(Instant deadline, Clock clock) {
    return !clock.instant().isBefore(deadline);
}
```

By this definition:

- Before deadline: not expired.
- **Exactly at deadline:** expired.
- After deadline: expired.

Exact test:

```java
Instant deadline = Instant.parse("2026-05-06T07:10:00Z");

Clock before = Clock.fixed(
        deadline.minusNanos(1), ZoneOffset.UTC);
Clock exact = Clock.fixed(
        deadline, ZoneOffset.UTC);
Clock after = Clock.fixed(
        deadline.plusNanos(1), ZoneOffset.UTC);

assertThat(expired(deadline, before)).isFalse();
assertThat(expired(deadline, exact)).isTrue();
assertThat(expired(deadline, after)).isTrue();
```

This is a **test logic snippet** assuming `Clock`, `Instant`, `ZoneOffset`, and AssertJ are imported. It demonstrates exact **boundary** testing, independent of CPU speed or scheduler jitter.

### Clock.offset and adjustable clocks

`Clock.offset(baseClock, Duration.ofMinutes(5))` represents an offset clock, yet if `baseClock` is the system clock, time still advances continuously. Do not apply an offset to a system clock and treat it as a fixed clock.

When you need to simulate time advancing across states, use a **test-only MutableClock** or inject distinct fixed clocks per test class. With a mutable clock, reset state and control parallel execution; never mutate `Clock.systemDefaultZone()` JVM-wide.

## 16. Testing ID Generators at the Right Level

An ID is an **observable business value**: used in records, events, logs, correlation IDs, and database keys. A fixed generator helps verify whether the exact same ID flows consistently through every step:

```text
OrderIdGenerator.nextId() -> FIXED_ID
                  |
                  +--> PaymentClient.authorize(FIXED_ID, ...)
                  |
                  +--> OrderReceipt(OrderId(FIXED_ID), ...)
                  |
                  +--> OrderPlaced(OrderId(FIXED_ID), ...)
```

This catches bugs where **a service generates IDs twice** or publishes an event with a different ID, instead of merely asserting "ID is not null."

However, separate production-level tests are still needed for:

1. Whether the ID format matches API/database conventions.
2. Whether collision risks exist under real data volume and concurrency.
3. Whether the database enforces constraints/unique keys protecting uniqueness.
4. If using distributed sequences, whether recovery/clock-skew/node-ID mechanisms meet requirements.

**A fake returning a fixed UUID does not prove the production generator guarantees uniqueness.** Those are two different testing goals.

## 17. External Client: Mock the Interface or Run an HTTP Stub?

In the section 12 test, `@MockitoBean PaymentClient` only checks **the contract between the service and the client interface**. No real HTTP request happens.

When you need to verify the `HttpPaymentClient` adapter, write an **HTTP contract/integration test** using a mock server capable of handling real requests:

```mermaid
flowchart LR
    T["HTTP adapter test"] --> A["REAL HttpPaymentClient"]
    A -->|"real HTTP"| S["Mock HTTP server<br/>random port"]
    S -->|"simulated JSON/status/timeout"| A
```

For example, with WireMock or an equivalent mock server:

1. Start the test server on a **dynamic port**.
2. Stub the `POST /authorizations` endpoint with matching request/response JSON.
3. Supply `shop.payment.base-url` from the running server.
4. Call the real `PaymentClient.authorize(...)`.
5. Verify HTTP method, path, body, timeout/error mapping, and invocation count.
6. Stop the server properly per lifecycle so other tests are unaffected.

### Using @DynamicPropertySource for a dynamic base URL

```java
// Illustrative snippet if mockServer is an already-started test resource.
@DynamicPropertySource
static void paymentEndpoint(DynamicPropertyRegistry registry) {
    registry.add("shop.payment.base-url",
            () -> mockServer.baseUrl());
}
```

The test class needs `DynamicPropertySource` and `DynamicPropertyRegistry` imports. `mockServer` is an illustrative abstraction that must have a real implementation/lifecycle from your chosen mock server library. `@DynamicPropertySource` **only registers properties**; it does not start or stub the server.

### Choosing by goal

| Goal | What to replace | Assurance gained |
| --- | --- | --- |
| `orders` behavior when payment is approved | `@MockitoBean PaymentClient` | Business logic and interface calls are right |
| `orders` behavior when payment is rejected | Stub mock returning `approved=false` | No bogus order/event emitted on failure |
| Adapter serializes JSON properly | HTTP mock server, real adapter | HTTP method/body/JSON/response mapping |
| Adapter handles 4xx/5xx/timeouts properly | HTTP mock server simulating error cases | Error mapping/retries per configuration |
| Real payment system compatibility | Controlled contract/staging integration test | Real external environment compatibility |
| Application module boundaries respected | `ApplicationModules.verify()` | Valid code dependencies, does not verify HTTP |

### Idempotency during retries

When an HTTP request times out, the payment system may **have already processed the transaction** even though the client never received a response. If retrying, you need a clear idempotency policy: for instance, sending `orderId` as an idempotency key and verifying duplicate handling on the provider side. A mock that simply returns success on the first call **does not prove** retry safety; test the adapter and integration under lost-response scenarios.

## 18. Event Testing: Keep the Real Publisher

In the main test, `DefaultOrderOperations` uses Spring's real `ApplicationEventPublisher`. `PublishedEvents` supported by `@ApplicationModuleTest` can verify the event was published and match ID/time against the service output.

```java
assertThat(events.ofType(OrderPlaced.class)
        .matching(OrderPlaced::orderId, receipt.orderId()))
        .hasSize(1);

assertThat(events.ofType(OrderPlaced.class)
        .matching(OrderPlaced::createdAt, FIXED_TIME))
        .hasSize(1);
```

This guarantees the **producer** emitted the right payload in the test context. However:

- Under `STANDALONE`, `notifications` is not necessarily bootstrapped.
- `PublishedEvents` does not prove the consumer successfully sent a notification.
- If the consumer uses `@ApplicationModuleListener` or `@TransactionalEventListener` with transactions/async, test **lifecycle and side effects** separately.
- Do not mock `ApplicationEventPublisher` itself in tests aimed at observing publications via `PublishedEvents`.

### Two kinds of event tests

| Check | Appropriate test |
| --- | --- |
| `orders` emits `OrderPlaced` with fixed ID/time | `orders` `@ApplicationModuleTest` + `PublishedEvents` |
| `notifications` receives event, processes, and triggers side effects | `notifications` module test or integration test with real listener |
| Consumer runs only after commit | Transaction/integration test with a **real commit** |
| Retries after listener failure | Integration/`Scenario` test with async waiting and assertions |

A fixed clock helps make payload timestamps deterministic, yet **does not turn asynchronous events into synchronous ones**.

## 19. Database: Fixing IDs Is Not Enough to Test Transactions

Suppose `orders` later adds `OrderRepository` and persists `OrderEntity`. Using a fixed ID makes it easy to assert a record was saved with the expected ID, yet caution is needed:

| Goal | Approach |
| --- | --- |
| Logic creating `OrderReceipt` and publishing events | Test in section 12, may not need a DB |
| JPA mappings, schema, unique constraints | Real repository + database/Testcontainers |
| ID from generator persisted properly | Integration test with deterministic ID and real DB |
| Production generator avoids collisions | Test real generator and unique constraints; do not use a single-ID fake |
| Events emitted/processed only after commit | Real transaction, commit, and observe side effects |
| Creating multiple orders in one test | Sequential generator with distinct IDs or reset fixture |

### Warning about @Transactional in tests

A test method annotated with `@Transactional` is typically rolled back by the framework at the end of the test. If a listener uses `@TransactionalEventListener(phase = AFTER_COMMIT)`, rollback can prevent the listener from running as it would on a real commit. To test post-commit obligations, design tests that create a **real commit** (or control test transactions via appropriate APIs) and assert side effects.

**Do not** use Mockito mocks for the repository/database under test, since no real queries, mappings, locking, or transactions execute.

### External clients and out-of-transaction calls

An HTTP payment call does not participate in the local database ACID transaction. If payment succeeds while order persistence fails, you need compensation workflows, outboxes, or suitable patterns. Replacing the client with a mock only tests a narrow use-case branch; **it does not prove distributed consistency**.

## 20. ApplicationModules.verify(): Keep Structural Tests Separate from Fakes

Spring Modulith infers application modules from package structure and declared rules. Replacing `Clock`, `OrderIdGenerator`, and `PaymentClient` in the **test context** does not alter which packages own the production types.

If the `notifications` module may only depend on `orders`'s event group:

```java
// src/main/java/com/acme/shop/notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders :: events"
)
package com.acme.shop.notifications;
```

Architectural JUnit test independent of HTTP/servers/databases:

```java
// src/test/java/com/acme/shop/ArchitectureVerificationTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ArchitectureVerificationTest {

    @Test
    void discoversExpectedModules() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertTrue(modules.getModuleByName("orders").isPresent());
        assertTrue(modules.getModuleByName("notifications").isPresent());
    }

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks:

1. **Cyclic dependencies** between application modules.
2. **Access to internal types** of other modules under the closed module model.
3. **`allowedDependencies` constraints** when declared by the source module.

If `orders` later uses a separate `payments` application module instead of owning its own HTTP adapter, define a **proper public API** for `payments` and verify the `orders → payments` edge. Mocking an interface in tests does not legitimize directly importing `payments.internal.HttpPaymentClient`.

**Distinction:** tests with fake clocks/IDs/clients prove **behavior under controlled conditions**; architectural tests prove **module relationships are valid**. Neither replaces the other.

## 21. Context Cache and Data Isolation Between Tests

Spring TestContext can cache the `ApplicationContext` and reuse singleton beans. This matters whenever fixtures are not stateless:

- `Clock.fixed(...)` is an immutable time source, safer than a mutable clock.
- The `() -> FIXED_ID` generator is stateless, yet **unsuitable if creating multiple DB-persisted entities**.
- An `AtomicLong`-based generator is stateful; the same context retains the counter across test methods.
- Mockito mocks have reset support per Spring TestContext; when changing configuration/reset policies, understand actual version lifecycles.
- A stateful fake HTTP server (request journal, queued responses) must reset between tests or isolate servers/contexts.

### Why field names/qualifiers matter?

With bean override mechanisms, the field name can participate in bean selection when multiple candidates exist. It can also contribute to the **context cache key**. If multiple tests want to share a context, use consistent field names and qualifiers rather than naming the same bean arbitrarily differently in each test.

### When to use @DirtiesContext?

`@DirtiesContext` can force Spring to refresh the context, but slows tests down. Prefer:

1. Stateless fakes.
2. Resetting state in `@BeforeEach`.
3. Separating test classes by distinct configurations/fixture types.
4. Dirtying the context only when state cannot be safely restored in a simpler way.

If tests run in parallel, strictly avoid shared mutable fake clocks/generators without explicit concurrency isolation.

## 22. Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Test must compare timestamps with tolerance windows | Service calls `Instant.now()` directly | Inject `Clock`; test with `Clock.fixed(...)` |
| Test fails intermittently at date/deadline boundaries | Uses real JVM timezone/clock | Inject `Clock` and business `ZoneId` |
| ID in receipt differs from ID in event | Service calls generator multiple times | Use deterministic fake ID and assert same ID throughout |
| Multi-order test hits unique-key violation | Fake generator always returns one ID | Use a sequence with distinct IDs; test constraints separately |
| `NoUniqueBeanDefinitionException` for `Clock` | `@Import` adds a second Clock without overriding | Use `@TestBean`, or intentional qualifier/primary |
| `@TestBean(enforceOverride=true)` cannot find bean | Production bean not registered in test scope or wrong name | Check `@Bean`, component scan, and bean name |
| `@MockitoBean(enforceOverride=true)` fails | No `PaymentClient` bean to replace | Check adapter, bootstrap mode, and type/qualifier |
| `@MockitoBean` cannot pick which bean | Multiple implementations of the same type | Specify bean name/`@Qualifier` |
| Test accidentally makes real network calls | Test mocked wrong interface/bean or loaded real adapter | Verify actual injected bean; mock the right port |
| Mock test passes yet JSON mapping is broken | Real HTTP adapter never ran | Write an HTTP contract test with a stub server |
| `PublishedEvents` sees no event | Service did not publish, payment rejected, or publisher was replaced | Keep real publisher; stub the approval branch |
| Consumer does not react even though event was published | `STANDALONE` excludes consumer, or async/transaction mismatch | Write consumer/`Scenario` test with real commit |
| DB test fails when reusing fixed ID | Test data not cleaned up or duplicate ID | Reset fixtures, isolate data, use sequential IDs |
| Test using mocks passes yet `verify()` errors | Production code violates public API/module dependencies | Fix architectural code, not just test config |
| Test A affects Test B | Shared singleton fixture/mock state, context cache | Reset state; keep tests independent |

### Investigation sequence

1. Identify **which modules the test loads**: `STANDALONE` or expanded dependencies.
2. Verify **the production bean exists** before overriding; inspect names and types.
3. Distinguish **adding a `@Bean`** from **bean overrides (`@TestBean`/`@MockitoBean`)**.
4. Check whether the real service **injects Clock/generator/client** or still calls static APIs directly.
5. Check time zones, fixed instants, fake IDs, and Mockito stubbing cases.
6. Run assertions on **outcomes, event payloads, and interactions**, not just `contextLoads()`.
7. When real HTTP/DB behavior is needed, write adapter/integration tests with suitable test infrastructure.
8. Check whether context caching or mutable fixtures cause cross-test interference.
9. Run `ApplicationModules.verify()` to separate architectural bugs from test runtime bugs.

## 23. CI Quality Gate: Separating Fast Tests from Infrastructure Tests

A pipeline should have multiple tiers rather than forcing every use-case test onto the network:

```mermaid
flowchart TD
    PR["Pull request"] --> COMPILE["Compile + verify model"]
    COMPILE --> ARCH{"ApplicationModules.verify() passes?"}
    ARCH -->|"No"| FAIL["Block merge / fix errors"]
    ARCH -->|"Yes"| MOD["Module tests<br/>Clock.fixed + fake ID + PaymentClient mock"]
    MOD --> PASS{"Outcomes, events, interactions valid?"}
    PASS -->|"No"| FAIL
    PASS -->|"Yes"| HTTP["HTTP contract tests<br/>real client + mock server"]
    HTTP --> DB["DB/event/transaction integration tests"]
    DB --> GATE{"All quality gates pass?"}
    GATE -->|"No"| FAIL
    GATE -->|"Yes"| MERGE["Allow merge per workflow"]
```

| Test group | External dependencies | Issues caught |
| --- | --- | --- |
| Architecture test | No Docker/network needed | Internal imports, cycles, dependencies outside allowlist |
| Deterministic module test | Fixed clock, fake ID, Mockito client | Business logic, event payloads, client calls |
| HTTP contract test | Mock HTTP server, dynamic test port | Serialization, HTTP statuses, request format, timeouts |
| Repository/transaction test | Test database/Testcontainers | SQL, schema, locking, unique constraints, commits |
| Consumer/event integration | Real listeners and event/transaction infrastructure | Event delivery, side effects, retries |

### Example CI commands

```bash
# Maven project with configured test/integration tasks:
./mvnw verify

# Or Gradle with integration suites wired to check:
./gradlew check
```

Commands are illustrative only: Maven `verify` does not automatically run integration tests without matching plugins/categorization; Gradle `check` must also be configured to depend on required test suites. **During authoring of this lesson, Gradle, Maven, Python, or Docker are not executed.**

### Review principles to enforce

- Logic tests do not unintentionally use system clocks, random IDs, or real HTTP networks.
- Tests prove **bean replacement actually occurred**, rather than adding a competing second candidate.
- Mocks/fakes live in the test source set; they do not alter production artifacts.
- `@ApplicationModuleTest` keeps real business services.
- Assertions cover IDs, timestamps, events, and failure branches.
- HTTP/DB integration tests still run whenever adapters or schemas change.
- The quality gate runs `ApplicationModules.verify()` independently of runtime tests.

## 24. Practice Exercise: Designing Three Replacement Points

A ticketing application has:

```text
com.example.ticket
├── TicketApplication.java
├── booking/
│   ├── BookingOperations.java
│   ├── BookingReceipt.java
│   └── internal/
│       ├── BookingService.java
│       ├── BookingIdGenerator.java
│       └── PaymentGateway.java
└── notifications/
    └── internal/BookingConfirmedListener.java
```

`BookingService` uses:

```java
Clock clock;
BookingIdGenerator idGenerator;
PaymentGateway paymentGateway;
```

Production supplies `Clock.systemUTC()`, a random UUID generator, and a real HTTP payment gateway. The team wants to test a ticket booked at `2026-11-26T08:00:00Z`, ID `00000000-0000-0000-0000-000000000123`, with payment returning `APPROVED`.

### Questions

1. Why should timestamps not be asserted against `Instant.now()` inside the test?
2. What is the benefit of injecting `Clock` instead of calling `Instant.now()` in `BookingService`?
3. Why should `BookingIdGenerator` be an injectable dependency?
4. If the test books only **one** ticket, is a generator returning a fixed UUID reasonable? When is it not reasonable?
5. If production already has `@Bean Clock clock()` and a test `@Import`s `@Bean Clock fixedClock()`, what risk occurs?
6. What extra assurance does `@TestBean(enforceOverride = true)` give compared to the default?
7. For `PaymentGateway`, when should you choose `@MockitoBean` instead of a stateful fake?
8. Does mocking `PaymentGateway` prove the adapter hits the right HTTP endpoint and deserializes JSON properly?
9. To test the real adapter, what test component should be added and how should its dynamic URL be provided?
10. If `PublishedEvents` records `BookingConfirmed`, can you conclude `notifications` sent an email?
11. If the test needs to verify database unique constraints, should you use a single-ID fake generator and a mocked repository?
12. A service uses `@Transactional`, and we replace the service itself with `@TestBean` — what might be lost?
13. If `booking` imports `notifications.internal.EmailSender`, do a fake clock and mocked payment make that dependency valid?
14. Propose a three- or four-tier quality gate for pull requests modifying booking code.

### Answers and Explanations

1. `Instant.now()` changes whenever the test runs; exact comparisons become flaky, while wide tolerances mask bugs. Use a fixed clock.
2. Controls time, time zones, and boundary logic; assertions run deterministically without sleeping.
3. Can return a known ID to verify consistency across receipts, payment requests, events, and the database; production still uses the real generator.
4. **Yes** for a single use case. **No** when creating multiple DB-persisted records or testing uniqueness; use a distinct ID sequence or the production generator there.
5. Two beans of type `Clock` can make injection ambiguous; `@Import` does not automatically override production beans.
6. The test fails if the target bean does not actually exist, preventing silent creation of a new bean.
7. When you only need to stub success/failure outcomes and verify calls; a stateful fake fits multi-step simulations and must reset state explicitly.
8. **No.** Mocking the interface sends no HTTP requests. Write an HTTP contract test with the real adapter.
9. Use a mock HTTP server/WireMock on a dynamic port; supply the base URL via `@DynamicPropertySource` or appropriate test properties and assert HTTP requests/responses.
10. **No.** `PublishedEvents` verifies the producer; the consumer needs its own module/integration test, including transaction/async checks where applicable.
11. Never mock the repository when testing unique constraints. Use a real DB, clear seed/cleanup logic, and a generator providing suitable data to test collisions.
12. A bean replaced by a test instance may lack Spring AOP advice like `@Transactional`; the test no longer exercises the real service.
13. **No.** Internal APIs remain restricted by Spring Modulith; fix the design and run `ApplicationModules.verify()`.
14. Architecture `verify()`; deterministic module tests; HTTP contract tests; and appropriate DB/event/integration tests, all acting as pre-merge quality gates.

### Advanced Practice

Write two `@ApplicationModuleTest` classes:

1. `BookingApprovedTest` using a fixed clock + fixed ID + payment mock returning success; assert the receipt, event payload, and single payment call.
2. `BookingRejectedTest` using the same clock/ID style while the payment mock declines; assert no `BookingConfirmed` event is published.

Then design an **HTTP adapter test** with a mock server on a dynamic mapped port and a **database integration test** verifying booking unique constraints. Explain why splitting these four tests is usually clearer than a single `@SpringBootTest` booting the whole system with uncontrolled fakes.

## 25. Pre-Merge Checklist

- [ ] Business code uses an injected `Clock`, avoiding direct time calls where deterministic testing is needed.
- [ ] The ID generator is extracted behind an interface or equivalent injectable dependency.
- [ ] External clients sit behind contracts; HTTP details do not leak into domain services.
- [ ] `@ApplicationModuleTest` sits in the target module's package and chooses an appropriate bootstrap mode.
- [ ] Beans to replace are overridden **by exact name/type**, not merely shadowed by adding competing beans.
- [ ] On Spring Framework 6.2+, `@TestBean` factories are parameterless `static` methods and `@MockitoBean` targets the right candidate.
- [ ] `enforceOverride=true` is used wherever tests must prove a production bean exists.
- [ ] Fixed clocks specify explicit instants and zones; global timezones are not mutated.
- [ ] Fixed IDs are used only when matching entity counts in tests; artificial DB collisions are avoided.
- [ ] Mockito stubs and fake state are isolated/reset between test methods.
- [ ] Real business services are not replaced by mocks when testing service logic or AOP/transactions.
- [ ] Real `ApplicationEventPublisher` is retained when verifying `PublishedEvents`.
- [ ] HTTP clients are verified by separate adapter/contract tests when required.
- [ ] Databases/transactions and event consumers are tested with real infrastructure at the proper level.
- [ ] `ApplicationModules.of(...).verify()` and module-set assertions run in CI.
- [ ] CI separates fast tests from integration tests and does not rely on production networks or real secrets.

**Key takeaway:** Replacing `Clock`, `OrderIdGenerator`, and `PaymentClient` **stabilizes volatile inputs** in module tests. Use `Clock.fixed(...)` and deterministic ID generators for assertions, `@MockitoBean` to control external clients, and `@TestBean` to override production beans with test implementations when supported by your Spring stack. **Do not confuse adding beans with replacing beans, do not mock away business logic under test, and do not treat passing tests as sole proof of architecture.** `ApplicationModules.verify()` protects module boundaries; module/event/HTTP/DB tests verify behavior across their respective runtime boundaries.

## References

- [Spring Framework Reference — @TestBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-testbean.html)
- [Spring Framework Reference — @MockitoBean and @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html)
- [Spring Framework Reference — Bean Overriding in Tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/bean-overriding.html)
- [Spring Framework Reference — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Boot Reference — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Java SE API — java.time.Clock](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html)
