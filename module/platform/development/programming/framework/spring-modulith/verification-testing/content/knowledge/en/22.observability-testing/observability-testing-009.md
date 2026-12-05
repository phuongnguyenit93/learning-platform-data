# Distinguishing Slow Tests from Slow Production Behavior

A Spring Modulith test takes 18 seconds to PASS, while the order-creation endpoint in production typically responds in 120 ms. Is the production system running slowly? Conversely, does a module test finishing in 40 ms prove production users will never wait several seconds? **Neither conclusion has a sound basis.**

During a test run, time can go into **compilation, JVM startup, building the Spring ApplicationContext, starting Testcontainers, database migrations, test data setup, transactions, business execution, event handling, Awaitility polling, or environment cleanup**. In production, latency is also shaped by concurrent load, contention, connection pools, networks, real data volumes, caches, request distribution, and async queues. Both environments share code, yet **do not necessarily measure the same quantity**.

This lesson belongs to the **Observability tests** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. We learn how to break down test duration instead of staring solely at `BUILD SUCCESSFUL`; time bootstrap, stimulus, event, and side effects separately; use `@ApplicationModuleTest`, `Scenario`, `ApplicationEvents`, and database/integration tests; and cross-check logs, metrics, and traces when production looks slow. Meanwhile, **`ApplicationModules.verify()`** keeps its distinct role as a quality gate preventing invalid module dependencies and architectural regressions.

> **Key rule:** *A long-running test* tells you **how long a verification check took to finish**. *Slow production behavior* is a statement about **the latency of a defined behavior under defined operating conditions**. Compare them only when you know the exact **start/end points, load, data, environment, and sampling**.

## 1. Three Questions to Answer Before Optimizing

Consider three situations:

| Situation | What was observed | What **cannot** yet be concluded |
| --- | --- | --- |
| Gradle runs the entire test suite in 2 minutes | Build/test suite duration in dev or CI environment | Production API takes 2 minutes |
| `@ApplicationModuleTest` needs 9 seconds to run one assertion | Most of the time may be context, container, or database initialization | Business method takes 9 seconds |
| Awaitility waits 3 seconds before seeing the invoice | Test observed the side effect after 3 seconds, including polling and real execution | HTTP request also takes 3 seconds; listener actually ran for 3 seconds |

Before jumping to conclusions, always clarify:

1. **What is being measured?** Build, test class, Spring context, service call, time to event, or time to database row?
2. **Which environment and workload?** Local/CI/staging/production, cold/warm, tiny test data vs. real data, how many concurrent requests and listeners?
3. **Which evidence suffices to decide?** Segmented logs, JUnit reports, Spring Boot/Micrometer metrics, distributed traces, SQL diagnostics, sample size, and latency distribution?

Until you can answer all three, "the test is slow because production is slow" is merely a hypothesis, not a finding.

## 2. Breaking Down the Time of a Test Run

For a Spring Boot test using `@ApplicationModuleTest`, picture the timeline:

```mermaid
flowchart LR
    B["Build / compile"] --> J["JVM test startup"]
    J --> C["Spring context + auto-config"]
    C --> F["Fixture / schema / seed data"]
    F --> S["Stimulus: call service"]
    S --> W["Await event / listener / DB"]
    W --> A["Assertions + cleanup"]
```

Total time observed from CI can often be decomposed **conceptually** as:

\[
T_{\mathrm{CI}} \approx T_{\mathrm{build}} + T_{\mathrm{JVM}}
+ T_{\mathrm{context}} + T_{\mathrm{fixture}}
+ T_{\mathrm{stimulus}} + T_{\mathrm{wait}} + T_{\mathrm{assert/cleanup}}
\]

This is an **analytical model**, not an exact measurement formula across every pipeline: steps can overlap, tasks run in parallel, contexts get cached, containers are shared, and log numbers may span different scopes. Never add durations recorded from different clocks or overlapping intervals without clarifying their boundaries.

| Component | Common signs | How to verify |
| --- | --- | --- |
| Compilation / dependency resolution | First run downloading dependencies is slow despite tiny test methods | Build logs, Gradle/Maven task timing |
| JVM/class loading/JIT | First run slower than subsequent runs | Controlled cold vs. warm comparison |
| Spring context bootstrap | Test method hasn't started; broad `@SpringBootTest` | Startup logs, test context cache, and bootstrap mode |
| Testcontainers / migrations | Container startup or schema migrations take several seconds | Container logs, migration timing, fixture timing |
| Stimulus | Execution time of the call through Spring proxy | Measure tightly around the call, excluding setup |
| Event/side-effect wait | Awaitility polls until listener finishes | Publish/commit/listener timestamps and polling interval |
| Assertion / cleanup | Verification query is slow; DB/container teardown takes time | Log around each phase |

**Intentional example:** if a test class needs 12 seconds to start its context while `orders.placeOrder(...)` takes only 25 ms, the accurate conclusion is **"the module test has high startup overhead."** It does not indicate the production endpoint is slow.

## 3. Do Not Measure the Wrong Kind of Time

In Java, distinguish **points in time** from **elapsed intervals**:

```java
long startNanos = System.nanoTime();

performOperation();

long elapsedNanos = System.nanoTime() - startNanos;
java.time.Duration elapsed =
        java.time.Duration.ofNanos(elapsedNanos);
```

`System.nanoTime()` fits measuring elapsed time between two points in the same JVM: it has an **arbitrary origin**, not a UTC timestamp. To attach business timestamps to events, use `Instant` and consider injecting `Clock` for repeatable deadline testing.

```java
java.time.Instant occurredAt =
        java.time.Instant.now(clock); // Clock injected into service
```

