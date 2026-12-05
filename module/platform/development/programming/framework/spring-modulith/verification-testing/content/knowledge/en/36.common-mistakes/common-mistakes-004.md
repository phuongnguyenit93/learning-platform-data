# Mocking All Dependencies Destroys Integration Value

A team writes tests for the `orders` module in Spring Modulith. They annotate the class with `@ApplicationModuleTest`, yet replace `OrderApprovalService`, `OrderApprovalPolicy`, the repository, and even `ApplicationEventPublisher` with mocks. Finally, the test calls `approve(orderId)`, runs `verify(...)` on the mocks, and concludes “the `orders` module has been integration-tested.” In reality, **most of the real logic and collaboration never executed**. A bug causing the service to bypass policy checks or publish the wrong event can still slip through when the test has mocked the very service/publisher it claims to verify.

This is the mistake of **“Mocking all dependencies destroys integration value”**: it is not that mocking is always wrong, but **replacing the exact components that the test is supposed to prove**. Mocks belong at boundaries outside the scope; mocking every bean reduces `@ApplicationModuleTest` to an expensive Spring context verifying artificial interactions.

This lesson belongs to the **Common Mistakes** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module focuses on verifying architectural boundaries with `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, testing events, databases, and integrations, combined with CI quality gates to prevent regressions. This lesson goes straight into **identifying which beans should be real, which can be faked/mocked, writing tests that prove collaboration, and checking test boundaries**. The goal is not to eliminate Mockito, but to use it in the right place.

## 1. Identifying “Green” Tests That Fail to Exercise Real Paths

Anti-pattern example:

```java
// ANTI-PATTERN: test uses @ApplicationModuleTest
// yet mocks the very class it claims to verify.
@ApplicationModuleTest
class OrdersMisleadingTests {

    @MockitoBean
    OrderApprovalService service;

    @Test
    void appearsToApproveOrder() {
        UUID orderId = UUID.randomUUID();
        var fabricated = new OrderApproved(
                orderId,
                Instant.parse("2026-11-26T02:00:00Z"));

        when(service.approve(orderId)).thenReturn(fabricated);

        assertThat(service.approve(orderId))
                .isEqualTo(fabricated);
        verify(service).approve(orderId);
    }
}
```

This is an **illustrative anti-pattern snippet**: imports for JUnit, Mockito, AssertJ, Java Time/UUID, and Spring Modulith Test are omitted. `@MockitoBean` is Spring Framework's annotation in supported versions; some older Spring Boot stacks use `@MockBean`. To bring this into a real project, pick the compatible annotation, and the context also needs matching beans/bean definitions to override.

**What this test actually proves:** Mockito returns the object pre-configured by the test author. The real `OrderApprovalService` never runs; no policy, database, transaction, or Spring event is verified. Even though an application context bootstraps, the focus of the assertion is merely **mock stubbing**.

### “Number of Mocks” Is Not the Sole Criterion

A test using three mocks is still valuable if it only intends to test one class against three collaborator ports. Conversely, an `@ApplicationModuleTest` that mocks **only one** bean can still be hollow if that bean happens to be the business service under verification. The deciding question:

> **If you delete or corrupt a business rule inside the module under test, does this test fail?**

If the answer is “no, because the class holding that rule was mocked,” that is a sign to fix how you isolate.

## 2. Defining Boundaries Before Choosing Test Doubles

Using an example application:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderApproved.java
│   └── internal
│       ├── OrderApprovalService.java
│       ├── OrderApprovalPolicy.java
│       ├── OrderSnapshot.java
│       ├── OrderStore.java
│       └── JdbcOrderStore.java
└── payments
    ├── PaymentApi.java
    └── internal
        └── PaymentApplicationService.java
```

`orders` owns the order-approval logic: the order must be in `DRAFT` status, contain at least one item, and have verified shipping details. `payments` owns the fact “the order is fully paid.” `orders` may call only the **public API** of `payments`, without importing `payments.internal.PaymentApplicationService`.

```mermaid
flowchart LR
    T["JUnit / @ApplicationModuleTest"] --> S["OrderApprovalService<br/>REAL"]
    S --> P["OrderApprovalPolicy<br/>REAL"]
    S --> R["OrderStore port<br/>FAKE or real DB"]
    S --> X["PaymentApi boundary<br/>STUB or real dependency"]
    S --> E["ApplicationEventPublisher<br/>REAL in module test"]
    E --> V["PublishedEvents assertions"]
```

