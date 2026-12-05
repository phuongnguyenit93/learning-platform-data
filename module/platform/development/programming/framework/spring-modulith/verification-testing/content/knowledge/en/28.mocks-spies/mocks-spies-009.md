# Mocking Clocks and Time-Dependent Data

## 1. A Test Dependent on the Real Clock Will Eventually Fail Without a Business Bug

Imagine an order that is accepted only while a price quote remains valid. The code is written naturally:

~~~java
if (Instant.now().isBefore(quote.expiresAt())) {
    acceptOrder();
}
~~~

The test author creates a quote expiring in one second, calls the service, and asserts the order is accepted. On a developer's laptop it passes; on a heavily loaded CI runner, garbage collection or OS scheduling delays the call past one second, and the test turns red. No refactoring broke the business logic — only **the real clock ticked forward**.

Time-related bugs can be even harder to spot:

- A request arriving at the exact expiration instant is accepted because `isAfter` was used instead of `isBefore`.
- Timezone-less `LocalDateTime` values are interpreted differently when a server switches to UTC.
- A report running near midnight counts data into the wrong business day.
- Java tests use `Clock.fixed`, while SQL uses the database's `CURRENT_TIMESTAMP`.
- Events carry `occurredAt` from the application clock, while a listener reads `Instant.now()` from the system clock.
- A test expects a scheduler to fire immediately after advancing a clock, yet the scheduler waits on **real wall time**.
- Tests interfere with each other because a mutable clock is shared across parallel tests.

**Principle:** Time is a **business input**. To make tests reproducible, pass the time source through an explicit abstraction (typically `java.time.Clock`), control the instant and zone in tests, and verify observable outputs: database state, events, exceptions, and transactions.

This lesson belongs to the **Mocks and Spies** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** course. The course develops skills for verifying Spring Modulith architectural boundaries with `ApplicationModules`, inter-module dependency rules, `@ApplicationModuleTest`, event/database/integration testing, and CI quality gates to prevent invalid dependencies and regressions. Within this scope, a mocked/faked clock is solely a **test double for time**, not a substitute for persistence or event infrastructure.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why calling `Instant.now()`, `LocalDate.now()`, or `System.currentTimeMillis()` directly makes tests hard to control.
2. Inject `Clock` into Spring services, using `Clock.systemUTC()` at runtime and `Clock.fixed(...)` in tests.
3. Compare `Clock.fixed`, `Clock.offset`, `Clock.tick`, `@Mock Clock`, `@MockitoBean Clock`, and mutable clocks.
4. Write tests for **before deadline, at exact deadline, and after deadline** without `Thread.sleep` and with clear inclusive/exclusive rules.
5. Distinguish `Instant` from `LocalDate`, `LocalDateTime`, `ZonedDateTime`, business timezones, and DST.
6. Write `@ApplicationModuleTest(STANDALONE)` keeping `OrderService`, JPA repositories, and event publishers real while mocking only external module APIs.
7. Verify timestamps in `OrderEntity` and `OrderPlaced`, understanding the limits of `PublishedEvents`, database precision, and alternative time sources.
8. Design integration tests for schedulers, async listeners, TTL/retries, clock skew, and CI quality gates.

## 2. "Time Sources" to Distinguish

| Time source | Example | Risk if uncontrolled |
| --- | --- | --- |
| **Application wall clock** | `Instant.now()`, `Clock.systemUTC().instant()` | Test outcomes vary with real execution time. |
| **Business calendar** | `LocalDate.now(ZoneId.of("Asia/Ho_Chi_Minh"))` | Day/midnight cutoffs, timezones, and DST. |
| **Database clock** | SQL `CURRENT_TIMESTAMP`, `now()`, triggers | May differ from the Spring-injected `Clock`. |
| **JPA/provider-generated time** | `@CreationTimestamp`, auditing providers | Time source and truncation depend on provider/config. |
| **Broker timestamp** | Kafka record timestamp, AMQP header | Does not automatically equal event `occurredAt`. |
| **Scheduler/timer** | `@Scheduled`, executor delays, Quartz | Changing `Clock` does not automatically trigger timers immediately. |
| **Monotonic elapsed time** | `System.nanoTime()`, stopwatches | Measures durations, not UTC calendar dates/times. |
| **External service time** | `expiresAt` from payment/quote/token providers | Clock skew and latency between two systems. |

A test that replaces only the `Clock` in `OrderService` controls **time reads that actually pass through that bean**, not every other time source in the application.

### 2.1. Instant and Zone Are Two Different Concepts

`Instant` represents **a point on the UTC timeline**. It fits expiration comparisons, event occurrences, deadlines, and expiry status checks:

~~~java
Instant expiresAt = Instant.parse("2026-11-26T02:00:00Z");
Instant now = clock.instant();

boolean valid = now.isBefore(expiresAt);
~~~

`ZoneId` is used when turning an instant into a date/time under **regional rules**:

~~~java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate businessDate = LocalDate.ofInstant(
        now, businessZone);
~~~

Never compare expirations by converting two instants to `LocalDateTime` and dropping the zone: the same instant can fall on different calendar dates in different regions.

## 3. Clock Is a Time Abstraction — Mockito Is Not Always Needed

Java Time provides `java.time.Clock`:

~~~java
Clock productionClock = Clock.systemUTC();

Clock testClock = Clock.fixed(
        Instant.parse("2026-11-26T02:00:00Z"),
        ZoneOffset.UTC);

Instant productionNow = productionClock.instant();
Instant stableNow = testClock.instant();
~~~

`Clock.fixed` is a **real, immutable, deterministic implementation**: every read returns the exact same instant. When testing time rules, it is usually better than a Mockito mock because:

- You do not need to stub `instant()` and `getZone()` separately.
- `Instant.now(clock)`, `LocalDate.now(clock)`, and `ZonedDateTime.now(clock)` exhibit valid time/zone behavior.
- It does not depend on how many times application code reads `clock.instant()`.
- It works in pure unit tests, module tests, and domain classes without needing Mockito.

**A fixed clock does not stop real wall time from passing.** It only makes code that **reads through that `Clock`** observe the same timestamp.

### 3.1. Do Not Call Instant.now() in Business Code Once Clock Is Injected

**Unsuitable:**

~~~java
@Service
class QuotePolicy {
    boolean active(Instant expiresAt) {
        return Instant.now().isBefore(expiresAt);
    }
}
~~~

**Better:**

~~~java
@Service
class QuotePolicy {
    private final Clock clock;

    QuotePolicy(Clock clock) {
        this.clock = clock;
    }

    boolean active(Instant expiresAt) {
        return clock.instant().isBefore(expiresAt);
    }
}
~~~

If a module has multiple services needing time, inject the same `Clock` bean, or create a `TimeSource` domain abstraction when stronger semantics are required (such as market-normalized business days).

## 4. Clock.fixed, offset, tick, and Mutable Test Clocks

| Approach | Behavior | Best for | Warning |
| --- | --- | --- | --- |
| `Clock.systemUTC()` | System time, UTC zone. | Production default. | Nondeterministic for boundary tests. |
| `Clock.system(zone)` | System instant, specified zone. | Business calendars needing a zone. | System clock still advances. |
| `Clock.fixed(instant, zone)` | **Constant** instant. | Testing an exact moment in time. | Delays/schedulers do not advance automatically. |
| `Clock.offset(base, duration)` | Base instant + offset. | Simulating clock skew or shifted time. | If base runs for real, results still change. |
| `Clock.tick(base, duration)` | Instant truncated to tick steps. | Testing resolution or production tick where suitable. | Not a fixed clock; can cache timestamps. |
| Mockito `@Mock Clock` | Returns stub/default values for methods. | Very narrow tests controlling individual reads. | `getZone()` may return null; sequence stubs are brittle. |
| Custom `MutableClock` | Supports `set`/`advance`. | Stateful workflows across multiple timestamps. | Shared mutable beans and parallel tests easily interfere. |

### 4.1. Clock.offset Cannot "Freeze" the System Clock

~~~java
Clock stillRunning = Clock.offset(
        Clock.systemUTC(), Duration.ofDays(3));
~~~

It runs three days ahead of system time, yet still keeps ticking. For a deterministic point in time:

~~~java
Clock fixedBase = Clock.fixed(
        Instant.parse("2026-11-26T02:00:00Z"),
        ZoneOffset.UTC);

Clock tomorrow = Clock.offset(
        fixedBase, Duration.ofDays(1));
~~~

The latter two clocks are pinned at distinct instants. When a test must move from "before deadline" to "after deadline," two independent `Clock.fixed` instances or an explicitly reset mutable test clock are straightforward choices.

### 4.2. Clock.tick Is Not for Simulating Elapsed Test Time

~~~java
Clock secondsClock = Clock.tick(
        Clock.systemUTC(), Duration.ofSeconds(1));
~~~

`secondsClock` still tracks real time, returning instants truncated to whole seconds. It can help when a contract specifies second-level timestamps, yet **does not replace `Clock.fixed`** for tests requiring an immutable instant.

## 5. Testing Exact Boundary Moments: isBefore, equals, and isAfter

Rule for this lesson:

> A quote is valid when `now < expiresAt`. At `expiresAt` itself, the quote has already expired.

Therefore:

~~~java
boolean valid = clock.instant().isBefore(expiresAt);
~~~

and:

~~~java
boolean expired = !clock.instant().isBefore(expiresAt);
~~~

Never write `now.isAfter(expiresAt)` to detect expiration if **exact equality** must also count as expired.

| Clock read timestamp | Comparison | Outcome |
| --- | --- | --- |
| `2026-11-26T01:59:59.999Z` | now before expiresAt | Accepted |
| `2026-11-26T02:00:00.000Z` | now equals expiresAt | Rejected |
| `2026-11-26T02:00:00.001Z` | now after expiresAt | Rejected |

### 5.1. Sleep-Free Unit Test

~~~java
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import static org.assertj.core.api.Assertions.assertThat;