| Need | Suitable tool | Warning |
| --- | --- | --- |
| Measure call duration inside JVM | `System.nanoTime()`, `Duration` | Never compare two `nanoTime` readings across JVMs |
| Check event timestamp | `Instant`, `Clock` | Fixed clock must not be used for benchmarking |
| Measure distribution across many calls | Micrometer `Timer` or load-testing tools | Needs sufficient samples and defined measurement points |
| Measure journey across components | Distributed tracing + correlated logs/metrics | Depends on instrumentation, sampling, and context propagation |
| Verify business deadline logic | `Clock.fixed(...)` in deterministic tests | Do not make tests sleep for real minutes |
| Stop tests from waiting forever | Awaitility/`Scenario` timeout | Timeout is not a production SLO |

Never write:

```java
// WRONG: incompatible epochs and units.
long latency = System.nanoTime()
        - event.occurredAt().toEpochMilli();
```

A number is meaningful only when **both points use the same clock type, same units, and same event definition**.

## 4. Example: `order` Emits Event, `billing` Creates Invoice

To observe both synchronous and asynchronous latency, use a sales app with two application modules:

```text
com.example.store
├── StoreApplication.java                    ← @SpringBootApplication
├── order/                                   ← order application module
│   ├── OrderPlacementService.java
│   ├── events/
│   │   ├── package-info.java               ← @NamedInterface("events")
│   │   └── OrderPlaced.java
│   └── internal/
│       ├── OrderEntity.java
│       └── OrderRepository.java
└── billing/                                 ← billing application module
    ├── package-info.java                   ← allowedDependencies=order::events
    └── internal/
        ├── OrderPlacedListener.java
        ├── InvoiceService.java
        └── InvoiceRepository.java
```

In this example, `order` exposes **the event contract**; `billing` depends on `order`'s event type without depending on `order`'s internal repository.

```mermaid
flowchart LR
    subgraph O["order — closed module"]
        PLACE["OrderPlacementService"]
        EVENT["events: OrderPlaced"]
        DB1["internal: OrderRepository"]
        PLACE --> DB1
        PLACE -->|"publish"| EVENT
    end
    subgraph B["billing — closed module"]
        LISTENER["OrderPlacedListener"]
        DB2["internal: InvoiceRepository"]
        LISTENER --> DB2
    end
    LISTENER -->|"Java dependency: order::events"| EVENT
```

The **business flow** direction is `order → billing`; the **Java dependency** direction is `billing → order`, because the listener must import `OrderPlaced`. This is not a cycle as long as `order` does not import types back from `billing`.

### 4.1. Exposing the Event Type via a Named Interface

File `src/main/java/com/example/store/order/events/package-info.java`:

```java
/**
 * Order events that other application modules are allowed to receive.
 *
 * <p>correlationId links the order-placement call, event, and invoice.
 * occurredAt is the business timestamp, not handler duration.
 */
@org.springframework.modulith.NamedInterface("events")
package com.example.store.order.events;
```

File `OrderPlaced.java`:

```java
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

File `src/main/java/com/example/store/billing/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::events"
)
package com.example.store.billing;
```

`eventId` identifies an event, `orderId` identifies an order, and `correlationId` identifies a business flow. Carrying the same correlation ID across milestones tells tests they are measuring the right operation instead of confusing events or rows from other tests.

### 4.2. Service Emits Event After Saving Order in Transaction

Assume `OrderRepository` is a Spring Data JPA repository for internal entity `OrderEntity` (having `UUID id`). Illustrative service:

```java
// src/main/java/com/example/store/order/OrderPlacementService.java
package com.example.store.order;

import com.example.store.order.events.OrderPlaced;
import com.example.store.order.internal.OrderEntity;
import com.example.store.order.internal.OrderRepository;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPlacementService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderPlacementService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(UUID correlationId) {
        Objects.requireNonNull(correlationId, "correlationId");

        UUID orderId = UUID.randomUUID();
        orders.save(new OrderEntity(orderId, correlationId));

        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                correlationId,
                orderId,
                Instant.now(clock)
        ));

        return orderId;
    }
}
```

**Assumptions to run the example:** the project must supply a `Clock` bean, matching entity/repository signatures, JPA/transaction manager, schema, and test database. This is a skeleton demonstrating measurement, not a complete runnable application. Production systems also need validation, idempotency, retry policies, and data protection.

`publisher.publishEvent(...)` executes **inside the transaction**; a test seeing the event does not prove an after-commit listener ran. When `placeOrder` is invoked through a Spring proxy without an outer enclosing transaction, successful method return normally occurs past the proxy's synchronous transaction completion.

## 5. Defining Four Distinct Measurement Points in the Same Flow

Never lump every measurement under "order creation time." State the exact scope:

```mermaid
sequenceDiagram
    participant Test as Test / HTTP caller
    participant Order as order service
    participant Pub as EventPublisher
    participant Billing as billing listener
    participant DB as Billing database
    Test->>Order: T0 call placeOrder(correlationId)
    Order->>Pub: publish OrderPlaced (Tpub)
    Order-->>Test: T1 return orderId
    Pub-->>Billing: dispatch per config
    Billing->>DB: save invoice
    DB-->>Test: T3 observe invoice on poll
    Note over Test,DB: Publication completed timestamp is T4 if observed separately
