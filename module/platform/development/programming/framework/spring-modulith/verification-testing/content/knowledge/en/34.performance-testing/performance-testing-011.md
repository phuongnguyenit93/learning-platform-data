# Optimizing Tests While Preserving Required Evidence

A good Spring Modulith test suite must run fast enough to appear on every pull request while still retaining **evidence of module boundaries, published events, receiving module reactions, and committed data state**. Optimizing simply by dropping slow tests makes teams lose regression signals. Checking every detail at every tier makes suites resource-heavy and hard to debug.

This lesson belongs to the **Performance tests** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. The focus is cutting execution cost, fixture setup, and context initializations **according to evidence scope**, combining `ApplicationModules.verify()`, `@ApplicationModuleTest`, JUnit 5, and real databases where needed. The goal is not high-load benchmarking; here “performance” means the speed and stability of **the test suite itself**.

## 1. Defining “Optimization” Through Runtime and Omission Risk

Suppose a suite tests the `checkout → inventory` flow: `checkout` publishes `CheckoutPlaced`; `inventory` receives the event and records a reservation. You could boot the entire application with `@SpringBootTest` for every assertion, but that typically creates a wide context with many unnecessary beans and external dependencies.

Three questions must be answered **before deleting or merging any test**:

1. **If a module dependency reverses direction**, which test fails?
2. **If the producer skips an event or emits the wrong ID**, which test fails?
3. **If the consumer receives the event yet writes wrong data or rolls back**, which test fails?

An optimization is valuable when it cuts runtime or variance while all three questions still have repeatable answers. Measure `wall-clock duration`, application context bootstraps, setup queries, container creations, and timeout rates before and after changes; never claim “faster” without numbers from a comparable runner.

## 2. Building a Minimal Evidence Matrix

Each risk needs only one **primary proof point** at the lowest trustworthy tier; escalate to a broader test tier only when technical boundaries require it.

| Regression risk | Evidence to preserve | Cheapest suitable test/construct | When a broader tier is needed |
| --- | --- | --- | --- |
| Invalid cross-module dependency | `ApplicationModules.verify()` throws no error | Pure JUnit, no Spring startup | When verifying specific wiring or runtime behavior |
| Producer alters payload/emission count | `PublishedEvents` has one `CheckoutPlaced` with correlation ID | `@ApplicationModuleTest` on `checkout` | When serialization or a message broker is part of the contract |
| Consumer drops event | Outcome event exists for the matching ID | `@ApplicationModuleTest` on `inventory` with direct dependencies | When events cross an out-of-process broker |
| Listener writes wrong data or rolls back | DB holds one committed reservation | Module integration test + independent DB query | When SQL/transactions rely on the production engine |
| Broken HTTP/API adapter | Correct request/response, auth, mapping | Web slice or an API integration test | When the full chain across gateway, broker, and DB is required |

This matrix does not mean “each row requires its own class.” A single consumer test can verify both the outcome event and committed state. Still, **the two assertions have distinct purposes**: the event only shows the listener reached publication; the DB query proves post-commit persistence. Avoid multiple tests calling the exact same method and repeating the exact same `assertThat(...)`.

## 3. Selecting the Bootstrap Scope of `@ApplicationModuleTest`

Spring Modulith lets you scope the Spring context to the module under test. Example package layout:

```text
demo.store
├── StoreApplication.java
├── checkout
│   ├── CheckoutService.java
│   └── CheckoutPlaced.java
└── inventory
    ├── InventoryListener.java
    └── StockReserved.java
```

`checkout` is the event-publishing module. `inventory` depends on the public API `checkout.CheckoutPlaced`, so **the dependency direction** is `inventory → checkout`, not the reverse. Each `public` class in the example belongs in its own `.java` file.

| Mode | Scope | Applies to |
| --- | --- | --- |
| `STANDALONE` (default) | Module under test | Producers and internal business rules |
| `DIRECT_DEPENDENCIES` | Module and direct dependencies | Testing `inventory` listener needing `checkout`'s `CheckoutService` |
| `ALL_DEPENDENCIES` | Module and all transitive dependencies | When fixtures genuinely require a multi-hop dependency branch |