class QuoteDeadlineTests {

    private static final Instant DEADLINE =
            Instant.parse("2026-11-26T02:00:00Z");

    boolean activeAt(Instant moment) {
        Clock clock = Clock.fixed(moment, ZoneOffset.UTC);
        return clock.instant().isBefore(DEADLINE);
    }

    @Test
    void beforeDeadlineIsValid() {
        assertThat(activeAt(DEADLINE.minusNanos(1))).isTrue();
    }

    @Test
    void exactlyAtDeadlineIsExpired() {
        assertThat(activeAt(DEADLINE)).isFalse();
    }

    @Test
    void afterDeadlineIsExpired() {
        assertThat(activeAt(DEADLINE.plusNanos(1))).isFalse();
    }
}
~~~

Here each test picks its exact instant. Neither `Thread.sleep(1000)` nor `Instant.now().plusSeconds(1)` is used, so tests do not depend on CI speed.

**Precision note:** unit tests on `Instant` can check nanosecond boundaries. Once timestamps pass through a database, JSON serializer, or broker, precision may be truncated; assertions there must match the precision contract.

## 6. Sample Architecture: orders Depends on quotes's Public API

Suppose `ShopApplication` lives at `com.example.shop`, with direct subpackages forming application modules:

~~~text
com.example.shop
├── ShopApplication.java
├── quotes
│   ├── api
│   │   ├── QuoteProvider.java
│   │   ├── QuoteSnapshot.java
│   │   └── package-info.java
│   └── internal
│       ├── QuoteService.java
│       └── QuoteRepository.java
└── orders
    ├── OrderService.java
    ├── QuoteExpiredException.java
    ├── package-info.java
    ├── events
    │   ├── OrderPlaced.java
    │   └── package-info.java
    └── internal
        ├── OrderClockConfiguration.java
        ├── OrderEntity.java
        └── OrderRepository.java
~~~

The `orders` module uses public API `quotes :: api` to retrieve a quote snapshot, **without accessing** `quotes`'s internal repository. The system uses a `Clock` injected into `OrderService` to establish a consistent `now` for the expiry check, `acceptedAt` in the database, and `occurredAt` on the event.

~~~mermaid
flowchart LR
    T["@ApplicationModuleTest orders"] --> O["Real OrderService"]
    O --> Q["quotes.api.QuoteProvider (MOCK)"]
    O --> C["Controlled Clock"]
    O --> R["Real OrderRepository"]
    O --> P["Real ApplicationEventPublisher"]
    R --> DB[("Test database")]
    P --> E["PublishedEvents"]
~~~

In `STANDALONE`, `quotes.internal.QuoteService` is not bootstrapped; tests mock only at the public boundary. `OrderService` and `orders`'s repository remain real to verify transactions, persistence, and events.

### 6.1. QuoteSnapshot as an Immutable Contract

File `quotes/api/QuoteSnapshot.java`:

~~~java
package com.example.shop.quotes.api;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record QuoteSnapshot(
        UUID quoteId,
        UUID customerId,
        BigDecimal total,
        Instant expiresAt
) {
    public QuoteSnapshot {
        Objects.requireNonNull(quoteId);
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(total);
        Objects.requireNonNull(expiresAt);
    }
}
~~~

File `quotes/api/QuoteProvider.java`:

~~~java
package com.example.shop.quotes.api;

import java.util.UUID;

public interface QuoteProvider {
    QuoteSnapshot quoteFor(UUID quoteId);
}
~~~

File `quotes/api/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.quotes.api;
~~~

File `orders/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "quotes :: api")
package com.example.shop.orders;
~~~

When testing `orders`, `QuoteProvider` can be mocked; the `expiresAt` **value** from the collaborator is a business input, while the **current time** must come from a controlled `Clock`. Stubbing a quote does not mean the real provider honors the contract — separate provider tests are needed.

## 7. Spring Clock Bean: Runtime Uses systemUTC

Spring Boot does not automatically provide a `Clock` bean in every application. Therefore, the module should register it explicitly:

File `orders/internal/OrderClockConfiguration.java`:

~~~java
package com.example.shop.orders.internal;

import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderClockConfiguration {

    @Bean
    Clock orderSystemClock() {
        return Clock.systemUTC();
    }
}
~~~

`Clock.systemUTC()` is the runtime clock. Choosing UTC for instant computations avoids server timezone dependencies. When a business calendar needs a specific region, keep `ZoneId` as configuration data for that policy rather than mutating the JVM's default timezone.

**Never declare `static final Clock CLOCK = Clock.systemUTC()` inside a service** expecting tests to override a Spring bean: static fields are not injected by Spring. Use constructor injection.

### 7.1. When Multiple Clock Beans Exist

An application may have a business clock, a metrics clock, or test clocks. When multiple beans share the same type, Spring needs `@Primary`, `@Qualifier`, or explicit bean names. For one unified time source across the `orders` domain, prefer **a single `Clock` bean in production** and a deliberate override in tests.

### 7.2. @TestConfiguration or @MockitoBean?

Two valid options for module tests:

- **`@TestConfiguration` + `Clock.fixed`:** uses a real clock with a valid instant/zone, ideal for general deterministic tests.
- **`@MockitoBean Clock`:** Spring Test replaces/creates a mock bean allowing `when(clock.instant()).thenReturn(...)`, useful when individual tests need distinct instants, though it is easy to forget `getZone` or over-verify read counts.

Keep the two styles in **different test classes** or maintain an explicit bean-override design. Never accidentally mix an `@Primary` clock and an ambiguous mock `Clock` in the same context.

## 8. Real Entity Persisting the Acceptance Timestamp

File `orders/internal/OrderEntity.java`:

~~~java
package com.example.shop.orders.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

@Entity
@Table(name = "shop_orders")
public class OrderEntity {

    @Id
    private UUID id;

    @Column(name = "quote_id", nullable = false)
    private UUID quoteId;

    @Column(name = "customer_id", nullable = false)
    private UUID customerId;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal total;

    @Column(name = "accepted_at", nullable = false)
    private Instant acceptedAt;

    protected OrderEntity() {}

    public OrderEntity(UUID id, UUID quoteId, UUID customerId,
                       BigDecimal total, Instant acceptedAt) {
        this.id = Objects.requireNonNull(id);
        this.quoteId = Objects.requireNonNull(quoteId);
        this.customerId = Objects.requireNonNull(customerId);
        this.total = Objects.requireNonNull(total);
        this.acceptedAt = Objects.requireNonNull(acceptedAt);
    }

    public UUID getId() { return id; }
    public UUID getQuoteId() { return quoteId; }
    public UUID getCustomerId() { return customerId; }
    public BigDecimal getTotal() { return total; }
    public Instant getAcceptedAt() { return acceptedAt; }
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

The `acceptedAt` timestamp is business data **explicitly computed from the injected `Clock`**. It differs from a column with a SQL `CURRENT_TIMESTAMP` default: SQL defaults use the database's chosen time, not automatically the service's `Clock`.

### 8.1. Events Sharing the Same Business Timestamp

File `orders/events/OrderPlaced.java`:

~~~java
package com.example.shop.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        BigDecimal total,
        Instant occurredAt
) {}
~~~

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

If a receiving module depends on the event, it is permitted to import `orders :: events`, not `orders.internal.OrderEntity`. `occurredAt` denotes when the **business event occurred**, not when a listener processed it or a broker forwarded it.

## 9. OrderService Reads the Clock Only Once per Command

File `orders/QuoteExpiredException.java`:

~~~java
package com.example.shop.orders;

public class QuoteExpiredException extends RuntimeException {
    public QuoteExpiredException() {
        super("Quote has expired");
    }
}
~~~

File `orders/OrderService.java`:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderEntity;
import com.example.shop.orders.internal.OrderRepository;
import com.example.shop.quotes.api.QuoteProvider;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

@Service
public class OrderService {

    private final QuoteProvider quotes;
    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderService(QuoteProvider quotes,
                        OrderRepository orders,
                        ApplicationEventPublisher publisher,
                        Clock clock) {
        this.quotes = quotes;
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void place(UUID orderId, UUID customerId, UUID quoteId) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(quoteId, "quoteId");

        var quote = Objects.requireNonNull(
                quotes.quoteFor(quoteId), "quote");

        if (!quote.quoteId().equals(quoteId)
                || !quote.customerId().equals(customerId)
                || quote.total().signum() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid quote or customer mismatch");
        }

        // Single time snapshot for this entire decision.
        Instant now = clock.instant();

        // Contract: expires at exact expiresAt (exclusive).
        if (!now.isBefore(quote.expiresAt())) {
            throw new QuoteExpiredException();
        }

        orders.save(new OrderEntity(
                orderId, quoteId, customerId,
                quote.total(), now));

        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(), orderId, customerId,
                quote.total(), now));
    }
}
~~~

**Why read only once?** If the service calls `clock.instant()` for the expiry check, then calls it again for the entity and again for the event, all three values can differ under a real clock; worse, the decision might pass before the deadline while `acceptedAt` lands after the deadline due to scheduling. Reading one instant and reusing it consistently simplifies auditing and testing.

Because `place` is called through a Spring-managed bean, `@Transactional` is active in module tests; in unit tests instantiated via `new OrderService(...)`, that annotation **does not open a transaction**.

**Example scope:** This does not implement full race prevention, clock synchronization with providers, replay protection for identical `orderId`s, or idempotency. In production, if quotes can be canceled/modified or repriced concurrently, you need reservation/optimistic-locking contracts or an atomic confirmation step; comparing `Instant` alone does not solve that.

## 10. Unit Tests: Use Clock.fixed Instead of Thread.sleep