```

| Metric | Start and end points | What it actually reflects |
| --- | --- | --- |
| **`placeOrderCallMs`** | Right before/after `orders.placeOrder` call | Time the caller waited on the call through the Spring proxy |
| **`eventObservedMs`** | From stimulus until callback/recorder sees event | Speed at which the test observes publication, not listener completion |
| **`handlerBodyMs`** | Start/end of handler body | Execution time of measured handler logic; excludes scheduling/transaction commit |
| **`invoiceVisibleMs`** | From stimulus until test sees invoice | End-to-end *as observed by the test*, including polling lag |
| **`publicationCompletedMs`** | From stimulus until registry marks completed | Requires dedicated test with Event Publication Registry/backend |
| **`testMethodMs`** | Start/end of JUnit method | Includes in-method setup, stimulus, assertions, wait, and cleanup |

**An event milestone can occur before the service call returns.** Because the event is published inside the transaction, a recorder can see `OrderPlaced` before T1. Never assume a rigid T0–T1–Tpub order purely from names.

## 6. Measuring the Business Call Without Counting Spring Context Time

```java
// src/test/java/com/example/store/order/OrderCallTimingTest.java
package com.example.store.order;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderCallTimingTest {

    @Autowired
    OrderPlacementService orders;

    @Test
    void recordsOnlyTheServiceCallDuration() {
        UUID correlationId = UUID.randomUUID();

        long started = System.nanoTime();
        UUID orderId = orders.placeOrder(correlationId);
        Duration callDuration = Duration.ofNanos(
                System.nanoTime() - started
        );

        assertThat(orderId).isNotNull();

        System.out.printf(
                "metric=placeOrderCallMs correlationId=%s value=%d%n",
                correlationId, callDuration.toMillis()
        );
    }
}
```

**Proper reading:** `callDuration` measures **the call inside the test method**, excluding Spring context bootstrap completed before the method ran. It may include synchronous Spring proxy and transaction manager steps. In the JPA example, it can also be affected by test SQL, data, and connection pool overhead.

**Avoid putting assertions like `callDuration.toMillis() < 50` on every PR** when CI runners share CPUs and test databases vary widely. A single slow reading does not mean a production SLO was breached; log numbers for diagnostics and use a dedicated performance suite if latency budgets are enforced.

### What Should You Know About This Test?

- `@ApplicationModuleTest` loads **the selected module scope**, not every module in the system by default.
- The usual default is `BootstrapMode.STANDALONE`, suited for testing `order` independently.
- If `OrderPlacementService` depends on a datasource/JPA, the module test may still need database infrastructure for Spring Boot auto-configuration.
- If you also need the `billing` consumer to verify side effects, an `order`-only test **is insufficient**.
- Method-level timing logs do not describe **production application startup** or HTTP round-trips.

### Three Bootstrap Modes and Their Impact on Test Speed

| Mode | Application meaning | How it can affect duration |
| --- | --- | --- |
| `STANDALONE` | Target module | Narrower context; may need test doubles |
| `DIRECT_DEPENDENCIES` | Target module + direct dependencies | May bring in dependencies' beans/infrastructure |
| `ALL_DEPENDENCIES` | Target module + transitive dependencies | Context can grow broader still |

Example:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
class OrderOnlyTest {
    // ...
}
```

**`ALL_DEPENDENCIES` does not mean "every module in the application."** It only expands along the dependency graph. Broadening scope just to silence missing-bean errors slows tests and reduces isolation; choose modes by **testing objective**, not to force tests green.

## 7. Comparing Test Class Duration with Method Duration

A JUnit report normally prints test/test-class duration as measured by the test runner. Yet actual wall time to execute a Spring test class includes bootstrap/test extensions and context reuse.

Illustrative example, **not an executed log**:

```text
Gradle test task:                         24.4 s
  JVM + Spring context + container setup: 22.7 s
  test method placeOrder():                0.1 s
  assertions / teardown / overhead:       1.6 s
```

In that situation, optimizing `OrderPlacementService` will barely speed up CI. Inspect context initialization, migrations, containers, datasets, and caching instead.

### Spring Test Context Caching Can Skew Comparisons

Tests sharing matching context configurations can be **cached and reused** by Spring Test within the same test JVM, amortizing bootstrap costs across later classes. However, changing `@ActiveProfiles`, test properties, `@MockBean`/`@MockitoBean`, `@DirtiesContext`, module bootstrap modes, or customizers forces a fresh context.

| Sign | Hypothesis to verify |
| --- | --- |
| First test class slow, subsequent classes fast | Cold startup and context caching |
| Many similar test classes all start up slowly | Context cache misses, differing keys, or separate JVM workers |
| Time jumps after adding custom test properties | Context cache fragmented |
| `@DirtiesContext` used everywhere | Contexts dirtied and rebuilt |
| Broad `@SpringBootTest` to test one small service | Paying startup costs for unneeded beans/infrastructure |
| Every test starts fresh Testcontainers | Repeated container startup/teardown |

These are **hypotheses**, not conclusions. Measure context startup logs, cache config, and actual boot counts before changing code. Never strip `@DirtiesContext` if a test genuinely mutates shared state; fix isolation and cleanup first.

### Always Note Cold vs. Warm Conditions

When comparing two commits, control for:

- Whether dependencies/build caches were downloaded on the first run.
- Whether the context was cached or newly constructed.
- Whether containers/databases were reused or started fresh.
- Whether the JVM had warmed JIT and data caches.
- Whether the CI runner shared CPU with concurrent jobs.

Never compare a cold run of commit A against a warm run of commit B and conclude B's algorithm is twice as fast.

## 8. Event Publish Tests: Fast Publisher Does Not Mean Fast Consumer

A producer test using `@RecordApplicationEvents`:

```java
// src/test/java/com/example/store/order/OrderEventContractTest.java
package com.example.store.order;

import com.example.store.order.events.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
@RecordApplicationEvents
class OrderEventContractTest {

    @Autowired
    OrderPlacementService orders;

    @Autowired
    ApplicationEvents events;

    @Test
    void publishesEventForThisStimulus() {
        UUID correlationId = UUID.randomUUID();

        UUID orderId = orders.placeOrder(correlationId);

        var matches = events.stream(OrderPlaced.class)
                .filter(event ->
                        correlationId.equals(event.correlationId()))
                .toList();

        assertThat(matches).hasSize(1);
        assertThat(matches.get(0).orderId()).isEqualTo(orderId);
        assertThat(matches.get(0).eventId()).isNotNull();
    }
}
```

This test confirms **E1: the event was published to the Spring ApplicationContext** with matching `correlationId` and `orderId`. It does not prove:

- That the transaction committed or order data persisted durably.
- That the `billing` listener was bootstrapped.
- Whether or how fast the listener wrote the invoice.
- That the publication in the registry completed.
- That production processes events quickly under real load.

A producer test running in 30 ms is completely normal even if the consumer is slow in production. **Producer duration and consumer latency are two distinct quantities.**

## 9. `Scenario` Event Waiting: Timeout Is Not Production Latency

Spring Modulith provides the `Scenario` test DSL to express stimulus → wait condition:

```java
// Inside @ApplicationModuleTest for the order module.
@Test
void waitsForMatchingEvent(Scenario scenario) {
    UUID correlationId = UUID.randomUUID();

    scenario.stimulate(() ->
                orders.placeOrder(correlationId)
            )
            .andWaitForEventOfType(OrderPlaced.class)
            .matching(event ->
                    correlationId.equals(event.correlationId()))
            .toArriveAndVerify(event ->
                    assertThat(event.correlationId())
                            .isEqualTo(correlationId)
            );
}
```

This snippet assumes the test class injects `orders`, imports `Scenario` from `org.springframework.modulith.test`, `OrderPlaced`, `UUID`, and AssertJ. Specific DSL timeout options must match your Spring Modulith version.

**Distinguish two concepts:**

- `Scenario` waits for the right event to be observed. This reflects **test infrastructure and the publisher**.
- The `billing` listener actually processes and writes an invoice. This is **integration behavior**, potentially happening post-commit and asynchronously.

A slow `Scenario` test may stem from a predicate filtering the wrong correlation ID or waiting for an event that is never emitted, rather than slow processing in a production service.

### A `Scenario` Measurement Can Measure the Wrong Scope

```java
long started = System.nanoTime();

scenario.stimulate(() -> orders.placeOrder(correlationId))
        .andWaitForEventOfType(OrderPlaced.class)
        .matching(event ->
                correlationId.equals(event.correlationId()))
        .toArriveAndVerify(event ->
                assertThat(event.orderId()).isNotNull()
        );

Duration observed = Duration.ofNanos(
        System.nanoTime() - started
);
```

Here `observed` includes **stimulus, `Scenario` wait, assertion callback, and test DSL overhead**. It is **not** the internal execution time of the listener. To capture event observation more precisely, timestamp inside the callback while still labeling it **test-observed event**.

When event publication is observed synchronously, the duration is tiny; when listeners run asynchronously, event observation can precede side effects by several seconds. That is why a separate E3 test is needed.

## 10. Measuring Side Effects in Integration Tests Without Confusing Them with HTTP Latency

To diagnose the consumer, use `@SpringBootTest` loading both modules, an appropriate datasource, and await the invoice by matching IDs. Assume `billing`'s listener uses `@ApplicationModuleListener` and writes to `billing_invoices(order_id, correlation_id, status)`.

```java
// src/test/java/com/example/store/OrderBillingIntegrationTest.java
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
class OrderBillingIntegrationTest {

    @Autowired
    OrderPlacementService orders;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void observesInvoiceForTheSameOrder() {
        UUID correlationId = UUID.randomUUID();

        long beforeCall = System.nanoTime();
        UUID orderId = orders.placeOrder(correlationId);

        Duration callDuration = Duration.ofNanos(
                System.nanoTime() - beforeCall
        );

        await()
            .pollInterval(Duration.ofMillis(100))
            .atMost(Duration.ofSeconds(8))
            .untilAsserted(() -> {
                Integer invoiceCount = jdbc.queryForObject(
                    "select count(*) from billing_invoices "
                      + "where order_id = ? "
                      + "and correlation_id = ?",
                    Integer.class, orderId, correlationId
                );
                assertThat(invoiceCount).isEqualTo(1);
            });

        Duration visibleDuration = Duration.ofNanos(
                System.nanoTime() - beforeCall
        );

        System.out.printf(
                "correlationId=%s callMs=%d invoiceVisibleMs=%d%n",
                correlationId,
                callDuration.toMillis(),
                visibleDuration.toMillis()
        );
    }
}
```

**Requirements to run in practice:** entity/repository, listener, idempotent `InvoiceService`, migrations and datasource for both tables, Awaitility dependency, transaction manager, and Spring Boot Test. The test has no outer `@Transactional`, allowing the service transaction to actually commit before the `AFTER_COMMIT` listener runs.

### Reading Both Numbers Correctly

If an illustrative log shows `callMs=65` and `invoiceVisibleMs=850`:

- The caller only waited around **65 ms** for the service to return.
- The test took around **850 ms** from before the call until the polling tick saw the invoice.
- **Do not** conclude "the HTTP request takes 850 ms" if the endpoint does not wait for invoicing.
- **Do not** conclude "the listener ran for exactly 785 ms": the difference includes scheduling, post-commit wait, polling interval, transaction, JDBC, and test overhead.

A passing E3 test **proves the side effect appeared before timeout**, not a production SLO. Production may have different load, data, executors, and infrastructure.

### Why Does Awaitility Inflate Observed Latency?

Awaitility checks the condition on polling ticks. If the invoice commits right after one tick, the test only notices it on the next tick. With `pollInterval(100 ms)`, polling quantization error can dwarf a handler that runs in just a few milliseconds.

To measure exact commit time, use telemetry on the **writer side** or completion events with proper instrumentation. Never subtract `invoiceVisibleMs - callMs` directly and call it handler duration.

### Never Use a Rolling-Back Test Transaction to Time After-Commit

A class-level `@Transactional` test is usually rolled back by Spring Test when finished. If the service joins that transaction, an `AFTER_COMMIT` listener **may never fire before timeout**. Seeing Awaitility wait 8 seconds may mean **the test transaction never committed**, not that the production listener is slow.

Call a transactional service via its Spring proxy with real commits, or explicitly control transactions via `TestTransaction`/`TransactionTemplate` when needed in tests.

