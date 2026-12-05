# Choosing @SpringBootTest for Cross-Module Flows

An `orders` module successfully persists an order and publishes `OrderPlaced`. The `billing` module receives the event and creates an invoice in its own transaction. If you only test `orders` with `@ApplicationModuleTest(STANDALONE)`, you can confirm the event was published, yet **cannot automatically confirm the invoice was created**: `billing` is an event **consumer**, not a Java dependency that `orders` imports.

For the requirement **"a successfully placed order must lead to a committed invoice in another module,"** the subject under test is a **cross-module flow**: a behavioral chain spanning module boundaries, beans, transactions, and persistence. `@SpringBootTest` is typically the right choice to bootstrap the full Spring Boot application context, including publisher, consumer, transaction manager, and test database. However, a broad context only has value when the test **asserts each business milestone explicitly**; a green `contextLoads()` test does not prove the flow completes.

This lesson belongs to the **Choosing a Testing Strategy** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. We will select the right test scope for the `orders → billing` flow, write Java/JUnit tests verifying **published event, committed order, and post-commit invoice creation**, construct a rollback test, explain event registry limitations, and set up CI quality gates. The goal is **distinguishing cross-module flow evidence from single-module or static-architecture evidence**, avoiding irrelevant introductory repetition.

> **Decision principle:** Use `@SpringBootTest` when the acceptance criterion requires **beans from multiple modules operating together**, especially when one module publishes an event and another handles it post-commit. Use `@ApplicationModuleTest` when you only need behavior/wiring within a module and selected dependencies. Use `ApplicationModules.verify()` **separately** to block invalid static dependencies.

## 1. Recognizing When a Cross-Module Flow Truly Needs the Full Application Context

State a clear *claim* before selecting annotations:

| Claim | Which test to pick first? | Why |
| --- | --- | --- |
| `orders` emits the right `OrderPlaced` event | `@ApplicationModuleTest` for `orders` + `ApplicationEvents` | Only producer needed |
| `orders` does not import `billing.internal` | JUnit calling `ApplicationModules.verify()` | Static structural rule |
| `billing` handles a given event properly | Module test for `billing` with matching stimulus | Consumer can be isolated |
| `orders` commits and `billing` creates invoice | **`@SpringBootTest` + database + Awaitility** | Needs producer, consumer, and transactions |
| Post-commit listener skips when order rolls back | **`@SpringBootTest` + rollback probe** | Needs real transaction boundary checks |
| Consumer handles retries without duplicate invoices | Integration/concurrency test + unique constraint and idempotent code | Needs persistence/retry semantics |
| HTTP returns the right status when placing an order | `@SpringBootTest` with matching web environment or web-layer test per claim | Needs HTTP if status/serialization is the contract |
| Production invoice creation p95 meets SLO | Metrics/load test in suitable environment and load | CI JUnit does not represent production |

**Pitfall:** `@ApplicationModuleTest(mode = ALL_DEPENDENCIES)` **does not mean** bootstrapping every module in the application. It expands along *the modules the target module depends on*. The `billing` module **depends on** `orders`'s event type; that does not make `orders` depend back on `billing`. Consequently, a test centered on `orders` may not bootstrap consumers, even in wide mode.

### Locking down the three end-to-end milestones

This example uses three distinct pieces of evidence:

1. **E1 — Published:** `OrderPlaced` with the right `orderId` and `correlationId` was published in the Spring context.
2. **E2 — Committed:** a row in `shop_orders` committed and is readable after the service call.
3. **E3 — Consumer side effect:** a row in `billing_invoices` with the matching order/correlation ID was written by `billing`'s listener and is readable after commit.

An application using the Event Publication Registry may also require **E4 — publication completed**, yet E4 is a separate milestone and cannot be inferred from E1/E3. This lesson uses the **core event flow**, without enabling a persistent publication registry by default.

## 2. Designing Module Boundaries and Event Contracts Before Testing

The sample application lives under `com.example.shop`:

```text
com.example.shop
├── ShopApplication.java
├── orders/                              ← orders application module
│   ├── OrderPlacementService.java
│   └── events/
│       ├── package-info.java          ← @NamedInterface("events")
│       └── OrderPlaced.java
└── billing/                             ← billing application module
    ├── package-info.java              ← allowedDependencies=orders::events
    └── internal/
        └── OrderPlacedListener.java
```

Java dependency direction and business flow have **opposite directions**:

```mermaid
flowchart LR
    subgraph ORD["orders"]
        SERVICE["OrderPlacementService"]
        EVENT["events: OrderPlaced"]
        ORDERDB["shop_orders"]
        SERVICE --> ORDERDB
        SERVICE -->|"publish"| EVENT
    end
    subgraph BILL["billing"]
        LISTENER["OrderPlacedListener"]
        INVOICE["billing_invoices"]
        LISTENER --> INVOICE
    end
    LISTENER -->|"Java dependency: orders::events"| EVENT
```

- **Java dependency:** `billing → orders::events`, because `billing`'s listener imports `OrderPlaced`.
- **Business flow:** `orders` publishes, `billing` handles.
- `orders` **does not import** repositories, services, or implementations from `billing`. If a reverse import appears in `orders`, rely on `ApplicationModules.verify()` to inspect boundaries/cycles rather than hoping an integration test catches it.

File `orders/events/package-info.java`:

```java
/**
 * Event contract that other application modules are allowed to reference.
 * Do not expose internal orders entities or repositories to the API.
 */
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

File `orders/events/OrderPlaced.java`:

```java
package com.example.shop.orders.events;

import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        UUID correlationId
) {
    public OrderPlaced {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(correlationId, "correlationId");
    }
}
```

File `billing/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.billing;
```

**Why include `correlationId`?** A database or test context may contain many events of the same type. Assertions looking for any `OrderPlaced` or counting all invoices can **PASS due to data from another stimulus**. `orderId` identifies the order, while `correlationId` ties the exact test request to the event and side effect.

## 3. Implementing Producer and Consumer with Clear Transaction Boundaries

The example uses **Spring JDBC** to make commits directly visible instead of adding JPA mapping details irrelevant to the topic. Both modules share a test datasource while owning separate business tables. This is a **modular monolith illustration**, not a microservice architecture or distributed message broker.

### 3.1. Application class and async support

```java
// src/main/java/com/example/shop/ShopApplication.java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;

@SpringBootApplication
@EnableAsync
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

`@EnableAsync` makes asynchronous processing intent explicit. In real projects, verify the executor, queue, and Spring Modulith/Spring Framework configuration in use; an async listener may run on the default executor or a custom one. Tests should not assume thread names or log ordering.

### 3.2. Producer: persisting the order and publishing inside the same transaction

```java
// src/main/java/com/example/shop/orders/OrderPlacementService.java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPlacementService {

    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher publisher;

    public OrderPlacementService(
            JdbcTemplate jdbc,
            ApplicationEventPublisher publisher) {
        this.jdbc = jdbc;
        this.publisher = publisher;
    }

    @Transactional
    public UUID placeOrder(UUID correlationId) {
        Objects.requireNonNull(correlationId, "correlationId");

        UUID orderId = UUID.randomUUID();

        jdbc.update(
                "insert into shop_orders "
              + "(order_id, correlation_id) values (?, ?)",
                orderId.toString(),
                correlationId.toString()
        );

        publisher.publishEvent(
                new OrderPlaced(orderId, correlationId)
        );

        return orderId;
    }
}
```

**Notable ordering:**

- The SQL insert runs **inside a Spring-managed transaction**.
- `publishEvent(...)` is invoked while that transaction is active.
- When the service is called **through the Spring proxy** and not wrapped by an outer transaction, returning normally happens after the service's synchronous transaction finishes.
- `publishEvent(...)` **does not** mean an `AFTER_COMMIT` listener has executed, nor does it prove the event is durably persisted.

The "through the Spring proxy" condition matters: self-invoking `this.placeOrder(...)` inside the same class may bypass `@Transactional` under standard proxy mechanics.

### 3.3. Consumer: handling the event after commit