In pure unit tests, repository and publisher can be Mockito mocks; `Clock` is a **real fixed object**.

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderEntity;
import com.example.shop.orders.internal.OrderRepository;
import com.example.shop.quotes.api.QuoteProvider;
import com.example.shop.quotes.api.QuoteSnapshot;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.context.ApplicationEventPublisher;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OrderClockUnitTests {

    static final Instant NOW =
            Instant.parse("2026-11-26T02:00:00Z");
    @Mock QuoteProvider quotes;
    @Mock OrderRepository repository;
    @Mock ApplicationEventPublisher publisher;

    @Test
    void usesFixedClockForEntityAndEventTimestamp() {
        Clock fixed = Clock.fixed(NOW, ZoneOffset.UTC);
        var service = new OrderService(
                quotes, repository, publisher, fixed);

        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        UUID quoteId = UUID.randomUUID();

        when(quotes.quoteFor(quoteId)).thenReturn(
                new QuoteSnapshot(quoteId, customerId,
                        new BigDecimal("100000.00"),
                        NOW.plusSeconds(60)));

        service.place(orderId, customerId, quoteId);

        var entityCaptor = ArgumentCaptor.forClass(
                OrderEntity.class);
        verify(repository).save(entityCaptor.capture());

        var eventCaptor = ArgumentCaptor.forClass(
                OrderPlaced.class);
        verify(publisher).publishEvent(eventCaptor.capture());

        assertThat(entityCaptor.getValue().getAcceptedAt())
                .isEqualTo(NOW);
        assertThat(eventCaptor.getValue().occurredAt())
                .isEqualTo(NOW);
        assertThat(eventCaptor.getValue().orderId())
                .isEqualTo(orderId);
    }
}
~~~

What this test **proves**: application code uses the injected `Clock`'s instant and passes entities/events with the exact timestamp to mocks. What it **does not prove**: committed rows, post-commit listener execution, or completed event registry entries. Because repository/publisher are mocks and the service is built with `new`, this is strictly a unit test.

### 10.1. Testing Before / At / After Expiry

~~~java
@Test
void exactlyAtQuoteExpiryDoesNotSaveOrPublish() {
    Instant expiresAt = NOW;
    Clock fixed = Clock.fixed(expiresAt, ZoneOffset.UTC);
    var service = new OrderService(
            quotes, repository, publisher, fixed);

    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    UUID quoteId = UUID.randomUUID();

    when(quotes.quoteFor(quoteId)).thenReturn(
            new QuoteSnapshot(quoteId, customerId,
                    new BigDecimal("100000.00"), expiresAt));

    assertThatThrownBy(() ->
            service.place(orderId, customerId, quoteId))
            .isInstanceOf(QuoteExpiredException.class);

    verifyNoInteractions(repository, publisher);
}
~~~

Add static imports `assertThatThrownBy` and `verifyNoInteractions`. The **exact-deadline** case must be rejected per contract, with no sleeps. Use `Clock.fixed(NOW.minusNanos(1), UTC)` and `Clock.fixed(NOW.plusNanos(1), UTC)` for the other two boundary cases.

### 10.2. Avoid "One Second After Now" Fixtures

**Prone to flakiness:**

~~~java
Instant expiresAt = Instant.now().plusMillis(50);
service.place(orderId, customerId, quoteId);
~~~

Outcomes change if the machine pauses for more than 50ms. Both the `expiresAt` fixture and the business decision must derive from **a single test-controlled instant**, never from real wall time across two separate calls.

## 11. @ApplicationModuleTest: Clock.fixed, Real Repository, and PublishedEvents

Suppose the `orders` module uses `OrderClockConfiguration` from Section 7 and has appropriate datasource/JPA setup. The test starts only the `orders` module, replaces `quotes`'s public `QuoteProvider` with `@MockitoBean`, yet lets `OrderService`, `OrderRepository`, and `ApplicationEventPublisher` run for real.

To avoid colliding `Clock` beans, the test imports a **@Primary** clock with a fixed instant:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderRepository;
import com.example.shop.quotes.api.QuoteProvider;
import com.example.shop.quotes.api.QuoteSnapshot;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ApplicationModuleTest
@Import(OrderTimeModuleTests.FrozenTime.class)
class OrderTimeModuleTests {

    static final Instant NOW =
            Instant.parse("2026-11-26T02:00:00Z");

    @Autowired OrderService service;
    @Autowired OrderRepository orders;

    // Mock only the public API outside the module under test.
    @MockitoBean QuoteProvider quotes;

    @TestConfiguration(proxyBeanMethods = false)
    static class FrozenTime {

        @Bean
        @Primary
        Clock fixedOrderClock() {
            return Clock.fixed(NOW, ZoneOffset.UTC);
        }
    }

    @Test
    void validQuotePersistsOrderAndPublishesStableTime(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        UUID quoteId = UUID.randomUUID();
        var total = new BigDecimal("250000.00");

        when(quotes.quoteFor(quoteId))
                .thenReturn(new QuoteSnapshot(
                        quoteId, customerId, total,
                        NOW.plusSeconds(1)));

        service.place(orderId, customerId, quoteId);

        verify(quotes).quoteFor(quoteId);

        // Real JPA: data was persisted by the service.
        assertThat(orders.findById(orderId))
                .get()
                .satisfies(entity -> {
                    assertThat(entity.getQuoteId())
                            .isEqualTo(quoteId);
                    assertThat(entity.getCustomerId())
                            .isEqualTo(customerId);
                    assertThat(entity.getTotal())
                            .isEqualByComparingTo(total);
                    assertThat(entity.getAcceptedAt())
                            .isEqualTo(NOW);
                });

        // Real publisher: event carries the same timestamp.
        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .singleElement()
                .satisfies(event -> {
                    assertThat(event.customerId())
                            .isEqualTo(customerId);
                    assertThat(event.total())
                            .isEqualByComparingTo(total);
                    assertThat(event.occurredAt())
                            .isEqualTo(NOW);
                    assertThat(event.eventId()).isNotNull();
                });
    }
}
~~~

**This moves beyond unit testing:** the repository actually executes via Spring Data JPA and events are observed through Spring's event infrastructure. Because `Clock.fixed` supplies a whole-second instant, timestamps in this example rarely hit precision mismatches between Java and the database. In other projects, verify the database column precision/type for `accepted_at` before asserting exact equality.

### 11.1. What This Module Test Does Not Yet Prove

- That the **real** quote provider accepts the quote and sets `expiresAt` per contract.
- That another module's listener was bootstrapped and processed `OrderPlaced`.
- That the Publication Registry completed per target.
- That an external broker or email provider received an integration event.
- That all services/brokers/databases share the same physical clock.

It thoroughly verifies the time logic of `orders`, while each other layer requires its own test.

### 11.2. Do Not Mock Both Repository and Publisher Together

A counterexample:

~~~java
@ApplicationModuleTest
class TooIsolatedOrderTests {

    @MockitoBean OrderRepository orders;
    @MockitoBean ApplicationEventPublisher publisher;
    @MockitoBean QuoteProvider quotes;

    // Only verifies save(...) and publishEvent(...).
}
~~~

This test can check pure orchestration, yet provides **no real persistence/event publication evidence**. If the goal is verifying the same timestamp flows through JPA and the Spring publisher, keep both components real. `@ApplicationModuleTest` cannot generate integration evidence if you mock away the key boundaries yourself.

## 12. Testing at the Exact Expiration Instant with Real JPA

Module tests also need negative assertions. In `OrderTimeModuleTests`:

~~~java
@Test
void quoteAtExactDeadlineIsRejectedWithoutDbOrEvent(
        PublishedEvents events) {

    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    UUID quoteId = UUID.randomUUID();

    // NOW == expiresAt: isBefore returns false.
    when(quotes.quoteFor(quoteId))
            .thenReturn(new QuoteSnapshot(
                    quoteId, customerId,
                    new BigDecimal("250000.00"), NOW));

    assertThatThrownBy(() ->
            service.place(orderId, customerId, quoteId))
            .isInstanceOf(QuoteExpiredException.class);

    assertThat(orders.existsById(orderId)).isFalse();
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .isEmpty();
}
~~~

This is a critical **boundary test**: a buggy implementation using `now.isAfter(expiresAt)` would **allow** the equality case, causing this assertion to fail.

### 12.1. Quote Already Expired by One Second

~~~java
@Test
void oldQuoteIsRejectedWithoutPersistence(
        PublishedEvents events) {

    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    UUID quoteId = UUID.randomUUID();

    when(quotes.quoteFor(quoteId))
            .thenReturn(new QuoteSnapshot(
                    quoteId, customerId,
                    new BigDecimal("250000.00"),
                    NOW.minusSeconds(1)));

    assertThatThrownBy(() ->
            service.place(orderId, customerId, quoteId))
            .isInstanceOf(QuoteExpiredException.class);

    assertThat(orders.existsById(orderId)).isFalse();
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .isEmpty();
}
~~~

### 12.2. Quote Belonging to Another Customer

This test is not purely about clocks, yet shows how **quote ownership validation** sits alongside expiration checks:

~~~java
@Test
void quoteOwnedByAnotherCustomerDoesNotPersist(
        PublishedEvents events) {

    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    UUID otherCustomerId = UUID.randomUUID();
    UUID quoteId = UUID.randomUUID();

    when(quotes.quoteFor(quoteId))
            .thenReturn(new QuoteSnapshot(
                    quoteId, otherCustomerId,
                    new BigDecimal("250000.00"),
                    NOW.plusSeconds(60)));

    assertThatThrownBy(() ->
            service.place(orderId, customerId, quoteId))
            .isInstanceOf(IllegalArgumentException.class);

    assertThat(orders.existsById(orderId)).isFalse();
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .isEmpty();
}
~~~

These tests use distinct UUIDs to avoid fixture collisions. When testing commits and `AFTER_COMMIT` listeners, **do not wrap the entire test in a rollback-by-default `@Transactional`**. When the service opens a transaction via Spring proxy and returns normally, its commit usually completes before the test queries the database.

## 13. @MockitoBean Clock: An Alternative and Its Traps

If each test wants to stub time independently without a `@TestConfiguration`, you can use Spring Test's `@MockitoBean Clock` **in a separate test class**:

~~~java
@ApplicationModuleTest
class OrderTimeWithMockitoBeanTests {

    @Autowired OrderService service;
    @Autowired OrderRepository orders;

    @MockitoBean QuoteProvider quotes;
    @MockitoBean Clock clock;

    @Test
    void usesStubbedInstant() {
        Instant testNow =
                Instant.parse("2026-11-26T02:00:00Z");
        when(clock.instant()).thenReturn(testNow);

        UUID orderId = UUID.randomUUID();
        UUID quoteId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        when(quotes.quoteFor(quoteId))
                .thenReturn(new QuoteSnapshot(
                        quoteId, customerId,
                        new BigDecimal("100.00"),
                        testNow.plusSeconds(10)));

        service.place(orderId, customerId, quoteId);

        assertThat(orders.findById(orderId))
                .get()
                .extracting(
                        com.example.shop.orders.internal
                                .OrderEntity::getAcceptedAt)
                .isEqualTo(testNow);
    }
}
~~~

This snippet highlights the setup difference; add corresponding imports. With a single `Clock` bean in `orders`, Spring Test can replace it by type; when multiple clock beans exist, select via `@Qualifier` or exact name. This test only uses `clock.instant()`, so stubbing that method suffices for the **sample service**.

### 13.1. A Mock Clock Is Not Automatically a Valid Clock

An unstubbed Mockito mock:

~~~java
Clock clock = mock(Clock.class);

clock.instant(); // May return null.
clock.getZone(); // May return null.
~~~

If code later switches from `clock.instant()` to:

~~~java
LocalDate.now(clock);
~~~

both `Clock.getZone()` and `Clock.instant()` may need valid values. Under-stubbed mocks easily trigger `NullPointerException`s unrelated to business rules.

To mock completely:

~~~java
when(clock.instant()).thenReturn(
        Instant.parse("2026-11-26T02:00:00Z"));
when(clock.getZone()).thenReturn(ZoneOffset.UTC);
~~~

Still, **`Clock.fixed` is usually simpler and more accurate**. Mockito fits when intentionally simulating distinct sequential reads, not as the default for every dependency.

### 13.2. Do Not Verify Clock Read Counts Unless Contractual

~~~java
verify(clock, times(1)).instant();
~~~

Use this only if the service truly commits to **taking a single snapshot**, such as keeping DB/event timestamps consistent under a moving clock. Usually, asserting `acceptedAt == occurredAt` and accurate expiry decisions carries stronger value.

If a test forces "read instant exactly twice," valid refactorings can break the test without changing behavior. Do not turn `Clock` into an over-verified collaborator like an internal helper.

### 13.3. Chained thenReturn Can Drift from One Extra Read

~~~java
when(clock.instant()).thenReturn(
        firstInstant, secondInstant);
~~~

This stubbing makes outcomes depend on **the order and count** of `clock.instant()` reads. A single logging/metrics line reading the clock early shifts the test onto the wrong timestamp. When simulating multi-step workflows, use an explicitly controlled mutable clock or inject a distinct clock per test phase.

## 14. MutableClock: Simulating Multiple Timestamps in One Scenario

`Clock.fixed` fits testing a single moment. When the same service lives through multiple steps, e.g.:

1. Create reservation at T0.
2. Query status at T0 + 3 minutes.
3. Expire at T0 + 6 minutes.

you can use a `MutableClock` in **test sources**:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class MutableClock extends Clock {

    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    public MutableClock(Instant initial, ZoneId zone) {
        this.current = new AtomicReference<>(
                Objects.requireNonNull(initial));
        this.zone = Objects.requireNonNull(zone);
    }

    @Override
    public Instant instant() {
        return current.get();
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        // Both clocks share the current instant while using different zones.
        return new Clock() {
            public Instant instant() {
                return current.get();
            }
            public ZoneId getZone() {
                return newZone;
            }
            public Clock withZone(ZoneId zone) {
                return MutableClock.this.withZone(zone);
            }
        };
    }

    public void set(Instant next) {
        current.set(Objects.requireNonNull(next));
    }

    public void advance(Duration amount) {
        current.updateAndGet(now -> now.plus(amount));
    }
}
~~~

This example is enough to simulate instant/zone without carrying it into production unless required. A simple test:

~~~java
Instant t0 = Instant.parse("2026-11-26T02:00:00Z");
MutableClock clock = new MutableClock(t0, ZoneOffset.UTC);

assertThat(clock.instant()).isEqualTo(t0);
clock.advance(Duration.ofMinutes(6));
assertThat(clock.instant()).isEqualTo(t0.plusSeconds(360));
~~~

`AtomicReference` makes reads/updates **atomic**, yet does not make an entire multithreaded workflow deterministic. When multiple threads run clock-based logic over shared state, synchronization and concurrency still need control.

### 14.1. Risk When a Mutable Clock Is a Singleton Spring Bean

Spring Test caches `ApplicationContext`; a `MutableClock` `@Bean` shared across test methods can retain state from the previous test. Under parallel execution, test A calling `advance` can unexpectedly expire test B's data.

Options:

- Explicitly reset the clock in `@BeforeEach` when tests run sequentially.
- Isolate Spring contexts/fixtures for tests with stateful clocks.
- Avoid parallel execution with shared singleton clocks unless isolated.
- Prefer separate test classes using distinct `Clock.fixed` instances for boundary conditions — simpler than a shared mutable clock.

**Never** turn a global static clock into a mutable variable set from tests; that leaks across the entire JVM, including modules outside the test.

## 15. Instant, LocalDate, and Business Timezones

A common bug is using the UTC date to enforce an "end-of-day expiration in the Vietnam market" rule. Look at the exact same instant:

~~~java
Instant moment = Instant.parse("2026-11-26T17:00:00Z");

LocalDate utcDate = LocalDate.ofInstant(
        moment, ZoneOffset.UTC);

LocalDate hcmDate = LocalDate.ofInstant(
        moment, ZoneId.of("Asia/Ho_Chi_Minh"));

assertThat(utcDate).isEqualTo(
        LocalDate.of(2026, 11, 26));
assertThat(hcmDate).isEqualTo(
        LocalDate.of(2026, 11, 27));
~~~

At `17:00 UTC`, Ho Chi Minh City has already crossed **00:00 into the next day**. A test run only during UTC daytime can miss date-rollover bugs.

### 15.1. Business Days May Need Their Own ZoneId

Instead of:

~~~java
LocalDate today = LocalDate.now(); // Uses system default zone.
~~~

prefer:

~~~java
LocalDate businessDay = LocalDate.ofInstant(
        clock.instant(),
        ZoneId.of("Asia/Ho_Chi_Minh"));
~~~

Or if `Clock` already carries the business zone:

~~~java
Clock businessClock =
        clock.withZone(ZoneId.of("Asia/Ho_Chi_Minh"));
LocalDate businessDay = LocalDate.now(businessClock);
~~~

Both are accurate given the same source instant. **Zone information is part of the business contract** whenever settlement dates, filing deadlines, or reporting days depend on region.

### 15.2. LocalDateTime Does Not Represent a Unique Instant

`LocalDateTime.of(2026, 11, 27, 0, 0)` knows no timezone, offset, or specific instant. Never store global deadlines as `LocalDateTime` without an explicit conversion rule.

Prefer:

- `Instant` for timestamps, deadlines, and event occurrences.
- `LocalDate` for "birth date," "estimated delivery date," or business calendar dates not tied to a fixed UTC hour.
- `ZonedDateTime` when expressing a date/time under regional rules.
- `OffsetDateTime` when carrying a specific offset, while noting it does not replace `ZoneId` DST rules.

## 16. Daylight Saving Time (DST): Test Both Gaps and Overlaps

Vietnam does not currently observe DST, yet systems serving multiple markets may use `Europe/Berlin`, `America/New_York`, or other zones with clock shifts.

For `Europe/Berlin` in 2026:

- **2026-03-29:** one local hour is skipped when springing forward to summer time; for instance, **02:30** does not exist as a standard wall-clock time.
- **2026-10-25:** one local hour repeats when falling back; **02:30** can correspond to two distinct instants.

~~~java
ZoneId berlin = ZoneId.of("Europe/Berlin");

LocalDateTime gap =
        LocalDateTime.of(2026, 3, 29, 2, 30);
ZonedDateTime resolvedGap = gap.atZone(berlin);

// Java time-zone rules resolve the nonexistent hour.
assertThat(resolvedGap.toLocalTime())
        .isEqualTo(LocalTime.of(3, 30));

LocalDateTime overlap =
        LocalDateTime.of(2026, 10, 25, 2, 30);
var offsets = berlin.getRules().getValidOffsets(overlap);
assertThat(offsets).hasSize(2);
~~~

This snippet requires imports for `LocalDateTime`, `ZonedDateTime`, `LocalTime`, and AssertJ. Avoid naively adding 24 hours via `Duration.ofDays(1)` to mean "tomorrow at the same local time" in DST markets. `Period.ofDays(1)`, `ZonedDateTime.plusDays(1)`, and adding `Duration.ofHours(24)` differ across clock transitions.

### 16.1. Testing One Instant, Multiple Zones

A business test can fix a **single `Instant`** and evaluate two zones:

~~~java
Instant fixed = Instant.parse("2026-03-29T01:30:00Z");

Clock utcClock = Clock.fixed(fixed, ZoneOffset.UTC);
Clock berlinClock = utcClock.withZone(
        ZoneId.of("Europe/Berlin"));

assertThat(utcClock.instant()).isEqualTo(
        berlinClock.instant());
assertThat(ZonedDateTime.now(berlinClock).getHour())
        .isEqualTo(3);
~~~

This guards the distinction between **a point on the timeline** and **local calendar display**.

## 17. Database Time Does Not Automatically Follow Spring Clock

In production, `acceptedAt` can be populated by application code, the JPA provider, or SQL schema defaults. Those three sources **do not stay in sync automatically** just because you override a `Clock` bean.

