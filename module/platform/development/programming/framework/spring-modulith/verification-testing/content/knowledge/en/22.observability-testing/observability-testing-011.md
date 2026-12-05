# Structural, Behavioral, and Operational Evidence

When a pull request modifies the `orders` module of a Spring Modulith application, the team might get three green signals: `ApplicationModules.verify()` reports no errors, the order-creation test PASSES, and logs state `"Event published"`. Are those three signals enough to claim **the module has no invalid dependencies**, **business logic works properly**, and **the system operates reliably**?

**No.** Each information source supports only one **type of conclusion** within a specific **scope**. A valid dependency graph does not prove a transaction committed. An event-recording test does not prove a listener handled it. A `SUCCESS` log line does not prove real data was persisted. A clean latency metric on one instance does not prove every request in the system meets its SLO.

**Structural, behavioral, and operational evidence** is a method for testing claims about software using appropriate, verifiable sources. In the **Observability tests** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track, we build an evidence chain from **the module model** → **module/event/database tests** → **logs, metrics, tracing, and publication lifecycles**, and then enforce mandatory checks inside **CI quality gates**.

> **Core idea:** Do not ask vaguely "do we have tests/logs?" Ask: **"What exact claim am I making? Which evidence directly measures it, in which environment, at which point in time, and does the check fail if I intentionally break that property?"**

## 1. Three Evidence Groups Answering Three Question Types

| Group | Core question | Appropriate Spring Modulith tools | Cannot conclude on its own |
| --- | --- | --- | --- |
| **Structural** | Do modules obey declared boundaries? | `ApplicationModules.of(...)`, `verify()`, `@ApplicationModule`, `@NamedInterface` | Beans work, events are processed, data commits |
| **Behavioral** | Do concrete inputs produce expected outputs and side effects? | JUnit, `@ApplicationModuleTest`, `@RecordApplicationEvents`, `ApplicationEvents`, `Scenario`, database/integration tests | All static dependencies are valid; production always meets SLO |
| **Operational** | In live execution, how are events/requests/transactions/workers behaving? | Structured logs, correlation IDs, Micrometer metrics, tracing, DB/executor metrics, Event Publication Registry | A log line proves a business contract; zero incidents across all time |

These three groups **complement one another without replacing one another**.

For instance, an `@ApplicationModuleTest` can PASS even when a consuming module references an internal class of another module in an unexecuted branch. `verify()` catches that dependency. Yet `verify()` can also PASS when a listener fails to create invoices due to missing transaction configuration. Finally, CI tests can PASS for one small request while production hits connection-pool exhaustion under high load.

### Distinguishing "True in Tests" from "True in Production"

A test can confirm:

- With **code at commit X**;
- on **JDK, dependencies, configuration, and test data Y**;
- when running **stimulus Z**;
- **assertion A** holds.

That does not automatically prove broader claims such as "every production request is always fast," "events are never lost," or "all network errors are handled." When making operational claims, collect **observations in the right environment and time window** alongside corresponding fault/retry tests.

## 2. Choosing Evidence by *Claim*, Not by Whichever Tool Is Handy

A *claim* is a statement you want to protect. For example: "The `billing` module depends only on `orders::events`." That claim is completely different from "Every successful order creates exactly one invoice."

| Claim ID | Claim to prove | Primary evidence | Negative test confirming the gate works |
| --- | --- | --- | --- |
| **S1** | No forbidden dependency cycles | `ApplicationModules.verify()` | Intentionally add a cycle and see the test FAIL |
| **S2** | `billing` avoids `orders.internal` | `verify()` and API review | Reference a public type inside the internal subpackage |
| **S3** | `billing` uses only allowed named interfaces | `allowedDependencies` + `verify()` | Reference an exposed yet unauthorized API |
| **B1** | Order creation emits event with right payload | `ApplicationEvents` or `Scenario` | Omit publish or change `orderId`/`correlationId` |
| **B2** | Listener creates invoice for right order | Module/integration test + state query | Listener skips writing or writes wrong correlation ID |
| **B3** | Event reprocessing creates no duplicate invoices | Idempotency/integration/concurrency test | Redeliver an event or trigger concurrent processing |
| **O1** | A business flow is traceable | Logs/traces with correlation ID, stable schema | Break ID propagation across async listener |
| **O2** | System does not accumulate incomplete publications beyond limits | Registry/backend + metrics/alerts over a time window | Trigger listener failure and verify backlog appears |
| **O3** | Invoice completion latency meets defined SLO | Histograms/traces under realistic load and window | Inject controlled load or bottleneck to verify measurement |

**Never pick secondary evidence purely out of convenience.** For instance, an `invoice created` log is not primary evidence for B2 if the transaction can still roll back. Conversely, testing B2 does not always require a production trace; post-commit state assertions are the core check.

## 3. Three Properties of Trustworthy Evidence

### 3.1. Clearly Scoped

Saying "tests PASS" is too vague. Be specific: "`OrdersPublicationTest` PASSES when calling `placeOrder` with a unique correlation ID, in a Spring Modulith standalone module test using an in-process event publisher."

For operational metrics, always note **environment, time window, traffic, instrumentation config**, and data completeness. A sampled trace does not cover 100% of traffic when sampling is enabled.

### 3.2. Falsifiable

A test that merely prints a module list or logs `success` without ever failing is **observational material**, not a quality gate.

For example:

```java
// Diagnostic utility only, not an architectural assertion.
System.out.println(
        ApplicationModules.of(ShopApplication.class)
);
```

Whereas:

