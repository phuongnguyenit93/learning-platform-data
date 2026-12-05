# Recording Scenario Timing

A Spring Modulith test can verify that "`OrderPlaced` was published" and "the listener created an invoice," yet still miss an important question: **how long did those conditions take to happen?** When handling events post-commit or asynchronously, checking only the final outcome can hide a slow listener, a long-running transaction, or a test that repeatedly scrapes the wait timeout.

**Recording scenario timing** means observing meaningful durations within a test scenario: stimulus start, call return, event observation, listener side-effect visibility, and—if tracking publications—completion status. Timing numbers must come with **explicit milestone definitions, a correlation ID, and test scope**, rather than a lone `elapsed=123ms`.

This lesson belongs to the **Observability tests** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. We will practice with `Scenario`, `@ApplicationModuleTest`, `@RecordApplicationEvents`, `System.nanoTime()`, conditional-wait event and database tests, metrics observation, and combining `ApplicationModules.verify()` with CI quality gates to catch invalid dependencies, behavioral regressions, and misleading measurements.

> **Principle:** Wait timeouts in tests **are not business SLAs/SLOs**. `await().atMost(10s)` only bounds **condition waiting**; a passing run does not prove production p95 or p99 latency is under 10 seconds. Distinguish "the test does not hang," "latency was observed," and "the system meets its performance budget."

## 1. Which Timing Milestones Exist in a Scenario?

Suppose an order-placement call in the `order` module emits `OrderPlaced`; the `billing` module receives the event and writes an invoice row. We can define these observation milestones:

| Milestone | Name | Meaning |
| --- | --- | --- |
| **T0** | Stimulus started | The test begins invoking `placeOrder(...)` |
| **T1** | Stimulus returned | The service call finishes; with a proxy-managed transaction, commit typically completes before the caller gets a successful return |
| **T2** | Event observed | The test observes an `OrderPlaced` **belonging to that exact stimulus** |
| **T3** | Side effect visible | The test sees the matching order's invoice in the database after listener execution |
| **T4** | Publication completed | The Event Publication Registry backend confirms the matching publication is complete, if configured and observable via API |

```mermaid
sequenceDiagram
    participant Test as Scenario test
    participant Order as order service
    participant Bus as ApplicationEventPublisher
    participant Listener as billing listener
    participant DB as billing database
    Test->>Order: T0 placeOrder(correlationId)
    Order->>Bus: publish OrderPlaced
    Bus-->>Test: T2 event observed by recorder/Scenario
    Order-->>Test: T1 service returns past transaction boundary
    Note over Test,Listener: T1 and T2 do not always occur in this order across configs
    Bus-->>Listener: dispatched appropriately post-commit
    Listener->>DB: write invoice
    DB-->>Test: T3 matching invoice condition becomes visible
    Note over Test,DB: T4 publication completion requires a separate observation
```

**Never assume every milestone always follows T0 → T1 → T2 → T3 → T4.** An event can be published **inside** the transactional method before the call returns, so a recorder can see T2 before T1. Async listeners may start post-commit, and marking publication completion depends on the registry/backend.

### Naming Intervals Properly

| Measured interval | Suggested measurement | Valid conclusion |
| --- | --- | --- |
| **Stimulus call duration** | T0 to T1 with a monotonic clock | Service call latency as observed by the test, including synchronous steps |
| **Time to observed event** | T0 to T2 | Time until the test sees the matching event; **not** listener completion time |
| **Time to side effect** | T0 to T3 | End-to-end latency **observed by the test** until business state appears |
| **Listener handler duration** | Handler start/end within one invocation | Execution time of handler logic, **excluding** prior queue wait |
| **Time to publication completion** | T0 to T4 via registry if available | Time until publication completion status per backend |
| **Test-method duration** | Before/after whole JUnit method | Includes fixtures, assertions, test overhead; **not** business latency |

When logging or graphing, use consistent names such as `stimulusMs`, `eventObservedMs`, and `sideEffectVisibleMs`. Vague names like `processingTime` leave readers unsure whether it covers the handler, the whole flow, or only wait time.

## 2. Which Clock Should You Use to Record Timing?

Distinguish two kinds of time:

- **Absolute point in time (*wall-clock timestamp*):** "the event happened at 10:00:00 UTC"; in Java, typically `Instant` and `Clock`.
- **Elapsed duration (*elapsed duration*):** "37 ms elapsed from stimulus start until the event was observed"; within the same JVM, use `System.nanoTime()` or a stopwatch built on a monotonic clock source.

```java
long startedNanos = System.nanoTime();

// Operation to observe
performAction();

long elapsedNanos = System.nanoTime() - startedNanos;
java.time.Duration elapsed =
        java.time.Duration.ofNanos(elapsedNanos);

System.out.println("Elapsed: " + elapsed.toMillis() + " ms");
```

`System.nanoTime()` has an arbitrary origin; **it is not Unix epoch**. Only use **the difference between two readings within the same JVM**. `Instant.now()` is appropriate for stamping timestamps onto events, yet can be affected by system clock sync/adjustments; avoid subtracting two independent wall-clock timestamps as your primary clock when testing short latencies.