Declare both tests in their respective module packages:

```java
// package demo.store.checkout;
@ApplicationModuleTest
class CheckoutPublicationTest {
    // Needs only checkout and infrastructure used by this module.
}

// package demo.store.inventory;
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class ReservationFlowTest {
    // Needs inventory and its direct dependency checkout.
}
```

Import `ApplicationModuleTest` from `org.springframework.modulith.test`. Place each class in the proper module package and ensure datasource/transaction manager configurations are available. If a test only passes with `@SpringBootTest` because it accidentally used another module's internal bean, fix the dependency and boundary rather than widening the entire context to mask a design flaw.

## 4. Keeping One Fast Architecture Verification

`ApplicationModules` verifies package structure, dependency relationships, and declared module rules without starting a Spring application context. This gate should run on every change touching module code:

```java
package demo.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {

    @Test
    void dependenciesFollowModuleBoundaries() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

`StoreApplication` is the `@SpringBootApplication` class in `demo.store`. This test catches violations supported by Spring Modulith, such as accessing unexposed internal types or module dependency cycles. When the project uses `@ApplicationModule(allowedDependencies = ...)`, keep those declarations aligned with the architectural contract.

Never replace architecture verification with “the application boots”: an app can start cleanly even when module A accesses module B's internal layer illegally. Conversely, do not require the same `verify()` call to run inside dozens of Spring-context classes; one standalone JUnit test suffices to deliver that evidence in CI.

## 5. Creating Small Business Fixtures with Correlation IDs

The example uses simple tables so tests can query post-commit data (SQL compatible with PostgreSQL or H2 with `uuid` support):

```sql
create table checkouts (
    id uuid primary key,
    sku varchar(40) not null,
    quantity integer not null
);

create table reservations (
    checkout_id uuid primary key,
    sku varchar(40) not null,
    quantity integer not null
);
```

The event belongs to `checkout`'s public API:

```java
// package demo.store.checkout;
public record CheckoutPlaced(UUID checkoutId, String sku, int quantity) {}
```

The producer needs a real transaction so post-commit listeners fire:

```java
// package demo.store.checkout;
@Service
public class CheckoutService {
    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher publisher;

    public CheckoutService(JdbcTemplate jdbc, ApplicationEventPublisher publisher) {
        this.jdbc = jdbc;
        this.publisher = publisher;
    }

    @Transactional
    public void place(UUID id, String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        jdbc.update(
            "insert into checkouts (id, sku, quantity) values (?, ?, ?)",
            id, sku, quantity
        );
        publisher.publishEvent(new CheckoutPlaced(id, sku, quantity));
    }
}
```

In `inventory`, a listener records the reservation and emits an outcome event:

```java
// package demo.store.inventory;
public record StockReserved(UUID checkoutId) {}

@Component
public class InventoryListener {
    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher publisher;

    public InventoryListener(JdbcTemplate jdbc,
                             ApplicationEventPublisher publisher) {
        this.jdbc = jdbc;
        this.publisher = publisher;
    }