```java
// Can FAIL when architectural rules are violated.
ApplicationModules.of(ShopApplication.class).verify();
```

For event tests, try **removing the publish call** and confirm the test actually FAILS. For integration tests, make the listener write the wrong ID and confirm data assertions catch it.

### 3.3. Traceable and Reproducible

When archiving evidence in CI, attach **commit SHA, job/test name, JDK/dependency versions, profile, timestamp, test report, and PASS/FAIL status**. For database tests, record schema migrations, test configuration, and fixture sources. Reproducibility does not require logging secrets or copying production user data.

Operational evidence from production needs matching version/deployment IDs and metric windows; **never pair last week's p95 with a new build** and treat it as a conclusion about that build.

## 4. Practice Model: `orders` and `billing`

Suppose `com.example.shop.ShopApplication` has two application modules detected via direct subpackage conventions:

```text
com.example.shop
├── ShopApplication.java
├── orders/                                  ← event-emitting module
│   ├── OrderService.java                   ← order placement API
│   └── events/
│       ├── package-info.java              ← @NamedInterface("events")
│       └── OrderPlaced.java
└── billing/                                 ← event-consuming module
    ├── package-info.java                  ← allowedDependencies: orders::events
    ├── InvoiceQueries.java                ← invoice state query API
    └── internal/
        ├── InMemoryInvoiceLedger.java
        └── OrderPlacedListener.java
```

The **business flow** direction is `orders → billing` as events travel to the listener. The **Java code dependency** direction is `billing → orders::events`, because the listener imports the event type owned by `orders`.

```mermaid
flowchart LR
    subgraph O["Application module: orders"]
        Service["OrderService"]
        Event["events: OrderPlaced"]
        Service -->|"publish"| Event
    end
    subgraph B["Application module: billing"]
        Listener["OrderPlacedListener"]
        Ledger["InMemoryInvoiceLedger"]
        Query["InvoiceQueries"]
        Listener --> Ledger
        Ledger -->|"implements"| Query
    end
    Listener -->|"allowedDependencies = orders::events"| Event
```

### 4.1. Root Class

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

Spring Modulith builds the application module model from actual packages and detection settings. If a project uses custom detection, verify the discovered module list; **`verify()` PASSING on a mis-scoped model is not sufficient evidence**.

### 4.2. Exposing `orders::events`

File `src/main/java/com/example/shop/orders/events/package-info.java`:

```java
/**
 * Event contract exposed to modules outside orders.
 * Do not expose internal entities, repositories, or implementations.
 */
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

File `OrderPlaced.java`:

```java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID correlationId,
        String sku,
        int quantity,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(correlationId, "correlationId");
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(occurredAt, "occurredAt");
        if (sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException(
                    "Invalid OrderPlaced payload"
            );
        }
    }
}
```

In this contract:

- `eventId` uniquely identifies one event.
- `orderId` identifies the order.
- `correlationId` links stimulus, event, listener, and logs.
- `occurredAt` is a business timestamp, **not** a measurement of listener duration.

Each field has a distinct purpose; **never replace all IDs with a single UUID** when a flow can emit multiple events.

### 4.3. Simple Publisher Allowing E1 Tests

```java
// src/main/java/com/example/shop/orders/OrderService.java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public UUID place(
            String sku, int quantity, UUID correlationId) {

        if (correlationId == null || sku == null
                || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        UUID orderId = UUID.randomUUID();

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                orderId,
                correlationId,
                sku,
                quantity,
                Instant.now()
        ));

        return orderId;
    }
}
```

**Example limitation:** `OrderService` currently only publishes the event; **it does not persist orders to a database and has no transaction**. Thus, initial tests only prove **an in-process event was published**. Never infer from them that a production transaction committed or a publication was durably saved.

### 4.4. Consumer with Observable State

File `billing/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.billing;
```

State query API of `billing`:

```java
// src/main/java/com/example/shop/billing/InvoiceQueries.java
package com.example.shop.billing;

import java.util.UUID;

public interface InvoiceQueries {
    boolean exists(UUID orderId, UUID correlationId);
}
```

Internal implementation:

```java
// billing/internal/InMemoryInvoiceLedger.java
package com.example.shop.billing.internal;

import com.example.shop.billing.InvoiceQueries;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
class InMemoryInvoiceLedger implements InvoiceQueries {

    private final ConcurrentMap<UUID, UUID> invoices =
            new ConcurrentHashMap<>();

    void createOnce(UUID orderId, UUID correlationId) {
        UUID previous = invoices.putIfAbsent(
                orderId, correlationId
        );

        if (previous != null && !previous.equals(correlationId)) {
            throw new IllegalStateException(
                    "Conflicting correlation ID"
            );
        }
    }

    @Override
    public boolean exists(UUID orderId, UUID correlationId) {
        return correlationId.equals(invoices.get(orderId));
    }
}
```

Synchronous listener:

```java
// billing/internal/OrderPlacedListener.java
package com.example.shop.billing.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final InMemoryInvoiceLedger invoices;

    OrderPlacedListener(InMemoryInvoiceLedger invoices) {
        this.invoices = invoices;
    }

    @EventListener
    void on(OrderPlaced event) {
        invoices.createOnce(
                event.orderId(),
                event.correlationId()
        );
    }
}
```

**Why `@EventListener`?** The introductory example has no transactions, so a default synchronous Spring listener tests the behavior chain without faking commits. **This is not yet an example of transactional event publication or failure recovery.** When switching to `@ApplicationModuleListener` and real JPA, add transactions and a matching publication backend.

The `ConcurrentHashMap` here proves state **within one JVM** and keeps tests independent of databases. It does not provide durable storage or replace unique constraints and multi-instance idempotency.

## 5. Structural Evidence: JUnit Calling `ApplicationModules.verify()`

Place the test in the application's root package:

```java
// src/test/java/com/example/shop/ModulithArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void dependenciesRespectPublishedModuleApis() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This is the **architecture gate**. If Spring Modulith detects a forbidden dependency, the JUnit test FAILS. `ApplicationModules.verify()` enforces core structural constraints, including dependency cycles, access to unexposed APIs of closed modules, and `allowedDependencies` rules.

