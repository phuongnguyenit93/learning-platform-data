# Running Event Flows with Minimal Data

In Spring Modulith, a business flow often begins in an event-publishing module and ends in a listening module, potentially accompanied by a separate database transaction. To detect performance regressions, measure **a complete end-to-end flow using the smallest dataset sufficient to trigger the target branch**. This test works well as a CI baseline and smoke test; it does not replace high-load testing.

## 1. Measurement Goals and Boundaries

For the *Performance tests* chapter, this exercise focuses on four verifiable outcomes:

1. One operation in the `orders` module produces exactly one `OrderPlaced` event for one order.
2. The `inventory` module receives the event after the publishing transaction commits and writes exactly one reservation.
3. Timing starts right before the business call and stops when the reservation **can be read from the database**, recording p50/p95 across multiple runs.
4. The test is repeatable without loading thousands of orders, products, or users.

The primary metric is **end-to-end latency** of a single event flow at low load. Because the measurement polls database state, it also includes polling and thread-scheduling overhead. Never call this number pure listener processing time or system throughput.

## 2. Defining the Event Flow and Completion Condition

The example uses two application modules under the root package `demo.shop`:

```mermaid
flowchart LR
    A["orders: place(orderId, SKU-A, 1)"] --> B["COMMIT orders transaction"]
    B --> C["OrderPlaced"]
    C --> D["inventory: @ApplicationModuleListener"]
    D --> E[("reservations: 1 row")]
    D --> F["ReservationCreated"]
    E --> G["Test observes committed row"]
    F --> H["Scenario verifies final event"]
```

`orders` exposes only its event type and ordering service; `inventory` depends on that API to register its listener. This dependency direction can be verified with `ApplicationModules.verify()`. Avoid having `orders` call `inventory`'s internal repository or service directly, as the test would no longer reflect event-driven communication.

`@ApplicationModuleListener` is designed for transactional event processing, typically running asynchronously after the publisher commits. If the application has not enabled async execution yet, configure `@EnableAsync`. The `ReservationCreated` event can be published **before the reservation-writing transaction commits**; therefore, seeing the final event alone is not enough to prove the row is durable.

## 3. Designing Minimal Yet Meaningful Fixtures

| Component | Data per run | Reason |
| --- | --- | --- |
| SKU | Fixed string `SKU-A` | No need to seed an entire catalog if the flow does not query catalog |
| Order | One fresh `orderId`, `quantity = 1` | Isolates each iteration and hits the normal processing branch |
| `orders` | From 0 to 1 row | Real transaction to trigger the post-commit listener |
| `reservations` | From 0 to 1 row | Completion condition observable via SQL |
| Events | `OrderPlaced`; optionally `ReservationCreated` | Checks both consumer input and output |

Keep the same SKU and quantity across samples; vary `orderId` using `UUID.randomUUID()` so you never read stale state from an earlier iteration. Clean up both records by `orderId` **after recording elapsed time**, never placing cleanup inside the timed section. If real business logic requires existing inventory or foreign keys, seed only the bare minimum rows needed to satisfy those invariants.

## 4. Implementing Producer and Consumer for Testing

This is an abbreviated Java example using `JdbcTemplate` so persistence points remain easy to observe. Each `public` type belongs in its own matching file; common imports are omitted. The application requires Spring Boot, Spring JDBC, Spring Modulith events, and a transaction manager for the datasource.

In the `orders` module, declare `OrderPlaced` as public API and publish the event **inside** a transactional method:

```java
// demo/shop/orders/OrderPlaced.java
public record OrderPlaced(UUID orderId, String sku, int quantity) {}

// demo/shop/orders/OrderService.java
@Service
public class OrderService {
    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    public OrderService(JdbcTemplate jdbc, ApplicationEventPublisher events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @Transactional
    public void place(UUID id, String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        jdbc.update(
            "insert into orders (id, sku, quantity) values (?, ?, ?)",
            id, sku, quantity
        );
        events.publishEvent(new OrderPlaced(id, sku, quantity));
    }
}
```

In the `inventory` module, the consumer handles the event, writes the reservation, and publishes an outcome event:

