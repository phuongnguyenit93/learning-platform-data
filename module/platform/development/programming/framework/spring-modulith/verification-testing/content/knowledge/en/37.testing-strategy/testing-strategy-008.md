# Choosing Mocks When the Boundary Is Clear Enough

## 1. Deciding on Mocks by Asking: Which Side of the Boundary Holds the Bug?

When testing Spring Modulith, **choose mocks when the test needs to verify how a module uses a clearly defined contract, without needing to reproduce the implementation behavior of a dependency beyond that contract**.

Suppose the `orders` module needs to send a capture request to an external payment service. The use case is responsible for:

1. Verifying the order is awaiting payment.
2. Calling `PaymentGateway.capture(...)` with the right `orderId`, `amount`, and idempotency key.
3. If the gateway declines or fails, not recording a successful payment.
4. If the gateway succeeds, updating the order and publishing `OrderPaid` per contract.

In a **use-case orchestration unit test**, we need to control whether the gateway returns success or failure while checking whether the service calls the port properly and preserves invariants. In that case, **mocking the gateway makes sense**: the test needs no real PSP, TLS, network, or PSP database.

However, if the question is "how does the HTTP adapter actually send JSON/headers, handle timeouts, or map 409 errors?", mocking **directly at** the `PaymentGateway` interface cannot catch bugs inside the HTTP adapter. Then you must test the adapter with an HTTP stub server or a real service test, depending on the contract to prove.

| Test question to answer | Is the boundary clear enough? | Primary choice |
| --- | --- | --- |
| Does the service call `capture(orderId, amount, key)` once for a valid order? | Yes: port input/output and error contracts are clear | Mockito mock `PaymentGateway` |
| Does the service keep the order unpaid if the gateway errors? | Yes: failure contract is clear | Mockito mock port; assert state/invariants |
| Does the module actually emit `OrderPaid` in the Spring context? | Never replace event bus with a mock if this is the goal | `@ApplicationModuleTest` + `PublishedEvents` |
| Does a listener handle `PaymentCaptured` and commit DB? | Event/state boundaries must execute for real | `@ApplicationModuleTest` + `Scenario` + real repository/query |
| Does the HTTP client serialize payload, headers, statuses, and retries properly? | Mocking the port skips the adapter | HTTP stub server / adapter contract test |
| Does PostgreSQL enforce unique constraints and transaction isolation? | Mocking the repository does not emulate the DB | Testcontainers PostgreSQL |
| Do Kafka/RabbitMQ handle routing, groups/acks, and retries properly? | Mocking the sender does not emulate the broker | Broker integration test |
| Is the dependency an internal module with a public API/event? | Mock **only when** isolating the caller against the contract | Consider module tests and contract-verifying integration tests |

**Minimal principle:** mock at **the point where the test's responsibility ends**. Never mock the very behavior, transaction, event dispatch, or persistence that the test claims to verify.

This topic belongs to the **Choosing a Testing Strategy** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` track. The track uses `ApplicationModules` to guard architectural boundaries and `@ApplicationModuleTest` to verify module behavior, events, and databases, paired with CI quality gates to prevent invalid dependencies and regressions. Mocking is one choice within that strategy, not a replacement for all other checks.

## 2. Making the Boundary Clear Enough Before Creating a Mock

An interface is not automatically a good boundary. A clear enough boundary must specify **input semantics**, **outputs**, **failures**, and **ownership**.

For example, the `orders` module owns a port for sending capture requests:

```java
// File: com/example/shop/orders/spi/PaymentGateway.java
package com.example.shop.orders.spi;

import java.math.BigDecimal;
import java.util.UUID;

public interface PaymentGateway {

    CaptureReceipt capture(
            UUID orderId,
            BigDecimal amount,
            String idempotencyKey);
}
```

```java
// File: com/example/shop/orders/spi/CaptureReceipt.java
package com.example.shop.orders.spi;

public record CaptureReceipt(String providerReference) {}
```

The contract must be stated concretely:

- `orderId` identifies an order belonging to the current request.
- `amount` is the amount in the agreed currency/unit; this example omits currency to focus on mocking strategy. Production should model currency explicitly.
- `idempotencyKey` must remain stable when **retrying the same logical request**, yet independent across distinct business requests.
- `CaptureReceipt.providerReference` is the reference confirmed by the PSP, not proof that the local DB committed.
- An exception defined by the contract indicates the gateway did not confirm success; for timeout errors where PSP outcome is unknown, the domain also needs an "indeterminate/reconcile" state rather than assuming "not charged."

If a contract merely says "call payment API and return Boolean," mocking `true`/`false` turns tests green easily without reflecting retries, duplicates, timeouts, or provider references. Clarify the contract **before** designing test doubles.

### 2.1. Placing the port on the right side of the Modulith architecture

`PaymentGateway` is a port required by the `orders` use case. The adapter implementing PSP communication may live in an infrastructure package inside the owning module or in a cleanly separated module. Tests in `orders` should know **the interface**, not import HTTP client classes or private repositories of another module.

This is the desired dependency direction:

```mermaid
flowchart LR
    T["Checkout service in orders"] --> P["PaymentGateway port"]
    A["HTTP adapter / PSP client"] --> P
    A --> X["External payment service"]
    U["Unit test / module test"] --> P
    C["Adapter contract test"] --> A