| Timestamp origin | Who decides the value? | Does `Clock.fixed` control it? |
| --- | --- | --- |
| `new OrderEntity(..., clock.instant())` | `OrderService` and the injected `Clock`. | **Yes.** |
| `@PrePersist void init() { this.createdAt = Instant.now(); }` | JVM system clock inside the entity callback. | **No**, unless the callback uses `Clock`. |
| `@CreationTimestamp` | Hibernate timestamp generation per version and selected source. | **Not by default.** |
| Spring Data `@CreatedDate` | Spring Data auditing via its `DateTimeProvider`. | Only when auditing is configured to use the matching `Clock`. |
| `DEFAULT CURRENT_TIMESTAMP` | Database. | **No.** |
| `BEFORE INSERT` trigger setting timestamp | Database trigger. | **No.** |
| Kafka record timestamp | Producer/broker, depending on config. | Not merely by injecting `Clock` into `OrderService`. |

### 17.1. Database CURRENT_TIMESTAMP Example

~~~sql
CREATE TABLE checkout_sessions (
    id UUID PRIMARY KEY,
    created_at TIMESTAMP WITH TIME ZONE
        DEFAULT CURRENT_TIMESTAMP NOT NULL
);
~~~

If a test pins:

~~~java
Clock clock = Clock.fixed(
        Instant.parse("2026-01-01T00:00:00Z"),
        ZoneOffset.UTC);
~~~

yet inserts omit `created_at` and let the database generate it, the actual value still follows the **database clock**. Do not assert it against the fixed instant and conclude `Clock.fixed` is broken.

**How to choose tests:** If the contract requires all modules to share one `business occurredAt`, compute the time at the application layer and pass it explicitly to entities/events. If the contract relies on the database clock (such as DB-certified audits), test against the real database source using appropriate time-window assertions instead of forcing it to match a Java `Clock`.

### 17.2. Spring Data Auditing Has Its Own Time Source

With `@CreatedDate`, `@EnableJpaAuditing`, and Spring Data auditing infrastructure, you can configure a `DateTimeProvider` backed by the injected `Clock`:

~~~java
import java.time.Clock;
import java.time.temporal.TemporalAccessor;
import java.util.Optional;
import org.springframework.context.annotation.Bean;
import org.springframework.data.auditing.DateTimeProvider;

@Bean
DateTimeProvider orderAuditingTimeProvider(Clock clock) {
    return () -> Optional.of(
            (TemporalAccessor) clock.instant());
}
~~~

Then reference that provider name via `@EnableJpaAuditing(dateTimeProviderRef = "orderAuditingTimeProvider")`, with entity listeners and JPA auditing annotations properly enabled. This is an **illustrative configuration pattern**, not a claim that every module test automatically enables auditing. Check your Spring Data version and active config.

Once the domain service is chosen as the timestamp source, do not force every `@CreatedDate` to equal that exact instant; distinguish **`occurredAt`** (business event time) from **`createdAt`** (database/audit record time).

### 17.3. @CreationTimestamp Is Not @CreatedDate

`@CreationTimestamp` is a Hibernate mechanism; `@CreatedDate` belongs to Spring Data auditing. They differ in configuration and time generation, potentially reading JVM or database time depending on source/version. A test injecting `Clock` **proves neither** is under control.

If your system uses those annotations, write real integration tests with entity mappings and verify timestamps after flush/read-back. Never guess the time source from an annotation name.

## 18. Timestamp Precision: Java Instant Nanoseconds vs. SQL Do Not Always Match

`Instant` supports nanoseconds, whereas database columns, JDBC drivers, and providers may store microseconds or milliseconds, or apply dialect timezone conversions.

For example, an instant from Java:

~~~java
Instant detailed =
        Instant.parse("2026-11-26T02:00:00.123456789Z");
~~~

may be read back from the database as:

~~~text
2026-11-26T02:00:00.123457Z
~~~

if the schema/provider rounds to microseconds. A test asserting `assertThat(reloaded.getAcceptedAt()).isEqualTo(detailed)` can fail even when business behavior is right if the contract requires only microsecond precision.

### 18.1. Define the Precision Contract Before Asserting

- If the contract stores timestamps **to whole seconds**, use whole-second fixed instants and assert equality.
- If the contract requires milliseconds, normalize/truncate per the **published rule** and test on the matching database.
- If true nanoseconds are required, verify column/driver/provider support and read-back values rather than trusting Java `Instant` alone.
- When checking deadlines, decide how **equality after rounding/truncation** is handled.
- Never mask discrepancies with an overly wide `isCloseTo(..., within(5, MINUTES))`; that can hide timezone offsets or minute-scale bugs.

An `Instant` predicate in code can be exact, yet writing to DB and reading back still requires migration/schema tests. Module tests using only H2 may miss PostgreSQL timezone/precision behavior.

### 18.2. SQL Zones and Database Sessions

Column type `TIMESTAMP WITH TIME ZONE` does not guarantee identical storage/read semantics across vendors. For example, PostgreSQL `timestamptz` normalizes instants and formats per session timezone, while other vendors behave differently. Be sure to:

1. Follow one consistent rule when storing `Instant`.
2. Specify the database dialect and JDBC timezone settings.
3. Test on a production-representative database when timestamps are a critical contract.
4. Compare **instants** rather than formatted offset strings when checking the same point on the timeline.

## 19. @Scheduled Cannot Be Fast-Forwarded with Clock.fixed

Suppose a job cleans up expired reservations:

~~~java
@Scheduled(fixedDelayString = "${app.reservations.cleanup-delay}")
public void cleanup() {
    expireAllBefore(clock.instant());
}
~~~

If a test advances `Clock` from T0 to T0 + one day, **that does not mean Spring's scheduler will immediately invoke `cleanup()`**. `@Scheduled`/schedulers/executors fire on their own timers or triggers.

### 19.1. Separate "When the Job Runs" from "What the Job Does"

A more testable design:

~~~java
@Service
public class ReservationExpiryService {

    private final ReservationRepository reservations;
    private final Clock clock;

    public ReservationExpiryService(
            ReservationRepository reservations, Clock clock) {
        this.reservations = reservations;
        this.clock = clock;
    }

    @Transactional
    public void expireDue() {
        Instant cutoff = clock.instant();
        reservations.markExpiredBeforeOrAt(cutoff);
    }
}
~~~

In another class dedicated strictly to triggering:

~~~java
@Component
class ReservationExpiryScheduler {

    private final ReservationExpiryService expiry;

    ReservationExpiryScheduler(ReservationExpiryService expiry) {
        this.expiry = expiry;
    }

    @Scheduled(fixedDelayString = "${app.reservations.cleanup-delay}")
    public void tick() {
        expiry.expireDue();
    }
}
~~~

This is an **illustrative pattern**, requiring definitions for `ReservationRepository.markExpiredBeforeOrAt`, query/update transactions, and scheduling enabled. Business logic tests call `expiry.expireDue()` through the Spring bean with a fixed clock and assert DB rows; schedule registration/timing belongs to a separate test.

**Note:** Here the scheduler calls a separate `@Transactional` service through its Spring proxy. Calling an `@Transactional` method via `this` inside the same bean can bypass the proxy.

### 19.2. Clock.fixed Is Unfit as a Test Polling Deadline

If a test writes a loop:

~~~java
Instant deadline = clock.instant().plusSeconds(10);
while (clock.instant().isBefore(deadline)) {
    // Wait for async callback.
}
~~~

under `Clock.fixed`, the condition **never changes**, and the loop may never terminate. To wait in **real wall time**, use Awaitility, JUnit timeouts, or a proper monotonic timer. Use fixed `Clock` solely to control the SUT's **business time**.

## 20. Async Event Listeners: occurredAt Differs from processedAt

In a Spring Modulith application:

~~~text
T0: OrderService accepts order and publishes OrderPlaced
T1: Source transaction commits
T2: @ApplicationModuleListener begins processing
T3: Listener saves side effect, publication completes
~~~

`OrderPlaced.occurredAt` should carry the business time T0. The listener may record a `processedAt` from the **receiving module's** clock at T2/T3. Do not force both timestamps to be identical just to make tests pass easily.

~~~mermaid
sequenceDiagram
    participant Orders
    participant DB as Orders DB
    participant Registry as Publication Registry
    participant Listener as Notifications listener
    participant Out as Notifications store
    Orders->>Orders: now = clock.instant()
    Orders->>DB: save acceptedAt = now
    Orders->>Registry: publish OrderPlaced(occurredAt = now)
    Orders-->>DB: COMMIT
    Registry-->>Listener: after-commit delivery
    Listener->>Listener: processedAt = receiverClock.instant()
    Listener->>Out: save processing result
    Listener-->>Registry: completion
~~~

This diagram is conceptual: Registry, store, async listener, and transaction behavior vary by configuration/version. Producer `PublishedEvents` sees the **emitted event**, not proof that listener T3 completed.

### 20.1. Testing Post-Commit Listeners

If the receiver must preserve the exact `occurredAt`, trigger the event through Spring event infrastructure in a committing transaction and use `Scenario` or Awaitility to await the side effect:

~~~java
await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() -> {
            var result = notificationRepository
                    .findByOrderId(orderId).orElseThrow();

            assertThat(result.getEventOccurredAt())
                    .isEqualTo(expectedOccurredAt);
        });
~~~

This snippet requires fixtures, the repository, and Awaitility imports; it is not a standalone test class. It protects the **event timestamp passed to the listener**. To confirm the listener runs only **after commit**, pair commit-vs-rollback controls with a real transaction.

### 20.2. Never Use Thread.sleep to "Wait for Another Day"

With a fixed `Clock`, `Thread.sleep(1000)` only sleeps **one real second**; the SUT still observes the exact same `clock.instant()`. For async events, use condition-based awaits for state; for business deadlines, advance the test clock or supply a new fixed clock.

## 21. Transactions and Time: A Snapshot Does Not Prove Commit