    @ApplicationModuleListener
    public void on(CheckoutPlaced event) {
        jdbc.update(
            "insert into reservations (checkout_id, sku, quantity)"
                + " values (?, ?, ?)",
            event.checkoutId(), event.sku(), event.quantity()
        );
        publisher.publishEvent(new StockReserved(event.checkoutId()));
    }
}
```

In real code, add the appropriate imports: `UUID`, `JdbcTemplate`, `ApplicationEventPublisher`, `@Service`, `@Component`, `@Transactional`, `@ApplicationModuleListener`, and `CheckoutPlaced` from `checkout`. `@ApplicationModuleListener` executes post-commit in its own transaction and supports asynchronous processing; the application must configure async execution appropriately. `StockReserved` is published **inside the listener body** and can reach observers before the reservation-writing transaction commits.

Each test fixture needs only one fresh `UUID`, one SKU, and `quantity = 1`, rather than loading the entire catalog. Add more rows only if business rules or foreign keys demand them. Fixture optimization means **eliminating unrelated overhead**, not disabling constraints, triggers, or transactions under test.

## 6. Using `PublishedEvents` to Preserve Event-Publication Evidence

Place the first test in `demo.store.checkout`. It does not need to boot `inventory` to prove the producer emits exactly **one event** for a new checkout:

```java
package demo.store.checkout;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class CheckoutPublicationTest {

    @Autowired CheckoutService checkout;

    @Test
    void emitsOneEventForCreatedCheckout(PublishedEvents events) {
        UUID id = UUID.randomUUID();

        checkout.place(id, "SKU-A", 1);

        assertThat(events.ofType(CheckoutPlaced.class)
            .matching(CheckoutPlaced::checkoutId, id))
            .hasSize(1);
    }
}
```

`PublishedEvents` verifies the **event-emission** contract, not consumer completion. The correlation ID keeps the test from matching events emitted by earlier runs or background tasks. If `CheckoutService` publishes duplicate events, the count differs from 1 and the test fails; if `publishEvent` is omitted, the count is 0.

Avoid adding repetitive tests asserting individual fields of the same event unless those fields belong to a public contract at risk of regression. If the payload must carry exact `sku`/`quantity` values, assert them inside this same test; never spin up another Spring context test just to verify a getter.

## 7. An Integration Test Proving Committed State

Place the second test in `demo.store.inventory`, which requires `checkout` as a direct dependency. `Scenario` awaits the matching outcome event; JDBC/Awaitility verifies **data readable by another transaction**:

```java
package demo.store.inventory;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import demo.store.checkout.CheckoutService;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class ReservationFlowTest {

    @Autowired CheckoutService checkout;
    @Autowired JdbcTemplate jdbc;

    @Test
    void writesOneReservationAfterEvent(Scenario scenario) {
        UUID id = UUID.randomUUID();

        scenario.stimulate(() -> checkout.place(id, "SKU-A", 1))
            .andWaitForEventOfType(StockReserved.class)
            .matching(StockReserved::checkoutId, id)
            .toArriveAndVerify(event ->
                assertThat(event.checkoutId()).isEqualTo(id));

        await().pollInterval(Duration.ofMillis(20))
            .atMost(Duration.ofSeconds(5))
            .untilAsserted(() -> {
                Integer count = jdbc.queryForObject(
                    "select count(*) from reservations "
                        + "where checkout_id = ? and sku = ? and quantity = ?",
                    Integer.class, id, "SKU-A", 1
                );
                assertThat(count).isEqualTo(1);
            });
    }
}
```

These two checks **do not overlap**: `Scenario` proves the listener reached `StockReserved` publication, whereas the post-commit query proves one row exists with the expected values. Never put `@Transactional` on the event-flow test: a wrapping test transaction may remain uncommitted when the `AFTER_COMMIT` listener needs to run. Never use `Thread.sleep(1000)`; polling state with a bounded timeout fails accurately if the consumer hangs or rolls back.

If the real application emits no outcome event, `Scenario` can wait on a **state change** instead, provided the final assertion checks committed data. Add a full-application integration test only when the flow also traverses HTTP, security filters, Kafka, or components excluded from the current module slice.

## 8. Optimizing Databases, Contexts, and Data Cleanup

These improvements generally trim suite duration without sacrificing evidence:

| High cost area | Appropriate improvement | What is preserved? |
| --- | --- | --- |
| Repeated Spring context bootstraps | Keep test configs uniform for Spring Test Context Cache reuse; avoid rampant `@DirtiesContext` | Same real beans and module boundaries |
| Heavy fixtures | Seed only required rows, unique `UUID` per run, post-test cleanup | Constraints and data needed by business branches |
| Starting a container per method | With Testcontainers, scope containers per class or job when isolation allows | Identical engine/SQL semantics when under test |
| Running H2 for PostgreSQL-specific SQL | Use PostgreSQL Testcontainers for critical SQL/transaction tests | Production database contract |
| Fixed sleep waits | Use `Scenario`/Awaitility waiting on explicit conditions | Proof the event or state occurred |
| Wide context per service | Use `@ApplicationModuleTest` or plain JUnit for Spring-free rules | Real runtime dependencies at verified boundaries |

Never claim H2 validates PostgreSQL-specific behavior (isolation, locks, types, SQL dialects). Illustrative PostgreSQL Testcontainers configuration for **integration tests needing the real engine** using Spring Boot's `@ServiceConnection`:

```java
@Testcontainers
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class ReservationPostgresIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // Tests rely on the datasource wired by Boot to this container.
}
```

This configuration requires `spring-boot-testcontainers`, Testcontainers PostgreSQL, and JUnit Jupiter. Within a project, choose **one container lifecycle policy** suited to the pipeline and avoid arbitrary property/profile differences across classes that break context-cache reuse.

Keep data state clean between tests; with async event handling, never rely on rolling back the JUnit thread's transaction to clean up rows committed on the listener thread. Use unique IDs and clean up after the listener completes, or isolate tests into dedicated databases/schemas.

## 9. Tiering Quality Gates by Cost and Measuring Optimization Impact

A sensible pipeline has two tiers of evidence:

```mermaid
flowchart TD
    A["Pull request"] --> B["Architecture JUnit: ApplicationModules.verify()"]
    B --> C["Module tests: PublishedEvents + Scenario/state"]
    C --> D{"Required evidence met?"}
    D -->|No| E["Fail gate and capture logs/assertions"]
    D -->|Yes| F["Allow review/merge"]
    F --> G["Broader / scheduled integration job as needed"]
    G --> H["Real DB, broker, concurrency, trend reports"]