| Tool | Good for | Avoid using for |
| --- | --- | --- |
| `System.nanoTime()` | Measuring elapsed time between two points in the same JVM | Printing UTC timestamps; comparing directly with DB or other-host timestamps |
| `Duration` | Expressing durations and wait bounds with explicit units | Acting as a clock source itself |
| `Clock` + `Instant` | Defining business time, testing deadlines/expirations | Measuring real latency if the clock is fixed in tests |
| `System.currentTimeMillis()` | Simple timestamps when interacting with absolute time | Short benchmarks requiring monotonicity |
| Micrometer `Timer` | Aggregating latency distributions across many runs | Proving behavior or architectural validity on its own |

### Do Not Mix Two Clock Domains

This example **is meaningless**:

```java
// WRONG: nanoTime does not share an epoch with Instant.
long elapsed = System.nanoTime() - event.occurredAt().toEpochMilli();
```

One side is nanoseconds since an arbitrary origin; the other is milliseconds since the UTC epoch. Even after converting units, the origins still differ.

To measure intervals across **two JVMs or two services**, use proper synchronization/distributed tracing and understand clock skew; subtracting `System.nanoTime()` readings taken across two processes is invalid.

## 3. Sample Application: `order` Emits Event, `billing` Processes It

Suppose `com.example.store.StoreApplication` detects two application modules from direct subpackages:

```text
com.example.store
├── StoreApplication.java
├── order/
│   ├── OrderPlacementService.java           ← test stimulus
│   ├── events/
│   │   ├── package-info.java               ← @NamedInterface("events")
│   │   └── OrderPlaced.java
│   └── internal/
│       ├── OrderEntity.java
│       └── OrderRepository.java
└── billing/
    ├── package-info.java                   ← allowedDependencies = "order::events"
    └── internal/
        ├── OrderPlacedListener.java
        └── InvoiceService.java
```

Module `order` owns order persistence and the **exposed event type**. Module `billing` knows `OrderPlaced` but must not import `order.internal.OrderRepository`.

```mermaid
flowchart LR
    subgraph ORDER["order — closed module"]
        SERVICE["OrderPlacementService"]
        EVENT["events: OrderPlaced"]
        ENTITY["internal: OrderEntity, OrderRepository"]
        SERVICE --> ENTITY
        SERVICE -->|"publish"| EVENT
    end
    subgraph BILLING["billing — closed module"]
        LISTENER["OrderPlacedListener"]
        INVOICE["internal: InvoiceService"]
        LISTENER --> INVOICE
    end
    LISTENER -->|"order::events"| EVENT
```

### Exposing the Event via a Named Interface

File `src/main/java/com/example/store/order/events/package-info.java`:

```java
/**
 * Order events for consuming application modules.
 *
 * <p>correlationId links steps across one business flow.
 * occurredAt is the business timestamp when the event was created, not
 * a measurement of listener processing time.
 */
@org.springframework.modulith.NamedInterface("events")
package com.example.store.order.events;
```

Event type:

```java
// order/events/OrderPlaced.java
package com.example.store.order.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID correlationId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(correlationId, "correlationId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
```

`eventId` identifies **a single event**, `orderId` identifies **an order**, and `correlationId` links the event to its stimulus. Never assume these three values are identical. Every test below uses a dedicated correlation ID to avoid matching events from other operations.

### Consumer Dependency Restriction

File `src/main/java/com/example/store/billing/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::events"
)
package com.example.store.billing;
```

This `@ApplicationModule` restricts **architectural dependencies**; it does not configure wait timeouts, transactions, or event processing speed.

## 4. Transactional Publisher for Clear Stimulus Boundaries

Using JPA in the example connects directly to post-commit tests. Internal entity:

```java
// order/internal/OrderEntity.java
package com.example.store.order.internal;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "shop_orders")
public class OrderEntity {

    @Id
    private UUID id;

    private UUID correlationId;

    protected OrderEntity() {}

    public OrderEntity(UUID id, UUID correlationId) {
        this.id = id;
        this.correlationId = correlationId;
    }
}
```

Internal repository:

```java
// order/internal/OrderRepository.java
package com.example.store.order.internal;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

/** Java-public but still an internal API of the order module. */
public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {}
```

Service in the root package:

```java
// order/OrderPlacementService.java
package com.example.store.order;

import com.example.store.order.events.OrderPlaced;
import com.example.store.order.internal.OrderEntity;
import com.example.store.order.internal.OrderRepository;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPlacementService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderPlacementService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID placeOrder(UUID correlationId) {
        Objects.requireNonNull(correlationId, "correlationId");

        UUID orderId = UUID.randomUUID();
        orders.save(new OrderEntity(orderId, correlationId));

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                correlationId,
                orderId,
                Instant.now()
        ));

        return orderId;
    }
}
```

The example needs JPA, a transaction manager, a datasource, schema, and appropriate test data to run. `@Transactional` applies when the method is called properly through a Spring proxy. If the service throws an exception or the transaction rolls back, the recorder **might still have seen** the event published before rollback, whereas a **post-commit** listener does not draw the same conclusion.

For the T0–T1 measurement, calling through the proxy includes synchronous transaction handling that the caller awaits. For T0–T2, the recorder observes the event at publish time, not when the invoice is created.

## 5. Timing a `Scenario` Until the Matching Event Arrives

Spring Modulith provides `org.springframework.modulith.test.Scenario` to declare a stimulus and an **event wait condition**. Pairing a correlation ID with a monotonic clock captures clean flow timing.