```java
// src/main/java/com/example/shop/billing/internal/OrderPlacedListener.java
package com.example.shop.billing.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderPlacedListener {

    private final JdbcTemplate jdbc;

    public OrderPlacedListener(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        jdbc.update(
                "insert into billing_invoices "
              + "(order_id, correlation_id) values (?, ?)",
                event.orderId().toString(),
                event.correlationId().toString()
        );
    }
}
```

In Spring Modulith, `@ApplicationModuleListener` is a convenience annotation for a **transactional application event listener** with asynchronous execution and its own transaction per library version semantics. With a transactional publisher like the example, the listener normally executes **after the producer commits**, not inside the order-creation transaction.

**Two important limitations of this illustration:**

1. `billing_invoices.order_id` has a primary/unique key. That prevents duplicate rows yet **does not automatically make the handler idempotent**: receiving the same event again and inserting a second time can throw an exception. Before going to production, design retry/idempotency — such as a database-appropriate upsert — and verify under concurrency.
2. This lesson has not configured a **durable event publication registry**. If a JVM crashes between producer commit and event handling, do not treat this in-process flow as guaranteed delivery evidence. Recovery claims require a registry backend and dedicated recovery tests.

If a project does not use `@ApplicationModuleListener`, `@TransactionalEventListener(phase = AFTER_COMMIT)` with explicit transaction boundaries can be used instead. Do not swap annotations in the article while silently keeping the same test assumptions; each mechanism must be verified under actual configuration.

## 4. Preparing a Reproducible Test Database

A cross-module test should never PASS thanks to stale data or a developer's local database. The example uses **H2 in test scope**, Spring Boot SQL initialization, and table names owned by the sample application.

Illustrative Gradle dependency set (requires a compatible Spring Boot / Spring Modulith BOM or version management):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testRuntimeOnly 'com.h2database:h2'
}
```

**Do not treat this snippet as a complete `build.gradle`.** Java, Spring Boot, Spring Modulith, Gradle plugin, and BOM versions must align; H2 is a test database for the example, not advice to replace production databases everywhere.

File `src/test/resources/application-cross-module.yml`:

```yaml
spring:
  datasource:
    url: jdbc:h2:mem:crossmodule;DB_CLOSE_DELAY=-1
    driver-class-name: org.h2.Driver
    username: sa
    password:
  sql:
    init:
      mode: always
```

File `src/test/resources/schema.sql`:

```sql
create table if not exists shop_orders (
    order_id varchar(36) primary key,
    correlation_id varchar(36) not null
);

create table if not exists billing_invoices (
    order_id varchar(36) primary key,
    correlation_id varchar(36) not null
);
```

With Spring Boot SQL initialization in the test profile, the schema is initialized on context startup. If a real project uses Flyway/Liquibase, manage **one** schema/migration source for tests to avoid conflicts between `schema.sql` and migrations. For production readiness, also verify against the same database engine to catch SQL dialect, index, locking, and transaction bugs.

### Data isolation practices

- Generate a fresh `UUID` for `orderId`/`correlationId` per test method; never assert total row count across an entire table.
- Query by **both `orderId` and `correlationId`** when evaluating a stimulus.
- Never wipe the database between methods while an async listener from the previous method may still be running; clean up deliberately after work finishes.
- Never rely on JUnit method execution order or thread ordering.
- With H2 in-memory and Spring Test context caching, understand that data persists across tests sharing a context; UUIDs reduce interference but do not replace every isolation mechanism.

## 5. Writing `@SpringBootTest` to Prove E1, E2, and E3

Place the test in the root package `com.example.shop` so it is not mistakenly treated as a single-module bootstrap test. `@SpringBootTest` loads the application context from `ShopApplication`, including the `orders` publisher and the `billing` consumer.

```java
// src/test/java/com/example/shop/OrderBillingFlowTest.java
package com.example.shop;

import com.example.shop.orders.OrderPlacementService;
import com.example.shop.orders.events.OrderPlaced;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;
import org.springframework.transaction.support.TransactionTemplate;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.awaitility.Awaitility.await;

@SpringBootTest
@ActiveProfiles("cross-module")
@RecordApplicationEvents
class OrderBillingFlowTest {