This check typically **does not need to boot the full Spring `ApplicationContext`**, connect to a database, or wait for listeners to analyze the dependency graph. However, it relies on **the detected module model**, classpath, and actual configuration.

### Logs and Diagrams Are Supporting Evidence, Not Assertions

```java
ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

// Helps inspect topology in CI, not a verification step:
System.out.println(modules.toString());

// PASS/FAIL condition:
modules.verify();
```

You can generate docs/diagrams with `Documenter` when `spring-modulith-docs` is present, yet a clean PlantUML file **never replaces** `verify()`. Do not snapshot `toString()` verbatim and treat formatting changes as architectural bugs.

### Negative Experiment: Internal API Access

Suppose `orders` has a `public` class in `orders.internal`:

```java
// For experiment only; do not keep.
package com.example.shop.orders.internal;

public class TemporaryOrderDiagnostic {
    public String explain() {
        return "internal";
    }
}
```

If `billing` genuinely references that type via a field or method signature in code, Java may compile, yet **a closed module** does not expose the `internal` subpackage. `verify()` must flag the boundary-crossing dependency.

**Do not merely add an unused import** and expect the analyzer to fail: unused imports may leave no dependency in bytecode. If the class is package-private, Java rejects compilation before Modulith verification runs.

### A "False PASS" at the Structural Layer

If someone **moves a repository into an exposed package** or widens `allowedDependencies`, `verify()` may PASS because **the declared rule itself changed**. Hence CI still needs review of public API surfaces and any `package-info.java` changes affecting module contracts.

## 6. Behavioral Evidence on the Publisher: `@ApplicationModuleTest`

A test in `orders` uses `@ApplicationModuleTest` and Spring Test's event recorder:

```java
// src/test/java/com/example/shop/orders/OrdersPublicationTest.java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest
@RecordApplicationEvents
class OrdersPublicationTest {

    @Autowired
    OrderService orders;

    @Autowired
    ApplicationEvents recordedEvents;

    @Test
    void recordsOrderPlacedFromThisStimulus() {
        UUID correlationId = UUID.randomUUID();

        UUID orderId = orders.place(
                "SKU-101", 2, correlationId
        );

        var matching = recordedEvents.stream(OrderPlaced.class)
                .filter(event ->
                        correlationId.equals(event.correlationId()))
                .toList();

        assertThat(matching).hasSize(1);
        OrderPlaced event = matching.get(0);

        assertThat(event.orderId()).isEqualTo(orderId);
        assertThat(event.sku()).isEqualTo("SKU-101");
        assertThat(event.quantity()).isEqualTo(2);
        assertThat(event.eventId()).isNotNull();
    }

    @Test
    void invalidRequestDoesNotPublishOrderPlaced() {
        UUID correlationId = UUID.randomUUID();

        assertThatThrownBy(() ->
                orders.place("", 0, correlationId))
                .isInstanceOf(IllegalArgumentException.class);

        long count = recordedEvents.stream(OrderPlaced.class)
                .filter(event ->
                        correlationId.equals(event.correlationId()))
                .count();

        assertThat(count).isZero();
    }
}
```

### What the Test Actually Confirms

- The service receives the stimulus and returns an `orderId`.
- One `OrderPlaced` event with the **exact correlation ID** is published.
- The event carries the right SKU, quantity, and order ID.
- Invalid input is rejected without emitting an event for that correlation ID.

### What the Test Does Not Confirm

- That `orders`'s database committed (this example **has no DB**).
- That the `billing` listener ran, because an `orders` module test usually bootstraps only the target module scope.
- That the event was durably delivered or completed in the Event Publication Registry.
- That under production load, no events suffer slow processing.

`ApplicationEvents` belongs to **Spring Test**, recording events **published inside the test context**. It is not a broker, not a publication store, and no substitute for integration tests.

### Avoiding the Wrong Source of Evidence

```java
// INSUFFICIENT:
assertThat(logOutput).contains("OrderPlaced published");

// RIGHT E1 TARGET:
assertThat(recordedEvents.stream(OrderPlaced.class)
        .filter(e -> correlationId.equals(e.correlationId()))
        .count()).isEqualTo(1);
```

A `published` line can print before a transaction rolls back or before payloads are verified. **Asserting directly on the event** keeps the contract clear.

## 7. `Scenario`: The Right Evidence for "Stimulus → Event"

Spring Modulith provides the `Scenario` DSL to express a stimulus and event wait condition. Snippet inside an `@ApplicationModuleTest` in `orders`:

```java
// Snippet: orders is an injected field.
@Test
void scenarioWaitsForMatchingEvent(Scenario scenario) {
    UUID correlationId = UUID.randomUUID();

    scenario.stimulate(() ->
                orders.place("SKU-101", 2, correlationId)
            )
            .andWaitForEventOfType(OrderPlaced.class)
            .matching(event ->
                    correlationId.equals(event.correlationId()))
            .toArriveAndVerify(event -> {
                assertThat(event.correlationId())
                        .isEqualTo(correlationId);
                assertThat(event.quantity()).isEqualTo(2);
            });
}
```