```

The diagram shows type/contract dependency direction. At runtime, dependency injection wires the adapter into the port; when testing the use case in isolation, Mockito stands in for the adapter.

**Do not** invent a fake port just to test a private method within the same module and call it an architectural boundary. For internal domain logic, normally call the real method so the check retains value.

### 2.2. Sample service to verify

```java
// File: com/example/shop/orders/OrderStore.java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderStore {
    boolean awaitingPayment(UUID orderId);
    void markPaid(UUID orderId, String providerReference);
}
```

```java
// File: com/example/shop/orders/events/OrderPaid.java
package com.example.shop.orders.events;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPaid(
        UUID eventId,
        UUID orderId,
        String providerReference,
        BigDecimal amount) {}
```

```java
// File: com/example/shop/orders/CheckoutApplicationService.java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

import com.example.shop.orders.events.OrderPaid;
import com.example.shop.orders.spi.CaptureReceipt;
import com.example.shop.orders.spi.PaymentGateway;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CheckoutApplicationService {

    private final OrderStore orders;
    private final PaymentGateway gateway;
    private final ApplicationEventPublisher events;

    public CheckoutApplicationService(
            OrderStore orders,
            PaymentGateway gateway,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.gateway = gateway;
        this.events = events;
    }

    @Transactional
    public void capture(
            UUID orderId,
            BigDecimal amount,
            String idempotencyKey) {

        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        if (!orders.awaitingPayment(orderId)) {
            throw new IllegalStateException("Order is not awaiting payment");
        }

        CaptureReceipt receipt =
                gateway.capture(orderId, amount, idempotencyKey);

        orders.markPaid(orderId, receipt.providerReference());

        events.publishEvent(new OrderPaid(
                UUID.randomUUID(),
                orderId,
                receipt.providerReference(),
                amount));
    }
}
```

This is a **sample service for learning test-level selection**. It is not yet a complete production payment architecture. Specifically, a network call inside a DB transaction can hold locks for too long; if the PSP captures payment while the DB commit fails, a JDBC transaction **cannot** roll back the PSP. Real applications need idempotency/reconciliation, transaction boundaries, outbox, or appropriate workflows. Mocks verify some orchestration branches, **without proving end-to-end payment safety**.

The `public` types in the example belong in separate Java files as annotated. Real projects must provide an `OrderStore` implementation and matching Spring configuration.

## 3. Mockito Unit Test: Mock the Right Gateway, Measure Service Outcomes

A unit test needs no Spring context when the goal is solely how the service handles port responses. The Mockito Jupiter extension creates mocks, while `CheckoutApplicationService` is instantiated via its real constructor.

### 3.1. Gateway succeeds: verify arguments and event payload

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.util.UUID;

import com.example.shop.orders.events.OrderPaid;
import com.example.shop.orders.spi.CaptureReceipt;
import com.example.shop.orders.spi.PaymentGateway;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.context.ApplicationEventPublisher;

@ExtendWith(MockitoExtension.class)
class CheckoutApplicationServiceTest {

    @Mock OrderStore orders;
    @Mock PaymentGateway gateway;
    @Mock ApplicationEventPublisher events;

    CheckoutApplicationService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutApplicationService(
                orders, gateway, events);
    }

    @Test
    void capturesOnlyForTheCurrentOrderAndPublishesContract() {
        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("125000.00");
        String requestKey = "capture-" + UUID.randomUUID();

        when(orders.awaitingPayment(orderId)).thenReturn(true);
        when(gateway.capture(orderId, amount, requestKey))
                .thenReturn(new CaptureReceipt("psp-ref-123"));

        service.capture(orderId, amount, requestKey);

        verify(orders).awaitingPayment(orderId);
        verify(gateway, times(1))
                .capture(orderId, amount, requestKey);
        verify(orders).markPaid(orderId, "psp-ref-123");

        ArgumentCaptor<OrderPaid> published =
                ArgumentCaptor.forClass(OrderPaid.class);

        // OrderPaid is a Java record, not extending ApplicationEvent:
        // the publishEvent(Object) overload is invoked.
        verify(events).publishEvent(published.capture());

        OrderPaid event = published.getValue();
        assertThat(event.eventId()).isNotNull();
        assertThat(event.orderId()).isEqualTo(orderId);
        assertThat(event.providerReference())
                .isEqualTo("psp-ref-123");
        assertThat(event.amount())
                .isEqualByComparingTo(amount);
    }
}
```