## 11. When Production Is Slow, Which Step Is Slow?

With an order-intake endpoint and an asynchronous listener, name each latency budget separately:

| Production metric | Measurement point | Question |
| --- | --- | --- |
| **HTTP request latency** | Request enters app → response leaves server (per instrumentation) | How long does the caller wait? |
| **Service call latency** | Before/after calling `OrderPlacementService` through proxy | How long do synchronous logic and transaction take? |
| **Database query latency** | Specific SQL query/operation | Is the DB slow, locked, or missing an index? |
| **Event enqueue/dispatch delay** | Publish/commit until listener begins | Is the worker/executor backed up? |
| **Listener handling duration** | Handler start/end | How long does invoice processing code take? |
| **Time to business completion** | Request start → invoice committed | How long until the async flow completes? |
| **Publication completion delay** | Publication start → registry completed | Are registry/retries prolonging incomplete state? |

If the HTTP API returns early, a slow listener **does not necessarily slow down HTTP**, yet it slows down invoicing and can breach a separate business SLO.

If the listener executes synchronously within the same call—or the app **actively awaits** consumer completion before responding—listener latency directly impacts the request. Verify your actual configuration rather than assuming `@ApplicationModuleListener` always behaves like a synchronous call.

## 12. Micrometer: Measuring Production Behavior Without Test Startup Costs

In a Spring Boot application configured with Micrometer, use `Timer` to measure calls across many invocations. For example, an adapter outside the service calling `placeOrder`:

```java
// Example measuring duration of a service call through the Spring proxy.
package com.example.store.web;

import com.example.store.order.OrderPlacementService;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
public class TimedOrderCommand {

    private final OrderPlacementService orders;
    private final MeterRegistry meters;

    public TimedOrderCommand(
            OrderPlacementService orders,
            MeterRegistry meters) {
        this.orders = orders;
        this.meters = meters;
    }

    public UUID execute(UUID correlationId) {
        Timer.Sample sample = Timer.start(meters);

        try {
            return orders.placeOrder(correlationId);
        } finally {
            sample.stop(Timer.builder("shop.order.place")
                    .description("Time observed by order command adapter")
                    .tag("operation", "place_order")
                    .register(meters));
        }
    }
}
```

**Definition:** the `shop.order.place` metric measures the duration of **the service proxy call from the adapter**, excluding the full HTTP stack, excluding Spring context initialization costs, and **without waiting** for the `billing` listener to finish if the flow is asynchronous.

This is illustrative instrumentation; real applications can use Spring/Micrometer Observation, auto-instrumentation, or AOP to avoid wrapping methods manually. Check existing instrumentation to avoid double-counting or emitting conflicting metrics.

### High Cardinality Is an Observability Bug

**Never use** `correlationId`, `orderId`, `eventId`, or customer emails as Micrometer `Timer` tags:

```java
// DO NOT DO THIS: every request creates a new time series.
Timer.builder("shop.order.place")
        .tag("correlationId", correlationId.toString());
```

Use tags from small bounded sets such as `operation=place_order`, `outcome=success/failure`, or `component=publisher/listener`; keep correlation IDs in **structured logs/traces** when tracing individual executions.

### Comparing p50, p95, and p99 Properly

A test measurement of `42 ms` is **one sample**, not a p95. Percentiles summarize a distribution of many observations over a time window and load profile:

- **p50:** roughly half of samples have latency at or below this threshold.
- **p95:** roughly 95% of samples fall at or below this threshold per the chosen histogram/statistic.
- **p99:** highlights the latency tail; sensitive to load spikes and rare bottlenecks.

When comparing production before and after a change, hold constant **the same endpoint/operation, traffic mix, time window, error rate, load level, region, and aggregation method**. A drop in p95 simply because traffic shifted to lighter requests does not prove code got faster.

When metrics use histograms or configured percentiles, understand your backend's accuracy and aggregation rules. A `SimpleMeterRegistry` in a test with one sample does not represent a production distribution.

## 13. Tracing: Finding Whether Latency Lives in Service, DB, or Listener

Suppose production shows rising invoice-creation latency. A trace might look like:

```text
Trace / correlationId: C1
  HTTP POST /orders                  125 ms
    OrderPlacementService            80 ms
      INSERT shop_orders             35 ms
    publish OrderPlaced               3 ms
  [request completed]
  Event delivery / billing flow     1.7 s
    queue/scheduling                 900 ms
    InvoiceService                   600 ms
      INSERT billing_invoices        520 ms
    completion/other                 200 ms
```

**This is an illustrative breakdown**, not a measured trace. Spans can overlap and should not be summed naively if intervals are non-sequential.

Tracing helps answer **"which component is slow?"**, but requires proper instrumentation, context propagation across events/executors, and sampling setup. Spring in-process events and transaction boundaries do not automatically guarantee a continuous distributed trace across every version and setup.

### Correlation ID and Trace ID Are Not Identical

- `correlationId` is a business ID linking stimulus → event → side effects, and can be persisted with events.
- `traceId` is a distributed tracing system ID; traces split into spans, undergo sampling, and follow context-propagation boundaries.
- `orderId` is the aggregate ID and is typically useful for inspecting data.

**When listeners are async**, MDC is usually thread-bound. To log the same correlation ID, the listener should read `event.correlationId()`, put it in MDC for the handling scope, and clean it up afterward; never assume the publisher's MDC automatically appears on the listener thread.

```java
// Snippet inside the listener, assuming event and InvoiceService invoices exist.
try (org.slf4j.MDC.MDCCloseable ignored =
        org.slf4j.MDC.putCloseable(
            "correlationId",
            event.correlationId().toString())) {

    invoices.createOnce(
            event.orderId(),
            event.correlationId()
    );
}
```

Here `InvoiceService.createOnce` must be implemented idempotently and tested separately; the snippet only demonstrates **log context propagation**, without addressing retries, durable publication, or transactions.

