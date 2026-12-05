# Avoiding Assertions That Depend on Unstable Logs

A Spring Modulith test passes because the console outputs `"OrderPlaced published successfully"`. After upgrading Spring Boot, changing the logger from `INFO` to `DEBUG`, enabling structured logging, or moving the listener to a different executor, the test starts failing even though business logic still works fine. Worse yet, a call might log `"published successfully"` **before the transaction rolls back**; the log-matching test still PASSES even though the order was never saved and the after-commit listener never ran.

The root problem lies in picking the **wrong assertion target**. Logs are primarily **observational evidence for diagnostics**; they are not automatically a stable business contract. Log messages can shift across framework versions, log-level settings, formatting, timestamps, locales, threads, MDC, buffering, and implementation details. Functional tests, event tests, and architecture tests must verify **the truths the system must guarantee**, not merely that a particular phrase happened to appear in stdout.

This lesson belongs to the **Observability tests** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. We will replace brittle log-based assertions with **`ApplicationModules.verify()`**, **`@ApplicationModuleTest`**, **`@RecordApplicationEvents` / `ApplicationEvents`**, **`Scenario`**, database state checks, and integration tests, while structuring CI quality gates to catch boundary mistakes and regressions. Logs still keep a vital role: telling you **where to investigate when real assertions fail**.

> **Rule of thumb:** If the guarantee is "an event was published," **assert the event**; if it is "an invoice was created," **assert invoice state**; if it is "modules avoid internal APIs," **call `verify()`**. Only assert logs when **the log/audit record itself is an explicit contract**, and even then check stable fields rather than whole log lines.

## 1. Why Is a Log String Not a Business Contract?

Look at three common tests:

```java
// Counterexample 1: depends on phrasing printed by the app or framework.
assertThat(output.getOut())
        .contains("Started Orders module in 1.37 seconds");

// Counterexample 2: assumes a message equates to a side effect.
assertThat(output.getOut())
        .contains("Invoice created successfully");

// Counterexample 3: awaits a log line instead of business state.
await().atMost(Duration.ofSeconds(5)).until(() ->
        output.getOut().contains("Billing listener completed")
);
```

Each snippet above can fail when the system works, or PASS when the system is broken:

| Change or scenario | How does the log string change? | Did the real contract change? |
| --- | --- | --- |
| Change `INFO` to `DEBUG` | Line is no longer printed in test environment | Not necessarily |
| Change template `Invoice created` to `Invoice issued` | Old assertion FAILS | Probably not |
| Change locale/timezone or enable JSON logging | Text line looks completely different | Probably not |
| Log includes timestamp, PID, thread name, trace ID | String contains variable parts | No |
| Listener runs asynchronously | Log appears late or out of order | Not necessarily |
| Service logs "done" before DB write or commit | Test can PASS early | **Business work may still be incomplete** |
| Listener starts then throws an exception on the next step | "Started" log exists | **Side effect never completed** |
| Log level suppressed in CI profile | Test FAILS even though data is right | No |
| Another test emits a similar event | Test can match the wrong log | **Wrong stimulus** may not have completed |

Logs can be part of an **operational contract**, such as audit codes, yet **free-form prose messages** must not automatically be treated as a stable API.

### A "False PASS" Example

```java
void handle(OrderPlaced event) {
    LOG.info("Invoice created successfully: {}", event.orderId());

    // This line may throw an exception or roll back.
    invoices.createOnce(event.orderId());
}
```

The log was emitted **before** the guaranteed action happened. An assertion checking only for the log sentence cannot confirm the invoice exists.

Even if you move the log below `createOnce`, the transaction can still roll back on a later step; **the log point is not always the commit point**. Integration tests must verify **post-transaction external state** or an equivalent observable contract.

## 2. Rules for Choosing Assertion Sources by Question

Start from the **business/architectural question**, then choose evidence least dependent on presentation formatting.

| What to prove | Do not rely on | Appropriate assertion |
| --- | --- | --- |
| Application modules have valid boundaries | `"Modules verified successfully"` in console | `ApplicationModules.of(...).verify()` |
| Module exposes the right public bean | `"Created bean foo"` line | Inject bean and assert its contract |
| Service returns right data | `LOG.info("Returned quote")` | Assert result, DTO, error, or state |
| Right event was published | `"Publishing OrderPlaced"` line | `ApplicationEvents.stream(OrderPlaced.class)` |
| Event belongs to right stimulus | Event name in logs | Match `correlationId` and business keys |
| Listener created right invoice | `"Billing listener completed"` | Query DB or read-state API of consuming module |
| Transaction committed | `"Saving order"` line | Query committed state via proper transaction scope |
| Publication completed | `"Event delivered"` line | Supported registry/backend status |
| Right profile/configuration active | Specific startup log line | `Environment`, bean/conditions, or test configuration |
| Audit observability quality | An arbitrary log sentence | Event codes/structured fields **defined as a contract** |

**Primary evidence** always comes first: Java objects, event payloads, HTTP responses, database rows, publication states, and dependency graphs. Logs supply context when that primary evidence fails.

## 3. Building an Example with Clear Spring Modulith Boundaries

Build an e-commerce app with two application modules `orders` and `invoices` under root package `com.example.shop`.