```java
// src/test/java/com/example/store/order/OrderScenarioTimingTest.java
package com.example.store.order;

import com.example.store.order.events.OrderPlaced;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderScenarioTimingTest {

    private static final Logger LOG =
            LoggerFactory.getLogger(OrderScenarioTimingTest.class);

    @Autowired
    OrderPlacementService orders;

    @Test
    void measuresTimeUntilMatchingEventIsObserved(Scenario scenario) {
        UUID correlationId = UUID.randomUUID();
        long startedNanos = System.nanoTime();

        scenario.stimulate(() ->
                    orders.placeOrder(correlationId)
                )
                .andWaitForEventOfType(OrderPlaced.class)
                .matching(event ->
                        correlationId.equals(event.correlationId()))
                .toArriveAndVerify(event -> {
                    assertThat(event.correlationId())
                            .isEqualTo(correlationId);
                    assertThat(event.orderId()).isNotNull();
                });

        Duration observedElapsed = Duration.ofNanos(
                System.nanoTime() - startedNanos
        );

        LOG.info(
                "scenario=order_event_observed correlationId={} elapsedMs={}",
                correlationId,
                observedElapsed.toMillis()
        );

        // Sanity check on measurement, NOT an SLA.
        assertThat(observedElapsed).isGreaterThanOrEqualTo(Duration.ZERO);
    }
}
```

This test relies on scenario APIs in Spring Modulith test; timeout configuration and DSL options may vary by library version. When implementing, use a `spring-modulith-test` version compatible with your project. This test also needs a datasource/schema for `OrderRepository` as before.

### Interpreting the Result Properly

- `Scenario.stimulate(...)` runs the stimulus, then `andWaitForEventOfType(...)` awaits an `OrderPlaced`.
- `.matching(...)` selects the event **belonging to the right correlation ID**, avoiding false PASSes from other tests/stimuli.
- `.toArriveAndVerify(...)` asserts the observed event's payload.
- `System.nanoTime()` wrapped **outside** the scenario chain measures the duration to complete **the stimulus call, wait step, assertion callback, and test API overhead**.

Therefore, `observedElapsed` in this code **is not strictly T2 minus T0**; it is **the time to execute the entire scenario chain until verification returns**. For synchronous events, the number mostly reflects call + test overhead; for asynchronous events, it can include queue/wait latency.

To report T2 more precisely, record `System.nanoTime()` **inside the callback** relative to T0; even then, the callback executes when the test processes the event, not the business timestamp inside the publisher.

```java
// Illustrating measurement up to the Scenario callback:
java.util.concurrent.atomic.AtomicLong observedAtNanos =
        new java.util.concurrent.atomic.AtomicLong();

long startNanos = System.nanoTime();

scenario.stimulate(() -> orders.placeOrder(correlationId))
        .andWaitForEventOfType(OrderPlaced.class)
        .matching(event ->
                correlationId.equals(event.correlationId()))
        .toArriveAndVerify(event -> {
            observedAtNanos.set(System.nanoTime());
            assertThat(event.correlationId())
                    .isEqualTo(correlationId);
        });

Duration toCallback = Duration.ofNanos(
        observedAtNanos.get() - startNanos
);
```

This snippet lives **inside an existing test method that has `orders`, `correlationId`, and `Scenario scenario`**; it is not a standalone Java file. `AtomicLong` is an explicit choice when the callback may execute in another context; also document **what** is measured in the metric/log name.

### "Event Arrived" Is Not "Listener Completed"

An `order` module test may run inside an isolated `@ApplicationModuleTest` **without bootstrapping `billing`**. Even when the recorder observes an event, you cannot conclude an invoice exists or a publication completed.

When measuring up to listener results, target **milestone T3** and run an integration test with the consuming module, real transactions, and a real database or equivalent test environment.

## 6. Measuring Stimulus Call Time Separately with `@RecordApplicationEvents`

Another way to avoid ambiguity is separating **synchronous call duration** from **published event verification**.

```java
// src/test/java/com/example/store/order/OrderStimulusDurationTest.java
package com.example.store.order;

import com.example.store.order.events.OrderPlaced;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
@RecordApplicationEvents
class OrderStimulusDurationTest {

    @Autowired
    OrderPlacementService orders;

    @Autowired
    ApplicationEvents events;

    @Test
    void separatesCallDurationFromPublicationAssertion() {
        UUID correlationId = UUID.randomUUID();

        long started = System.nanoTime();
        UUID orderId = orders.placeOrder(correlationId);
        Duration callDuration = Duration.ofNanos(
                System.nanoTime() - started
        );

        var matching = events.stream(OrderPlaced.class)
                .filter(event ->
                        correlationId.equals(event.correlationId()))
                .toList();

        assertThat(matching).hasSize(1);
        assertThat(matching.get(0).orderId()).isEqualTo(orderId);

        System.out.printf(
                "scenario=order_call correlationId=%s callMs=%d%n",
                correlationId, callDuration.toMillis()
        );
    }
}
```

These are **two distinct checks**: duration measures the call through the service proxy; `ApplicationEvents` verifies a matching event was published. When the test lacks an outer test-managed transaction, returning cleanly from a `@Transactional` service normally includes committing the transaction; however, E1 **does not verify after-commit listeners**.