A module test may assert:

~~~java
assertThat(events.ofType(OrderPlaced.class)
        .matching(OrderPlaced::orderId, orderId))
        .singleElement()
        .satisfies(e ->
                assertThat(e.occurredAt()).isEqualTo(NOW));
~~~

This proves **the event was emitted with the right timestamp**. It does not prove the source transaction committed; `publisher.publishEvent(...)` can execute **before an exception rolls back the transaction**.

When verifying each aspect:

- **Commit:** Query `OrderRepository` after `OrderService.place` returns normally through the Spring proxy.
- **Rollback:** Inject a real failure before commit; assert no row remains, without inferring no event was ever published.
- **`AFTER_COMMIT` listener:** Real listener with a committing positive control and a rolling-back negative control.
- **Publication Registry:** Check per-target publication status when persistence is enabled.
- **External effects:** Test transport/idempotency independently; never treat `Clock.fixed` as an exactly-once guarantee.

### 21.1. Class-Level @Transactional on Tests Misleads Commit Claims

~~~java
@ApplicationModuleTest
@Transactional
class OrdersRollbackByDefaultTests {
    // ...
}
~~~

Spring Test typically rolls back the outer transaction after each method. `OrderService` with `REQUIRED` propagation may join that transaction, so a query inside the test sees an **uncommitted** row and `AFTER_COMMIT` listeners have not run. Never treat that as proof of commit or listener completion.

### 21.2. Timestamps Captured Before Commit Can Be Much Earlier

`acceptedAt = clock.instant()` inside a service reflects the **acceptance decision time**, not necessarily SQL commit time. Under lock contention, the gap can be significant. Name timestamp fields to reflect their true semantics (`acceptedAt`, `requestedAt`, `committedAt`, `processedAt`), rather than using an ambiguous `createdAt` for everything.

## 22. Clock Skew and External System Time

A quote's `expiresAt` emitted by the `quotes` service may rely on another host's clock. If `orders` runs **two minutes fast** due to clock drift, it may reject quotes prematurely; if slow, it may accept a quote the provider already treats as expired.

A `Clock.fixed` test proves the module's **comparison rule**, not that two physical clocks are synchronized.

### 22.1. Safety Policies Must Be Specified

For high-risk providers, a business contract might require a **safety margin** before expiration:

~~~java
Duration safetyMargin = Duration.ofSeconds(5);
boolean safeToAccept =
        clock.instant().plus(safetyMargin)
                .isBefore(quote.expiresAt());
~~~

Under this policy, quotes are rejected **5 seconds early** to reduce timeout/skew risk; that is a business choice, not a Java Time default. Test the exact boundary `expiresAt.minus(safetyMargin)` (rejected on equality), just before, and just after.

If a contract specifies a **post-expiry grace period**, the logic differs. Never invent margins or grace periods just to silence flaky tests without a business rule.

### 22.2. Clock Synchronization and Time Authority

For security tokens, payments, and distributed leases, establish who is the **time authority**: identity provider, payment service, DB, or another distributed system. NTP/time sync and drift monitoring are operational measures, not replacements for tests.

Specifically for JWT `exp`/`nbf`, security libraries may use their own clock source or configurable clock skew. Injecting `Clock` into `OrderService` does not control security library validation; test that at the proper security integration layer.

## 23. Event Time, Processing Time, and Delivery Order

In event-driven architectures, distinguish:

| Concept | Example | Appropriate test |
| --- | --- | --- |
| **Occurred time** | Order accepted at T0. | Producer test with injected `Clock` and `PublishedEvents`. |
| **Published time** | `publishEvent` called inside transaction. | `PublishedEvents`; does not assert commit. |
| **Committed time** | Database transaction finished successfully. | Integration test through real transaction manager/DB. |
| **Delivered time** | Listener begins receiving event at T1. | Receiver/listener integration test. |
| **Processed time** | Side effect persisted at T2. | Receiver DB state, metrics, or acknowledgements. |
| **Retry time** | Incomplete publication resent at T3. | Event Publication Registry and recovery integration tests. |

An `OrderPlaced` event can be redelivered **minutes later**. On replay, `event.occurredAt()` must preserve the original business event timestamp. If a listener builds `new OrderPlaced(..., Instant.now())` on each retry, downstream consumers may treat it as a brand-new event and corrupt logic.

### 23.1. Late Arrival Does Not Mean Late Occurrence

Suppose two events:

~~~text
OrderPlaced A: occurredAt = 09:00, deliveredAt = 09:10
OrderPlaced B: occurredAt = 09:05, deliveredAt = 09:06
~~~

The receiver sees B before A. Ordering by **callback arrival** differs from ordering by **business event time**. Even raw `occurredAt` timestamps do not guarantee **authoritative ordering** if host clocks drift; when strict ordering is required, use sequences/versions, aggregate versions, partition ordering, or an explicit concurrency protocol.

Mockito `InOrder` between two listener mocks proves neither broker ordering nor cross-node commit order.

### 23.2. One Snapshot Instant Gives Consistency, Not Cross-DB Atomicity

In `OrderService`, `acceptedAt` and `occurredAt` share `now`:

~~~java
Instant now = clock.instant();
orders.save(new OrderEntity(
        orderId, quoteId, customerId, total, now));
publisher.publishEvent(new OrderPlaced(
        UUID.randomUUID(), orderId, customerId, total, now));
~~~

This gives **timestamp consistency** between the two records. Yet atomicity between persistence and event publication still depends on transactions, listener phases, publication stores, and externalization mechanisms. **A shared `Clock` does not turn a database and a broker into a distributed transaction.**

## 24. Parameterized Boundary Tests and Mutation Analysis

When expiration is a small predicate, test **all three regions** rather than one happy path. With JUnit 5:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import static org.assertj.core.api.Assertions.assertThat;

class ExpiryBoundaryParameterizedTests {

    private static final Instant EXPIRY =
            Instant.parse("2026-11-26T02:00:00Z");

    @ParameterizedTest
    @CsvSource({
        "-1, true",
        "0, false",
        "1, false"
    })
    void quoteValidOnlyBeforeDeadline(
            long nanosecondDelta, boolean expected) {
        Clock clock = Clock.fixed(
                EXPIRY.plusNanos(nanosecondDelta),
                ZoneOffset.UTC);

        boolean active =
                clock.instant().isBefore(EXPIRY);

        assertThat(active).isEqualTo(expected);
    }
}
~~~

The values `-1`, `0`, `1` are **nanoseconds around the boundary**, not three seconds. This is a pure rule unit test. The module tests in Sections 11–12 add evidence that on each branch the real repository saves or refrains from saving and the right event is published.

### 24.1. Mutations That Should Be Caught

| Code mutation | Test that must catch it |
| --- | --- |
| Replacing `isBefore` with `!isAfter` | Test at **exact deadline**, where equality flips. |
| Switching injected `Clock` to `Instant.now()` | Test with a fixed instant far from today; DB/event timestamps mismatch expectation. |
| Using `LocalDate.now()` instead of business zone | Test at a UTC date boundary differing from market local date. |
| Reading clock twice and writing different DB/event timestamps | Assert `acceptedAt` and `occurredAt` share the same snapshot. |
| Removing quote-customer ownership check | Negative mismatch test saves/publishes nothing. |
| Using DB default `CURRENT_TIMESTAMP` instead of service-computed `acceptedAt` | JPA read-back test with fixed instant catches the drift. |
| Dropping `@Transactional` or breaking rollback | Integration commit/rollback test, not just clock assertions. |
| Listener regenerating `occurredAt` on retry | Receiver/replay contract test. |
| Changing `<=` to `<` in cleanup query | Test at exact boundary `expiresAt == cutoff`. |
| Using `Clock.systemDefaultZone()` in calendar policies | Timezone CI tests across differing zones. |

You do not need a huge wall of mocks to catch these mutations; you need **assertions at the exact semantic boundaries** and meaningful test timestamps.

## 25. Choosing Clock Doubles by Test Type

| Scope | Time source | Other dependencies | Evidence gained |
| --- | --- | --- | --- |
| Predicate unit test | Real `Clock.fixed`. | No Mockito needed. | Before/at/after expiry rules. |
| Service unit test | `Clock.fixed`; repository/publisher may use `@Mock`. | Stub `QuoteProvider`. | Service passes exact entity/event timestamps to mocks. |
| Modulith `STANDALONE` | `@TestConfiguration` + `@Primary Clock.fixed` or `@MockitoBean Clock`. | Mock public `quotes.api`; real JPA/publisher. | Accurate DB/event state and timestamps inside module. |
| Modulith `DIRECT_DEPENDENCIES` | Clock controlled per integration contract. | Real quote provider. | Cross-module wiring and expiry contract. |
| JPA slice | Fixture/Clock timestamps if supported by entity. | Real repository/`EntityManager`. | Mappings, precision, and SQL/read-back. |
| Scheduler business logic | Fixed or mutable test clock. | Real job method/repository. | Cleanup predicate and state. |
| Scheduler trigger | Appropriate scheduler/virtual-time mechanism. | Spring scheduling setup. | When the job is triggered per config. |
| Async listener | Receiver clock per goal. | Real listener and transaction/event infra. | Preserved event time and final side effects. |
| External integration | Appropriate clock/time authority. | Real/fake DB/broker/HTTP test environment. | Schema, transport, skew/retry behavior. |

### 25.1. When Should You Use Mockito.spy(Clock)?

Normally **never**. Spying on `Clock.systemUTC()` still reads **real system time** for unstubbed methods; `when(spy.instant())` can invoke the real method during stubbing (a Mockito spy quirk). It is not as dangerous as spying on a payment gateway, yet introduces confusion when determinism is needed.

To advance time, use `Clock.fixed` or a controlled `MutableClock`. To count how many times code reads the timestamp, use Mockito `@Mock Clock` in a very narrow unit test; never spy just to call `verify(clock).instant()`.