**What this test measures:** the service passes the right arguments to the boundary, records the provider reference returned by the gateway, and asks to publish `OrderPaid` with the right payload. It needs no network or real DB.

**What this test does not measure:** that the DB transaction committed, a real listener received the event, the Event Publication Registry recorded/completed the publication, or the HTTP adapter transmitted the right request. Mocking `ApplicationEventPublisher` in an **orchestration unit test** makes sense because the goal is the service's *publishing intent*. In module tests aiming to verify real event dispatch, never mock the publisher.

### 3.2. Gateway fails: do not record successful payment

```java
@Test
void doesNotMarkPaidOrPublishWhenGatewayFails() {
    UUID orderId = UUID.randomUUID();
    BigDecimal amount = new BigDecimal("125000.00");
    String key = "capture-" + UUID.randomUUID();

    when(orders.awaitingPayment(orderId)).thenReturn(true);
    when(gateway.capture(orderId, amount, key))
            .thenThrow(new IllegalStateException("PSP unavailable"));

    assertThatThrownBy(() -> service.capture(orderId, amount, key))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("PSP unavailable");

    verify(orders, never())
            .markPaid(any(UUID.class), anyString());
    verifyNoInteractions(events);
}
```

This test belongs **inside `CheckoutApplicationServiceTest`** above and needs the `assertThatThrownBy` import from AssertJ. `IllegalStateException` is an illustrative exception, not a recommended PSP error contract. In real code, classify timeouts/declines/unknown outcomes instead of treating "any exception means no charge."

Here, mocking ensures the test exercises **the exact failure branch** without breaking an external service to simulate network errors.

### 3.3. Invalid precondition: gateway is never called

```java
@Test
void rejectsOrderThatIsNotAwaitingPayment() {
    UUID orderId = UUID.randomUUID();
    BigDecimal amount = new BigDecimal("125000.00");
    String key = "capture-" + UUID.randomUUID();

    when(orders.awaitingPayment(orderId)).thenReturn(false);

    assertThatThrownBy(() -> service.capture(orderId, amount, key))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("not awaiting");

    verifyNoInteractions(gateway);
    verifyNoInteractions(events);
    verify(orders, never())
            .markPaid(any(UUID.class), anyString());
}
```

Such a test helps guard the rule "never call the external dependency when domain preconditions fail." However, **do not mock every object** just because Mockito can mock it: `Money`, `OrderStatus`, or domain value objects should be used for real to verify domain rules.

### 3.4. Avoid assertions over-coupled to implementation

`verify(gateway, times(1))` is valuable when "one logical request never sends twice" is a use-case contract. Yet placing `verifyNoMoreInteractions(orders, gateway, events)` in every test can turn tests red just because the service adds a legitimate query or logging/metrics call. Only verify **contract-significant interactions**; prefer state and event payloads over helper method order.

## 4. `@ApplicationModuleTest`: Mock External Port, Keep Service, Database, and Events Real

The unit test in section 3 mocked both `OrderStore` and the event publisher to test orchestration. At the **module test** level, when the goal is proving the `orders` module updated state and emitted a Spring event, **keep those components real** and replace only the external `PaymentGateway` dependency.

With Spring Framework 6.2+ (typically paired with Spring Boot 3.4+), `@MockitoBean` creates or overrides a bean in the Spring TestContext:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.util.UUID;

import com.example.shop.orders.events.OrderPaid;
import com.example.shop.orders.spi.CaptureReceipt;
import com.example.shop.orders.spi.PaymentGateway;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class CheckoutModuleWithGatewayMockTests {

    @MockitoBean PaymentGateway gateway;

    @Autowired CheckoutApplicationService checkout;
    @Autowired OrderFixture fixture;
    @Autowired OrderQueries queries;

    @Test
    void persistsOrderAndPublishesEventForGatewayReceipt(
            PublishedEvents publishedEvents) {

        BigDecimal amount = new BigDecimal("125000.00");
        UUID orderId = fixture.awaitingPaymentAndCommit(amount);
        String key = "capture-" + UUID.randomUUID();
        String reference = "psp-" + UUID.randomUUID();

        assertThat(queries.paymentOf(orderId).orElseThrow().paid())
                .isFalse();

        when(gateway.capture(orderId, amount, key))
                .thenReturn(new CaptureReceipt(reference));

        checkout.capture(orderId, amount, key);

        OrderPaymentView result =
                queries.paymentOf(orderId).orElseThrow();

        assertThat(result.paid()).isTrue();
        assertThat(result.providerReference())
                .isEqualTo(reference);

        assertThat(publishedEvents.ofType(OrderPaid.class)
                .matching(OrderPaid::orderId, orderId))
                .isNotEmpty();

        verify(gateway).capture(orderId, amount, key);
    }
}
```

In this example, the project must supply these **self-defined APIs and test support**:

```java
// File: com/example/shop/orders/OrderPaymentView.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPaymentView(
        UUID orderId, boolean paid, String providerReference) {}