**Not every test needs `Scenario`.** If your goal is simply timing a call and asserting synchronous publication, `@RecordApplicationEvents` can be sufficient and clearer. When you have stimulus → async event or awaited side effects, `Scenario` or conditional wait tools clarify intent.

## 7. Measuring Until the Listener Writes Data: Observed End-to-End Time

Suppose `billing` handles `OrderPlaced` and writes an invoice containing `order_id` and `correlation_id`. That is an **observable side effect**—milestone T3. An integration test can measure from right before the stimulus until the record becomes visible:

```sql
-- Illustrative DDL, not a pre-existing project schema:
create table billing_invoices (
    order_id uuid primary key,
    correlation_id uuid not null,
    status varchar(32) not null
);
```

Inside `billing`, the listener is managed by Spring Modulith:

```java
// billing/internal/OrderPlacedListener.java
package com.example.store.billing.internal;

import com.example.store.order.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final InvoiceService invoices;

    OrderPlacedListener(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        invoices.createOnce(
                event.orderId(),
                event.correlationId()
        );
    }
}
```

Here `InvoiceService.createOnce(...)` is a **service the project must implement**, backed by an appropriate repository/schema/transaction and idempotency to avoid duplicate invoices. Without that implementation, this integration example **cannot run verbatim**.

### Waiting for the Result with Awaitility

```java
// src/test/java/com/example/store/OrderBillingTimingTest.java
package com.example.store;

import com.example.store.order.OrderPlacementService;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@SpringBootTest
class OrderBillingTimingTest {

    @Autowired
    OrderPlacementService orders;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void recordsTimeUntilInvoiceBecomesVisible() {
        UUID correlationId = UUID.randomUUID();

        long started = System.nanoTime();
        UUID orderId = orders.placeOrder(correlationId);

        await()
                .atMost(Duration.ofSeconds(10))
                .untilAsserted(() -> {
                    Integer count = jdbc.queryForObject(
                            "select count(*) from billing_invoices "
                                    + "where order_id = ? "
                                    + "and correlation_id = ?",
                            Integer.class,
                            orderId,
                            correlationId
                    );
                    assertThat(count).isEqualTo(1);
                });

        Duration endToEnd = Duration.ofNanos(
                System.nanoTime() - started
        );

        System.out.printf(
                "scenario=order_to_invoice correlationId=%s elapsedMs=%d%n",
                correlationId,
                endToEnd.toMillis()
        );
    }
}
```

**Conditions to run this example:**

1. `@SpringBootTest` loads both `order` and `billing`, including `OrderPlacedListener` and `InvoiceService`.
2. Datasource/schema for both orders and invoices tables, the Awaitility dependency, a transaction manager, and event processing matching your Spring Modulith version are present.
3. The test **has no outer auto-rolling-back transaction** preventing post-commit listeners from firing; `placeOrder` runs through a real committing Spring bean/proxy.
4. Each test creates a unique correlation ID, with seeded/cleaned or isolated data so rows from earlier runs never interfere.
5. The 10-second timeout is an **illustrative wait bound**, not a product latency requirement.

### What Does `endToEnd` Actually Measure?

It measures **the time from before the order call until the polling cycle in which the test observes the matching invoice row**. The exact moment the listener committed may be earlier than the next poll tick. Therefore, this is **test-observed latency**, not an exact commit timestamp, and it does not separate queue delay from execution time.

Never label this number "listener processing time." To measure the handler itself, put the clock **inside the listener**; to measure queue wait, explicitly observe enqueue and processing-start timestamps via a dedicated mechanism.

## 8. Timing the Handler Separately and Keeping Correlation ID in Logs

To distinguish a slow listener from a listener invoked late, instrument the handler itself. Example:

```java
// Snippet used inside billing/internal/OrderPlacedListener.java
private static final org.slf4j.Logger LOG =
        org.slf4j.LoggerFactory.getLogger(
                OrderPlacedListener.class
        );

@org.springframework.modulith.events.ApplicationModuleListener
void on(com.example.store.order.events.OrderPlaced event) {
    try (org.slf4j.MDC.MDCCloseable ignored =
            org.slf4j.MDC.putCloseable(
                    "correlationId",
                    event.correlationId().toString())) {

        long started = System.nanoTime();
        boolean successful = false;

        try {
            invoices.createOnce(
                    event.orderId(),
                    event.correlationId()
            );
            successful = true;
        } finally {
            long elapsedMs = java.time.Duration.ofNanos(
                    System.nanoTime() - started
            ).toMillis();

            LOG.info(
                    "stage=listener_handling event=OrderPlaced "
                            + "handlerMs={} success={}",
                    elapsedMs,
                    successful
            );
        }
    }
}
```

This is a **method-replacement snippet** inside the listener example that already has the `invoices` field, not a standalone Java class. On failure, never swallow exceptions to force `success=true`. Let the exception propagate per listener mechanics so publication tracking/retries operate as configured.

**Note on MDC:** `MDC` is typically thread-bound. An async listener can run on a different thread from the publisher, so **never assume MDC propagates automatically** across async boundaries. The snippet above reads the correlation ID **from the event payload**, puts it in MDC on the listener thread, and clears it on exit.

### Avoid Guessing Queue Delay by Subtracting `Instant` Values Hastily

You could record a `listenerStartedAt` timestamp and approximate `listenerStartedAt - event.occurredAt()`, yet that interval conflates several factors: time from event creation to transaction commit, executor scheduling, queue wait, and clock drift. Inside the same JVM with a consistent `Clock`, it can assist observation, **but it is not pure queue latency**.