```java
// demo/shop/inventory/ReservationCreated.java
public record ReservationCreated(UUID orderId) {}

// demo/shop/inventory/ReservationHandler.java
@Component
public class ReservationHandler {
    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    public ReservationHandler(JdbcTemplate jdbc, ApplicationEventPublisher events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        jdbc.update(
            "insert into reservations (order_id, sku, quantity) values (?, ?, ?)",
            event.orderId(), event.sku(), event.quantity()
        );
        events.publishEvent(new ReservationCreated(event.orderId()));
    }
}
```

`OrderPlaced` must be imported from the public package `demo.shop.orders`; `ReservationHandler` lives in `demo.shop.inventory`. This pattern assumes **once-only** delivery per `orderId`. In real systems with retries or at-least-once delivery, the consumer needs idempotency (such as a unique key paired with a database-appropriate upsert strategy); do not infer duplicate-event resilience from this test.

## 5. Preparing the Database and Test Bootstrap Scope

Create two minimal tables via migrations or a test `schema.sql`:

```sql
create table orders (
    id uuid primary key,
    sku varchar(40) not null,
    quantity integer not null
);

create table reservations (
    order_id uuid primary key,
    sku varchar(40) not null,
    quantity integer not null
);
```

Place the event-publication test in package `demo.shop.orders` with the default `@ApplicationModuleTest` to boot the producer module. Place the end-to-end flow test in `demo.shop.inventory` with `BootstrapMode.DIRECT_DEPENDENCIES`: both `inventory` and its direct dependency `orders` will boot together. Switch to `@SpringBootTest` only when you genuinely need the full application or adapters outside those modules.

An in-memory database works well for checking logic. To benchmark performance closer to deployment, use the same database engine and connection-pool configuration as your target environment (e.g., via Testcontainers). Keep SQL logging, JVM, worker counts, and CI resources consistent between comparisons.

## 6. Verifying the Producer with `PublishedEvents`

Before timing anything, prove the producer emits the right event. Place the following test in package `demo.shop.orders`; `PublishedEvents` is a Spring Modulith testing utility:

```java
@ApplicationModuleTest
class OrderPublicationTest {

    @Autowired OrderService orders;

    @Test
    void emits_one_event_for_one_order(PublishedEvents events) {
        UUID id = UUID.randomUUID();

        orders.place(id, "SKU-A", 1);

        assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, id))
            .hasSize(1);
    }
}
```

Expected result: one `OrderPlaced` matching the newly generated `orderId`, never an event left over from a prior test. This test proves **event publication**, not that the consumer ran. If it fails, fix the publisher's contract and transaction before running performance tests.

## 7. Verifying the Cross-Module Event Flow with `Scenario`

The next test belongs in package `demo.shop.inventory`, using JUnit 5, AssertJ, Spring Modulith Test, and Awaitility. Assume `OrderService`, `ReservationCreated`, and `Scenario` are imported from their respective packages:

```java
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class InventoryFlowTest {
    @Autowired OrderService orders;
    @Autowired JdbcTemplate jdbc;
    @Autowired Scenario scenario;

    private int reservationCount(UUID id) {
        return jdbc.queryForObject(
            "select count(*) from reservations where order_id = ?",
            Integer.class, id
        );
    }

    @Test
    void handles_one_order_and_commits_one_reservation() {
        UUID id = UUID.randomUUID();

        scenario.stimulate(() -> orders.place(id, "SKU-A", 1))
            .andWaitForEventOfType(ReservationCreated.class)
            .matching(ReservationCreated::orderId, id)
            .toArriveAndVerify(event ->
                assertThat(event.orderId()).isEqualTo(id));

        await().atMost(Duration.ofSeconds(5))
            .untilAsserted(() ->
                assertThat(reservationCount(id)).isEqualTo(1));
    }
}
```

`Scenario` awaits the final event without relying on `Thread.sleep()`. The separate `await()` step verifies the reservation is queryable **after commit**; this avoids a race condition when the event fires inside the listener's transaction. Never add `@Transactional` at the end-to-end test level: an uncommitted transaction on the test thread can keep post-commit listeners from firing as expected.

## 8. Measuring Latency with a Small Batch and Warmup

Once functional correctness is verified, add the following method to `InventoryFlowTest`. Each iteration uses a single order; the first 5 iterations warm up the JVM, and the next 30 collect samples. Import `ArrayList`, `Duration`, `TimeUnit`, and `UUID`.