```

```java
// File: com/example/shop/orders/OrderQueries.java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;

public interface OrderQueries {
    Optional<OrderPaymentView> paymentOf(UUID orderId);
}
```

```java
// Test support in package com.example.shop.orders.
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

interface OrderFixture {
    UUID awaitingPaymentAndCommit(BigDecimal amount);
}
```

**Requirements for the test to work properly:**

1. The test class resides in the `orders` module so `@ApplicationModuleTest` picks the right module.
2. Implementations of `OrderStore`, `OrderQueries`, `OrderFixture`, schema/database, and transaction manager exist in the test context.
3. `awaitingPaymentAndCommit(...)` genuinely commits the baseline before services/readers in another transaction need it; `saveAndFlush()` does not equal commit.
4. `@MockitoBean` overrides only the external `PaymentGateway` port; it does not mock `CheckoutApplicationService`.
5. If multiple beans share the type, specify name/qualifier; if the goal is **requiring replacement** of an existing real bean, consider `@MockitoBean(enforceOverride = true)` per framework version. By default, the annotation can **create** a mock bean when none exists in the context.
6. The sample code has no configuration to run `AFTER_COMMIT` listeners automatically; the test only proves state and publication **according to the producer's configured behavior**.
7. Fixtures commit or clean up by ID/namespace; never call `deleteAll()` on a shared DB.

**On older Spring Boot/Spring Framework versions**, you may see Boot's `@MockBean` instead of Framework's `@MockitoBean`. `@MockBean` was deprecated in Boot 3.4; choose the annotation matching your stack and never copy both into the same test.

### 4.1. Why is `PublishedEvents` better than mocking the event publisher here?

Spring Modulith's `PublishedEvents` lets the test observe **real events published inside the test context**. If you declare `@MockitoBean ApplicationEventPublisher`, the test only verifies a mock call while replacing the very event publication mechanism you wanted to test.

When the goal is **producer output**, observe the exact event type and correlation ID; when the goal is **post-event consumers**, use `Scenario` and state assertions in the consumer module. A producer test showing `OrderPaid` does not prove a subscriber listener committed.

### 4.2. Keeping mocks at narrow boundaries also keeps architecture clean

If `orders` exposes a public event contract, `orders.events` can be published as a named interface for other modules:

```java
// File: com/example/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

If `notifications` only needs `OrderPaid`, it should depend on the named interface rather than importing `orders.internal.OrderRepository`. Mocking an external gateway **does not** exempt checking the dependency graph; `ApplicationModules.verify()` must still run.

## 5. Event Consumer: Mock External Services, **Never** Mock Internal Event Delivery

When testing a consumer of a Spring application event, let Spring dispatch the real event. Mock only an external port that the listener depends on, such as `FraudScreening` (if its allow/deny contract is clear).

Assume the `orders` module receives a public event from `payments.events`:

```java
// File: com/example/shop/payments/events/PaymentCaptured.java
package com.example.shop.payments.events;

import java.math.BigDecimal;
import java.util.UUID;

public record PaymentCaptured(
        UUID eventId,
        UUID orderId,
        String providerReference,
        BigDecimal amount) {}
```

Consumer module's port:

```java
// File: com/example/shop/orders/spi/FraudScreening.java
package com.example.shop.orders.spi;

import java.math.BigDecimal;
import java.util.UUID;

public interface FraudScreening {
    boolean allow(UUID orderId, BigDecimal amount);
}
```

Example test:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;