Selection by **goal**:

| Component | Goal: test collaboration inside `orders` | Goal: test DB/broker end-to-end |
| --- | --- | --- |
| `OrderApprovalService` | **Real bean** | Real bean |
| `OrderApprovalPolicy` | **Real bean** | Real bean |
| `OrderStore` | Controlled fake when not testing persistence | Real adapter + test database |
| `PaymentApi` in another module | Stub/mock at module boundary | Real bean with `DIRECT_DEPENDENCIES` if needed |
| `ApplicationEventPublisher` | **Real Spring bean** for `PublishedEvents` to observe | Real bean + appropriate adapter |
| Kafka/AMQP adapter | Not needed if testing Spring events only | Real adapter and broker |

**Mock at the right boundary to keep the in-scope logic running for real.** `@ApplicationModuleTest` defaults to the scope of the module under test in `STANDALONE` bootstrap mode on supported versions; the test only needs to replace collaborators outside the target scope.

## 3. Minimal Java Model: The Logic Under Test Must Exist for Real

Defining the event contract:

```java
// com/example/shop/orders/OrderApproved.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderApproved(UUID orderId, Instant occurredAt) {}
```

Public API of the `payments` module:

```java
// com/example/shop/payments/PaymentApi.java
package com.example.shop.payments;

import java.util.UUID;

public interface PaymentApi {
    boolean isSettled(UUID orderId);
}
```

Internal model and port of `orders`:

```java
// com/example/shop/orders/internal/OrderSnapshot.java
package com.example.shop.orders.internal;

import java.util.UUID;

enum OrderStatus { DRAFT, APPROVED }

record OrderSnapshot(
        UUID id,
        OrderStatus status,
        int itemCount,
        boolean shippingVerified
) {}
```

```java
// com/example/shop/orders/internal/OrderStore.java
package com.example.shop.orders.internal;

import java.util.Optional;
import java.util.UUID;

interface OrderStore {
    Optional<OrderSnapshot> find(UUID id);

    /** True if the DRAFT -> APPROVED transition was persisted successfully. */
    boolean approveIfDraft(UUID id);
}
```

Policy as a **real business bean**:

```java
// com/example/shop/orders/internal/OrderApprovalPolicy.java
package com.example.shop.orders.internal;

import org.springframework.stereotype.Component;

@Component
class OrderApprovalPolicy {

    void requireApprovable(OrderSnapshot order) {
        if (order.status() != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                    "Only draft orders can be approved");
        }
        if (order.itemCount() <= 0) {
            throw new IllegalStateException(
                    "Order must contain items");
        }
        if (!order.shippingVerified()) {
            throw new IllegalStateException(
                    "Shipping details not verified");
        }
    }
}
```

Service coordinating policy, store, payment boundary, and Spring events:

```java
// com/example/shop/orders/internal/OrderApprovalService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderApproved;
import com.example.shop.payments.PaymentApi;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class OrderApprovalService {

    private final OrderStore orders;
    private final OrderApprovalPolicy policy;
    private final PaymentApi payments;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    OrderApprovalService(
            OrderStore orders,
            OrderApprovalPolicy policy,
            PaymentApi payments,
            ApplicationEventPublisher publisher,
            Clock clock) {
        this.orders = orders;
        this.policy = policy;
        this.payments = payments;
        this.publisher = publisher;
        this.clock = clock;
    }

    OrderApproved approve(UUID orderId) {
        OrderSnapshot order = orders.find(orderId)
                .orElseThrow(() -> new IllegalStateException(
                        "Order not found"));

        // If someone mocks the policy, the test will skip these three rules.
        policy.requireApprovable(order);

        if (!payments.isSettled(orderId)) {
            throw new IllegalStateException(
                    "Payment not settled");
        }

        // Conditional update guards against concurrent order status changes.
        if (!orders.approveIfDraft(orderId)) {
            throw new IllegalStateException(
                    "Order state changed concurrently");
        }

        var event = new OrderApproved(orderId, clock.instant());
        publisher.publishEvent(event);
        return event;
    }
}
```

**Sample limitation:** the service does not have `@Transactional` yet so that the module test using a fake store does not have to pull in a real transaction manager. Production needs an appropriate transaction boundary for state changes + event publication, database race-condition protection, and separate integration tests for commit/rollback. Section 8 explains how to select that evidence.

Design dependency diagram:

```text
orders.internal.OrderApprovalService
  -> orders.internal.OrderApprovalPolicy  (real logic)
  -> orders.internal.OrderStore            (storage port)
  -> payments.PaymentApi                   (public boundary)
  -> Spring ApplicationEventPublisher      (in-JVM event)
```

Do not “make tests easier” by letting `orders` call `payments.internal` directly or mocking internal payment implementation classes. Invalid module-graph dependencies must be caught by `ApplicationModules.verify()`.

## 4. Turning the Anti-Pattern into a Targeted Unit Test

If the narrow question is “the policy rejects an order with no items,” **no Spring context is needed**; the cleanest test simply instantiates `OrderApprovalPolicy`:

```java
// com/example/shop/orders/internal/OrderApprovalPolicyTests.java
package com.example.shop.orders.internal;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderApprovalPolicyTests {

    private final OrderApprovalPolicy policy =
            new OrderApprovalPolicy();

    @Test
    void rejectsEmptyOrder() {
        var order = new OrderSnapshot(
                UUID.randomUUID(), OrderStatus.DRAFT, 0, true);

        assertThrows(IllegalStateException.class,
                () -> policy.requireApprovable(order));
    }

    @Test
    void rejectsUnverifiedShipping() {
        var order = new OrderSnapshot(
                UUID.randomUUID(), OrderStatus.DRAFT, 2, false);

        assertThrows(IllegalStateException.class,
                () -> policy.requireApprovable(order));
    }

    @Test
    void acceptsValidDraft() {
        var order = new OrderSnapshot(
                UUID.randomUUID(), OrderStatus.DRAFT, 2, true);

        assertDoesNotThrow(
                () -> policy.requireApprovable(order));
    }
}
```

If the service needs tests for collaborator-call branches, Mockito remains useful in a **pure unit test**:

```java
// Body of a unit test without @ApplicationModuleTest:
OrderStore store = mock(OrderStore.class);
PaymentApi payments = mock(PaymentApi.class);
ApplicationEventPublisher events =
        mock(ApplicationEventPublisher.class);

var service = new OrderApprovalService(
        store,
        new OrderApprovalPolicy(), // REAL policy
        payments,
        events,
        Clock.fixed(
                Instant.parse("2026-11-26T02:00:00Z"),
                ZoneOffset.UTC));

UUID id = UUID.randomUUID();
when(store.find(id)).thenReturn(Optional.of(
        new OrderSnapshot(id, OrderStatus.DRAFT, 2, false)));

assertThrows(IllegalStateException.class,
        () -> service.approve(id));

verifyNoInteractions(payments, events);
verify(store, never()).approveIfDraft(any());
```

Additional imports needed for the test body: Mockito static methods, `java.util.Optional`, `Clock`/`Instant`/`ZoneOffset`, `ApplicationEventPublisher`, and JUnit assertions. This snippet illustrates the test setup rather than a full JUnit class.

**Unit test evidence:** the real policy rejects invalid input; the service does not call payment, store updates, or the publisher when the policy fails. **There is no evidence** about Spring bean wiring or event infrastructure because the publisher here is a mock. This is still a good test **when named accurately and not over-extrapolated**.

## 5. Proper Module Test: Run Real Service/Policy, Fake Only Out-of-Scope Ports

To test internal collaboration with Spring, let `OrderApprovalService` and `OrderApprovalPolicy` be created through `orders`'s component scan. Replace only `OrderStore` with a fake and `PaymentApi` with a test stub (another module); keep the real `ApplicationEventPublisher` so `PublishedEvents` can observe events.