```java
@Test
void measures_low_volume_event_flow() {
    int warmup = 5;
    int samples = 30;
    List<Long> durationsNs = new ArrayList<>();

    for (int i = 0; i < warmup + samples; i++) {
        UUID id = UUID.randomUUID();
        long started = System.nanoTime();

        orders.place(id, "SKU-A", 1);
        await().pollInterval(Duration.ofMillis(10))
            .atMost(Duration.ofSeconds(5))
            .untilAsserted(() ->
                assertThat(reservationCount(id)).isEqualTo(1));

        long elapsedNs = System.nanoTime() - started;
        if (i >= warmup) {
            durationsNs.add(elapsedNs);
        }

        // Clean up after timing so every iteration starts from a minimal state.
        jdbc.update("delete from reservations where order_id = ?", id);
        jdbc.update("delete from orders where id = ?", id);
    }

    durationsNs.sort(Long::compareTo);
    long p50 = TimeUnit.NANOSECONDS.toMillis(
        durationsNs.get((int) Math.ceil(samples * 0.50) - 1));
    long p95 = TimeUnit.NANOSECONDS.toMillis(
        durationsNs.get((int) Math.ceil(samples * 0.95) - 1));

    System.out.printf("samples=%d, p50=%d ms, p95=%d ms%n",
        samples, p50, p95);

    // Enable the threshold only after calibrating a baseline on dedicated CI.
    long p95LimitMs = Long.getLong("flow.p95.max.ms", -1L);
    if (p95LimitMs > 0) {
        assertThat(p95).isLessThanOrEqualTo(p95LimitMs);
    }
}
```

`System.nanoTime()` is suitable for elapsed-time intervals within the same JVM; never use `currentTimeMillis()` as a latency clock. Cleanup stays **outside** the timed region, and the 5-second timeout guards against hung flows. A 10 ms poll interval can skew measurements at the single-digit millisecond scale; for finer listener profiling, capture metrics right at the publish/commit boundaries with Micrometer or tracing and cross-check against the end-to-end timing.

## 9. Interpreting Measurements and Eliminating Noise

Suppose an *illustrative* report reads `samples=30, p50=28 ms, p95=65 ms`. That means only that across those 30 iterations in that specific environment, the median was ~28 ms and at least 95% of samples did not exceed the computed p95 value. It is **not** a guarantee that 95% of production requests will finish within 65 ms.

| Symptom | How to check and address |
| --- | --- |
| Event emitted, but no reservation row | Check transaction commit, whether listener is inside a bootstrapped module, `@EnableAsync`, and listener errors |
| `ReservationCreated` appears, yet query still returns 0 | Final event was emitted before commit; wait on database state as in section 7 |
| First sample unusually slow | Likely JVM warmup, connection opening, or context initialization; keep warmup and report separately |
| p95 fluctuates wildly | Reduce noisy co-scheduled CI jobs, pin resource limits, increase sample size in performance jobs |
| Later samples steadily increase in latency | Check uncleaned data, connection pool, executor backlog, and event publication registry |
| Test passes quickly, yet production is slow | Compare DB engines, I/O, event brokers, dataset sizes, and concurrency; minimal tests only baseline low load |

Never use `Thread.sleep(1000)` to “wait long enough”; it slows runs down without confirming target state. Never evaluate throughput using the sequential loop above: measuring events/second and backlog requires a dedicated load test with controlled concurrent producers, consumers, and publish rates.

## 10. CI Quality Gates and Completion Criteria

Layer verification gates in order: **architecture → event publication → flow completion → latency baseline**. You can add an independent module-boundary check:

```java
@Test
void verifies_module_boundaries() {
    ApplicationModules.of(ShopApplication.class).verify();
}
```

Here `ShopApplication` is the `@SpringBootApplication` class in the root package `demo.shop`; `ApplicationModules` comes from `org.springframework.modulith.core`. This gate catches invalid module dependencies before performance numbers can be trusted. Run functional tests on every pull request; enable `-Dflow.p95.max.ms=<baseline-value>` only on calibrated runners with an appropriate database. Store p50/p95, JVM version, DB, sample count, and revision to track trends; never impose an arbitrary millisecond cap across every developer machine.

A run meets acceptance criteria when: `PublishedEvents` confirms one `OrderPlaced`, `Scenario` observes the matching `ReservationCreated`, SQL finds one committed reservation, 30 timed iterations complete without timeout, and test data is cleaned up. Once stable, minimal-data measurements serve as an early signal for broken transaction configurations, listener wiring bugs, or latency regressions in Spring Modulith event flows.