    @Autowired
    OrderPlacementService orders;

    @Autowired
    JdbcTemplate jdbc;

    @Autowired
    ApplicationEvents recordedEvents;

    @Autowired
    TransactionTemplate transactions;

    @Autowired
    ApplicationEventPublisher publisher;

    @Test
    void placedOrderIsCommittedAndBilledByAnotherModule() {
        UUID correlationId = UUID.randomUUID();

        // T0: stimulus executes through Spring proxy.
        UUID orderId = orders.placeOrder(correlationId);

        // E1: publisher emits the right event and IDs.
        var matching = recordedEvents.stream(OrderPlaced.class)
                .filter(event ->
                        correlationId.equals(event.correlationId()))
                .toList();

        assertThat(matching).hasSize(1);
        assertThat(matching.get(0).orderId()).isEqualTo(orderId);

        // E2: service committed the order; queried outside a test transaction.
        Integer committedOrders = jdbc.queryForObject(
                "select count(*) from shop_orders "
              + "where order_id = ? and correlation_id = ?",
                Integer.class,
                orderId.toString(),
                correlationId.toString()
        );
        assertThat(committedOrders).isEqualTo(1);

        // E3: async consumer completes, recording invoice for this stimulus.
        await()
            .alias("billing for order " + orderId)
            .pollInterval(Duration.ofMillis(100))
            .atMost(Duration.ofSeconds(10))
            .untilAsserted(() -> {
                Integer invoices = jdbc.queryForObject(
                        "select count(*) from billing_invoices "
                      + "where order_id = ? and correlation_id = ?",
                        Integer.class,
                        orderId.toString(),
                        correlationId.toString()
                );
                assertThat(invoices).isEqualTo(1);
            });
    }

    @Test
    void rolledBackOrderDoesNotCommitOrTriggerAfterCommitBilling() {
        UUID orderId = UUID.randomUUID();
        UUID correlationId = UUID.randomUUID();

        // TransactionTemplate is a TEST probe; do not add a
        // forceRollback method to the production service.
        assertThatThrownBy(() ->
                transactions.executeWithoutResult(status -> {
                    jdbc.update(
                        "insert into shop_orders "
                      + "(order_id, correlation_id) values (?, ?)",
                        orderId.toString(),
                        correlationId.toString()
                    );
                    publisher.publishEvent(
                        new OrderPlaced(orderId, correlationId)
                    );
                    throw new IllegalStateException("rollback probe");
                })
        ).isInstanceOf(IllegalStateException.class);

        Integer ordersAfterRollback = jdbc.queryForObject(
                "select count(*) from shop_orders "
              + "where order_id = ? and correlation_id = ?",
                Integer.class,
                orderId.toString(),
                correlationId.toString()
        );

        Integer invoicesAfterRollback = jdbc.queryForObject(
                "select count(*) from billing_invoices "
              + "where order_id = ? and correlation_id = ?",
                Integer.class,
                orderId.toString(),
                correlationId.toString()
        );

        assertThat(ordersAfterRollback).isZero();
        assertThat(invoicesAfterRollback).isZero();
    }
}
```

### Analyzing the strength of each assertion

| Assertion | Evidence | If omitted, which bug gets masked? |
| --- | --- | --- |
| `matching.hasSize(1)` with correlation ID | E1: right event published | Event dropped or published with wrong ID |
| `committedOrders == 1` | E2: order row visible after transactional service call | Insert/commit failed |
| Awaitility query matching `orderId`/`correlationId` | E3: `billing` processed and wrote invoice | Listener failed to bootstrap, never ran, or SQL failed |
| Rollback probe order count = 0 | Producer transaction rolled back data | Transaction boundary misconfigured |
| Rollback probe invoice count = 0 | No immediate side effect in DB after rollback | Handler ran at wrong phase or listener bypassed intended semantics |

**Important limitation of the rollback probe:** a single read showing invoice count = 0 **cannot prove no async task will ever write later**. Concluding that `@ApplicationModuleListener` does not execute on rollback also relies on **the annotation's `AFTER_COMMIT` semantics and Spring configuration**, not solely a DB snapshot. If strict "never processed" proof is required, add listener/cancellation observation or dedicated transaction/event lifecycle tests.

**Never place `@Transactional` at the test class level** for E3 tests. If a test transaction wraps `orders.placeOrder` and rolls back when the method finishes, `AFTER_COMMIT` events may **never reach listeners before Awaitility times out**. This is a common reason cross-module tests hang even though producer logic is right.

## 6. Testing Transactions and Async Processing Properly Without False PASSES

A cross-module flow crosses at least three time boundaries:

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant O as orders service
    participant P as Event publisher
    participant B as billing listener
    participant D as Database
    T->>O: placeOrder(correlationId)
    O->>D: insert shop_orders in transaction
    O->>P: publish OrderPlaced
    Note over O,P: E1: event published while transaction is open
    O-->>T: returns after proxy transaction succeeds
    Note over O,D: E2: order committed
    P-->>B: dispatched AFTER_COMMIT, async per configuration
    B->>D: insert billing_invoices in separate transaction
    D-->>T: E3: test query observes invoice
```