## 14. Causes That Make Tests Slow While Production Remains Normal

### 14.1. Startup Costs, Context Caching, and Auto-Configuration

The first test must construct an `ApplicationContext`, parse bean definitions, and auto-configure infrastructure. If each test class alters profiles or context customizers, Spring Test cannot reuse the cache.

**Check:** context startup/cache logs, actual number of contexts built, test properties, `@DirtiesContext`, and differences between `@ApplicationModuleTest` and `@SpringBootTest`.

**Action:** narrow scope to fit the goal; standardize test configuration; reduce context variants where sensible; fix cleanup so contexts can be safely reused. Never sacrifice test accuracy just for smaller timing numbers.

### 14.2. Testcontainers, Schema Migrations, and Seed Data

A JPA test may start a database container and execute migrations. This work normally **does not happen before every production request**, so container startup cost must never be mistaken for API latency.

**Check:** container startup logs, migration duration, container start/stop counts, seed volume, and image cache state.

**Action:** keep fixtures small and reproducible; share test infrastructure appropriately; manage container lifecycles cleanly. Do not replace test DBs with mocks everywhere if your goal still includes testing transactions, queries, and mappings.

### 14.3. CI Runners Contending for CPU/I/O

Shared runners can fluctuate in speed. A test passing in 2 seconds one run and timing out at 8 seconds the next points to environment, scheduling, GC, CPU throttling, and database container contention.

**Check:** multiple runs under identical conditions, CPU/memory/GC, runner specs, and infrastructure logs.

**Action:** improve isolation, reduce contention-inducing parallelism, and pick sensible functional test timeouts. Never claim production is slow just because one CI runner was busy.

### 14.4. Polling Interval and Misconfigured Test Setup

Awaitility may observe conditions later than they were actually satisfied. A predicate filtering the wrong correlation ID can even force the test to wait until timeout even though the listener finished.

**Check:** event payload, `orderId`, `correlationId`, real DB rows, `pollInterval`, `atMost`, and transaction boundaries.

**Action:** await meaningful conditions; avoid fixed `Thread.sleep` or counting stale rows. Tighten polling intervals only when needed and after considering query load.

### 14.5. Test Transaction Never Commits

Test-level `@Transactional` typically rolls back at test end. With `@ApplicationModuleListener` or `@TransactionalEventListener(phase = AFTER_COMMIT)`, the listener **is not invoked under post-commit semantics** while the test holds an uncommitted transaction.

**Check:** transaction logs, annotation placement, test runner rollback behavior, and expected listener firing time.

**Action:** design E3 tests with real commits or control transactions with `TestTransaction`; never stretch timeouts indefinitely waiting for an event that will never fire.

## 15. Causes That Make Production Slow While Module Tests Stay Fast

| Production symptom | Why tests may miss it | Appropriate evidence |
| --- | --- | --- |
| Slow SQL on large tables | Test DB has a few rows, warm cache | Query plans, representative data distributions |
| Connection pool exhaustion | Tests run sequentially with few connections | Pool active/idle/pending counts, acquisition time |
| Lock contention across concurrent orders | Tests lack concurrency | Transaction/lock waits, concurrency tests |
| Listener backlog | Test emits one event; production emits thousands | Queue depth, active workers, time-to-handle |
| Network latency to external services | Tests use stubs/in-process handlers | Dependency metrics, traces, timeout/error rates |
| Different resource limits | CI has different CPU and memory from production | Capacity, GC, CPU throttling, I/O |
| Cache misses or cold data | Test queries only one familiar SKU | Hit ratios, varied keys/data shapes |
| Retries and pending publications | Tests cover only happy paths without listener errors | Registry state, retry counts, idempotency tests |
| Load- or peak-hour degradation | Tests do not simulate arrival rates and bursts | Load tests + production histograms |
| HTTP slowness at edge/network | Test calls Java service directly, skipping HTTP stack | Server/client timings, ingress/load balancer traces |

A fast `@ApplicationModuleTest` is useful evidence that **local behavior under test conditions** is quick; it does not prove throughput, tail latency, or production load capacity.

### Separating Load from Correctness

When production p95 climbs, start from live observations:

1. Did traffic and concurrency increase?
2. Did error and retry rates increase?
3. Did DB connection acquisition, lock waits, or query durations shift?
4. Did queue depth or pending event publications grow?
5. Were there deployment, resource limit, feature flag, or schema changes?
6. Which traces represent slow requests vs. normal ones?

Only then build a **controlled reproduction test** rather than treating unit-test timings as proof.

## 16. Experiments Distinguishing Causes: Four Cases with Different Conclusions

### Experiment A — Cold Context, Fast Logic

**Setup:** run a fresh `@ApplicationModuleTest` with cold datasource/container; record total task duration and duration tightly around `placeOrder`.

**Expected:** the task may take many seconds while the method call takes tens of milliseconds. If warm runs are much faster, optimize startup/caching before touching business logic.

**Do not conclude:** the production API is as slow as the build time.

### Experiment B — Test Awaits Event with Wrong ID

**Setup:** fire two stimuli with different correlation IDs, deliberately setting the Awaitility/`Scenario` predicate to look only for an unpublished ID.

**Expected:** the test waits until timeout even though the other stimulus's valid event was published and the listener can run normally.

**Fix:** filter by the right ID, asserting both event presence and matching side effects. Never increase timeouts just to let the test run longer.

### Experiment C — Listener Blocked in Database

**Setup:** use a dedicated test DB/transaction with a concurrency barrier or controlled lock so the listener must wait. Record publish, listener start, and invoice visibility timestamps; capture DB/connection-pool diagnostics.

**Expected:** the producer call returns promptly while time-to-invoice climbs or times out. When listeners stall on locks/connections, fixing contention, transactions, or queries addresses the root cause.

**Do not conclude:** a fast producer `@ApplicationModuleTest` means production listeners are healthy.