### 25.2. Is One Clock for Multiple Modules Always Right?

Some systems need one shared `TimeSource` to unify instants; others need distinct business zones per tenant or domain. Do not create an arbitrary shared module dependency just because several modules need `Clock`: `java.time.Clock` is a JDK abstraction that can be configured at application bootstrap and injected wherever needed.

If you design a **shared time module**, expose a clear API, verify dependencies with `ApplicationModules.verify()`, and avoid dependency cycles. Never let `orders` import `quotes`'s internal repositories or configs just to share a clock.

## 26. Verifying Architectural Boundaries with ApplicationModules

Suppose `orders` declares:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "quotes :: api")
package com.example.shop.orders;
~~~

Then `OrderService` may depend only on public `QuoteProvider` and `QuoteSnapshot`, never importing `quotes.internal.QuoteRepository` to "check expiration directly in the database."

Architecture test:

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

`ApplicationModules.verify()` enforces module dependency graph rules, unexposed API access, and `allowedDependencies` under Spring Modulith's model. It **does not replace** time-boundary or DB/event tests. A service can obey module APIs yet still call `Instant.now()` or pick the wrong timezone.

### 26.1. Easy Test Startup Does Not Mean Valid Modules

When `@ApplicationModuleTest(STANDALONE)` misses `QuoteProvider`, replacing it with `@MockitoBean QuoteProvider` makes sense because it is a cross-module public collaborator. Replacing `quotes.internal.QuoteRepository` with a mock lets the test boot yet leaves an architecture-violating dependency. Mockito never legalizes cross-boundary imports.

Because `orders` uses `Clock` as a JDK abstraction, mocking/faking `Clock` **does not require** adding a dependency on `quotes`; they are two separate boundaries: **time source** and **expiry value**.

## 27. CI Quality Gates: Do Not Run Tests in Only One Timezone

| Gate | What to protect | Tools | Bugs caught |
| --- | --- | --- | --- |
| **Unit time boundary** | `now < expiresAt`, equality expires. | `Clock.fixed`, parameterized tests. | Off-by-one nanosecond/equality bugs. |
| **Unit orchestration** | Consistent snapshot timestamp, right payload. | Mockito repository/publisher, captors. | Code bypassing injected `Clock`. |
| **Module persistence** | Order persists accurate `acceptedAt`. | `@ApplicationModuleTest`, real JPA. | Unpersisted timestamps or broken mappings. |
| **Module event publication** | Event carries accurate `occurredAt`. | `PublishedEvents`. | Event timestamp reading a different system clock. |
| **Negative expiry** | Expired quote creates no row/event. | Clock fixed at and past deadline. | Accepting expired quotes. |
| **Business timezone** | Calendar date matches specified region. | Clock fixed with matching `ZoneId`. | Date drift at UTC midnight. |
| **DST** | Gaps/overlaps resolved per policy. | `ZoneId`/real calendar rules. | Schedules firing on wrong summer/winter hour. |
| **Database precision** | Timestamps read back per schema. | `@DataJpaTest`, matching dialect. | Truncation/mapping/zone bugs. |
| **Migration/schema** | Column types, defaults, and DB time sources. | Real migrations + DB integration tests. | H2/DDL-auto hiding production drift. |
| **Provider contract** | Quote expiry and customer ownership are right. | `quotes` module tests. | Mocks assuming wrong provider behavior. |
| **Wiring** | `orders` gets real quotes per contract. | `DIRECT_DEPENDENCIES` tests. | Missing beans or cross-module mismatches. |
| **Scheduler** | Cleanup uses right cutoff and triggers properly. | Unit job method + scheduler integration. | Assuming advancing `Clock` runs timers. |
| **Async/registry** | Listener finishes post-commit; replay keeps event time. | `Scenario`/Awaitility, registry tests. | Event time overwritten during retries. |
| **Clock skew** | External systems honor safety margin/authority. | Contract/integration tests. | Accepting expired quotes under drift. |
| **Architecture** | Valid named interfaces and dependency rules. | `ApplicationModules.verify()`. | `quotes.internal` imports, cycles. |

### 27.1. Cost-Balanced CI Strategy

PRs should run **unit time boundary**, architecture tests, and fast JPA module tests. For products serving multiple regions, test explicit inputs around midnight/DST rather than relying on the CI runner's timezone.

Tests involving real DBs, brokers, schedulers, or external providers can live in a dedicated integration stage, yet must run when changes touch schemas, time handling, event contracts, or reliability. **Never turn everything into mocked-clock unit tests** and skip the real infrastructure you need to prove.

### 27.2. Never Depend on the CI OS Clock

A deterministic suite should pass whether:

- CI runs at midnight.
- The server timezone is UTC or another region.
- Builds slow down or cron schedules shift.
- Servers differ from a developer's local timezone.

When a business contract needs a specific zone, tests must **declare that zone explicitly**. For boundary tests, use `Clock.fixed` rather than mutating JVM-wide `System.setProperty("user.timezone", ...)`, which interferes with parallel tests and cached timezones.

## 28. Common Anti-Patterns

### 28.1. Calling Instant.now() Directly in Services

~~~java
if (Instant.now().isBefore(expiresAt)) {
    // ...
}
~~~

Tests cannot control the current instant. Inject `Clock` and call `clock.instant()`.

### 28.2. Thread.sleep to Pass Expiration

~~~java
Thread.sleep(1_000);
assertThat(service.isExpired()).isTrue();
~~~

Slow, flaky, and misses nanosecond boundaries. Use fixed/mutable clocks and test exact moments.

### 28.3. Mocking Clock.instant and Forgetting getZone

~~~java
when(clock.instant()).thenReturn(T0);
// LocalDate.now(clock) may need a valid clock.getZone().
~~~

Use `Clock.fixed(T0, zone)` or stub every method the SUT uses.

### 28.4. Calling Clock.offset on systemUTC "Fixed"

~~~java
Clock clock = Clock.offset(
        Clock.systemUTC(), Duration.ofDays(1));
~~~

The clock still ticks with real time; unsuitable for testing an exact boundary.

### 28.5. Using Clock.fixed to Wait on Async Timeouts

Business time never advances, so wait loops may never finish; use Awaitility or monotonic wall-clock timeouts.

### 28.6. Mocking OrderRepository in DB Tests

`verify(save)` proves only an invocation. Keep repositories/JPA real in `@ApplicationModuleTest`.

### 28.7. Mocking ApplicationEventPublisher in Tests Needing PublishedEvents

Replacing the publisher can bypass event dispatch. Keep the publisher real; mock only cross-module APIs or I/O boundaries.

### 28.8. Assuming @CreatedDate Automatically Uses the Injected Clock

Spring Data auditing uses its own `DateTimeProvider`; JPA/Hibernate and databases have distinct time sources. Configure explicitly and write integration tests.

### 28.9. Comparing Post-DB Instants with Exact Nanoseconds

Databases may truncate precision; testing the wrong contract produces pointless red builds. Pick precision and assert against the published schema.

### 28.10. Using Zoneless LocalDateTime for Cross-Region Expiry

Local wall times do not identify a unique instant, especially across DST. Use `Instant` for absolute deadlines and `ZoneId` for business calendars.

### 28.11. Advancing Clock and Expecting @Scheduled to Fire Automatically

`Clock` controls only business time in code that reads it; scheduler triggers use their own timers. Separate job logic from trigger wiring.

### 28.12. Sharing Mutable Singleton Clocks Across Parallel Tests

Test A advances test B's clock, causing flakiness. Use fixed clocks per context or explicit isolation/reset.

### 28.13. Verifying Exact Clock.instant Call Counts in Every Test

Freezes implementation details; prefer asserting resulting timestamps and expiry decisions.

### 28.14. Equating occurredAt and processedAt

Events can be redelivered minutes later, and listeners have their own processing time. Preserve original event time on retries.

### 28.15. Testing Only One Midday Instant

Misses equality boundaries, timezone midnights, DST transitions, database precision, and clock skew. Add targeted boundary cases.

## 29. Debugging Guide When Time Tests Flake

When a time-related test flakes or differs between laptops and CI, investigate systematically:

1. **Where does source code read time?** Search for `Instant.now()`, `LocalDate.now()`, `System.currentTimeMillis()`, `Clock`, SQL `now()`, JPA auditing, or library clocks.
2. **Did the test inject the right `Clock` bean?** Check the Spring context for multiple clock beans, `@Primary`, `@Qualifier`, or bean overrides.
3. **Is the `Clock` truly fixed?** `Clock.offset(Clock.systemUTC(), ...)` still advances; `Clock.tick(...)` also tracks system time.
4. **Is a Mockito mock missing `getZone`?** `LocalDate.now(clock)` differs from `Instant.now(clock)` in needing a zone.
5. **Are there multiple `now` reads?** One read for expiry and another for timestamping can straddle the deadline.
6. **How is the equality boundary defined?** `isBefore`, `isAfter`, `!isBefore`, and `!isAfter` differ at exact equality.
7. **What is the contract's timezone?** UTC timestamps and local business dates diverge at midnight.
8. **Is DST involved?** Nonexistent or repeated local times must resolve per policy.
9. **Does the DB use another time source?** `CURRENT_TIMESTAMP`, triggers, or Hibernate auditing can bypass the injected `Clock`.
10. **Do Java and DB precisions match?** `Instant` nanoseconds may be truncated/rounded.
11. **Is the test inside a rolling-back outer transaction?** A row may be readable before commit yet vanish after the test.
12. **Does the test depend on schedulers/async callbacks?** Changing a business clock does not fast-forward executor timers; await side effects conditionally.
13. **Is a clock shared across tests?** Mutable singletons, Spring context caching, or parallel tests cause interference.
14. **Do external providers use another clock?** Quote expirations, JWTs, and payment validity may rely on the provider's time authority.
15. **Was architecture compromised to make tests pass?** If `orders` imports `quotes.internal`, run `ApplicationModules.verify()`.

### 29.1. Minimal Debugging Workflow