import com.example.shop.orders.spi.FraudScreening;
import com.example.shop.payments.events.PaymentCaptured;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class PaymentCapturedConsumerTests {

    @MockitoBean FraudScreening screening;

    @Autowired OrderFixture fixture;
    @Autowired OrderQueries queries;

    @Test
    void listenerUpdatesCurrentOrderAfterApprovedEvent(
            Scenario scenario) {

        BigDecimal amount = new BigDecimal("125000.00");
        UUID orderId = fixture.awaitingPaymentAndCommit(amount);
        UUID eventId = UUID.randomUUID();
        String reference = "provider-" + UUID.randomUUID();

        when(screening.allow(orderId, amount)).thenReturn(true);

        assertThat(queries.paymentOf(orderId).orElseThrow().paid())
                .isFalse();

        scenario.publish(new PaymentCaptured(
                        eventId, orderId, reference, amount))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> queries.paymentOf(orderId),
                        view -> view.filter(v ->
                                v.paid()
                                && reference.equals(
                                        v.providerReference()))
                                .isPresent())
                .andVerify(view -> {
                    OrderPaymentView paid = view.orElseThrow();

                    assertThat(paid.orderId()).isEqualTo(orderId);
                    assertThat(paid.providerReference())
                            .isEqualTo(reference);
                });

        verify(screening).allow(orderId, amount);
    }
}
```

This test **is only a conditional integration skeleton**: the `orders` module must have a real listener receiving `PaymentCaptured`, calling `FraudScreening.allow(...)` before updating the order, and committing in a proper transaction; `OrderQueries` must observe the new state. If the handler uses `@TransactionalEventListener(AFTER_COMMIT)`, the publishing path must commit a transaction. Class, port, fixture, and query names are **illustrative application code**, not generated Spring Modulith APIs.

**Upgrading the oracle when business rules require:** the read model should include `processedEventId` and `amount` so predicates/assertions match **the scenario's exact `eventId`**, not merely the provider reference. In the current example, `reference` is freshly generated per test, reducing false-pass risk; production-grade integration tests should still verify full correlation/invariants per contract.

### 5.1. Why not mock `ApplicationEventPublisher` or the listener?

If you mock the publisher, `Scenario.publish(...)` no longer guarantees the real listener runs. If you mock the listener itself, you only measure that a method was called, missing transaction visibility, retries, DB state, or broken event mapping.

Mocking **the external port** lets you control one input condition; the Spring Modulith parts under proof — event dispatch, listener orchestration, and public state — stay real code.

### 5.2. Negative assertions require a completion signal

To verify "fraud was rejected so no `OrderPaid`/DB write occurred," reading the database **immediately after publish** and seeing no update is not enough: the listener might simply not have run yet.

Wait for the event attempt to finish or reach a terminal state like `REJECTED` before asserting "no payment side effect." Calling Mockito `verify(screening, never())` immediately after publish can also false-PASS if the listener is still queued. Pick a completion signal matching the contract rather than `Thread.sleep(...)`.

## 6. Mock, Stub, Fake, or Spy: Picking the Right Double for Evidence

Terms are easily mixed up. A Mockito mock can provide stubbed answers and support interaction verification; the choice should follow **what the test wants to observe**.

| Technique | Appropriate when | Inappropriate when |
| --- | --- | --- |
| **Mockito mock** | Need to control external port success/failure and verify key calls | Need to verify the real implementation of an external adapter |
| **Simple stub** | Static input→output without needing call-count verification | Want to catch call counts, order, or idempotency keys |
| **In-memory fake** | Need simple stateful behavior for a test-owned dependency | DB constraints/locking or event durability depend on real engines |
| **Spy** | Need to observe a real implementation while letting it run | Risk of unwanted side effects or stubbing calling real methods |
| **Real adapter + stub server** | Need client HTTP methods/headers/bodies/error mapping | Need production server behavior outside stub contract |
| **Testcontainers** | Need real SQL dialects, broker semantics, networked dependencies | Pure domain rules or port interactions already provide enough evidence |

### 6.1. Mock by contract, not by implementation detail

Good:

```java
verify(gateway).capture(orderId, amount, requestKey);
verify(orders).markPaid(orderId, providerReference);
```

Because these are two meaningful responsibilities. Brittle:

```java
verify(orderHelper, times(3)).normalizeOrderId(any());
verify(logger, times(2)).debug(anyString());
```

If the test does not care about internal normalization/logging, these verifications lock down implementation details and break valid refactorings.

### 6.2. Do not let Mockito default return values decide business outcomes

An unstubbed mock returns `null`, `false`, `0`, or empty collections depending on return type/Mockito mode. If `screening.allow(...)` returns `false` by default, a fraud-rejection test can turn green **without proving the stub was ever configured**.

Be explicit:

- Stub **the right arguments** and verify the call.
- When using matchers, avoid overly broad `any()` that hides wrong order/correlation IDs.
- For important return values, assert state/events carry the exact provider reference.
- Avoid sprinkling `lenient()` broadly to mask unused stubs; Mockito strict stubbing helps catch dead test setup.

### 6.3. For stateful domains, a fake can be clearer than long mock chains

When testing a multi-step workflow, a fresh `InMemoryOrderStore` created **per test method** can show state transitions more clearly than a dozen `when(...).thenReturn(...)` calls. However, fakes never claim to verify DB transactions/constraints. Add adapter integration tests whenever those semantics affect correctness.

## 7. Two Major Traps: Async and Transactions

Boundary mocks can make tests steadier because external calls return instantly. Yet **instant mock responses do not reproduce real dependencies' latency, retries, or unknown outcomes**.

### 7.1. Never use `verify(..., timeout(...))` as a substitute for business completion

Mockito supports waiting for invocations:

```java
verify(screening, timeout(2000)).allow(orderId, amount);
```

This only proves Mockito observed a call within the time window; it **does not** prove the listener committed its transaction, the broker acknowledged, the registry publication completed, or all callbacks finished.

When tests need post-event state, use `Scenario` to await the public read model. When verifying completion of **a second retry** or absence of duplicate side effects, await the terminal/completion signal of that logical event attempt before asserting. Never use a fixed sleep.

### 7.2. Mocking the gateway does not fix transaction boundary bugs

In the sample service, `@Transactional` rolls back local DB writes on local exceptions; however, an external PSP that already captured funds **cannot roll back with JDBC**. Unit tests with mocks alone cannot prove distributed transactions or idempotency.

If the listener uses `@TransactionalEventListener(AFTER_COMMIT)`, a test method with default `@Transactional` rollback can also prevent the listener from running. Raising `verify(timeout(...))` will not fix the root cause: inspect publisher/fixture transactions and real commits.

### 7.3. Mock beans and Spring TestContext caching

`@MockitoBean` replaces a bean inside the test context. Tests with equivalent configurations can reuse the `ApplicationContext`, while mocks are managed/reset per the framework's Spring TestContext mechanics. Still, avoid:

- Two concurrent tests **re-stubbing** the same mock bean in a shared context.
- An async listener from test A still calling the mock after test B reset/re-stubbed it.
- Static recorders or singleton fakes retaining events from earlier tests.
- Sprinkling `@DirtiesContext` everywhere just to hide uncleaned callbacks/fixtures.

Prefer scenario-scoped data and correlation IDs, wait for quiescence before teardown, and choose separate contexts or serialized execution when mocks carry mutable contracts unsafe to share.

### 7.4. Do not mock the very Spring mechanism you mean to verify

For `SPRING_MODULITH_VERIFICATION_TESTING`:

- Need to verify the dependency graph? Use `ApplicationModules.verify()`, never mock the class/module graph.
- Need to verify Spring event dispatch? Use real events, `PublishedEvents`, or `Scenario`.
- Need to verify durable Event Publication Registry? Use provider/DB integration tests; a mock registry does not prove persistence/resubmission.
- Need to verify DB constraints? Use a real DB (e.g., Testcontainers) with real migrations.
- Need to verify the module's PSP error branch? Mock the external payment port per contract.

## 8. Mocks Suffice for the Caller, Yet Adapter Contract Tests Are Still Needed

When unit/module tests mock `PaymentGateway`, you assume the external adapter honors the port contract. If the production adapter renames a JSON field or handles HTTP 409 wrong, every test using mocks may still PASS.

Thus a complete strategy has **two verification directions**:

```mermaid
flowchart LR
    A["Caller: CheckoutApplicationService"] --> P["PaymentGateway port"]
    M["Unit/module test + Mockito"] --> A
    M --> P
    I["Real HTTP adapter"] --> P
    I --> H["Payment provider HTTP endpoint"]
    C["Adapter contract test + stub server"] --> I
    C --> S["Stub server with contract request/response"]