Import `org.springframework.modulith.test.Scenario`, `OrderPlaced`, `UUID`, and AssertJ in the enclosing class. Specific Spring Modulith versions may offer different timeout options; consult your version's reference/Javadoc.

**Evidence provided:** an `OrderPlaced` event **with this stimulus's correlation ID** was observed with a valid payload. Do **not** conclude an external module's listener finished handling it.

Never replace `.matching(...)` with "some event of that type arrived" when multiple stimuli can overlap: the test could PASS thanks to a different event.

## 8. Behavioral Evidence on the Consumer: Verifying Side Effects

With a synchronous listener, in-memory state in the example is already updated when `OrderService.place(...)` returns. An integration test can assert via **`billing`'s read API** instead of importing internal implementations:

```java
// src/test/java/com/example/shop/OrderBillingIntegrationTest.java
package com.example.shop;

import com.example.shop.billing.InvoiceQueries;
import com.example.shop.orders.OrderService;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class OrderBillingIntegrationTest {

    @Autowired
    OrderService orders;

    @Autowired
    InvoiceQueries invoices;

    @Test
    void invoiceExistsForThisOrderAndCorrelation() {
        UUID correlationId = UUID.randomUUID();

        UUID orderId = orders.place(
                "SKU-101", 2, correlationId
        );

        assertThat(invoices.exists(orderId, correlationId))
                .isTrue();
    }
}
```

This is B2 evidence **within an in-memory Spring context**, not proof that data survives JVM shutdown. The test needs neither `"Invoice created successfully"` logs nor access to `billing.internal.InMemoryInvoiceLedger`.

### What If the Listener Becomes Asynchronous?

Suppose the real app uses `@ApplicationModuleListener` and transactional flows. Asserting right after `placeOrder` can run **before the listener**, creating flaky tests. You then need:

1. A publisher with a **real transaction** where `@Transactional` applies via Spring proxy.
2. The listener bootstrapped in the integration test with its required infrastructure.
3. No outer rolling-back test transaction suppressing `AFTER_COMMIT`.
4. Waiting for **committed side effects** with a bounded timeout.
5. Checking correlation ID to avoid picking up another stimulus's data.

An example post-commit check, **for use only once the application has a database and schema**:

```java
// Inside @SpringBootTest with JdbcTemplate jdbc,
// transactional OrderService, and migrated tables.
UUID correlationId = UUID.randomUUID();
UUID orderId = orders.place(
        "SKU-101", 2, correlationId
);

await()
    .atMost(java.time.Duration.ofSeconds(10))
    .untilAsserted(() -> {
        Integer count = jdbc.queryForObject(
                "select count(*) from billing_invoices "
                        + "where order_id = ? "
                        + "and correlation_id = ?",
                Integer.class, orderId, correlationId
        );
        assertThat(count).isEqualTo(1);
    });
```

**Never drop this snippet into the in-memory version and claim you tested commits.** This is an **implementation variant** when the service genuinely saves orders, the listener writes invoices, the `billing_invoices` schema exists, and Awaitility/JDBC test dependencies are present. In real projects, seed and clean up fixtures to keep runs isolated.

### Idempotency and Consistency Need Dedicated Tests

Checking "one invoice exists" does not prove "two invoices cannot be created." With JPA/JDBC, enforce unique business constraints and test duplicate/concurrent delivery—e.g., **one `orderId` yields at most one invoice**. If a listener reprocesses an event after a failure, side effects must remain safe.

Behavioral evidence grows stronger when it also covers **failure paths**: invalid inputs, transaction rollbacks, duplicate delivery, unavailable databases, listener retries, and error handling.

## 9. Clearly Separating `@ApplicationModuleTest` and `@SpringBootTest`

Both annotations involve Spring test contexts yet serve distinct goals:

| Goal | Recommended scope | Evidence obtained |
| --- | --- | --- |
| Test a single module in isolation | `@ApplicationModuleTest` default / `STANDALONE` | Module beans and contracts |
| Test a module with direct dependencies | `DIRECT_DEPENDENCIES` | Wiring and interaction within direct-dependency scope |
| Test a module and transitive dependencies | `ALL_DEPENDENCIES` | Behavior across the loaded dependency chain |
| Test publisher and consumer outside the same selective dependency graph | `@SpringBootTest` or explicitly configured context | End-to-end interaction in a test application |
| Verify real production environment | Observability/metrics/traces with SLOs and release controls | Operational evidence, never a substitute for CI |

`ALL_DEPENDENCIES` **does not mean every module in the application**. It expands along the target module's dependency graph. An event-**receiving** module is not automatically a dependency of the **publishing** module; hence an isolated `orders` test may not load `billing`.

When a test lacks a bean, inspect bootstrap mode, test doubles, and configuration. **Never fix every error by opening modules or relaxing `allowedDependencies`**: those edits hide design flaws instead of producing more trustworthy evidence.

## 10. Operational Evidence: Logs, Metrics, Traces, and Publication Registry

Operational evidence explains **why a flow runs slowly, errors out, or stalls**, and monitors systems after deployment. Yet it must be interpreted accurately.

### 10.1. Structured Logs with Correlation IDs

Example application-defined logs:

```text
stage=EVENT_PUBLISHED correlationId=C1 orderId=O1
stage=LISTENER_STARTED correlationId=C1 orderId=O1
stage=INVOICE_COMMITTED correlationId=C1 orderId=O1
```