**Two pitfalls to avoid:**

- "`publishEvent` was called, so the listener finished." False: that is only **E1**.
- "`orders.placeOrder` returned, so the invoice must exist." False: producer commit and consumer execution are separated in time.

### Why is Awaitility better than `Thread.sleep(...)`?

```java
// Counterexample: 1000 ms is not proof of completion.
orders.placeOrder(correlationId);
Thread.sleep(1000);
assertThat(invoiceExists()).isTrue();
```

If a CI runner is busy and the listener finishes at 1.2 seconds, the test FAILS despite being right; if the listener failed yet an invoice from an earlier test exists, the test can even falsely PASS.

With Awaitility:

```java
await()
    .pollInterval(Duration.ofMillis(100))
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> assertThat(invoiceCountForThisOrder())
            .isEqualTo(1));
```

It waits on an **actual state condition** with a bounded timeout and reports errors if unmet. Never treat `atMost(10s)` as a **production SLO**; it is a test timeout distinguishing success from hanging forever.

One technical caveat: if **a single JDBC query itself blocks**, Awaitility's timeout does not guarantee the JDBC call is immediately canceled. Configure infrastructure query/connection timeouts when investigating real hangs.

### Tips for preserving diagnostics on FAIL

- Log `correlationId` in both producer and listener to correlate threads.
- Preserve original exceptions and nested causes from listeners/transactions.
- Inspect bean bootstrap and executor setup when processing never appears.
- Use JUnit XML/test reports; never assert on a log line `"Invoice created"`, as logs can appear before commit.
- For recurring hangs, capture a thread dump **before the JVM exits**, alongside checking connection pools/SQL locks.

## 7. Choosing Real Infrastructure at the Needed Fidelity: H2, Testcontainers, and External Clients

`@SpringBootTest` only guarantees the Spring context starts; how closely **databases, HTTP clients, and external brokers** resemble production depends on test configuration.

| Infrastructure/condition | How to choose | What the test can prove |
| --- | --- | --- |
| Simple SQL, JDBC transactions, small data | In-memory H2 in test scope | JDBC/commit interaction in H2 |
| PostgreSQL/MySQL SQL dialects/locks/indexes or migrations | Testcontainers or same-engine test DB | Behavior under authentic engine/schema |
| External HTTP called by a module | Contract HTTP stub (e.g., WireMock) or dedicated integration env | Adapter request/response/retry behavior |
| Kafka/Rabbit or external brokers | Testcontainers/broker test, not in-process events alone | Transport, consumer, and broker acknowledgements |
| Consumer module invoked solely via application events | `@SpringBootTest` + real listener | In-process cross-module flow |
| Observing production p95/p99 | Real load tests/observability | Latency distribution under load, not one JUnit run |

**Do not mock the very consumer the test aims to prove.** If `billing` is completely replaced with `@MockitoBean`, the test only confirms "mock was invoked," **not that the invoice committed**. Mocking makes sense at **external system boundaries** (payment providers, email gateways) when testing the full **in-application** flow without triggering real charges or emails.

### Limitations of H2 to note explicitly