```

### 8.1. Separating caller tests and adapter tests

**Caller test** (mocked port):

- Inputs: order ID, amount, idempotency key.
- Action: return `CaptureReceipt` or deliberate error.
- Assertions: service invokes port properly, updates domain, and emits the right event.

**Adapter contract test** (real HTTP adapter, stub server):

- Inputs: application gateway port and endpoint served by stub server.
- Action: real HTTP request from adapter.
- Assertions: method, path, JSON body, content type, auth header/test token, idempotency header, timeout/error translation, and response parsing.
- No real production PSP needed; stub server can be WireMock or a mock HTTP server with request verification.

**Dependency-integration test** (when real behavior matters):

- Use provider sandboxes per policy or compatible containers when possible.
- Verify behavior only reproducible with real dependencies (routing, persistence, protocol negotiation, transactions).
- Run in a separate job/suite; never use production payment accounts or data.

### 8.2. Contract mismatches that mocks hide

| Mock caller PASSES, yet production breaks | Why mocks missed it | Complementary test |
| --- | --- | --- |
| HTTP adapter sends wrong `Idempotency-Key` header | Mocks know nothing of headers | HTTP adapter contract test |
| JSON amount uses float instead of decimal/string per contract | Mocks receive `BigDecimal`, never serialize | Serialization/HTTP test |
| API returns 409 duplicate yet adapter treats as 500 | Mocks never run status translation | Stub server 409 scenario |
| Timeout yet PSP already charged | Mock exception does not model unknown outcome | Idempotency/reconciliation workflow tests |
| DB unique index never migrated | Mock repository runs no SQL | PostgreSQL/Testcontainers |
| Wrong Kafka consumer group, event misses listener | Mock event sender has no broker | Kafka integration test |
| `@TransactionalEventListener` skipped due to rollback | Mock publisher records call without commit | Spring module/integration test |

**Takeaway:** a mock suffices only when tests make no claims beyond the mocked contract. An adapter contract test closes the "mock right, adapter wrong" gap.

## 9. Modulith Architecture and CI: Placing Mocks at the Right Quality Gate Tier

A `SPRING_MODULITH_VERIFICATION_TESTING` strategy should have multiple tiers without collapsing everything into one giant Spring Boot test.

| Test tier | Real SUT | Mocked dependencies | Valid conclusion |
| --- | --- | --- | --- |
| **Unit service** | `CheckoutApplicationService` | `PaymentGateway`, `OrderStore`, event publisher | Branching, port arguments, publish intent |
| **Module producer** | Service + store/transaction + Spring publisher | External `PaymentGateway` | Business state + published event |
| **Module consumer** | Listener + state/query + Spring dispatch | External `FraudScreening` | Right state after handling event |
| **Adapter contract** | HTTP adapter, serializer/error mapper | Stubbed server endpoint | Wire protocol and mapping |
| **DB integration** | Repository/transactions/constraints | Never mock DB behavior under proof | SQL/transaction correctness |
| **Broker integration** | Producer/consumer adapters + broker | Never mock routing/acks under proof | Transport/retry correctness |
| **Architecture verification** | `ApplicationModules` module graph | None | Valid public dependencies and cycles |

### 9.1. Preserving module boundaries

If `notifications` depends on `orders`'s public `OrderPaid` event:

```java
// File: com/example/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