This is a **format illustration**, not executed logs. Those three lines are valuable when investigating flow C1. However:

- `PUBLISHED` logs do not prove transaction commit.
- `LISTENER_STARTED` logs do not prove listener completion.
- `INVOICE_COMMITTED` logs do not guarantee reality matches wording if logged pre-commit.
- If the app changes log levels or formatting, **the business contract does not necessarily change**.

Assert on **events/DB/state**; use logs to locate timestamps and failure causes.

### 10.2. Correlation ID, Trace ID, and Event ID

| ID | Used for | Pitfall to avoid |
| --- | --- | --- |
| `correlationId` | Linking stimulus → event → listener → state | Letting listeners mint new IDs |
| `orderId` | Identifying aggregates and verifying data | Using SKU alone as order identity |
| `eventId` | Uniquely identifying an event, helpful for deduplication | Assuming every event in a flow shares one `eventId` |
| `traceId` | Linking telemetry spans/traces | Assuming zero sampling or automatic cross-executor propagation |

SLF4J's `MDC` is normally thread-bound. Asynchronous listeners may run on another thread and **do not automatically inherit MDC from the publisher**. The clear approach is carrying the correlation ID in **the event payload** and restoring MDC inside the listener:

```java
// Snippet inside the listener, assuming event and service invoices exist.
try (org.slf4j.MDC.MDCCloseable ignored =
        org.slf4j.MDC.putCloseable(
                "correlationId",
                event.correlationId().toString())) {

    invoices.issueOnce(
            event.orderId(), event.correlationId()
    );
}
```

This snippet fits the persistence variant rather than dropping directly into `InMemoryInvoiceLedger` if `issueOnce` is not implemented. `try-with-resources` cleans up MDC on the active thread. Never dump secrets or full customer entities into logs just for tracing.

### 10.3. Metrics Answer Distribution-Over-Time Questions

When Micrometer is configured, a `Timer` can measure service call durations:

```java
// Snippet inside an adapter with injected MeterRegistry meters
// and OrderService orders.
io.micrometer.core.instrument.Timer.Sample sample =
        io.micrometer.core.instrument.Timer.start(meters);

try {
    orders.place("SKU-101", 2, correlationId);
} finally {
    sample.stop(
        io.micrometer.core.instrument.Timer
            .builder("shop.orders.place")
            .tag("operation", "place")
            .register(meters)
    );
}
```

This `Timer` measures **the call from the adapter**, excluding the full HTTP request, queues, listeners, or committed invoices. `finally` records duration even on errors; if metrics must distinguish success/failure, add a low-cardinality `outcome` tag.

**Never use `correlationId`, `orderId`, or email as metric tags.** Near-unique values create high cardinality. Put IDs in logs/traces; reserve bounded sets like `operation`, `outcome`, and `component` for metric tags.

A single test where `Timer.count()==1` proves only that instrumentation runs, **not production p95/p99**. Those metrics require many samples under load over defined windows and proper aggregation.

### 10.4. Tracing Depends on Scope and Sampling Rates

A trace can reveal the order request, transaction, event emission, and invoice-handling listener. Yet connecting spans across executors or messaging requires proper instrumentation/context propagation, and sampling may drop some requests.

Do not conclude "no span means the listener never ran" before checking **sampling, configuration, and correlation IDs**. When verifying business behavior, database state or event publications remain primary evidence.

### 10.5. Event Publication Registry Proves Different States from the Recorder

When configured with the **Spring Modulith Event Publication Registry** and a suitable publication store backend, the registry tracks publications to transactional listeners, incomplete states, and successful completions.

```mermaid
flowchart TD
    P["Event published"] --> R["Publication recorded for eligible target listener"]
    R --> L{"Listener handles successfully?"}
    L -->|"Yes"| C["Completed per registry/backend"]
    L -->|"Error"| N["Incomplete / pending"]
    N --> RECOVERY["Configured retry or republication"]
    RECOVERY --> L
```

**Never conflate milestones:**

| Milestone | Appropriate evidence |
| --- | --- |
| `OrderPlaced` published in Spring context | `ApplicationEvents` or `Scenario` |
| Order-creation transaction committed | DB/transaction integration test |
| Listener created invoice | Post-commit invoice state query |
| Publication marked completed | Matching registry API/backend |
| Retries create no duplicate invoices | Idempotency + DB concurrency/integration test |

The registry is not enabled merely by `@RecordApplicationEvents`. Publication records, retry mechanics, completion timing, and schemas depend on **the Spring Modulith version, transactional listeners, and persistence backend**. Never guess table/column names or methods to "prove" an unobserved milestone.

## 11. One Business Flow Has Multiple Pieces of Evidence at Multiple Moments

For the transactional and asynchronous variant, the conceptual timeline is:

```mermaid
sequenceDiagram
    participant T as Test / Request
    participant O as orders service
    participant E as Event publisher
    participant B as billing listener
    participant D as Database / registry
    T->>O: T0 stimulus(correlationId=C1)
    O->>D: save order inside transaction
    O->>E: publish OrderPlaced(C1)
    Note over E: E1: event published
    O-->>T: response past transaction boundary
    Note over T,D: E2: commit must be verified separately
    E-->>B: dispatched per config
    B->>D: create invoice(orderId, C1)
    D-->>T: E3: side effect becomes observable
    Note over B,D: E4: registry completion has its own check
```