```java
// com/example/shop/orders/internal/OrderApprovalModuleTests.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.shop.orders.OrderApproved;
import com.example.shop.payments.PaymentApi;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(OrderApprovalModuleTests.Fixtures.class)
class OrderApprovalModuleTests {

    @Autowired OrderApprovalService service;
    @Autowired FakeOrders orders;
    @Autowired StubPayments payments;

    @BeforeEach
    void resetFakes() {
        orders.clear();
        payments.clear();
    }

    @Test
    void validOrderFlowsThroughRealPolicyAndPublishesEvent(
            PublishedEvents published) {
        UUID id = UUID.randomUUID();
        orders.put(new OrderSnapshot(id, OrderStatus.DRAFT, 2, true));
        payments.settled(id);

        OrderApproved result = service.approve(id);

        assertThat(result.orderId()).isEqualTo(id);
        assertThat(result.occurredAt())
                .isEqualTo(Instant.parse("2026-11-26T02:00:00Z"));
        assertThat(orders.find(id).orElseThrow().status())
                .isEqualTo(OrderStatus.APPROVED);
        assertThat(published.ofType(OrderApproved.class)
                .matching(e -> e.orderId().equals(id)))
                .hasSize(1);
    }

    @Test
    void realPolicyRejectsUnverifiedShipping(
            PublishedEvents published) {
        UUID id = UUID.randomUUID();
        orders.put(new OrderSnapshot(id, OrderStatus.DRAFT, 2, false));
        payments.settled(id);

        assertThatThrownBy(() -> service.approve(id))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("Shipping details");

        assertThat(orders.find(id).orElseThrow().status())
                .isEqualTo(OrderStatus.DRAFT);
        assertThat(published.ofType(OrderApproved.class)
                .matching(e -> e.orderId().equals(id)))
                .isEmpty();
    }

    @Test
    void unpaidOrderDoesNotPublish(PublishedEvents published) {
        UUID id = UUID.randomUUID();
        orders.put(new OrderSnapshot(id, OrderStatus.DRAFT, 2, true));

        assertThatThrownBy(() -> service.approve(id))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("Payment not settled");

        assertThat(orders.find(id).orElseThrow().status())
                .isEqualTo(OrderStatus.DRAFT);
        assertThat(published.ofType(OrderApproved.class)
                .matching(e -> e.orderId().equals(id)))
                .isEmpty();
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class Fixtures {

        @Bean
        FakeOrders fakeOrders() {
            return new FakeOrders();
        }

        @Bean
        StubPayments stubPayments() {
            return new StubPayments();
        }

        @Bean
        Clock clock() {
            return Clock.fixed(
                    Instant.parse("2026-11-26T02:00:00Z"),
                    ZoneOffset.UTC);
        }
    }

    static final class FakeOrders implements OrderStore {
        private final Map<UUID, OrderSnapshot> data =
                new ConcurrentHashMap<>();

        void put(OrderSnapshot order) {
            data.put(order.id(), order);
        }

        void clear() {
            data.clear();
        }

        @Override
        public Optional<OrderSnapshot> find(UUID id) {
            return Optional.ofNullable(data.get(id));
        }

        @Override
        public boolean approveIfDraft(UUID id) {
            OrderSnapshot current = data.get(id);
            if (current == null
                    || current.status() != OrderStatus.DRAFT) {
                return false;
            }
            var next = new OrderSnapshot(
                    id, OrderStatus.APPROVED,
                    current.itemCount(), current.shippingVerified());
            return data.replace(id, current, next);
        }
    }

    static final class StubPayments implements PaymentApi {
        private final java.util.Set<UUID> settled =
                ConcurrentHashMap.newKeySet();

        void settled(UUID id) {
            settled.add(id);
        }

        void clear() {
            settled.clear();
        }

        @Override
        public boolean isSettled(UUID id) {
            return settled.contains(id);
        }
    }
}
```

**Specific points to check when integrating into a project:**

- The test must reside in a package belonging to the `orders` module; `ShopApplication` must be the application root recognized by Spring Modulith.
- `OrderApprovalService` and `OrderApprovalPolicy` must be real component-scanned beans; **do not put `@MockitoBean` on these two classes**.
- `FakeOrders` and `StubPayments` are beans from `@TestConfiguration`; a production repository adapter in the same scope can still be instantiated and require a datasource. If multiple `OrderStore` beans exist, explicitly choose via `@Primary`/profile or exclude unrelated adapters. **`@Primary` does not prevent production beans from being instantiated**.
- The fakes hold mutable state with `@BeforeEach` resets. For parallel tests sharing a cached context, ensure isolation or disable parallel execution to avoid races across resets. This is **not** a repository concurrency test.
- `PublishedEvents` only proves the event was published **inside the Spring application context**, not that Kafka/AMQP received the message.

**Stronger evidence than the anti-pattern:** Spring genuinely injects the service/policy, the policy rejects unverified shipping, the service transitions state in the fake store, and the Spring event fires when conditions hold. **We cannot yet conclude JDBC transactions/rollbacks or broker delivery work**; those belong to other test layers.

## 6. Expanding Scope Purposefully, Not Mocking to Hide Bad Dependencies

`@ApplicationModuleTest` lets you test a module with an adjustable scope. In supported Spring Modulith versions:

| Bootstrap mode | Primary verification scope | Role of mocks/stubs |
| --- | --- | --- |
| `STANDALONE` | `orders` module independently | Stub `payments.PaymentApi`, fake persistence when not testing DB |
| `DIRECT_DEPENDENCIES` | `orders` and direct dependency modules, such as `payments` | Use real `PaymentApi` bean when testing the cross-module contract |
| `ALL_DEPENDENCIES` | `orders` along with transitive dependencies | Fake only external adapters outside the test objective |

Example switching to test real collaboration with `payments`:

```java
// This is the skeleton of a module integration test;
// add real beans and corresponding fixtures.
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
        mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersPaymentsIntegrationTests {

    @Autowired OrderApprovalService service;
    @Autowired PaymentApi paymentApi;

    @Test
    void moduleDependenciesCanBeInjected() {
        assertThat(service).isNotNull();
        assertThat(paymentApi).isNotNull();
    }
}
```

**Do not copy this snippet and call it a complete business integration test**: checking only `isNotNull` proves bean wiring, not business execution. To prove real collaboration, create an order in `DRAFT`, record a settled payment in the **real payment repository/bean**, call `service.approve(...)`, and assert the resulting state/event. Also do not keep `StubPayments` in a test claiming to verify the real `payments` implementation.

An opposite risk is picking `ALL_DEPENDENCIES` solely to **avoid analyzing missing beans**. The context can gradually bloat, tests slow down, more beans get mocked, and you end up repeating the original anti-pattern. **Raise the bootstrap mode only when the business scope requires it**.

### The Module Graph Must Be Checked Separately

If `orders` imports `payments.internal.PaymentApplicationService` illegally or creates a dependency cycle, runtime tests might still PASS because mocks or contexts happen to start up. Run in addition:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void applicationModulesObeyDependencyRules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` checks the architectural boundaries supported by the framework, such as dependency cycles, illegal imports of implementation packages, and `allowedDependencies` when declared. It **does not check databases or event delivery**. Conversely, `@ApplicationModuleTest` is not a static architecture certificate for the entire app.

### Faking the Right Port — Do We Still Need Contract Tests?

A fake `OrderStore` is easy to write, yet may lack production adapter semantics: atomic updates, isolation, optimistic locking, or SQL constraints. Therefore, for critical ports:

1. Write **port contract tests** applied to both the fake and the real adapter, if the design requires identical semantics.
2. Use **Testcontainers/a real database** for concurrency/transaction/locking properties.
3. If the goal is only policy/event wiring, document the fake's assumptions and **do not elevate the conclusion to database integration**.

You do not need to delete fakes from module tests just because they cannot catch every database issue. You need to **add the right test layer**, not turn every scenario into a full-context suite.

## 7. Proving Tests Catch Bugs with Negative Probes

A suite is only trustworthy when **defects within its responsibility make the test go red**. You can run intentional probes on a temporary branch, then revert the changes before merging.

### Probe A — Remove a Real Business Rule

In `OrderApprovalPolicy.requireApprovable(...)`, temporarily remove:

```java
if (!order.shippingVerified()) {
    throw new IllegalStateException("Shipping details not verified");
}
```

Expected results:

| Test kind | Observed result required |
| --- | --- |
| `OrderApprovalPolicyTests.rejectsUnverifiedShipping` | **FAIL** |
| `OrderApprovalModuleTests.realPolicyRejectsUnverifiedShipping` | **FAIL** |
| Anti-pattern test mocking all of `OrderApprovalService` | May **still PASS** because the real service never ran |

This probe directly measures **test sensitivity to the logic under test**. It does not require runtime benchmarks or a full `@SpringBootTest`. The proper module test fails because it actually executes the policy bean.

### Probe B — Remove Spring Component Registration

Temporarily remove `@Service` from `OrderApprovalService`. When the module test **does not manually import or mock a replacement**, `@Autowired OrderApprovalService` context injection must fail. A pure unit test invoking the constructor directly may still PASS.

This illustrates the **distinct value of a module test**: catching wiring/configuration errors that standalone unit tests do not check. If the module test still PASSes after deleting `@Service`, investigate whether the test has a `@Bean` or `@MockitoBean` inadvertently creating a **substitute bean**.

### Probe C — Stop Publishing the Application Event

Temporarily remove `publisher.publishEvent(event)` in the service. The module `PublishedEvents` test must FAIL; a pure unit test asserting only state may miss this change if it does not verify the publisher.

The key point is that **each test has its own contract**. You can let unit tests verify state/policies and module tests verify Spring events; not every test needs to duplicate every assertion.

### Probe D — Break the Module API

On a test branch, add a valid Java import violating boundaries: `orders → payments.internal` (assuming the target class is `public`). Expect `ModularityTests` to FAIL, even though module tests might remain green.

**Do not treat module tests still passing in this probe as a failure of module tests.** They are not designed as static architecture analyzers. Simply ensure the **architecture quality gate** catches the violation and blocks merges.

### Conclusions from Negative Probes

An evidence table is clearer than a “mock count” metric:

| Invariant | Protecting test | Caught by probe? |
| --- | --- | --- |
| Shipping must be verified | Policy unit + module test | Yes |
| Service bean must be Spring-scanned | Module test | Yes |
| Order approval must publish a Spring event | `PublishedEvents` module test | Yes |
| Must not import `payments.internal` | `ApplicationModules.verify()` | Yes |
| Atomic SQL update and commit | DB integration | Not proven by fakes |
| Event reaches Kafka on the right route | Broker integration | Not proven by `PublishedEvents` |

A test using mocks is not wrong if it protects **a named invariant**, provided another suite protects the invariants of real collaborators.

## 8. What Fakes/Mocks Cannot Prove: DB, Transactions, and Brokers

After fixing over-mocking in module tests, there are still properties that must be tested against **real infrastructure**:

| Claim to prove | Why are mocks/fakes insufficient? | Additional testing |
| --- | --- | --- |
| `approveIfDraft` succeeds only once under two competing requests | A fake Map does not reproduce RDBMS isolation/row locks | Integration test on the production DB engine |
| State change and event publication share the right transaction boundary | A fake store does not commit/roll back | DB test + `TestTransaction` or transaction orchestration |
| `@Transactional` is properly applied via Spring proxies | Constructor unit tests bypass AOP/proxies | Spring context + real transaction manager |
| External event reaches the broker only after commit | Mocking `ApplicationEventPublisher` skips the adapter | Spring Modulith externalization + broker test |
| Incomplete publications recover after a broker outage | `PublishedEvents` does not measure a durable registry | Registry persistence + recovery integration test |

### Example: Real Repository Semantics Differ from Fakes

In PostgreSQL, an atomic state transition typically relies on a conditional update:

```sql
UPDATE orders
SET status = 'APPROVED'
WHERE id = :order_id AND status = 'DRAFT';
```

With JDBC, the updated row count gives the boolean result of `approveIfDraft`. The fake Map in Section 5 mimics single-update behavior, yet **does not model SQL transactions, locks, rollbacks, constraints, or isolation**.

Targeted DB test example:

```text
Given:
  Order O is in DRAFT state in test PostgreSQL