The `varchar(36)` schema and SQL inserts in the example work well for illustration. However, H2 cannot substitute for PostgreSQL/MySQL when tests must check:

- Engine-specific locking/isolation/transaction anomalies.
- Production column types, indexes, or query plans.
- Concurrency and unique conflicts when two listeners retry simultaneously.
- Dialect-dependent migration scripts.
- Connection pool behavior under heavy load.

When acceptance criteria include any of these, **a same-engine test DB** is the right choice while still using `@SpringBootTest`.

## 8. Cross-Module Regressions Also Include Duplicate Delivery and Publication Lifecycle

Test E3 proves *"at least one matching invoice appeared within the wait window, and at query time, exactly one row existed."* It **does not** automatically prove an event is processed exactly once under all conditions.

### A primary key does not replace an idempotent handler

In the example, `billing_invoices.order_id` is a primary key. If the same `OrderPlaced` is replayed, the second `insert` throws an exception. No duplicate invoice is stored, yet **the listener fails**, potentially leaving publications retrying/pending. A production consumer needs a **"safe duplicate handling"** contract, such as:

- Using a stable idempotency key (`eventId` or `orderId` per domain rules).
- Relying on unique constraints combined with upserts or re-reading results per DB semantics.
- Distinguishing identical-payload retries from conflicting-payload collisions.
- Testing both sequential duplicates and concurrent duplicates if real workloads can produce them.

That requires a **dedicated integration test**; do not assume a simple E3 JUnit test covers all of it.

### Event Publication Registry is a separate testing scope

If an application uses **Spring Modulith's Event Publication Registry** with JDBC/JPA (or another supported backend), you must also observe:

| Milestone | Evidence to use |
| --- | --- |
| Event published | `ApplicationEvents` / event contract |
| Order committed | Committed `shop_orders` row |
| Invoice side effect | Matching data in `billing_invoices` |
| Registry recorded publication | Configured publication store API/backend |
| Registry marked completed | Completed status for the matching target publication |
| Listener failed then recovered | Pending/republication and idempotent side effect |

**Do not infer E4 from E3.** An invoice can be written while the publication status remains uncompleted if a failure occurs at the boundary; conversely, publishing an event does not guarantee invoice creation.

Registry schema and operations **depend on the Spring Modulith version and backend**. This lesson neither assumes a specific `event_publication` table nor invents registry APIs. Only add lifecycle tests when the project genuinely configures the persistent store and needs to prove retry/recovery.

## 9. Distinguishing Flow FAILs from Architecture or Bootstrap Errors

When a `@SpringBootTest` FAILS or times out, pinpoint **the exact milestone** instead of "fixing it by raising the timeout."

| Symptom | First milestone to inspect | Primary hypothesis |
| --- | --- | --- |
| Spring context fails to start | Before E1 | Missing bean, datasource, schema, auto-configuration |
| Producer throws on insert | Before E1/E2 | SQL/schema/transaction, invalid inputs |
| `ApplicationEvents` sees no `OrderPlaced` | E1 | Publisher omitted, exception before publish, wrong ID predicate |
| Recorder sees event but order row is missing | E2 | Transaction rolled back or uncommitted |
| Order committed yet Awaitility times out on invoice | E3 | Listener not loaded, missing `AFTER_COMMIT`, executor, SQL error |
| Fails only on CI | Test environment | Resource contention, profile, port/DB, fixtures, timeout |
| Invoice exists yet registry stays pending | Separate E4 | Completion/retry/registry backend |
| Full flow PASSES yet `verify()` flags bad dependency | Structural | Code accesses internal APIs even though it runs |
| `@ApplicationModuleTest` on orders PASSES, E3 FAILS | Scope/integration | Consumer was never exercised in producer-only test |

### Verifying the listener actually exists in the context

In the example's `@SpringBootTest`, both `orders` and `billing` must be component-scanned from the root package. If the listener sits outside scan scope, gets excluded by a profile, or loses its annotation, E3 will time out.

To check that beans exist in the context:

```java
@Autowired
org.springframework.context.ApplicationContext context;

@Test
void billingListenerIsPresent() {
    assertThat(context.getBeansWithAnnotation(
            org.springframework.stereotype.Component.class))
            .isNotEmpty();
}
```

**This is only a weak example of component presence**, neither verifying the exact listener nor replacing E3. In a real project, check **the specific expected bean type** or exact wiring conditions while keeping invoice assertions. Never write a vague assertion counting arbitrary beans and treat it as proof of the flow.

### The `@Transactional` trap on tests

Never wrap an end-to-end test in a transaction and wait for an `AFTER_COMMIT` listener before the method ends. The test transaction may roll back, preventing the listener from firing. If commit control is needed inside a test, use `TransactionTemplate`/`TestTransaction` cleanly; **never remove `@Transactional` from the production service** just to work around a timeout.

### Do not infer outcomes from logs

`"OrderPlaced published"` can be logged before rollback; `"Invoice inserted"` can appear before commit. When a flow FAILS, logs help locate errors, while JUnit must assert **event payloads, committed rows, and consumer state**. Changing log levels/formats while behavior stays right must not break tests.

## 10. CI Quality Gates and Hands-On Selection of `@SpringBootTest`

### 10.1. Including cross-module tests in mandatory suites

A pipeline can separate tests by responsibility:

1. **Architecture gate:** JUnit invoking `ApplicationModules.of(ShopApplication.class).verify()` to block invalid inter-module dependencies.
2. **Module contract gate:** `@ApplicationModuleTest` for isolated producer/consumer contracts.
3. **Cross-module flow gate:** `@SpringBootTest` with test datasource, event listeners, transactions, and E1/E2/E3 assertions.
4. **Reliability gate:** duplicate delivery, retries, and registry recovery if domain rules require them.
5. **Operational evidence:** logs/traces/metrics for diagnostics or separate SLO verification, not replacing the assertions above.

Minimal architecture test in the root package:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void crossModuleDependenciesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` PASSING does not prove `OrderBillingFlowTest` PASSES; and full flow PASSING does not prove zero unauthorized imports. **Both tests belong in CI quality gates**.

With Gradle/JUnit 5:

```bash
./gradlew test
```

With configured Maven/Surefire:

```bash
mvn -B test
```

If a project isolates integration tests into an `integrationTest` task or Maven Failsafe, invoke that specific suite; `test` does not automatically run extra source sets/plugins.

### 10.2. Illustrative GitHub Actions workflow

```yaml
name: Modulith cross-module flow gate

on:
  pull_request:

jobs:
  verify-modulith-flow:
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

      - name: Run architecture and behavioral tests
        run: bash ./gradlew --no-daemon test

      # Enable only if the project defines an integrationTest task:
      # - name: Run cross-module database integration
      #   run: bash ./gradlew --no-daemon integrationTest

      - name: Upload JUnit results for diagnosis
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: modulith-cross-module-test-results
          path: |
            **/build/test-results/**/*.xml
            **/build/reports/tests/**
          if-no-files-found: warn
```

**This is illustrative YAML, not executed in the assigned repository.** It assumes a Gradle wrapper, a `test` task running JUnit 5, matching JDK/Spring dependencies, and the test database configured per section 4. In CI, if Testcontainers needs Docker or another database engine, provision the matching runner infrastructure and permissions.

The job only acts as a merge-blocking quality gate when the repository configures **branch protection/rulesets requiring `verify-modulith-flow` to succeed**. `if: always()` preserves reports when tests FAIL; it **never** turns FAIL into PASS.

### 10.3. Hands-on exercise: from producer test to cross-module flow

**Context:** the team has an `@ApplicationModuleTest` for `orders` asserting `OrderPlaced` properly. The next release requires `billing` to automatically create an invoice once the order commits.

Execute in order:

1. Create `orders` and `billing` matching the section 2 package model; expose `orders::events` and set `billing.allowedDependencies = "orders::events"`.
2. Write `@Transactional` `OrderPlacementService` inserting into `shop_orders` and publishing `OrderPlaced`.
3. Write the `@ApplicationModuleListener` in `billing.internal` inserting into `billing_invoices`.
4. Set up H2 `schema.sql` and test profile; include `@EnableAsync` so async listeners run in the example.
5. Write `@SpringBootTest` in the root package, **without** `@Transactional` on the test class.
6. Assert E1 via `ApplicationEvents` filtered by `correlationId`; E2 via querying `shop_orders`; E3 via Awaitility querying `billing_invoices`.
7. Break the flow: remove `publishEvent`; **E1/E3 must FAIL** even though E2 may PASS.
8. Break the consumer: remove invoice insert; **E1/E2 may PASS**, while E3 must time out/FAIL.
9. Test rollback with `TransactionTemplate`; confirm zero committed order rows and explain why the `AFTER_COMMIT` listener is not triggered.
10. Temporarily add `@Transactional` at the test class level to observe the trap; revert immediately and never keep bad configuration.
11. Introduce a dependency from `orders` into `billing.internal`: behavior may still PASS, yet `ApplicationModules.verify()` must FAIL if detected by the verifier.
12. Add separate duplicate-delivery/transaction-failure tests if retries are required; never treat a primary key as full idempotency.
13. Run the proper Gradle/Maven suites in CI, inspect JUnit reports and required checks; revert all mutations before merge.

**Acceptance matrix:**

| Experimental change | E1 — Event | E2 — Order commit | E3 — Invoice | Architecture gate |
| --- | --- | --- | --- | --- |
| Valid baseline | PASS | PASS | PASS | PASS if model valid |
| Remove `publishEvent` | **FAIL** | May PASS | **FAIL** | May PASS |
| Listener skips invoice insert | PASS | PASS | **FAIL** | May PASS |
| Wrong `correlationId` in event | **FAIL** if filtered right | PASS | **FAIL** if ID checked | May PASS |
| Producer transaction rolls back | Recorder may still see event | **FAIL** on commit claim | No `AFTER_COMMIT` side effect | May PASS |
| Test transaction uncommitted | Event may be recorded | E2 invisible to external query | E3 times out | May PASS |
| Listener bean excluded from context | PASS | PASS | **FAIL** | May PASS |
| `orders` imports `billing` internals | Behavior may PASS | May PASS | May PASS | **FAIL** on boundary |

These are **experimental expectations**, not test results executed in the workspace.

### Self-assessment questions

**1. When is `@SpringBootTest` preferable to `@ApplicationModuleTest`?** When both producer and consumer across different modules must bootstrap together, or when cross-module transactions/DB/infrastructure are needed to prove side effects.

**2. Why does `ALL_DEPENDENCIES` on `orders` not necessarily load `billing`?** Because `billing` depends on `orders`'s event type; that does not make `billing` a dependency of `orders`.

**3. Does `@RecordApplicationEvents` seeing `OrderPlaced` prove the invoice committed?** No. It proves publication inside the Spring test context; E3 must be asserted separately.

**4. Why do cross-module tests avoid `@Transactional` on the test class?** A test transaction may roll back without committing, preventing `AFTER_COMMIT` listeners from running while Awaitility waits.

**5. Why do queries need both `orderId` and `correlationId`?** To bind observations to the exact stimulus and avoid false PASSES from pre-existing data or other events.

**6. Once an invoice table has one row, is the system guaranteed idempotent?** No. Concurrent replays can still trigger duplicate-key exceptions; idempotency design and retry tests are required.

**7. Why is `ApplicationModules.verify()` still needed when the end-to-end flow PASSES?** Because a business flow can run fine even while code accesses forbidden internal APIs or creates dependency cycles.

### Key Takeaways

**Choose `@SpringBootTest` when the goal is verifying a genuine cross-module flow:** multiple application modules, producer transactions, consumer listeners, and database side effects must coexist in one Spring test context. For event-driven flows, write **three distinct assertions**: E1 right event payload, E2 committed producer data, and E3 observed consumer side effect; use Awaitility for async steps and test rollback paths separately. `@SpringBootTest` does not automatically guarantee event registries, idempotency, performance, or clean code boundaries. Keep `@ApplicationModuleTest` for isolated contracts and `ApplicationModules.verify()` for the architecture gate, placing **all required checks** in CI at their proper scope.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html)