The diagram shows **types of evidence**; exact ordering and timing depend on transactions, listeners, and backends. In the synchronous in-memory `@EventListener` version from section 4, there is no commit/order persistence or publication registry; do not project transactional variant semantics onto that baseline.

### Responsibility Breakdown Table

| Group | Observation after stimulus | Responsible test/metric |
| --- | --- | --- |
| Structural | Dependency graph valid | `ModulithArchitectureTest` |
| Behavioral E1 | One event with matching ID/payload | `OrdersPublicationTest`, `Scenario` |
| Behavioral E3 | Invoice exists with matching ID | `OrderBillingIntegrationTest` or DB test |
| Behavioral duplicate | No two invoices for one order | Concurrency/idempotency test |
| Operational | Correlated logs/traces searchable | Instrumentation/dedicated smoke test |
| Operational | P95 time-to-invoice within observation window | Metrics/histograms in appropriate environment |
| Reliability | Pending publications stay within bounds | Registry state + monitoring/alerts |

**Key takeaway:** operational metrics provide **post-deployment operational evidence**, rather than turning into a naive `assertTrue` inside a unit test. SLO claims require defined latency, success rate, time window, and traffic volume.

## 12. Never Turn Logs into the Test Oracle

Four counterexamples worth remembering:

```java
// 1. Does not check module rules:
assertThat(capturedLogs).contains("Modules verified");

// 2. Does not check event payload:
assertThat(capturedLogs).contains("Publishing OrderPlaced");

// 3. Does not confirm post-commit invoice:
assertThat(capturedLogs).contains("Invoice created");

// 4. Does not confirm production latency:
assertThat(capturedLogs).contains("completed in 25ms");
```

Those strings can change across framework versions, logger levels, formats, locales, threads, or log timing. They can also print even when downstream business steps fail.

**Exception:** if an audit code or structured logging schema **is declared an official contract**, write a dedicated logging contract test checking **stable event codes/fields**. For example, `eventCode=ORDER_REJECTED` is an application-owned operational contract; still avoid snapshotting timestamps, threads, and prose messages. For critical auditing, a typed `AuditRecord` and `AuditSink` are far easier to test reliably than free-form `LOG.info` prose.

Never assert log ordering across multiple async threads unless ordering itself is a **business contract** and the test controls synchronization.

## 13. Negative Evidence Matters More Than One Passing Run

Suppose all current tests PASS. To evaluate their quality, perform **controlled manual mutations** on a practice branch and revert afterward:

| Experiment | Deliberately broken behavior | Right gate must FAIL |
| --- | --- | --- |
| **A** | `billing` imports public type in `orders.internal` | Structural |
| **B** | Add module dependency cycle | Structural |
| **C** | Remove `@NamedInterface("events")` while consumer keeps using subpackage | Structural |
| **D** | Remove `publishEvent` | Producer behavior |
| **E** | Emit `OrderPlaced` with wrong `correlationId` | Producer behavior |
| **F** | Skip `createOnce` inside listener | Consumer behavior |
| **G** | Listener creates invoice for wrong order | Consumer behavior |
| **H** | Duplicate delivery creates duplicate rows | Idempotency/integration |
| **I** | Transaction rolls back after publish | Commit/state test; E1 recorder may still see event |
| **J** | Publication completion fails | Registry/integration when backend configured |
| **K** | Disable `INFO`, change log text while keeping behavior right | Business/structural tests **must keep PASSING** |
| **L** | Listener slows down under load | Performance/operational observability must reflect it |

Results reflect **exercise design expectations**, not code runs executed in the current repository.

Never leave mutations behind after testing. For JUnit architecture tests, confirm the test class actually runs in CI; a test skipped by the runner yields a **false green gate**.

## 14. How to Handle Conflicting Evidence

### Case A — `verify()` PASSES, Listener Test FAILS

This is not a contradiction. The dependency model satisfies rules while **runtime behavior** may be broken. Check whether the listener was bootstrapped, whether transactions committed, whether correlation IDs match, or whether beans/DB config are missing.

**Do not fix** by widening `allowedDependencies` or opening modules if the architecture is already sound.

### Case B — Event Recorder PASSES, Invoice Never Appears

`@RecordApplicationEvents` only proves the event was published. Investigate transaction rollbacks, post-commit `@ApplicationModuleListener`, executors, listener errors, publication registry, schemas, or faulty wait conditions.

Use **correlation IDs** to connect stimulus to event and invoice; never accept just any invoice row in the database.

### Case C — Integration Test PASSES, `verify()` FAILS

A flow can work at runtime while code dependencies violate boundaries. For instance, a consumer uses the publisher's internal repository; integration tests PASS because DI resolves beans, yet boundaries were broken.

Refactor the design to use **exposed APIs or event contracts**; never disable `verify()` simply because the app "still runs."

### Case D — CI PASSES, Production Shows Growing Pending Publications

Testing one error-free stimulus in CI does not guarantee simulation of production database errors, retries, and concurrent load. Inspect **windowed metrics, registry states, listener errors, and recovery settings**, then add a new regression test for the discovered root cause.

Never declare production healthy solely from passing JUnit tests; likewise, do not blame Spring Modulith before inspecting transaction/DB/executor traces.

### Case E — Logs Say Completed, DB Has No Invoice

The log may have printed before commit, from another request, or on a branch missing error handling. Trust post-commit DB state and matching IDs as primary evidence; use logs to find the misplaced log statement or rollback cause.

## 15. Building CI Quality Gates Around the Three Evidence Groups

A CI pipeline must separate **merge-blocking verdicts** from **supporting observational artifacts**.