```text
com.example.shop
├── ShopApplication.java
├── orders/                             ← orders application module
│   ├── OrderService.java               ← order placement API
│   └── events/
│       ├── package-info.java          ← @NamedInterface("events")
│       └── OrderPlaced.java            ← public event
└── invoices/                           ← invoices application module
    ├── package-info.java              ← allowedDependencies = orders::events
    ├── InvoiceQueries.java             ← read API for tests/consumers
    └── internal/
        ├── InMemoryInvoiceLedger.java
        └── OrderPlacedListener.java
```

The intended **Java dependency** direction is `invoices → orders::events`, because the listener in `invoices` imports `OrderPlaced`. The **business information flow** direction is `orders → invoices` when the event is published.

```mermaid
flowchart LR
    subgraph O["Module orders"]
        SERVICE["OrderService"]
        EVENT["events: OrderPlaced"]
        SERVICE -->|"publish"| EVENT
    end
    subgraph I["Module invoices"]
        LISTENER["OrderPlacedListener"]
        STATE["InMemoryInvoiceLedger"]
        QUERY["InvoiceQueries"]
        LISTENER --> STATE
        STATE -->|"implements"| QUERY
    end
    LISTENER -->|"allowed: orders::events"| EVENT
```

Spring Boot root class:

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

This is an **in-process and in-memory** example designed to keep tests easy to follow without starting a database. Later we expand to transactions, `@ApplicationModuleListener`, and databases; do not treat the in-memory version as a production persistence solution for orders/invoices.

### 3.1. Exposing the Event via a Named Interface

File `orders/events/package-info.java`:

```java
/**
 * Business events of orders exposed to other modules.
 * Must not expose internal entities, repositories, or adapters.
 */
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

Event type:

```java
// orders/events/OrderPlaced.java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        UUID correlationId,
        String sku,
        int quantity,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(correlationId, "correlationId");
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid event payload");
        }
    }
}
```

`correlationId` connects the test stimulus to the event and side effects. `orderId` identifies one order. Never use a log sentence containing the SKU as a correlation key because SKUs do not uniquely identify a single operation.

### 3.2. Event-Emitting Service

```java
// orders/OrderService.java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import java.time.Instant;
import java.util.Objects;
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
        Objects.requireNonNull(correlationId, "correlationId");

        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        UUID orderId = UUID.randomUUID();

        events.publishEvent(new OrderPlaced(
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

**Intentional limitation:** the service only publishes the event and **does not persist an order yet**. Therefore, the tests below prove the publish contract and **must not** be interpreted as proving an order-creation transaction committed. In a real app, add persistence and ensure proper transaction boundaries.

Regardless of what—or whether—this service logs, business tests must verify return values and events.

### 3.3. Module `invoices` Depends Only on `orders::events`

File `invoices/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.invoices;
```

Define the invoice read API:

```java
// invoices/InvoiceQueries.java
package com.example.shop.invoices;

import java.util.UUID;

public interface InvoiceQueries {
    boolean exists(UUID orderId, UUID correlationId);
}
```

In-memory implementation inside the **internal package of `invoices`**:

```java
// invoices/internal/InMemoryInvoiceLedger.java
package com.example.shop.invoices.internal;

import com.example.shop.invoices.InvoiceQueries;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
public class InMemoryInvoiceLedger implements InvoiceQueries {

    private final ConcurrentMap<UUID, UUID> correlations =
            new ConcurrentHashMap<>();

    public void createOnce(UUID orderId, UUID correlationId) {
        UUID previous = correlations.putIfAbsent(
                orderId, correlationId
        );

        if (previous != null && !previous.equals(correlationId)) {
            throw new IllegalStateException(
                    "Conflicting correlation for order"
            );
        }
    }

    @Override
    public boolean exists(UUID orderId, UUID correlationId) {
        return correlationId.equals(correlations.get(orderId));
    }
}
```

Idempotency here applies strictly to **a single JVM map**. It provides no durable persistence, does not span multiple instances, and does not replace database unique constraints or transactions in production.

**Synchronous** listener using `@EventListener` so the example does not depend on a database/commit:

```java
// invoices/internal/OrderPlacedListener.java
package com.example.shop.invoices.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final InMemoryInvoiceLedger ledger;

    OrderPlacedListener(InMemoryInvoiceLedger ledger) {
        this.ledger = ledger;
    }

    @EventListener
    void on(OrderPlaced event) {
        ledger.createOnce(
                event.orderId(), event.correlationId()
        );
    }
}
```

**Why `@EventListener` instead of `@ApplicationModuleListener` yet?** This simple example lacks a producer transaction for an after-commit listener. `@EventListener` runs synchronously by default under Spring application events (unless configured otherwise). When testing reliable transactional event publication, add transactions, eligible listeners, and a persistence backend; section 9 examines that separately.

We now have **three contracts to verify independently**: module dependencies, published events, and created invoice state. None of these contracts requires a fixed log line.

## 4. Architecture Tests: Check with `verify()`, Not Log Grepping

A common counterexample:

```java
// DO NOT DO THIS:
@Test
void modulesAreValid() {
    System.out.println(ApplicationModules.of(
            ShopApplication.class));
    assertThat(capturedLogs)
            .contains("orders -> invoices");
}
```

This merely matches text descriptions and can even misread **Java dependency direction**. It does not enforce named interfaces or `allowedDependencies`.

Correct test:

```java
// src/test/java/com/example/shop/ModulithArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void applicationModulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` enforces primary structural rules, including **cyclic dependencies**, **accessing unexposed APIs of closed modules**, and declared **dependency limits**. On violations, JUnit fails directly without needing any test to grep for `"Violation detected"` in logs.

Meanwhile, `toString()` can supply diagnostic context:

```java
@Test
void printsModelAndVerifiesIt() {
    ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

    System.out.println(modules); // Used to inspect the model.
    modules.verify();             // This is the architectural assertion.
}
```

In a real project, avoid keeping two duplicate tests for the same job. Pick one clearly named architecture test; print the model when helpful. **Do not treat `toString()` output as a stable snapshot format.**

### A Violation Even When Logs Look Clean

If `invoices` references a dummy `public` type in `orders.internal`, Java may compile, yet closed modules forbid accessing that type. `verify()` catches the violation while event logs can still print normally.

To experiment accurately, create a **real dependency** via a field/signature/method call; an unused `import` may not appear in analyzed bytecode. If the internal class is package-private, Java blocks it before architecture tests run.

## 5. Event Tests: Check Payloads Instead of "Published" Messages

With `@ApplicationModuleTest` in `com.example.shop.orders`, we can test the publishing module independently. The `invoices` module does not need to run.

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
    void emitsEventWithCorrectBusinessData() {
        UUID correlationId = UUID.randomUUID();

        UUID orderId = orders.place(
                "SKU-101", 2, correlationId
        );

        var matches = recordedEvents.stream(OrderPlaced.class)
                .filter(event ->
                        correlationId.equals(event.correlationId()))
                .toList();

        assertThat(matches).hasSize(1);

        OrderPlaced event = matches.get(0);
        assertThat(event.orderId()).isEqualTo(orderId);
        assertThat(event.sku()).isEqualTo("SKU-101");
        assertThat(event.quantity()).isEqualTo(2);
        assertThat(event.occurredAt()).isNotNull();
    }

    @Test
    void rejectsInvalidInputWithoutPublishingEvent() {
        UUID correlationId = UUID.randomUUID();

        assertThatThrownBy(() ->
                orders.place("", 0, correlationId))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(recordedEvents.stream(OrderPlaced.class)
                .filter(event ->
                        correlationId.equals(event.correlationId()))
                .count()).isZero();
    }
}
```

**What this test protects:**

- Exact event type and **exact correlation ID** for the stimulus.
- Event contains business-expected `orderId`, SKU, and quantity.
- Invalid input is rejected and emits no event for that stimulus.

**What this test does not yet protect:** database commit, delivery to consuming modules, Event Publication Registry state, or after-commit listeners. Spring Test's `ApplicationEvents` records events published inside the test context, **not a message broker or durable registry**.

Even if the log template changes from `"OrderPlaced published"` to `"Order placed"`, the assertions above still verify the true contract.

### Why Assert Exception Types Rather Than Message Strings?

When the rule is "invalid orders must be rejected," exception types and business state are usually better contracts:

```java
assertThatThrownBy(() ->
        orders.place("", -1, UUID.randomUUID()))
        .isInstanceOf(IllegalArgumentException.class);
```

Do not default to matching exact strings like `"Invalid order"`, unless **that error message is a documented public API**. In REST APIs, assert **error codes, HTTP status, and machine-readable fields** rather than localized English/Vietnamese prose.

## 6. Using `Scenario` to Await the Right Event, Not a Log Phrase

Spring Modulith provides the `Scenario` DSL to express *stimulus → wait condition*. Example in `orders`:

```java
// Snippet belonging to OrdersScenarioTest in package com.example.shop.orders.
// Test class has @ApplicationModuleTest and injects OrderService orders.
@Test
void matchesEventFromThisStimulus(Scenario scenario) {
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

Import `org.springframework.modulith.test.Scenario` and the types used in the snippet. Depending on the Spring Modulith version, timeout options and DSL variants may differ; use the API matching your selected dependency.

**Counterexample prone to false PASSes:**

```java
scenario.stimulate(() ->
            orders.place("SKU-101", 2, correlationId))
        .andWaitForEventOfType(OrderPlaced.class)
        .toArriveAndVerify(event ->
                assertThat(event).isNotNull());
```

This test only proves an event of the right **type** exists. When multiple stimuli run close together, an overly broad condition can match the wrong event. Use `.matching(...)` by **correlation ID** and assert payloads; never wait for a log containing `"OrderPlaced"`.

### When `Scenario` Times Out

Do not respond by:

```java
// Reaction NOT to use as a first fix:
// Raise every timeout from 5 seconds to 60 seconds because no log line appeared.
```

Instead:

1. Confirm the stimulus ran and returned/threw as expected.
2. Use `ApplicationEvents` to check whether the event was actually published.
3. Verify the correlation ID predicate is right.
4. Distinguish whether the test is awaiting **an event** or **a listener side effect**.
5. Read logs to diagnose dispatch, transactions, executors, and databases when behavior tests fail.

Logs become useful **after** tests pinpoint which contract failed.

## 7. Side-Effect Tests: Assert State Instead of "Listener Completed"

Because our initial example uses a synchronous `@EventListener` and `InMemoryInvoiceLedger`, we can write a simple integration test:

```java
// src/test/java/com/example/shop/OrderToInvoiceIntegrationTest.java
package com.example.shop;

import com.example.shop.invoices.InvoiceQueries;
import com.example.shop.orders.OrderService;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@SpringBootTest
class OrderToInvoiceIntegrationTest {

    @Autowired
    OrderService orders;

    @Autowired
    InvoiceQueries invoices;

    @Test
    void invoiceStateMatchesTheEvent() {
        UUID correlationId = UUID.randomUUID();

        UUID orderId = orders.place(
                "SKU-101", 2, correlationId
        );

        await().atMost(Duration.ofSeconds(3))
                .untilAsserted(() ->
                        assertThat(invoices.exists(
                                orderId, correlationId))
                                .isTrue());
    }
}
```

In **this example's default configuration**, `@EventListener` runs synchronously, so state may already be updated when `orders.place(...)` returns. Awaitility still illustrates asserting observable conditions; it does not turn the example into an asynchronous flow. Once migrated to `@ApplicationModuleListener` with transactions, tests genuinely need post-commit waiting.

The test only needs to inspect **`InvoiceQueries`, the public API exposed by `invoices`**; it does not need to import `invoices.internal.InMemoryInvoiceLedger`. That keeps the test aligned with contract consumption rather than internal implementation details.

### Why Not Assert the Listener's Log?

A listener might log:

```java
LOG.info("Invoice handler completed orderId={}", event.orderId());
```

yet a transaction or database failure can happen right afterward. A test matching that line **does not verify durable results**. In production-like systems, query the database or read state through an owning module's exposed API once transactions have committed.

### When Is a Real Database Needed?

When moving from in-memory to persistence, only proper tests protect these properties:

- Transaction commits/rollbacks and post-commit data visibility.
- Entity/DTO mappings, schema migrations, and unique constraints.
- Idempotency when the same event is reprocessed.
- Post-commit coordination between publisher and listener.
- Event Publication Registry state when enabled.

An integration test can query the invoice table via `JdbcTemplate`:

```java
// Snippet inside @SpringBootTest with real datasource/schema.
await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() -> {
            Integer count = jdbc.queryForObject(
                    "select count(*) from issued_invoices "
                            + "where order_id = ? "
                            + "and correlation_id = ?",
                    Integer.class,
                    orderId,
                    correlationId
            );

            assertThat(count).isEqualTo(1);
        });
```

This snippet assumes the `issued_invoices` table, `order_id`, and `correlation_id` **are defined by the project**, alongside suitable datasource, transactions, and test data. This is not a built-in Spring Modulith schema. `jdbc`, `orderId`, and `correlationId` are variables in the integration test. Use Testcontainers or your project's test DB mechanism for reproducible results.

**Never count total invoices** to decide whether a stimulus succeeded: leftover rows from earlier tests can trigger false PASSes. Check the exact `orderId` and `correlationId`.

## 8. When Using `@ApplicationModuleListener` and the Event Publication Registry

In a real transactional app, `order` saves the order via JPA inside a `@Transactional` method and publishes `OrderPlaced`. The `invoices` module uses `@ApplicationModuleListener` to handle events under Spring Modulith's module listener model.

```java
// Illustrative snippet: applies only when the publisher has a real transaction.
@Component
class TransactionalOrderPlacedListener {

    private final InvoiceService invoices;

    TransactionalOrderPlacedListener(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        invoices.issueOnce(
                event.orderId(), event.correlationId()
        );
    }
}
```

**Never place this listener side-by-side with the in-memory `OrderPlacedListener` for the same event in one test app and assume they are equivalent.** This is **an alternative implementation**: it requires publisher transactions, a real persistence service, a datasource, and compatible listener/registry config. When switching, remove or disable the earlier illustrative listener to prevent unintended double execution.

Milestones to test when publication tracking is active:

| Milestone | Evidence to assert | How do logs help? |
| --- | --- | --- |
| **E1 — Event published** | `ApplicationEvents` and payload | Locate stimulus/correlation ID |
| **E2 — Transaction finished** | Committed state or test transaction | Read commit/rollback errors |
| **E3 — Listener processed** | Visible invoice or side effect | Know whether handler started, errored, or timed out |
| **E4 — Publication completed** | Supported Event Publication Registry/backend state | Investigate pending publications and recovery |

The registry is not `ApplicationEvents`: it tracks publication lifecycles to eligible transactional listeners **when persistence infrastructure is configured**. Never assume identical tables, columns, APIs, or retry semantics across all Spring Modulith versions. Registry state tests must rely on backends/APIs **supported by your current version**.

**A `"Event delivered"` log is not enough to prove publication completion.** A listener may commit its side effect yet fail before marking completion, and get invoked again. Test idempotency, pending/recovery states, and DB state.

## 9. How Can Logs Be Unstable?

### 9.1. Startup, Framework, and Bean Bootstrap

Spring Boot's startup line changes across versions, profiles, auto-configuration, and wall-clock time:

```text
Started ShopApplication in 4.207 seconds ...
```

Never write snapshot tests matching `"4.207"`, PID, thread names, bean counts, or every configuration class name. Those values **are not module contracts**.

To confirm a bean is truly present:

```java
@Autowired
OrderService orders;

@Test
void ordersApiIsWired() {
    assertThat(orders).isNotNull();
}
```

In module tests, asserting bean behavior is even more valuable than `isNotNull()`. If `@ApplicationModuleTest` fails to start the context, the `@Test` method never executes: read **stack traces and nested causes** from Spring Test rather than expecting a log line inside the method to rescue bootstrap failures.

### 9.2. Levels, Filters, and Appenders

Any environment may configure:

```yaml
logging:
  level:
    com.example.shop: WARN
```

An `LOG.info(...)` line will then vanish. **Business tests must not FAIL** simply because a profile deliberately raised the log threshold. Conversely, a test dedicated to a **logging contract** must configure its own logger/output and have an explicit reason to check a specific log level.

### 9.3. Async Execution and Log Ordering

Two events can be handled on different executor threads; a line from listener B can appear before a line from listener A even though event A was published first.

Never assert a log sequence **in fixed cross-thread order** unless the business contract requires ordering. When serialization is required, test the **state/order contract** using appropriate synchronization or transactional mechanisms.

### 9.4. MDC, Trace IDs, and Correlation IDs

`MDC` is normally thread-bound. Asynchronous listeners do not automatically inherit the publisher's MDC. Thus, a test looking for `correlationId` in logs may FAIL even when the event payload is completely right.

Put the correlation ID **inside the event**, then if logging is needed:

```java
try (org.slf4j.MDC.MDCCloseable ignored =
        org.slf4j.MDC.putCloseable(
                "correlationId",
                event.correlationId().toString())) {

    invoices.issueOnce(
            event.orderId(), event.correlationId()
    );
}
```

This is a snippet of a transactional/persistence listener already holding `invoices`, not a standalone class. `try-with-resources` cleans MDC on the executing thread. **Payload and database** tests remain the primary assertions; MDC merely aids log lookup.

### 9.5. Locales, Serialization, and Structured Logs

An application can switch from text patterns to JSON:

```text
2026-11-26 INFO billing - Invoice created orderId=...
```

or:

```json
{"level":"INFO","logger":"billing","eventCode":"INVOICE_ISSUED","orderId":"..."}
```

**These are two illustrative formats, not captured outputs.** If a real log consumer depends on JSON fields, use a **log-schema contract test** or a stable structured event emitter. Never force every business test to match full JSON strings including timestamps, field order, and escaping.

### 9.6. Buffering and Captured Output

Captured console output depends on test extensions, appenders, logging backends, context initialization, and flushing. With async appenders or off-thread logging, lines might not be flushed yet when assertions run.

Even when `CapturedOutput` works, it **is not a reliable mechanism for awaiting event processing**. Wait on business conditions with a timeout, then use logs to understand why a condition failed.

## 10. When Is Asserting Logs Justified? Intentional Exceptions

There are cases where **the log/audit record itself is the product**:

- Security policy requires every rejected access attempt to emit a consistent **audit event code**.
- Monitoring tools rely on documented **event codes or structured fields**.
- Pipelines must scrub secrets/PII from log messages.
- Operations teams rely on a versioned logging schema treated as an integration contract.

In those cases, testing logging makes sense, yet **check stable components** rather than entire verbatim log lines.

### Example of a Diagnostic Code with Stable Meaning

```java
// orders/OrderDiagnosticReporter.java
package com.example.shop.orders;

import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public class OrderDiagnosticReporter {

    private static final Logger LOG =
            LoggerFactory.getLogger(OrderDiagnosticReporter.class);

    public void reject(UUID correlationId) {
        LOG.warn("eventCode=ORDER_INPUT_REJECTED correlationId={}",
                correlationId);
    }
}
```

If **`ORDER_INPUT_REJECTED` is specified by operations as a contract**, tests can check that code. With Spring Boot's `OutputCaptureExtension`:

```java
// src/test/java/com/example/shop/orders/OrderDiagnosticContractTest.java
package com.example.shop.orders;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;

import static org.assertj.core.api.Assertions.assertThat;

@ExtendWith(OutputCaptureExtension.class)
class OrderDiagnosticContractTest {

    private final OrderDiagnosticReporter reporter =
            new OrderDiagnosticReporter();

    @Test
    void emitsStableAuditCode(CapturedOutput output) {
        UUID correlationId = UUID.randomUUID();

        reporter.reject(correlationId);

        assertThat(output.getOut())
                .contains("eventCode=ORDER_INPUT_REJECTED")
                .contains("correlationId=" + correlationId);
    }
}
```

**Limitations and conditions:**

- This tests **an intentionally designed logging contract**, not whether a real business order gets rejected.
- `OutputCaptureExtension` belongs to `org.springframework.boot.test.system`; it needs compatible Spring Boot Test dependencies and a logging backend writing to captured output.
- Because the test instantiates `OrderDiagnosticReporter` directly, it **does not test Spring DI**. Add a context test separately if wiring must be verified.
- Check only **application-controlled event codes and correlation IDs**; never match timestamps, threads, PIDs, durations, or whole lines verbatim.
- If logging disables `WARN` or uses non-flushing async appenders, configure the test environment intentionally; never reuse this test as evidence of side effects.
- When structured logging is an official API, prefer **testing typed audit objects or JSON schemas** at the source to minimize console-formatting coupling.

### When Auditing Matters, Typed Events/Sinks Beat Strings

For example, define:

```java
public record AuditRecord(
        String eventCode,
        UUID correlationId,
        String outcome
) {}
```

Then provide an `AuditSink` receiving `AuditRecord`, and test with a **fake sink** or inspect durably persisted audit records. The logger becomes merely one adapter formatting the typed record.

This turns the contract into **typed data**, instead of relying on incidental wording inside `LOG.info(...)`. For compliance/security auditing, tests must also check retention, audit-persistence failures, and no-data-leakage policies rather than merely grepping codes.

## 11. Anti-Patterns and How to Replace Them with Stable Assertions

| Anti-pattern | Risk | Replace with |
| --- | --- | --- |
| `assertThat(log).contains("Started ...")` | Startup log changes with version and duration | Bootstrap test + bean or behavior assertions |
| `assertThat(log).contains("No cycles")` | No real architectural assertion | `ApplicationModules.verify()` |
| `assertThat(log).contains("Publishing OrderPlaced")` | Log may precede commit or carry wrong payload | `ApplicationEvents` event assertions |
| `assertThat(log).contains("Listener finished")` | Listener may fail after logging | Assert post-commit database/state |
| Exact string matching on stack traces | Exception wrapping and line numbers shift | Assert exception type, contract, meaningful cause |
| Snapshotting entire bean list | Auto-config/proxies change bean lists | Assert required API beans and behavior |
| Snapshotting `ApplicationModules.toString()` | Format is not a stable API | `verify()` + meaningful invariant tests |
| Parsing console timestamps to assert speed | Clock/format/timezone/async skew | `System.nanoTime()`, `Timer`, dedicated perf tests |
| Waiting for a log line with event type | May match an event from another stimulus | Predicate by correlation ID / aggregate ID |
| Asserting log order across two async listeners | Thread scheduling is nondeterministic | State/ordering contract via proper sync mechanics |
| Checking `INFO` appeared to prove no errors | `INFO` still prints when downstream fails | Assert results and error exceptions/reports |
| Broad regex `.*success.*` | False PASS from another case's log text | Assertions checking exact type/ID/state |

Common theme: a good assertion must **fail when the contract breaks** and **keep PASSING when only log presentation changes**.

## 12. Diagnosing a Timed-Out Asynchronous Test

Suppose a test waits 8 seconds for an invoice and sees no data. In CI, logs might contain:

```text
INFO  orders   correlationId=C1 stage=EVENT_PUBLISHED
INFO  invoices correlationId=C1 stage=LISTENER_STARTED
ERROR invoices correlationId=C1 stage=DATABASE_FAILURE
```

These lines are **illustrative examples**, not captured outputs. They guide investigation, not primary assertions.

Proper procedure:

1. Verify whether the **stimulus** ran and returned its result/exception.
2. Use `ApplicationEvents` or `Scenario` to confirm `OrderPlaced` with the **matching ID** was published.
3. Verify the transaction committed if the listener requires `AFTER_COMMIT`; `@Transactional` on the test may roll back and prevent listener firing.
4. Check whether the listener was bootstrapped in context; a `STANDALONE` `@ApplicationModuleTest` on the publisher usually **does not load the consumer**.
5. Inspect executors, connection pools, DB locks, migrations, and schemas if the listener started.
6. Use correlation-ID logs and stack traces to pinpoint the cause; capture thread dumps while the JVM is alive if needed.
7. Fix the root cause and re-verify **side effects** with state assertions and bounded timeouts.

**Never increase timeouts indefinitely just because `"LISTENER_COMPLETED"` is missing.** If the listener was never bootstrapped or the transaction never committed, waiting longer will not make business logic work.

### `@ApplicationModuleTest` and Bootstrap Scope

Common modes:

| Mode | Module scope | Meaning for event tests |
| --- | --- | --- |
| `STANDALONE` | Target module | Suitable for testing publisher/contracts independently |
| `DIRECT_DEPENDENCIES` | Target module and direct dependencies | Used when the module truly integrates with dependencies |
| `ALL_DEPENDENCIES` | Target module and transitive dependencies | Does not mean "every module in the app" |

Changing modes only makes sense when dependency scope and test goals require it. An event-**consuming** module is not automatically a dependency of the **publishing** module; producer tests do not need consumers loaded to assert E1. End-to-end tests should declare full scope explicitly via `@SpringBootTest` or equivalent integration setup.

## 13. Verifying Logs Do Not Contain Sensitive Data

Learning "not to depend on unstable logs" does not mean **never testing logging for security**. Certain criteria can be defined as contracts:

- Never log access tokens, passwords, or payment card details.
- Never dump entire `OrderEntity` objects or personal data purely for debugging.
- Logs carrying event codes/correlation IDs contain no sensitive info if policy requires.
- Errors are categorized with stable codes; internal details appear only in authorized sinks.
- Mandatory audit details are recorded per compliance rules.

However, **checking a few banned strings in console output does not prove leakage is impossible** across all appenders, exceptions, or telemetry channels. Combine code/config reviews, sanitization/redaction, sink tests, and storage access controls.

For example, a supplementary test can use test-controlled sentinel data to verify a log adapter **does not print raw tokens**. Never use real tokens or real PII in tests. If the logging backend is not the console, test the **actual sink** rather than assuming `CapturedOutput` covers everything.

## 14. CI Quality Gate: Logs for Diagnostics, Assertions for Decisions

A quality gate for Spring Modulith should cleanly separate check types:

| Gate | Assertion deciding PASS/FAIL | What logs/reports are for |
| --- | --- | --- |
| **Compile** | Valid Java types/signatures | Inspecting compiler error causes |
| **Architecture** | `ApplicationModules.verify()` | Locating offending modules, types, and dependencies |
| **Module contract** | `@ApplicationModuleTest` and value/bean assertions | Investigating bootstrap and profiles |
| **Event producer** | `ApplicationEvents` or `Scenario` with payload/ID | Tracing publish paths |
| **Listener/DB integration** | Post-commit queries or state APIs | Diagnosing timeouts, transactions, DBs |
| **Publication lifecycle** | Registry pending/completed/recovery when used | Analyzing listener failures |
| **Audit/logging contract** | Only explicitly stabilized fields/schemas | Diagnosing logging adapter bugs |
| **Dedicated performance** | Latency budgets with defined methodology/samples | Analyzing bottlenecks |

Common Gradle/JUnit command:

```bash
./gradlew test
```

Maven command when configured for JUnit 5:

```bash
mvn -B test
```

A project may place integration tests in Gradle's `integrationTest` task or Maven Failsafe; **`test` does not automatically include every suite**. CI must invoke the right configured tasks/plugins. Tests must never be skipped with `-x test` or `-DskipTests` in required quality gates.

### GitHub Actions Example

```yaml
name: Modulith architecture and behavior checks

on:
  pull_request:

jobs:
  modulith-quality:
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

      - name: Verify architecture and module contracts
        run: bash ./gradlew --no-daemon test

      - name: Verify database and event integration
        run: bash ./gradlew --no-daemon integrationTest

      - name: Keep JUnit reports on failure
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: modulith-test-reports
          path: |
            **/build/test-results/**/*.xml
            **/build/reports/tests/**
          if-no-files-found: warn
```

**This is an illustrative workflow**, only runnable when the repository has a Gradle wrapper, compatible Java, an actual `integrationTest` task, and provided database/test infrastructure. There is no claim this workflow ran in the lesson workspace.

To block merges, configure **branch protection/rulesets** requiring the `modulith-quality` job to succeed. `if: always()` saves failure reports; it **does not** turn a FAILED test into a PASS.

### Keep Enough Logs on Failure, Without Making Logs the Oracle

With Gradle, one usable configuration is:

```groovy
tasks.named('test') {
    useJUnitPlatform()

    testLogging {
        events 'failed', 'skipped'
        exceptionFormat = 'full'
        showStandardStreams = true
    }
}
```

Printing full stdout/stderr on every PR can generate huge output, so enable it selectively or retain via JUnit reports as needed. When tests FAIL, **preserve the exception and exit code**; never write a `catch` block that logs and returns normally.

**A `"BUILD SUCCESSFUL"` or `"Tests passed"` log line copied from another task is not a decision source.** CI must rely on the test runner's exit status and configured required checks.

## 15. Designing Negative Cases to Prove Assertions Protect Contracts

A good test does not only PASS at baseline; it also **FAILS when you intentionally break the exact property under test**.

| Experiment | Controlled change | Right assertion must react |
| --- | --- | --- |
| **A — Change log wording** | Change `"Order placed"` to `"Placed order"` | Architecture/event/DB tests **still PASS** |
| **B — Turn off `INFO`** | Configure `com.example.shop: WARN` | Behavior tests **still PASS**, except dedicated logging contracts |
| **C — Emit event with wrong quantity** | Service puts `quantity = 999` in event | Producer contract test **FAILS** |
| **D — Skip `publishEvent`** | Remove `publishEvent` call | `ApplicationEvents`/`Scenario` **FAILS** |
| **E — Listener creates no state** | Remove `ledger.createOnce(...)` | Side-effect test **FAILS** |
| **F — Use wrong correlation ID** | Listener writes a fresh random ID | State-matching test **FAILS** |
| **G — Violate internal API** | `invoices` imports `public` type in `orders.internal` | `ApplicationModules.verify()` **FAILS** |
| **H — Change committed audit event code** | Change `ORDER_INPUT_REJECTED` to another code | **Dedicated logging contract test FAILS** |
| **I — Slow async listener** | Use latch/test harness to coordinate handler | Side-effect test uses bounded wait; log ordering does not decide |
| **J — DB rollback** | Force transaction failure after publish | Commit/state test **FAILS**; recorder may still see event |

These are **practice expectations**, not test runs executed against a specific project. After each negative case, **restore the baseline** and re-run required tests.

### An Easy Review Criterion

For every assertion, ask:

1. Will it **FAIL when behavior breaks** even if logs still print `success`?
2. Will it **PASS when behavior works** even if log prose is translated or reformatted?
3. Does it distinguish **the exact stimulus** by ID, or could it PASS from another test's event/data?
4. Does it check **the right layer**: structure, publish, commit, side effect, or publication completed?
5. When the test FAILS, do logs hold enough correlation IDs/root causes to diagnose without leaking secrets?

If the answer to (1) or (2) is "no," the assertion is likely coupled to an unstable implementation detail.

## 16. Exercise: Fixing a Fragile Log-Dependent Test Suite

### Context

The `orders` / `invoices` system has a test suite that PASSES whenever it finds three strings:

```text
"Orders module initialized"
"OrderPlaced published"
"Invoice created successfully"
```

After changing CI logging configuration, the whole suite FAILS even though the team made no business changes. Your task is to rewrite the tests so they **depend on real contracts** while remaining easy to diagnose on failures.

### Steps

1. **Classify each string:** which tried to verify bootstrap, which publish, which side effects? Rewrite each requirement as an API/state assertion.
2. **Create application modules:** `orders` exposes `@NamedInterface("events")`; `invoices` declares `allowedDependencies = "orders::events"`.
3. **Write architecture gate:** JUnit `ApplicationModules.of(ShopApplication.class).verify()`. Create a dummy `public` type in `orders.internal`, reference it from `invoices`, prove the gate FAILS, then revert.
4. **Write producer contract test:** use `@ApplicationModuleTest` and `@RecordApplicationEvents`; assert `OrderPlaced` payload and exact correlation ID.
5. **Write bad-input test:** pass an invalid quantity; assert exception type and zero events emitted for that stimulus.
6. **Use `Scenario` when waiting:** stimulate `place`, use `.andWaitForEventOfType(...).matching(...)` to confirm the event belongs to that stimulus rather than searching log strings.
7. **Write consumer test:** use `@SpringBootTest` with `InvoiceQueries` to assert `exists(orderId, correlationId)`; if the listener is async, use Awaitility with a bounded timeout.
8. **Add DB version:** with real transactions, assert post-commit invoices via repository/API or JDBC; keep E1 publisher tests separate from E3 listener tests.
9. **Alter logs:** change messages, switch `INFO` to `DEBUG`, enable structured JSON logging. Confirm functional/architectural tests **do not change outcome**.
10. **Break behavior deliberately:** remove `publishEvent` or `createOnce`; related tests must **FAIL** even while leaving `LOG.info("...success...")` intact.
11. **If an audit contract exists:** define code `ORDER_INPUT_REJECTED`, write a **separate** logging contract test asserting only stable codes/fields or checking a typed audit sink.
12. **Lock CI:** run architecture/module/event/integration tests; preserve JUnit reports and correlation-ID logs on FAIL; configure required status checks before merge.

### Acceptance Matrix

| Change | Architecture test | Producer event test | Consumer/state test | Logging contract test |
| --- | --- | --- | --- | --- |
| Valid baseline | PASS | PASS | PASS | PASS if defined |
| Change non-contract log text | PASS | PASS | PASS | No need to test |
| Disable `INFO` | PASS | PASS | PASS | Depends on logging contract policy |
| Remove `publishEvent` | May PASS | **FAIL** | **FAIL** if consumer depends on event | Inconclusive |
| Event wrong `correlationId` | May PASS | **FAIL** | **FAIL** if matching right ID | Inconclusive |
| Skip writing invoice | May PASS | May PASS | **FAIL** | Inconclusive |
| Import `orders.internal` | **FAIL** | May PASS | May PASS | Inconclusive |
| Change committed audit code | May PASS | May PASS | May PASS | **FAIL** |

Outcomes above are **exercise expectations**, not workspace execution reports.

### Self-Assessment Questions

**1. Why should you never assert `"Started ShopApplication in 2.5 seconds"`?** Because duration, PID, formatting, and framework phrasing can change; that is not an application contract. Assert required beans and behavior instead.

**2. What does `"OrderPlaced published"` in logs prove?** Only that code might have emitted a log message at some moment; it does not prove event payload validity, transaction commit, or listener completion.

**3. Which tools fit testing published events in module tests?** `@RecordApplicationEvents` with `ApplicationEvents`, or the `Scenario` DSL filtering events by correlation ID.

**4. Which tool protects `invoices` from using `orders.internal` types?** `ApplicationModules.verify()` in architecture tests; logs never replace static dependency rules.

**5. Why should listener tests assert database or state APIs?** Because those represent actual business side effects. A `"completed"` log can print before commit or at the wrong time.

**6. When does a logging test have a valid reason to exist?** When audit codes, structured fields, log schemas, or non-disclosure conditions are defined as contracts to protect. Test them separately and check stable elements.

**7. Should `CapturedOutput` be used to wait for async listeners to finish?** Not reliably. Wait on side effects or publication states with a timeout, then use captured logs for diagnostics.

**8. Why should CI preserve logs even without asserting on them?** Because when API/state-based tests FAIL, logs with correlation IDs, stack traces, and transaction/executor/DB info speed up root-cause analysis.

## 17. Key Takeaways

**Avoiding assertions that depend on unstable logs** means choosing the **right source of evidence** for each contract. In Spring Modulith, use **`ApplicationModules.verify()`** to verify boundaries, **`@ApplicationModuleTest`** to verify modules, **`ApplicationEvents` or `Scenario`** to verify events, and **database/state APIs** to confirm listeners, transactions, and integrations. Logs, thread names, timestamps, bean counts, `toString()`, and output ordering aid diagnostics without deciding business PASS/FAIL. When logging/auditing **genuinely is a contract**, test stable codes or schemas in dedicated tests with controlled configuration. In **CI**, let assertions and exit codes act as the quality gate, while logs and JUnit reports provide evidence to diagnose regressions—never a replacement for testing.

### References

- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Framework Reference — Testing](https://docs.spring.io/spring-framework/reference/testing.html)
- [Spring Boot Reference — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