To measure queue delay meaningfully, capture **enqueue timestamp** and **dequeue/start timestamp** within the same queuing mechanism while accounting for clocks, retries, and transactions. Never claim higher precision than the observed data supports.

## 9. Separating "Business Time" from "Real Runtime" with `Clock`

Another business test may need to assert that an event carries the right `occurredAt`. Do not reuse duration-timing techniques to test absolute timestamps.

A clean design injects `Clock` into the event-emitting module:

```java
// Example addition to the service, requiring an appropriate Clock bean.
private final java.time.Clock clock;

// In constructor accepting Clock:
this.clock = clock;

// When constructing the event:
java.time.Instant occurredAt = java.time.Instant.now(clock);
```

In business-time tests, use `Clock.fixed(...)` to generate **deterministic, precisely assertable timestamps**:

```java
java.time.Clock fixedClock = java.time.Clock.fixed(
        java.time.Instant.parse("2026-01-01T00:00:00Z"),
        java.time.ZoneOffset.UTC
);

assertThat(java.time.Instant.now(fixedClock))
        .isEqualTo(java.time.Instant.parse("2026-01-01T00:00:00Z"));
```

**A fixed clock is unsuitable for measuring elapsed time.** Reading `Instant.now(fixedClock)` before and after an operation gives a difference of zero even if the operation takes seconds. Separate the two questions:

- *When did the event occur in business time?* → `Clock`/`Instant`.
- *How long did the operation take in the test?* → `System.nanoTime()` or `Timer`.

If you need deterministic multi-stage duration testing, wrap the elapsed-time source in an interface and supply a **fake ticker** in unit tests. Never present simulated durations as real runtime performance measurements.

## 10. Adding Metrics with Micrometer `Timer` When Aggregating Runs

Logging `elapsedMs` helps investigate **a single run**. To observe timing distributions across many runs or environments, Micrometer `Timer` fits better by recording durations and integrating with metrics systems.

Simple example using a `SimpleMeterRegistry` in a test:

```java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

SimpleMeterRegistry registry = new SimpleMeterRegistry();

try {
    Timer.Sample sample = Timer.start(registry);

    try {
        // Run the stimulus/scenario with real wait conditions.
        performObservedScenario();
    } finally {
        sample.stop(Timer.builder("modulith.scenario.elapsed")
                .description("Observed elapsed time for a test scenario")
                .tag("scenario", "order_to_billing")
                .register(registry));
    }

    long samples = registry.get("modulith.scenario.elapsed")
            .timer()
            .count();

    assertThat(samples).isEqualTo(1L);
} finally {
    registry.close();
}
```

This snippet illustrates **how to instrument**, assuming `performObservedScenario()` and AssertJ assertions exist in the test; it is not a complete Java file. `Timer.Sample` starts at `Timer.start`, and `stop` records the duration against a timer with the declared tags. The `finally` block ensures recording happens even if the scenario throws; failure metrics must be distinguished via outcome tags/logs in real systems.

**Never attach `correlationId`, `orderId`, `eventId`, emails, or raw URLs as metric tags.** Nearly unique values cause *high cardinality*, exploding time-series counts and storage costs. Instead:

| Use in logs/traces | Use as metric tags |
| --- | --- |
| `correlationId=...` | `scenario=order_to_billing` |
| `orderId=...` | `outcome=success/failure` |
| `eventId=...` | `component=publisher/listener` |
| Specific stack trace | `failureType=timeout/database/business` (bounded set of values) |

Metrics require **many samples** before percentiles become meaningful. A single test with `Timer.count() == 1` only proves instrumentation is wired, not actual p95 or p99 latency. When enabling histograms/percentiles, configure them appropriately for your observability backend and understand aggregation windows.

## 11. Wait Timeouts and Latency Budgets Are Different Concepts

A scenario may have to wait until a listener writes data. Setting a wait bound is necessary so **CI does not hang**:

```java
await()
    .atMost(java.time.Duration.ofSeconds(10))
    .untilAsserted(() -> {
        // Assertion on the awaited side effect.
    });
```

This is a **failure bound for waiting**, not a claim that the system is fast enough for users. Likewise, logging `elapsedMs=8000` and passing because it is under 10 seconds does not prove the service meets a 200 ms SLO.

| Goal | How to measure/verify | Caveat |
| --- | --- | --- |
| Never hang indefinitely | `Scenario` wait bound or Awaitility `atMost` | Timeout must fail when condition is never met |
| Reduce async flakiness | Wait on **conditions** instead of fixed `Thread.sleep` | Still needs data isolation and correlation ID |
| Verify business deadline logic | Inject `Clock` and use controlled test time | Never measure performance with a fixed clock |
| Catch clear latency regressions | Compare multiple samples on stable hardware with defined metrics | Requires a baseline and controlled environment |
| Prove operational SLO | Production/staging metrics with sufficient samples, percentiles, realistic load | Never rely on a single JUnit assertion |
| Diagnose slow processing | Separate sync, queue, handler, and DB latencies | Never lump everything into one opaque number |

### Why Not Assert `elapsedMs < 100` in Every Unit Test?

Latency observed in CI is affected by:

- JVM class loading, JIT compilation, and garbage collection.
- Shared CPU on runners, contention, or parallel test execution.
- Spring context initialization and database/test container startup.
- Async schedulers, polling intervals, and timeout settings.
- Cold/warm caches, migrations/schemas, and background data.

Setting tight thresholds without controlling these variables creates **flaky tests** and erodes trust in the quality gate. In functional tests, assert **the right outcome before a reasonable timeout** and log duration for observation. If the organization needs a **performance gate**, build a dedicated suite with controlled load, environment, iteration counts, baselines, and defined budgets.

**Intentional exception:** some business contracts have hard deadlines to test (e.g., a token expiring after 5 minutes). Usually you should test **deadline logic with a simulated `Clock`**, rather than waiting 5 real minutes in CI.

## 12. Correlation ID Keeps Timing Measurements Bound to the Right Stimulus

When listeners run asynchronously, an end-to-end duration is only valid if the endpoint belongs to **the same stimulus**. If a test merely checks "at least one invoice exists," it can pass on leftover data.

A stronger measurement uses both `correlationId` and the aggregate key:

```java
UUID correlationId = UUID.randomUUID();
long started = System.nanoTime();

UUID orderId = orders.placeOrder(correlationId);

// Then await:
// select count(*) from billing_invoices
// where order_id = ? and correlation_id = ?

Duration observed = Duration.ofNanos(
        System.nanoTime() - started
);
```

**Note:** the snippet above only illustrates clock placement; you must include the actual `await().untilAsserted(...)` block from section 7 between the two readings. Omitting the wait reduces `observed` to roughly stimulus call duration.

### Two Stimuli Running Close Together

| Stimulus | Correlation ID | Order ID | Expected event | Expected side effect |
| --- | --- | --- | --- | --- |
| A | C-A | O-A | `OrderPlaced(C-A, O-A)` | Invoice for O-A, C-A |
| B | C-B | O-B | `OrderPlaced(C-B, O-B)` | Invoice for O-B, C-B |

Negative tests must prove **event/side effect B does not satisfy the wait condition for A**. Invoking two stimuli sequentially verifies filtering; proving concurrency correctness requires running them concurrently with proper coordination tools.

### Idempotency Also Affects Timing

If a listener retries because a publication was not yet marked completed, the same order's event may be processed again. You can then record:

- Flow-wide `correlationId`.
- Event-specific `eventId`.
- `attempt` or `retryCount` if exposed by infrastructure.
- `handlerMs` per attempt and `timeToCompletedMs` for the whole publication.

**Never sum durations across multiple attempts and call that end-to-end latency**, because backoff delays between retries and commit phases also occur. To measure time to completion, bracket the entire lifecycle with two timestamps.

## 13. When the Event Publication Registry Is Present

Spring Modulith supports tracking event publications to transactional listeners via the **Event Publication Registry** when a suitable backend is configured. When a listener fails, a publication can remain incomplete; after successful recovery, the registry marks it completed per backend semantics.

However:

- `@RecordApplicationEvents` only records events published inside the test context, **not** the publication database.
- `Scenario.andWaitForEventOfType(...)` waits for an event to be observed, **without guaranteeing** publication completion status.
- End-to-end tests awaiting invoice creation prove the side effect, yet **do not necessarily prove** the registry recorded completion.
- The registry's APIs/queries/schemas vary by version and publication store; **never guess table names or methods** to measure T4.
- Measuring T0–T4 must specify which publication and listener target are tracked, especially when multiple listeners subscribe to one event.

When T4 must be verified, use the registry observation APIs supported by your current version, synchronize properly to avoid racing the listener, assert pending/completed states, and record metrics/logs tagged as `publication_completion`. For critical flows, test **listener fails once → pending → retry/republication → completed** while ensuring idempotent side effects.

### Warning on "Invoice Visible" vs. "Marked Completed"

A listener may **commit invoice data successfully** and fail right afterward before the publication is marked completed. When the event is reprocessed, duplicate invoices risk being created without a unique constraint or business key. That is why T3 and T4 must be distinguished, and data/idempotency tests must run alongside publication lifecycle tests.

## 14. Separate Architectural Verification with `ApplicationModules.verify()`

A scenario can run fast and produce right values while still breaking module boundaries—for example, `billing` directly accessing `order.internal.OrderRepository`. Short latency **does not prove architectural validity**.

Place the test in the root package:

```java
// src/test/java/com/example/store/ModulithArchitectureTest.java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

`verify()` checks key structural rules, including closed-module dependency limits, `allowedDependencies`, and dependency cycles. It does not check `elapsedMs`, transactions, event payloads, or invoice state.

| Experiment | Expected `verify()` | Scenario/event/integration tests |
| --- | --- | --- |
| `billing` uses only `order::events` | PASS if entire model is valid | Need event and side-effect tests |
| `billing` uses public type in `order.internal` | **FAIL** when real dependency exists | May PASS |
| `billing` uses unauthorized named interface | **FAIL** | May PASS |
| `order` depends back on `billing`, forming cycle | **FAIL** | May PASS |
| Valid event but unusually slow listener | May PASS | Log duration, use appropriate timeout/performance tests |
| Listener writes invoice with wrong correlation ID | May PASS | **FAIL** if filtered by ID |
| Repository accidentally exposed in named interface | May PASS per declared model | Needs separate API review |

To build a compilable internal-access violation, place a **dummy public type** in `order.internal` and reference it from `billing` in a field/signature/call. Package-private types may be blocked by Java compilation before architecture tests run; an unused import alone may not create a dependency visible to analysis tools.

## 15. Using Logs and Metrics Without Breaking Tests

A timing record is valuable when it carries enough **context**. Illustrative log example:

```text
INFO scenario=order_event_observed correlationId=C1 eventObservedMs=36
INFO scenario=order_to_invoice    correlationId=C1 sideEffectVisibleMs=81
INFO component=billing_listener   correlationId=C1 handlerMs=11 success=true
```

These **are not measured runs**, only field-naming illustrations. Do not treat those numbers as baselines or expected values.

Useful conventions:

| Field | Suggestion |
| --- | --- |
| `scenario` | Bounded-cardinality name, e.g. `order_to_invoice` |
| `correlationId` | Stimulus UUID; include in logs or traces, not as a metric tag |
| `stage` | `stimulus`, `event_observed`, `listener_handling`, `side_effect_visible` |
| `elapsedMs` or `durationNs` | Explicit units; never mix milliseconds and nanoseconds |
| `outcome` | `success`, `timeout`, `failure` |
| `attempt` | If retried, distinguish each processing attempt |
| `environment` | Identify local, CI, staging, or production |

Never log tokens, passwords, payment details, or full entities just to inspect latency. In CI, use a fresh correlation ID per test and retain JUnit reports/stack traces on timeout rather than printing one final number and swallowing the exception.

### When a Scenario Fails, You Still Want Duration

You can record duration in `finally` **without swallowing errors**:

```java
long started = System.nanoTime();

try {
    performObservedScenario();
} finally {
    Duration elapsed = Duration.ofNanos(
            System.nanoTime() - started
    );
    LOG.info("scenario={} elapsedMs={}",
            "order_to_billing",
            elapsed.toMillis());
}
```

This assumes `LOG` and `performObservedScenario()` exist in the same test. `finally` runs even if the scenario throws an assertion/timeout error, while the exception still propagates so the test **FAILS properly**. When distinguishing successes from failures in metrics, record `outcome` in `catch` or track explicit status rather than logging every run as "completed."

## 16. Integrating Timing into CI Quality Gates

A good CI pipeline **separates mandatory checks from observational data**:

| Check group | PASS/FAIL based on | Role of timing |
| --- | --- | --- |
| **Compile** | Valid Java code and signatures | Not directly involved |
| **Architecture** | `ApplicationModules.verify()` | Does not measure latency; guards module boundaries |
| **Producer contract** | Valid event type, payload, correlation ID | Can log stimulus/event-observed time |
| **Module bootstrap** | `@ApplicationModuleTest` has right beans and behavior | Log scenario time; do not hard-assert bean counts/timings |
| **Listener/database integration** | Matching invoice for matching order post-commit | Wait with timeout and log `sideEffectVisibleMs` |
| **Publication lifecycle** | Valid pending/completed and recovery when registry is used | Can log time to completion |
| **Dedicated performance gate** | Agreed-upon budgets and measurement methodology | Compare multiple samples in controlled environments |

With Gradle:

```bash
./gradlew test
```

With Maven:

```bash
mvn -B test
```

If Awaitility/JPA/registry tests are separated into `integrationTest` or the Maven Failsafe plugin, the pipeline must run **the actual configured task/plugin**; running `test` alone does not automatically cover every integration test.

### GitHub Actions Example

```yaml
name: Modulith scenario timing tests

on:
  pull_request:

jobs:
  architecture-module-integration:
    runs-on: ubuntu-latest
    permissions:
      contents: read

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Run architecture and module tests
        run: bash ./gradlew --no-daemon test

      - name: Run event and database integration tests
        run: bash ./gradlew --no-daemon integrationTest

      - name: Preserve test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: modulith-scenario-reports
          path: |
            **/build/test-results/**/*.xml
            **/build/reports/tests/**
          if-no-files-found: warn
```

This is an **illustrative workflow**, only working if the project has a Gradle wrapper, a defined `integrationTest` task, compatible Java, a datasource/schema, and required test dependencies. There is no claim that this workflow ran in the current workspace.

To block merges, branch protection/rulesets must require the job to succeed. Uploading reports with `if: always()` aids failure investigation without turning a FAILED test into a PASS.

### Avoiding a "False Green" Quality Gate

1. Never only `System.out.println(elapsed)` and forget business assertions: the scenario could still return wrong prices or match the wrong event.
2. Never replace conditional waits with fixed `Thread.sleep`.
3. Never raise timeouts indefinitely to mask event-handling bugs.
4. Never assert overly tight latency thresholds on shared CI runners without performance-testing rigor.
5. Never check only `Scenario` event arrival and skip listener/DB verification when completed invoices are required.
6. Never let `verify()` be skipped via test filters or `-x test` / `skipTests` flags.
7. Never widen `allowedDependencies`, make modules open, or expose repositories in public APIs just to turn CI green.
8. Never conclude production SLO compliance from a single JUnit run on tiny data.

## 17. Exercise: Timing from Order Placement to Invoice

### Context

The team maintains `order` and `billing`. On a pull request, someone reports that the invoice-creation listener is **occasionally slow**, yet existing tests only check whether `OrderPlaced` was published. You need to add measurements and checks separating **event wait** from **side-effect wait**.

### Steps

1. **Sketch the timeline:** define T0 stimulus started, T1 service returned, T2 event observed, T3 invoice visible, and T4 publication completion (if using registry). Note which milestones the test can observe.
2. **Create boundaries:** `order` exposes `@NamedInterface("events")`; `billing` declares `allowedDependencies = "order::events"`; keep repositories and entities in internal subpackages.
3. **Generate correlation ID:** in the test, create a unique `UUID` and pass it through the service into `OrderPlaced`.
4. **Write producer test:** use `@ApplicationModuleTest` and `@RecordApplicationEvents` to verify the exact event for the correlation ID; measure T0–T1 separately with `System.nanoTime()`.
5. **Write `Scenario` test:** `stimulate(...).andWaitForEventOfType(OrderPlaced.class).matching(...).toArriveAndVerify(...)`; record total chain duration and explain wait/overhead components.
6. **Instrument handler:** have the listener log `handlerMs` per invocation and set MDC on the listener thread without relying on the publisher's MDC.
7. **Write T3 test:** with a real test DB and invoice service, use Awaitility to await an invoice matching both `orderId` and `correlationId`, recording duration with a bounded timeout.
8. **Test two stimuli:** generate two distinct correlation IDs, proving A's wait condition cannot be satisfied by B's event or invoice.
9. **Simulate controlled listener slowdown:** swap the handler with a test double coordinated via latch/barrier; observe T3 grow while T2 stays largely unchanged. Avoid `Thread.sleep` to assume deterministic ordering.
10. **Simulate listener failure:** force the listener to throw an exception; confirm T3 FAILS/times out and diagnostic logs are captured without swallowing the error.
11. **Verify publication if applicable:** use the real registry/backend to confirm pending state followed by completion after recovery; do not infer T4 from the recorder.
12. **Introduce architectural violation:** make `billing` reference a dummy public type in `order.internal`, run `ApplicationModules.verify()`, and revert.
13. **Lock CI:** require architecture + producer + module/event/database integration tests; log durations in reports; if adding a performance gate, define environment, sample count, and budget separately.

### Expected Result Matrix

| Scenario | `Scenario` to event | Side-effect test T3 | `verify()` |
| --- | --- | --- | --- |
| Valid publish, listener writes valid invoice | PASS | PASS | PASS if architecture is valid |
| Valid publish, listener fails | May PASS | **FAIL/timeout** | May PASS |
| Publishes wrong correlation ID | **FAIL/timeout** when filtered properly | **FAIL/timeout** if filtered properly | May PASS |
| Slow listener still finishes before timeout | PASS; T2 roughly unchanged | PASS, logs higher T3 | May PASS |
| Listener writes invoice with wrong ID | Producer test may PASS | **FAIL** when filtering `orderId`/`correlationId` | May PASS |
| `billing` imports public `order.internal` | May PASS | May PASS | **FAIL** |
| `billing` not bootstrapped in producer test | PASS with recorder | Inconclusive; run integration test | May PASS |

These outcomes are **design expectations**, not execution logs. When choosing CI timeouts, base thresholds on reasonable variance rather than stretching indefinitely to hide bugs.

### Self-Assessment Questions

**1. Is `Duration.between(Instant.now(), ...)` suitable as a primary short-duration performance timer?** Not the preferred choice. Use a monotonic clock such as `System.nanoTime()` for elapsed time; `Clock`/`Instant` are for business timestamps.

**2. Why does a passing `Scenario` test not prove the listener created an invoice?** Because it may only wait for the event to be published/observed. To verify side effects, include the listener in context and inspect the database or real business state.

**3. Is `await().atMost(10s)` a 10-second SLA?** No. It is a test wait bound; defining an SLO requires operational methodology and production data.

**4. Why use a correlation ID?** To measure from stimulus to event and side effects **for the exact same flow**, avoiding passes caused by unrelated data/events.

**5. Why avoid using correlation ID as a Micrometer tag?** Because virtually unbounded values cause high cardinality; keep IDs in logs/traces and use tags with bounded value sets.

**6. What if `verify()` PASSES while the listener is slow?** The dependency model obeys architectural rules, whereas latency is a runtime concern; add event, handler, DB measurements and appropriate performance observability.

**7. How do you avoid flaky tests with async listeners?** Use bounded conditional waits, isolated data, unique correlation IDs, controlled infrastructure, and avoid fixed `Thread.sleep`.

## 18. Key Takeaways

**Recording scenario timing requires clear milestones, scope, and semantics.** Use `System.nanoTime()` for intra-JVM elapsed durations, `Clock`/`Instant` for business timestamps, and `Duration` for explicit units. With **`@ApplicationModuleTest`**, **`Scenario`**, or **`@RecordApplicationEvents`**, only conclude that an event was observed; to measure through **listener completion**, write integration tests awaiting post-commit side effects. Separate handler duration, time to event, time to invoice, and publication completion; use correlation IDs to prevent cross-stimulus confusion. When aggregating, use Micrometer `Timer` with low-cardinality tags. Finally, combine **`ApplicationModules.verify()`** with event, database, and CI quality gates to protect both **architectural boundaries** and **behavior**, without turning a single timing reading into an unfounded claim about production performance.

### References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework Reference — Testing](https://docs.spring.io/spring-framework/reference/testing.html)
- [Micrometer Reference — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