### Experiment D — Production Queue Backed Up While Sequential Integration Tests PASS

**Setup:** run a separate performance/integration suite with designed load and arrival rates, monitoring executor queue depth, active workers, durations, and error rates; avoid flooding uncontrolled `Thread.sleep` calls to fake load.

**Expected:** p95 time-to-invoice may climb under load while a single E1 test still PASSES.

**Fix:** locate bottlenecks via metrics/traces, inspect parallelism/backpressure, transactions/DB, and retries; tune capacity to real SLOs. Functional tests and performance tests need two independent sets of criteria.

## 17. A Decision Table When the Team Reports "Slow Tests"

| What you see | Next measurement/inspection | Fix priority |
| --- | --- | --- |
| Whole build slow, test methods fast | Build task durations, dependency/cache, JVM startup | Build/test infrastructure |
| Only first test class slow | Context startup, Testcontainers, warm/cold cache | Test setup and context sharing |
| Standalone module test fast, `@SpringBootTest` slow | Scope, auto-config, external dependencies | Narrow test scope to goal |
| `Scenario` times out awaiting event | `ApplicationEvents`, event type, correlation ID | Publisher/predicate/transaction |
| Event emitted yet invoice missing | Listener bootstrap, after-commit, queue, DB | Consumer/integration |
| Random failures only in CI | Runner contention, timeouts, test order, shared state | Flaky tests and isolation |
| Production p95 high while tests stay green | Traffic-sliced metrics, traces, dependency bottlenecks | Production analysis |
| Test fails correctness very quickly | Assertions/contracts and business logic | Fix correctness before latency |
| Module dependency violation present | `ApplicationModules.verify()` | Fix architecture; never cure with larger timeouts |

**Sensible order:** confirm correctness and measurement scope → isolate the slow phase → form a hypothesis → gather evidence → fix → re-measure under comparable conditions.

## 18. What Does `ApplicationModules.verify()` Protect When Tests Are Slow?

A behavior test can PASS very quickly even when code breaks boundaries: `billing` directly imports `order.internal.OrderRepository`. This is an altogether different problem from performance, yet still must be caught.

```java
// src/test/java/com/example/store/ModulithArchitectureTest.java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void moduleDependenciesStayValid() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

`verify()` checks essential architectural rules, such as **dependency cycles**, **referencing unexposed parts of closed modules**, and **`allowedDependencies`**. It typically does not need to start a full Spring `ApplicationContext` or database just to analyze boundaries.

| Situation | `verify()` | Behavior tests | Timing tests |
| --- | --- | --- | --- |
| `billing` uses only `order::events` | PASS if model is valid | Must test publish and side effects | Record durations per milestone |
| `billing` uses public `order.internal` | **FAIL** on boundary | May still PASS | Unrelated |
| `order` depends back on `billing`, forming cycle | **FAIL** | May still PASS | Unrelated |
| Listener not loaded in test | May PASS | **FAIL/timeout** | May appear slow due to waiting |
| Database query slow under load | May PASS | May PASS or timeout | Needs metrics/load tests |
| Test context starts slowly | May PASS | May PASS | Test suite slow; does not imply production |
| API exposes repository too broadly | May PASS under current rules | Needs API review | Not a timing issue |

If an internal type is package-private, Java blocks cross-module access at compile time. To isolate Spring Modulith's own error, place a dummy `public` type in an internal package and create a **real dependency** via field/signature/call; do not merely add an unused import. Revert code after experimenting.

**Never relax `allowedDependencies`, make modules open, or expose repositories in APIs to "make tests faster or stop errors."** Those changes alter architecture without solving timing causes.

## 19. CI Quality Gates: Test Speed and Production Performance Need Separate Criteria

A trustworthy pipeline verifies **both structure and behavior**, without relying on an arbitrary latency threshold as its sole criterion.

| Gate group | PASS/FAIL condition | Need timing measurement? |
| --- | --- | --- |
| **Compile** | Valid Java types and signatures | Task timing only for build optimization |
| **Architecture** | `ApplicationModules.verify()` has zero violations | Can time test; do not treat as performance SLO |
| **Module contract** | `@ApplicationModuleTest` returns right results | Log durations to aid diagnostics |
| **Event contract** | `ApplicationEvents`/`Scenario` captures right payload | Finite timeout, clear correlation ID |
| **DB/integration** | Correct post-commit side effects | Awaitility with timeout to prevent hangs |
| **Publication lifecycle** | Valid registry pending/completed/recovery when used | Can measure time-to-completion separately |
| **Performance gate** | Budget with baseline, sufficient samples, defined environment and load | Dedicated latency/throughput check |

Gradle example:

```bash
./gradlew test
```

Or Maven:

```bash
mvn -B test
```

If DB, listener, or performance tests are isolated into `integrationTest` or the Maven Failsafe plugin, CI must invoke those exact steps. A single `test` command does not cover every suite by default.

### Illustrative CI Workflow

```yaml
name: Modulith architecture and behavior gates

on:
  pull_request:

jobs:
  module-checks:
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

      - name: Architecture and module tests
        run: bash ./gradlew --no-daemon test

      - name: Database and event integration tests
        run: bash ./gradlew --no-daemon integrationTest

      - name: Save JUnit reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: modulith-quality-reports
          path: |
            **/build/test-results/**/*.xml
            **/build/reports/tests/**
          if-no-files-found: warn
```

**This is illustrative YAML**, not an executed pipeline. It works only when the repository includes the Gradle wrapper, compatible Java, a real defined `integrationTest` task, and supporting database/container environments.

**To block merges**, the repository must mark the `module-checks` status check required via branch protection/rulesets. Uploading artifacts with `if: always()` aids failure investigation without masking or flipping FAIL outcomes.

### What Should a Report Record When Tests Are Slow?

A diagnostic report can look like:

```text
Test: OrderBillingIntegrationTest.observesInvoiceForTheSameOrder
Environment: CI, Java 21, cold Spring context
Context startup: measured separately
Fixture setup: measured separately
Correlation ID: C1
Place-order call: 46 ms
Invoice visible to poller: 630 ms
Awaitility limit: 8 s
Result: PASS
Interpretation: producer completed before billing side effect; not HTTP p95.
```

All numbers above are **reporting format illustrations**, not executed benchmarks. On FAILed tests, retain root causes, correlation-ID logs, stack traces, and executor/DB details if needed—never just a single line reading "timeout after 8 seconds."

## 20. Exercise: Diagnosing "Slow Tests" Before Optimizing Production

### Context

The team gets a report: "`OrderBillingIntegrationTest` takes 15 seconds; maybe our production order service is too slow." You must reach an evidence-based conclusion using targeted measurements rather than single test-suite wall time.

### Tasks

1. **Define architecture:** create `order` and `billing`; expose `order::events`, restrict `billing` to that API, and keep repositories internal.
2. **Create architecture gate:** write a JUnit test calling `ApplicationModules.of(StoreApplication.class).verify()`.
3. **Write producer:** `OrderPlacementService` saves the order inside a transaction and emits `OrderPlaced` carrying `orderId` and `correlationId`.
4. **Create E1 test:** use `@ApplicationModuleTest` and `@RecordApplicationEvents` to prove the exact stimulus's event is published.
5. **Time the method:** read `System.nanoTime()` tightly around `orders.placeOrder(...)`; log `callMs` excluding context startup.
6. **Time the scenario:** use `Scenario.stimulate(...).andWaitForEventOfType(...).matching(...)`; record scenario chain duration and explain what polling/overhead it includes.
7. **Time E3:** run `@SpringBootTest` with the `billing` listener and test database, using Awaitility to await the invoice matching `orderId` and `correlationId`.
8. **Break down startup:** record context creation counts, Testcontainers/migration durations, and test method duration; compare cold vs. warm under identical conditions.
9. **Create test skew:** deliberately filter by the wrong correlation ID or leave a rolling-back `@Transactional` around the E3 test. Show that the timeout does not mean the production listener is slow.
10. **Simulate real consumer slowdown:** use a test double/latch or coordinated DB data to slow the listener deliberately; compare `callMs` against `invoiceVisibleMs`.
11. **Observe production safely:** in staging or an authorized environment, compare service duration, queue depth, DB latency, and p50/p95/p99 distributions at documented load. Never mix test fixtures with real traffic.
12. **Test architectural violation:** make `billing` reference a dummy public type in `order.internal`; confirm `verify()` FAILS, then revert.
13. **Lock CI:** require compile, architecture, module/event, and DB/integration tests; preserve JUnit reports. If adding a performance gate, define budgets, sample counts, and environments separately.

### Acceptance Matrix

| Scenario | Test suite | `callMs` | `invoiceVisibleMs` | Primary conclusion |
| --- | --- | --- | --- | --- |
| Cold context slow, business logic fast | Long | May be low | May be low | Optimize setup/caching first |
| Predicate waits for wrong event | Hits timeout | May be low | Unmeasurable with wrong predicate | Fix test; do not infer production |
| Listener DB slow | May be long | May be low | High or times out | Investigate listener/DB |
| Synchronous API hits DB lock | May be long | High | High or never arrives | Investigate transaction/SQL |
| Production queue backed up, 1-event test fast | Test may be fast | Low | Low in test | Needs metrics/representative load tests |
| `billing` imports `order.internal` | May run fast | Inconclusive | Inconclusive | **Architecture gate FAILS** |

This table states **expectations for experimentation**, not live workspace measurements.

### Self-Assessment Questions

**1. Why does a 10-second `@ApplicationModuleTest` not prove the service takes 10 seconds?** Because that duration can include Spring context startup, JPA, migrations, and fixtures before the business method runs.

**2. Does a producer test PASSING in 30 ms prove invoices are always created in 30 ms?** No. It only verifies test-scoped publication/contract; post-commit listeners and side effects can happen later.

**3. When is `System.nanoTime()` preferred over `Instant.now()`?** When measuring elapsed time inside the same JVM. `Instant` serves business timestamps and can be adjusted by system clock sync.

**4. Does `await().atMost(8s)` mean an 8-second production SLO?** No. It is a wait bound to prevent hanging tests; SLOs require defined metrics, environments, and sample distributions.

**5. Why is `invoiceVisibleMs` typically larger than actual handler duration?** It includes the service call, post-commit delay, scheduling, resource waits, and polling quantization lag.

**6. Why avoid using correlation ID as a Micrometer tag?** Because near-unique values per request create high cardinality. Put it in logs/traces rather than low-cardinality metric tags.

**7. Does `verify()` tell you production p95 latency?** No. It guards static dependency boundaries without measuring requests, transactions, or listeners.

**8. When two commits yield different test durations, how should you compare them?** Control for runner, warm/cold state, context cache, data, concurrency, run count, and measurement definitions before attributing cause.

## 21. Key Takeaways

**Distinguish slow tests from slow production behavior by defining and measuring the right phases.** Build time, Spring context, Testcontainers, and fixtures **are not** production call latency. `@ApplicationModuleTest` and `Scenario` help verify modules and events; `@RecordApplicationEvents` confirms publication, while integration tests with Awaitility observe post-commit side effects—yet observed polling time **is not** exact handler duration. Use `System.nanoTime()` for elapsed intervals, `Clock`/`Instant` for business points in time, and Micrometer/tracing to analyze production latency distributions. Keep `ApplicationModules.verify()` as an **independent architecture gate**, paired with contract/event/database/integration tests and a **dedicated performance gate when defined requirements exist**. Optimize only after identifying **the right bottleneck, the right environment, and the right evidence**.

### References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Framework Reference — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html)
- [Micrometer Reference — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Spring Boot Reference — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