| Step | Requires PASS/FAIL? | Appropriate artifacts |
| --- | --- | --- |
| Compilation | Yes | Compiler/build reports |
| `ApplicationModules.verify()` | Yes | JUnit XML, dependency/cycle errors |
| `@ApplicationModuleTest` and event contracts | Yes | JUnit XML, test logs |
| Consumer/database/integration tests | Yes if in release scope | JUnit XML, migrations/test DB setup |
| Publication/retry/idempotency tests | Yes when business requires | Test reports, failure diagnostics |
| CI test metrics/logs/traces | Usually supporting evidence | Structured logs, diagnostics |
| Post-deploy production SLOs/alerts | Belongs to separate release/ops policy | Dashboards, traces, alert history |
| Module docs/diagrams | Used for review, never replaces verifier | PlantUML/documentation artifacts |

### GitHub Actions Example

Illustrative workflow for a repository with a Gradle wrapper and a configured **`integrationTest` task**:

```yaml
name: Modulith evidence gates

on:
  pull_request:
  push:
    branches: [main]

jobs:
  architecture-behavior:
    runs-on: ubuntu-latest
    permissions:
      contents: read

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Configure Gradle
        uses: gradle/actions/setup-gradle@v4

      - name: Run architecture, module and event tests
        run: bash ./gradlew --no-daemon test

      - name: Run DB and integration tests
        run: bash ./gradlew --no-daemon integrationTest

      - name: Preserve JUnit evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: modulith-evidence
          path: |
            **/build/test-results/**/*.xml
            **/build/reports/tests/**
          if-no-files-found: warn
```

**This workflow has not been executed in the workspace.** Using it requires a Gradle wrapper at the root, compatible JDK, an existing `integrationTest` task, and configured test databases/containers. For Maven, choose Surefire/Failsafe and project-appropriate phases.

`if: always()` preserves **reports when tests FAIL**, without turning a FAILED job into a PASS. To block merges, configure branch protection/rulesets requiring the `architecture-behavior` job to succeed.

### Avoiding "False Green CI"

- Never run `./gradlew build -x test` or `mvn -DskipTests package` instead of a quality gate.
- Never apply test filters that skip `ModulithArchitectureTest`.
- Never widen module scopes or `allowedDependencies` just to bypass errors.
- Never treat a CI log containing `"success"` as business evidence.
- Never omit database-backed integration tests without explicitly documenting scope and consequences.
- Never set production latency thresholds from a single test on a shared CI runner.
- Never store secrets, access tokens, or customer data inside test reports or uploaded logs.

## 16. Minimum Evidence Bundle for a Pull Request

To help reviewers evaluate a significant change, include a *claim → evidence → scope → result* table in the PR description.

| Claim | Verification check / data source | Scope | Illustrative status |
| --- | --- | --- | --- |
| No unauthorized module dependencies | `ModulithArchitectureTest` | Entire application module model of the commit | PASS |
| Producer emits event matching contract | `OrdersPublicationTest` | `orders`, isolated stimulus ID | PASS |
| Consumer creates invoice with matching ID | `OrderBillingIntegrationTest` | Test `ApplicationContext`, in-memory | PASS |
| JPA transaction/commit works | DB integration suite if implemented | Declared test database and schema | NOT VERIFIED |
| Retries create no duplicate invoices | Idempotency test if implemented | Duplicate delivery/concurrency | NOT VERIFIED |
| Production time-to-invoice meets SLO | Matching metrics/histograms | Defined deployment and monitoring window | INCONCLUSIVE FROM CI |

**This is an illustrative report template, not executed results.** Never fill in PASS for rows solely because artifacts/test code exist; only actual execution outcomes support a PASS status.

### Metadata to Attach to Evidence

- Commit/revision, branch, and build/dependency versions.
- Test/job name, PASS/FAIL status, and error report.
- JDK/OS/test profile, datasource/test container if applicable.
- Run duration and observation window when comparing metrics.
- Correlation ID of failing cases, **excluding** secrets/PII.
- Verified scope and unverified assumptions.

Do not expose sensitive internal details in public PRs. For production data, comply with organizational access controls, retention, and log/trace policies.

## 17. Preventing Confusion Between *Evidence*, *Diagnostics*, and *Policy*

These three concepts play distinct roles:

| Concept | Example | Role |
| --- | --- | --- |
| **Evidence** | `verify()` assertion PASSES; invoice exists with right ID | Supports a defined conclusion |
| **Diagnostics** | Thread dumps, JDBC logs, traces of failing requests | Helps find root causes when conditions fail |
| **Policy** | "PRs cannot merge when architecture tests FAIL" | Governs actions based on evidence |

Rich logs are helpful yet do not enforce a merge-blocking policy on their own. Conversely, a "required status check" policy is meaningful only when the job executes **tests with real assertions** and fails properly on errors.

A dashboard showing rising latency cannot automatically tell which business flow broke without defined SLOs/thresholds. Likewise, a p95 quality gate has no value if metrics lack representative traffic or proper collection configuration.

## 18. Exercise: Building an Evidence Chain for an Event-Driven Module

### Context

An application has `orders` and `billing`. In a pull request, the team refactors `OrderPlaced` and the invoicing listener. Reviewers must verify three claims:

- **Structural:** `billing` depends only on `orders::events`.
- **Behavioral:** the event carries the right order, the listener creates the right invoice, and duplicates are avoided.
- **Operational:** when event handling fails or slows down, flows remain traceable and incomplete publications needing recovery are visible (if using the registry).

### Steps