When:
  Two transactions concurrently try to move O to APPROVED

Then:
  Only one transaction observes UPDATE count = 1
  The other transaction observes UPDATE count = 0
  The database ends in status APPROVED
```

To test concurrency, use **Testcontainers PostgreSQL** and two real transactions/connections, rather than stubbing Mockito `when(store.approveIfDraft(id)).thenReturn(true, false)` and claiming the database was tested.

### Commit/Rollback with Spring Test

When a production variant puts `@Transactional` on the service and uses a real database:

```java
// Integration test body template with Spring Test-managed @Transactional,
// testOrders helper, and an appropriate transaction manager.
UUID id = testOrders.insertDraftWithPaymentSettled();

service.approve(id);

TestTransaction.flagForCommit();
TestTransaction.end(); // Ends the test-managed transaction.

assertThat(testOrders.readStatusInNewTransaction(id))
        .isEqualTo("APPROVED");
```

`TestTransaction` belongs to `org.springframework.test.context.transaction`. `testOrders` is an illustrative helper, not a Spring Modulith API. You must configure a real repository, schema, transaction manager, and test fixtures. **Do not run this snippet with `FakeOrders` and conclude the transaction committed**.

For the rollback branch, use a matching test with `TestTransaction.flagForRollback(); TestTransaction.end();`, read state from a separate transaction, and verify no external business fact is emitted for the rolled-back change.

**`PublishedEvents` boundary:** when it observes `OrderApproved`, you only have evidence the event was published inside the JVM; the Kafka adapter, serializer, broker ack, publication registry, and consumer handling all require dedicated verification. A test named `OrderApprovalModuleTests` does not provide those guarantees automatically.

## 9. Decision Matrix to Avoid Bad Mocking in Practice

Before writing `@MockitoBean`, `@MockBean`, or a fake `@Bean`, identify the “subject under test” and its true responsibility:

| Test goal | Beans kept real | Substitutable | Recommended test/assertion |
| --- | --- | --- | --- |
| Policy rejects unverified shipping address | `OrderApprovalPolicy` | No Spring/DB needed | JUnit `assertThrows` |
| Service coordinates policy → payment → store | `OrderApprovalService` and `OrderApprovalPolicy` | `OrderStore`, `PaymentApi`, event publisher if **pure unit test** | Verify no update/publish on reject |
| Spring wiring + Spring event in `orders` | Real service, policy, `ApplicationEventPublisher` | Store fake and payment stub | `@ApplicationModuleTest`/`PublishedEvents` |
| `orders` integrates real bean from `payments` | Service, policy, real `PaymentApi` implementation | DB/external adapters per scope | `DIRECT_DEPENDENCIES` + business fixture |
| Repository rollback/concurrency | JDBC/JPA repository, transaction manager | Do not mock the repository itself | PostgreSQL/Testcontainers |
| Event reaches Kafka after commit | Application service, registry/adapter, serializer | Consumer business service if out of scope | Broker integration |
| Valid dependency graph | Actual classes/modules | No dependency mocks | `ApplicationModules.verify()` |

### Distinguishing Claims by Test Level

- **Unit test with mocked collaborators:** proves how the logic class interacts with simulated contracts; does not check runtime wiring.
- **Module test with real internal collaborators:** proves Spring wiring and module-scoped collaboration; can use fakes at boundaries without defeating the goal.
- **Integration test with real infrastructure:** proves database/broker/transaction adapter behavior under the specific setup.
- **Architecture verification:** proves the module rules supported by `ApplicationModules.verify()`; does not rely on mocks.

You do not replace one suite with another; you assemble **complementary evidence**, placing test doubles in the right spots.

### Review Rules Before Mocking a Bean

Ask in sequence:

1. Does this bean hold a **business invariant** or internal logic that the scenario needs to test?
2. Does it belong to **the module under test**, a dependency module, or external infrastructure?
3. If mocked, what assertions still observe real behavior?
4. Is there a simpler alternative, such as **faking at a port boundary** or testing a single class with a pure unit test?
5. Does another test verify the real adapter/implementation and this port's contract?
6. Are the test name and conclusions aligned with what was mocked?

If the three most important parts of the module are all mocked, consider turning the test into a **pure unit test without Spring** or adjusting `@ApplicationModuleTest` scope so real collaborators run.

## 10. CI Quality Gate, Checklist, and Self-Check Exercises

A pipeline that guards against over-mocking cannot just check **tests PASS**; it must execute **meaningful test groups**:

```text
Pull request
  |
  v