```

Illustrative command if the project uses Gradle and all three tests belong to the `test` task:

```bash
./gradlew test --tests '*ModuleBoundaryTest' \
  --tests '*CheckoutPublicationTest' \
  --tests '*ReservationFlowTest'
```

On Windows PowerShell, write the command on one line if not using Bash. If the project splits integration tests into an `integrationTest` task, configure CI to run the actual tasks used; the example above **does not create** a task automatically. Pull requests must retain the architecture gate and core outcomes; broader jobs run when transactions, SQL, or event infrastructure change—or on a schedule if very expensive.

Record per-class duration, context creations, container startups, timeouts, and intermittent failures for the same revision. Compare across identical runner/JVM/database environments, prioritizing speed and stability of **full-suite** duration percentiles. Never slash timeouts to absurdly low values just to “make tests faster”: that turns CI scheduling jitter into false failures.

## 10. Post-Optimization Verification Checklist

After streamlining the suite, review changes against this table:

| Practical check | Pass criterion | Intentional breakage to verify assertions |
| --- | --- | --- |
| Module boundaries | `ApplicationModules.verify()` passes | Add an illegal internal-module import; gate must fail |
| Event producer | One `CheckoutPlaced` with fresh ID | Remove `publishEvent`; producer test must fail |
| Event consumer | `StockReserved` matches correlation ID | Disable listener; consumer test must time out/fail |
| Committed state | One reservation matching SKU, quantity, ID | Remove `jdbc.update` or force rollback; query must fail |
| Fixtures | Unique ID per test, order-independent | Repeat/reorder tests; results remain identical |
| Module bootstrap | Expand scope only for real dependencies | Try a narrower mode; test must fail clearly if real beans are missing |
| Database | Right engine when testing vendor SQL/transactions | Never treat H2 passes as PostgreSQL proof |
| CI operations | Logs, reports, and failure evidence are traceable | Intentionally break an assertion; verify report shows ID and condition |

When testing “intentional breakage,” do so in a temporary edit and **revert** before committing; this audits assertion quality, not a request to introduce bugs. If two tests fail for the exact same reason while verifying the exact same invariant, consider merging them. If they fail for **two different contracts**, keep both even if that costs a little extra runtime.

Expected outcome of this lesson: a test suite leaner in context count, fixtures, and waits, while preserving independent evidence of **valid architecture, accurate event publication, and committed business state**. Mark optimization complete only once all three forms of evidence still run inside CI quality gates and suite timings have been re-measured.