```java
// File: com/example/shop/notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events")
package com.example.shop.notifications;
```

The code above is illustrative: module/named-interface names must match real layout. Never use Mockito to paper over `notifications` importing `orders.internal.OrderRepository`; that is an architectural violation, not a dependency to mock.

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTests {

    @Test
    void respectsAllowedDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the example's Spring Boot application class. `ApplicationModules.verify()` checks configured boundaries/cycles and rules; it does not prove wire protocols or committed business events.

### 9.2. Which bugs should CI block?

1. **Architecture gate:** `ApplicationModules.verify()` blocks invalid dependencies.
2. **Unit mocks:** verify input/output/failure contracts at external ports, fast.
3. **Module tests:** `@ApplicationModuleTest`, `PublishedEvents`, `Scenario`, and state assertions; mock only out-of-scope dependencies.
4. **Adapter contract tests:** HTTP/JSON/status mapping against stub servers.
5. **Selected integration tests:** PostgreSQL/brokers where fakes miss engine/protocol semantics.
6. **Failure paths:** test rejections/timeouts/unknown outcomes, rollbacks, and idempotency per contract.
7. **Isolation:** fixtures scoped by event/aggregate ID, safe cleanup, no mock state leaking across tests.
8. **Async:** bounded waits and terminal signals; never treat interaction verification as business completion.
9. **Mutation checks:** intentionally alter a critical field or break an adapter in a practice branch; the matching tier must turn red.
10. **Reporting:** on failure, log test/module/event IDs and sanitized info; never log credentials or sensitive PSP data.

**A green mock-only CI suite is not proof that production integrations work.** Conversely, spinning up full real environments in every unit test adds little value when the goal is simply branching around a stable port.

## 10. Checklist, Exercises, and References

### 10.1. Mock decision checklist

- [ ] Can I state clearly **which module or external dependency** the boundary belongs to and who owns the contract?
- [ ] Does the port have clear input/output/failure semantics, including correlation/idempotency where needed?
- [ ] Does the test verify **caller behavior**, rather than the dependency's SQL/HTTP/broker implementation?
- [ ] Are mocks placed strictly at the boundary, never replacing the service/domain rule or listener under test?
- [ ] Do I have at least one assertion on **business outcomes**, not just `verify(...)`?
- [ ] Are critical arguments like `orderId`, `amount`, and `idempotencyKey` verified accurately?
- [ ] Are success/failure stubs deliberately configured rather than relying on Mockito default returns?
- [ ] Do I distinguish "publisher called" from "Spring event dispatched" and "consumer committed"?
- [ ] If using `@MockitoBean`, have I verified the Spring Boot/Framework version and bean replacement scope?
- [ ] Do tests avoid re-stubbing shared mocks while async workers from earlier tests may still run?
- [ ] Do HTTP serialization/status/retry bugs have dedicated adapter contract tests?
- [ ] Do DB constraint/locking or broker ack/offset bugs have appropriate integration tests?
- [ ] Do fixtures/transactions commit for real when `Scenario` awaits state from another listener thread?
- [ ] Do mocks avoid hiding dependencies on another module's `internal` package, with architecture tests still running?
- [ ] Does CI reporting distinguish mock unit/module PASSES from unexecuted adapter/integration suites?

### 10.2. Hands-on exercises

**Exercise A — Choosing the right boundary:** compare mocking `CheckoutApplicationService` vs. `PaymentGateway` in a checkout use-case test. Explain why the service must stay real and the gateway mocked when testing order state/orchestration.

**Exercise B — Mocking success/failure:** implement the three unit tests from section 3: gateway returns receipt, gateway throws exception, order ineligible. Alter one `idempotencyKey` argument inside the service on a learning branch; the right test must FAIL.

**Exercise C — Is the contract clear enough?** Change the port return type to `boolean`; list lost information: provider reference, unknown outcomes, retry semantics. Strengthen the contract before expanding mock tests.

**Exercise D — Module test:** keep `CheckoutApplicationService`, `OrderStore`, and Spring publisher real; use `@MockitoBean PaymentGateway`. Verify DB state via `OrderQueries` and `OrderPaid` via `PublishedEvents`. State explicitly what remains unverified.

**Exercise E — Consumer event:** run `Scenario.publish(PaymentCaptured)` with mocked `FraudScreening`. After observing `PAID`, add `processedEventId` to the read model so assertions cannot pass from a different event.

**Exercise F — Adapter contract:** using an HTTP stub server, make the adapter send the wrong idempotency header name; demonstrate that the Mockito caller test stays green while the adapter contract test turns red. Revert the adapter.

**Exercise G — Transactions:** test a publisher paired with `@TransactionalEventListener(AFTER_COMMIT)`; roll back the publisher transaction. Explain why `verify(mockPublisher)` does not prove the listener ran.

**Exercise H — Real dependencies:** replace a mock repository with PostgreSQL Testcontainers for a unique constraint test; explain why Mockito `when(...).thenThrow(...)` alone does not prove real migrations.

**Exercise I — Async and isolation:** make a listener run slowly after test A while test B re-stubs a mock bean in the same context. Identify the race and design terminal signals/ownership before teardown.

**Exercise J — Module boundaries and CI:** introduce a dependency violating `orders::events` on a learning branch, run `ApplicationModules.verify()`, then revert. Add an adapter contract test to CI; never equate it with mocked unit tests.

### 10.3. Quick self-check (with answers)

1. **Does testing how a service handles "gateway declines" need a real PSP?** No, if the gateway's failure contract is clear and the test verifies service reaction; separate contract tests are needed for adapter error mapping.
2. **Is mocking `ApplicationEventPublisher` enough to prove Spring listeners ran?** No. It only records call intent in unit tests; use `PublishedEvents` or `Scenario` plus state assertions depending on goal.
3. **Does an `@MockitoBean PaymentGateway` + `@ApplicationModuleTest` prove HTTP headers are right?** No; the HTTP adapter does not run when replaced by a mock.
4. **Does `verify(gateway, times(1))` prove a DB commit?** No; observe committed state via a public query API / fresh transaction.
5. **Does mocking a repository and stubbing duplicate exceptions verify a PostgreSQL unique index exists?** No; real migrations and a PostgreSQL integration test are required.
6. **If an unstubbed mock returns `false`, is a green rejection test trustworthy?** Not yet; explicit stubbing, argument verification, and invariant/terminal-outcome assertions are needed.
7. **Can Spring Modulith architecture tests be replaced by mock tests?** No; `ApplicationModules.verify()` inspects the graph/rules, while Mockito tests dependency behavior against contracts.
8. **When should real RabbitMQ/Kafka be used?** When verifying routing, consumer groups, acks, retries, offsets, or serialization over real transport — not merely that a caller invoked a send port.

### 10.4. References

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario`.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and allowed dependencies.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event listeners and Event Publication Registry.
- [Spring Framework — MockitoBean and MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): bean overrides in Spring TestContext.
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): context reuse and test configuration.
- [Mockito — JUnit Jupiter](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/index.html): `MockitoExtension`.
- [Mockito — Core API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html): stubbing, verify, argument captors.
- [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/index.html): test slices and Boot test infrastructure.
- [Testcontainers for Java](https://java.testcontainers.org/): real dependencies when SQL/broker semantics are central.

**Final rule:** **mock when you know the exact boundary contract and are testing the caller's responsibility.** To prove implementations beyond that contract — HTTP, transactions, databases, brokers, or event listeners — run those parts for real in the appropriate test tier.