If a test fails with "expired quote was still accepted":

~~~text
1. Log quote.expiresAt in ISO-8601 UTC.
2. Log Clock.instant() inside OrderService.
3. Write a test right at expiresAt with no sleep.
4. Assert exception + no DB row + no OrderPlaced.
5. Verify @MockitoBean QuoteProvider returns the expected customer/quote ID.
6. Confirm OrderService uses the test Clock bean, not Instant.now().
7. If DB still has a row despite the test throwing, inspect transaction boundaries.
8. If another listener caused side effects, check AFTER_COMMIT separately.
~~~

Never "fix" it by raising timeouts from one second to ten seconds without identifying the time source; longer timeouts only hide nondeterminism.

## 30. Case Study: Flash Sales, Orders, and Processing Time

A Spring Modulith platform has:

- `promotions` module exposing public API `PromotionQuote` with `expiresAt` as a UTC instant.
- `checkout` module using `Clock` to accept/reject quotes.
- `orders` module persisting orders with `acceptedAt` in PostgreSQL.
- `notifications` module with an `@ApplicationModuleListener` sending emails after commit.
- An `@Scheduled` job canceling expired reservations.
- Customers in Vietnam and Germany; summary reports grouped by **the market's local calendar date**.

Business contract:

1. Quotes expire **at** `expiresAt`, becoming invalid from equality onward.
2. Take only one `Clock` snapshot for both the decision and `acceptedAt` of a checkout command.
3. If expired, persist no order and publish no `OrderPlaced`.
4. Once an order commits, `OrderPlaced.occurredAt` must remain unchanged when listeners retry.
5. Vietnam reports calculate dates in `Asia/Ho_Chi_Minh`; Germany reports use `Europe/Berlin`.
6. The reservation job selects records with `expiresAt <= cutoff`, though the schedule trigger is not the business clock.

### Questions

1. Why is a test using `Instant.now().plusMillis(100)` then `Thread.sleep(50)` prone to flakiness?
2. For expiration at exact deadline, use `isBefore` or `!isAfter`?
3. To test `expiresAt.minusNanos(1)`, `expiresAt`, and `expiresAt.plusNanos(1)`, how should `Clock` be supplied?
4. Is `Clock.offset(Clock.systemUTC(), Duration.ofDays(1))` deterministic?
5. Why can `@Mock Clock` throw `NullPointerException` when code uses `LocalDate.now(clock)`?
6. In `@ApplicationModuleTest(STANDALONE)` for `checkout`, should you mock the public `promotions` API or `checkout`'s repository?
7. If `acceptedAt` is generated by JPA `@CreationTimestamp`, does injecting `Clock.fixed` control that value automatically?
8. Does `PublishedEvents` seeing `OrderPlaced` prove the transaction committed?
9. If the UTC date is still Nov 26 while Ho Chi Minh City is already Nov 27, which type/zone computes the business date?
10. If a German `LocalDateTime` is 02:30 on a DST overlap day, does it map to a unique instant?
11. Does advancing a mutable clock by six minutes make `@Scheduled(fixedDelay = 60000)` run immediately?
12. If an order commits and a listener receives the event ten minutes late, may `occurredAt` be replaced with `clock.instant()` on retry?
13. PostgreSQL stores timestamps to microseconds while Java has nanoseconds; how should assertions be written?
14. When two nodes drift by a few seconds, is a `Clock.fixed` unit test enough to manage quote expiry risk?
15. If `checkout` imports `promotions.internal.PromotionRepository`, which quality gate catches it?

### Suggested Answers

1. OS scheduling, GC, and high CI load make wait durations/latency unpredictable; tests can unexpectedly cross the deadline.
2. Valid when `now.isBefore(expiresAt)`; equality must reject. `!isAfter` would treat equality as valid, violating the contract.
3. Supply three `Clock.fixed(instant, ZoneOffset.UTC)` instances or a parameterized test with fixed instants, without sleeping.
4. **No.** Its base is the system clock, which keeps advancing in real time; it only adds an offset.
5. An unstubbed Mockito mock's `getZone()` can return null; `Clock.fixed` provides both valid instant and zone.
6. Mock the **public `promotions` API** when testing `checkout` in isolation; keep the tested module's service/repository and event infrastructure real if persistence/events are in scope.
7. Not automatically. Hibernate timestamp generation uses its own source; check provider/config and JPA read-back.
8. No. Events can be published inside a transaction before rollback; test DB commit/rollback and `AFTER_COMMIT` listeners separately.
9. Compute `LocalDate` from `Instant` using `ZoneId.of("Asia/Ho_Chi_Minh")`.
10. No. DST overlap has two valid offsets/instants; `ZoneId` and an explicit offset-selection policy are required.
11. No. Scheduler triggers/real timers are independent of the business `Clock` injected into the job; invoke the job logic directly in unit/integration tests when needed.
12. No. `occurredAt` is the original event time and must stay intact across retries; receivers may track a separate `processedAt`.
13. Define the precision contract, test against the production database/dialect, and normalize if needed; never blindly assert nanoseconds against a microsecond-only schema.
14. Not enough. You need a contract defining time authority, clock sync, and drift/safety margins if applicable, plus integration tests.
15. `ApplicationModules.of(...).verify()` catches dependencies on unexposed/non-named-interface packages or `allowedDependencies` violations.

## 31. Checklist Before Writing Time-Based Data Tests

- [ ] Business rules clearly define when values are **valid**, especially at exact equality.
- [ ] Know whether `expiresAt` is a UTC instant or local date; never mix `Instant` and `LocalDateTime` carelessly.
- [ ] Domain/services use an injected `Clock`, avoiding direct `Instant.now()` calls at controlled points.
- [ ] Production defines an explicit `Clock` bean; tests override the exact bean without ambiguity.
- [ ] Unit tests prefer `Clock.fixed` with explicit instants/zones.
- [ ] When using `@Mock Clock`/`@MockitoBean Clock`, stub both `instant()` and `getZone()` as used by real code.
- [ ] When using `MutableClock`, enforce reset/isolation and avoid unisolated parallel execution.
- [ ] Never use `Thread.sleep` to wait for business expiration.
- [ ] Tests cover three cases: before deadline, **at exact deadline**, and after deadline.
- [ ] Entity/event timestamps share one `now` snapshot when consistency is contractual.
- [ ] Unit tests mocking repositories/publishers claim only invocation evidence.
- [ ] `@ApplicationModuleTest` keeps services, JPA repositories, and publishers real when DB/event assertions are needed.
- [ ] Mock only cross-module public collaborators via `@MockitoBean` in `STANDALONE`.
- [ ] For DB tests, include read-back and recognize test `@Transactional` can prevent real commits.
- [ ] For `@CreatedDate`, `@CreationTimestamp`, and SQL defaults/triggers, confirm their distinct time sources.
- [ ] Schema/JDBC precision is defined; never assert nanoseconds when the DB lacks support.
- [ ] Business dates use explicit `ZoneId` values instead of CI's default timezone.
- [ ] For markets with DST, test gaps/overlaps and local-date rules.
- [ ] For `@Scheduled`, separate business job tests from scheduler trigger tests.
- [ ] For async listeners, await observable state with `Scenario`/Awaitility rather than inferring completion from `PublishedEvents`.
- [ ] On event replay/retry, `occurredAt` is preserved rather than regenerated; idempotency keys/event IDs remain stable.
- [ ] When quotes/tokens originate externally, define time authority, clock skew, and contract margins.
- [ ] Provider modules have their own contract tests rather than relying solely on consumer mock assumptions.
- [ ] Have integration tests without overriding the quote provider when testing real cross-module wiring.
- [ ] `ApplicationModules.verify()` runs in CI to protect named interfaces/`allowedDependencies`.
- [ ] CI covers time boundaries, timezones/DST, persistence precision, event semantics, and appropriate integration layers.

**Conclusion:** Good time testing is not about making the system "run faster" with `Thread.sleep` or mutating the OS clock; it is about **turning time into a controllable input**. `Clock.fixed` is usually the simplest, most reliable test double; Mockito `@Mock Clock` or `@MockitoBean Clock` helps when stubbing individual reads while respecting its limits. In Spring Modulith, mock cross-module public APIs, keep logic/JPA/event publishers real in `@ApplicationModuleTest`, and verify exact-deadline boundaries and timestamps with observable data — while distinguishing the application clock from DBs, schedulers, listeners, brokers, and external time authorities. Finally, `ApplicationModules.verify()` and CI quality gates protect both architecture and hard-to-reproduce time regressions.

### References

- [Java SE — Clock](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html): `fixed`, `offset`, `tick`, `instant`, `withZone`.
- [Java SE — Instant](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Instant.html): points on the UTC timeline, precision, and comparisons.
- [Java SE — ZoneId](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/ZoneId.html): time-zone rules and DST.
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, bootstrap modes, `PublishedEvents`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional listeners, publication registry, and reliability.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): module boundaries, named interfaces, and verification.
- [Spring Framework — @MockitoBean and @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): Spring Test bean overrides.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `AFTER_COMMIT` and transaction phases.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): scheduler triggers and `@Scheduled`.
- [Spring Data — Auditing](https://docs.spring.io/spring-data/jpa/reference/auditing.html): `@CreatedDate` and auditing infrastructure.
- [Mockito — Mockito API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/Mockito.html): stubbing, mocks/spies, and verification.

> Application note: examples assume Java 17+ (Java Time APIs), Spring Framework 6.2+ for `@MockitoBean`, Spring Modulith, Spring Data JPA, JUnit 5, and appropriate datasource/event infrastructure configuration. Several snippets are test skeletons or standalone illustrations requiring project-specific imports, beans, fixtures, and schemas. Exact behavior of JPA auditing, SQL timestamp precision, `@Scheduled`, and the Event Publication Registry depends on versions and configuration. Per the STEP_4 workflow, this is an authored draft; Gradle execution and specialist Content QA have not yet been run.