JUnit pure unit tests
  -> OrderApprovalPolicyTests
  |
  v
ApplicationModules.verify()
  -> no cycles/illegal module API imports
  |
  v
@ApplicationModuleTest
  -> real OrderApprovalService and OrderApprovalPolicy
  -> PublishedEvents and negative paths
  |
  v
Database integration (if module has persistence)
  -> real repository, commit/rollback/concurrency
  |
  v
Externalization/broker integration (if emitting external events)
  -> route/serialization/ack
  |
  v
Required CI check PASS -> merge
```

With Maven, Surefire-compatible tests can run via `./mvnw -B -ntp test`; integration tests named `*IT` typically require configuring/running Failsafe, such as `./mvnw -B -ntp verify` **when the project has actually configured that plugin**. With Gradle, check the `test` task and actual integration-test suites. **Do not infer from a green build that every test ran**; inspect JUnit/test discovery reports, skip flags, and required CI checks.

### Module Test Quality Checklist

| Question | Evidence |
| --- | --- |
| Is the subject under test a real bean? | `OrderApprovalService` is not mocked |
| Do key internal policies run for real? | Negative policy test fails when a rule is deleted |
| Are mocks/fakes at intentional boundaries? | `OrderStore`, `PaymentApi` clearly justified |
| Is `ApplicationEventPublisher` mocked when Spring events are needed? | **No**; use `PublishedEvents` |
| Does the module test use the right mode? | `STANDALONE`/`DIRECT_DEPENDENCIES`/`ALL_DEPENDENCIES` matching the question |
| Do test fixtures prevent state leakage? | Fakes reset, unique test IDs, parallel isolation |
| Is a fake repository mistaken for a real DB? | Separate database tests exist where needed |
| Are architectural boundaries verified separately? | `ApplicationModules.verify()` |
| Can tests fail when logic is broken? | Negative probes on a test branch |
| Does CI genuinely execute the test layers? | JUnit reports + required checks |
| Do conclusions match test scope? | Do not use mock verification as broker/DB evidence |

### Exercise 1 — Mocking the Service Under Test

A test uses `@ApplicationModuleTest` yet places `@MockitoBean OrderApprovalService` and asserts the service returns the event configured via `when(...).thenReturn(...)`. What does this prove?

**Answer:** It only proves **mock configuration/stubbing**, without executing the real service/policy. Use the real bean; mock/fake only at proper boundaries, or use a unit test if checking interactions alone.

### Exercise 2 — Mocking Policy, Keeping Service

`OrderApprovalService` runs for real, while `OrderApprovalPolicy` is mocked. A developer deletes the rule requiring a verified shipping address, and the test remains green. What should be fixed?

**Answer:** Use the **real policy** in the module test and add a negative `shippingVerified=false` scenario; out-of-scope payment APIs can still be stubbed.

### Exercise 3 — Fake Store Updates Properly

`FakeOrders` transitions state successfully and `PublishedEvents` contains `OrderApproved`. Can we declare PostgreSQL transactions correct?

**Answer:** **No.** An in-memory fake does not execute SQL transactions/rollbacks. A real repository and transaction manager in an integration test are required.

### Exercise 4 — Cross-Module Dependency

`orders` needs `payments.PaymentApi`. A `STANDALONE` test lacks a real implementation and reports a missing bean. Should we mock all of `orders` to make the context start?

**Answer:** **No.** If you want to test `orders` independently, stub/mock **`PaymentApi` at the module boundary**. If you want real integration with `payments`, choose `DIRECT_DEPENDENCIES` and provide fixtures for the real implementation.

### Exercise 5 — In-JVM Event

A unit test mocks `ApplicationEventPublisher` and calls `verify(publisher).publishEvent(...)`. Can this be called testing Spring `PublishedEvents`?

**Answer:** **No.** It only checks a method call on a mock. `@ApplicationModuleTest` with the real Spring publisher and `PublishedEvents` tests the module-scoped event infrastructure.

### Exercise 6 — What Does the Gate Catch?

Unit/module tests PASS, yet an import from `orders` into `payments.internal` causes `ApplicationModules.verify()` to FAIL. Should we remove the architecture gate because runtime tests are green?

**Answer:** **No.** Runtime tests do not replace static dependency checks. Fix the code/module API or perform a reviewed architecture policy change; keep the mandatory CI gate.

### Exercise 7 — Valuable Negative Test

A developer temporarily removes the `shippingVerified` rule in `OrderApprovalPolicy`. Both the policy unit test and the module test FAIL, while the mock-all test still PASSes. What does this prove?

**Answer:** The real unit/module tests are genuinely **sensitive to the business invariant under protection**; the mock-all test never executed that logic. This is practical proof of why real internal collaborators matter.

### Exercise 8 — Does a Module Test Need a Broker?

To test a policy disallowing approval of an empty order, a developer spins up Kafka Testcontainers because the module emits external events. Is that necessary?

**Answer:** **No.** Policies use pure JUnit tests; module wiring uses `@ApplicationModuleTest` when relevant; Kafka is needed only when verifying real externalization routing/payloads/acks.

### Summary

**Mocking all dependencies** can make tests pass easily, yet leaves them **unable to verify meaningful module collaboration**. The fix is identifying the subject under test, keeping **internal services and policies real**, faking/mocking only at **module boundaries or out-of-scope infrastructure**, and using `PublishedEvents` instead of a mocked publisher when testing Spring events.

In `SPRING_MODULITH_VERIFICATION_TESTING`, combine unit tests for individual rules, `@ApplicationModuleTest` for Spring/module collaboration, `ApplicationModules.verify()` for dependency boundaries, and real integration tests for databases/transactions/brokers. When reviewing CI, do not look solely at green badges or mock counts: require **proof that an intentional business defect fails the right test**.

## References

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html)
- [Spring Framework — Bean Overrides in Tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/bean-overriding.html)
- [Spring Framework — Transaction-managed Tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [JUnit 5 — User Guide](https://docs.junit.org/current/user-guide/)
- [Mockito — Documentation](https://site.mockito.org/)
- [Testcontainers — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/)