1. **Define the model:** create both application modules and keep `OrderPlaced` in `orders.events` annotated with `@NamedInterface("events")`.
2. **Restrict dependencies:** declare `allowedDependencies = "orders::events"` on `billing`. Keep repositories, entities, and adapters in internal subpackages.
3. **Write architecture test:** call `ApplicationModules.of(ShopApplication.class).verify()`; never assert on `toString()` text.
4. **Write publisher:** `OrderService.place` returns `orderId` and emits `OrderPlaced` with `eventId`, `orderId`, `correlationId`, SKU, and quantity.
5. **Verify E1:** use `@ApplicationModuleTest` and `@RecordApplicationEvents`, filter `ApplicationEvents` by correlation ID, and assert every meaningful payload field.
6. **Verify negative path:** pass invalid input, confirming exception type and zero matching events.
7. **Verify consumer:** use `@SpringBootTest` and `InvoiceQueries` to verify the invoice by ID without relying on listener logs.
8. **Move to a real database if the exercise includes persistence:** add transactions, schemas, listeners, and committing integration tests. Use Awaitility to await DB state while avoiding rolling-back test transactions.
9. **Test duplicate delivery:** replay the same `OrderPlaced`; confirm unique constraints/idempotency prevent duplicate side effects.
10. **Enable observability:** add correlation-ID logs in publisher and listener, low-cardinality duration metrics, and tracing per instrumentation setup.
11. **If using Event Publication Registry:** configure a suitable backend, force the listener to fail once, and verify pending → recovery → completed via real APIs/state.
12. **Introduce structural violation:** reference a dummy public type in `orders.internal` from `billing`; confirm `verify()` FAILS, then revert.
13. **Test false PASS:** keep the `"Invoice created"` log while removing the side effect; integration tests must still FAIL. Change log wording while keeping behavior intact and confirm business tests still PASS.
14. **Integrate into CI:** run architecture, module, event, and database/integration suites in the proper tasks; preserve JUnit reports and configure required status checks.
15. **Draft PR evidence table:** document claim, test/source, commit, and scope. Mark **NOT VERIFIED** for rows lacking real execution results.

### Expected Result Matrix

| Change | Structural gate | Behavioral gate | Operational evidence |
| --- | --- | --- | --- |
| Valid baseline, right invoice | PASS | PASS | Observable if instrumentation enabled |
| `billing` uses `orders.internal` | **FAIL** | May PASS | Logs cannot fix bad dependencies |
| Event has wrong `correlationId` | May PASS | **FAIL** | Logs help trace the wrong ID |
| Event published yet listener never runs | May PASS | Producer E1 may PASS; consumer E3 **FAILS** | Check commits, registration, executor |
| Transaction rolls back after publish | May PASS | E1 may PASS; commit/state test **FAILS** | Logs do not prove DB commit |
| Listener creates duplicates on retry | May PASS | Idempotency test **FAILS** | Registry/retry metrics aid investigation |
| Only `INFO` log text changed | PASS | PASS | Dedicated logging contract may need update |
| Production has publication backlog | May PASS | Happy-path tests may PASS | Registry/metrics/alerts must reflect it |
| Module turned open to legitimize fault | May PASS under new rule | May PASS | Needs architecture/API policy review |

This table states **design expectations**, not live workspace measurements.

### Self-Assessment Questions

**1. What does a passing `ApplicationModules.verify()` prove?** That the module model detected by Spring Modulith satisfies configured architectural rules; it does not prove data committed or listeners ran.

**2. If `@RecordApplicationEvents` sees `OrderPlaced`, can you conclude an invoice exists?** No. It records published events inside the test context, not DB state or publication completion.

**3. When do you use `@ApplicationModuleTest` vs. `@SpringBootTest`?** Module tests verify a selected module and dependency scope; broader integration tests are used when producer, consumer, and shared infrastructure are all needed.

**4. Logs show `LISTENER_COMPLETED` yet the DB lacks an invoice—which source do you trust?** Post-commit state queries and business contracts are primary evidence; logs help trace misplaced log statements or transaction rollbacks.

**5. Does a single-sample Micrometer `Timer` prove production p95?** No. You need many samples under load over defined observation windows with proper histograms/percentiles.

**6. Does a completed registry entry prove the listener created no duplicate data?** No. You need idempotency tests and data constraints, especially for reprocessing scenarios.

**7. Why inject controlled violations when testing CI?** To prove assertions and runners genuinely FAIL on the exact defect categories the gate claims to prevent.

**8. Can you declare a release safe just because three CI jobs turned green?** Do not overclaim. Inspect test scope, uncovered DB/retry/concurrency paths, and operational conditions or release SLOs.

## 19. Key Takeaways

**Structural, behavioral, and operational evidence must be matched to each claim.** Use **`ApplicationModules.verify()`** to test static boundaries; use **`@ApplicationModuleTest`**, **`ApplicationEvents`/`Scenario`**, database, and integration tests to verify concrete outcomes; use **logs, metrics, traces, correlation IDs, and the Event Publication Registry** to observe and diagnose runtime lifecycles. Never replace assertions with log sentences, never treat a published event as proof of listener completion, and never extrapolate production SLOs from one CI run. Every conclusion needs **scope, source, timing, environment, and falsifiability**. When wiring **CI quality gates**, let real verifications decide PASS/FAIL, preserve reports for traceability, and explicitly document what remains **unverified**.

### References

- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Reference — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Spring Framework Reference — Testing](https://docs.spring.io/spring-framework/reference/testing.html)
- [Spring Boot Reference — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Micrometer Reference — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
