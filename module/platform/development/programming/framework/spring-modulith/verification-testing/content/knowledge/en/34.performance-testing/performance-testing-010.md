# Detecting Resource Leaks in Tests

A Spring Modulith test can pass yet leave behind open connections, threads, file handles, or temporary data after finishing. Across an entire suite, accumulated resources gradually slow down subsequent tests, exhaust connection pools, hang event waits, or trigger intermittent CI failures. Conversely, certain resources—such as **idle connections in a pool** and **intentionally cached Spring application contexts**—are not leaks.

This lesson belongs to the **Performance tests** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` learning track. The goal is detecting unreleased resources when running `@ApplicationModuleTest`, particularly in transactional event flows and async tasks, while maintaining module boundary verification with `ApplicationModules` and integrating stable checks into CI.

## 1. Distinguishing Test Resource Leaks from Application Resource Leaks

Classify resource ownership properly before writing assertions:

| Category | Examples | Who is responsible for releasing? | What to verify |
| --- | --- | --- | --- |
| Test-created resources | `ExecutorService`, sockets, streams, temp directories | The test, JUnit extension, or fixture | Closed in `@AfterEach`, `@AfterAll`, or `try-with-resources` |
| Application resources | JDBC connections borrowed from HikariCP, event-processing tasks | Application/framework lifecycle management | Once the flow finishes, connections return and queues drain |
| Shared infrastructure | Spring test `ApplicationContext`, pools holding idle connections | Spring Test and containers on context close | Counts stabilize per cache/pool policy without unbounded growth |
| Accumulated data | Test rows, unprocessed events, outbox records | Fixture cleanup or completion/retry mechanisms | No leftover records from prior runs pollute new tests |

A **leak** is a resource that is no longer needed yet remains held or lacks proper lifecycle release. Do not diagnose a leak merely because the live thread count is non-zero, HikariCP retains idle connections, or heap size has not dropped immediately after one GC cycle.

In event-flow testing, the end state must satisfy both **business criteria** and **quiescence**: listeners have finished, temporary resources have been returned, and pending tasks do not linger outside expected policy.

## 2. Selecting Measurement Signals Before Running Multiple Iterations

These quantitative signals help pinpoint accumulation sources:

| Signal source | Metric | How to read it accurately |
| --- | --- | --- |
| `HikariPoolMXBean` | `getActiveConnections()` | Currently borrowed connections; staying positive long after tasks finish suggests a leak |
| `HikariPoolMXBean` | `getIdleConnections()` | Connections returned to the pool awaiting reuse; **not a leak** |
| `HikariPoolMXBean` | `getThreadsAwaitingConnection()` | Threads waiting to borrow a connection; sustained growth signals contention |
| `ThreadPoolTaskExecutor` | `getActiveCount()` and queue size | Running or queued tasks; ensure you inspect the exact executor running the event |
| Event publication registry | Publications not yet marked completed | Could indicate listener errors or retries; cross-check record age and retry policy |
| JVM / OS | Thread count, open file descriptors, post-GC heap | Trend-diagnostic signals; noisy if turned into rigid thresholds |

Measurement principle: **warmup → capture idle baseline → run multiple identical iterations → await quiescence → re-measure**. Running a single operation rarely exposes leaks that accumulate per execution. For shared resources, compare only under identical load states and test lifecycles.

## 3. Setting Up a Reproducible Spring Modulith Scenario

The example application under root package `demo.shop` has two modules:

- `billing`: records an invoice and publishes `InvoiceIssued(UUID invoiceId)`.
- `ledger`: receives `InvoiceIssued` via `@ApplicationModuleListener` and writes a ledger entry.

`ledger` depends on `billing`'s event API. `billing` does not call `ledger`'s internal repositories or services, enabling verification of the architectural boundary direction `ledger → billing`.

```mermaid
flowchart LR
    A["Test: issue(invoiceId)"] --> B["billing: InvoiceIssued"]
    B --> C["ledger: event listener"]
    C --> D[("ledger_entries")]
    C --> E["JDBC connection returned"]
    C --> F["Task executor finishes"]
    D --> G["Test verifies ledger entry"]
    E --> H["Test verifies pool quiescent"]
    F --> H
```

Minimal test schema compatible with PostgreSQL or H2 with `uuid` support:

```sql
create table invoices (
    id uuid primary key
);

create table ledger_entries (
    invoice_id uuid primary key,
    description varchar(80) not null
);
```

Use a real datasource in integration tests; if you need numbers close to deployment, match the database engine and pool settings of CI/production. When looping, generate a unique `UUID` per invoice. Do not put `@Transactional` at the test class or method level: an uncommitted test transaction can block after-commit listeners and skew measurements.

## 4. Implementing Producer and Listener That Release Connections Properly

Each `public` type below belongs in its own matching `.java` file. `billing`'s event API:

```java
// demo/shop/billing/InvoiceIssued.java
package demo.shop.billing;

import java.util.UUID;

public record InvoiceIssued(UUID invoiceId) {}
```

The producer publishes the event inside a transaction and commits before the `@ApplicationModuleListener` processes it:

```java
// demo/shop/billing/InvoiceService.java
package demo.shop.billing;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InvoiceService {
    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher publisher;

    public InvoiceService(JdbcTemplate jdbc, ApplicationEventPublisher publisher) {
        this.jdbc = jdbc;
        this.publisher = publisher;
    }

    @Transactional
    public void issue(UUID id) {
        jdbc.update("insert into invoices (id) values (?)", id);
        publisher.publishEvent(new InvoiceIssued(id));
    }
}
```

The consumer uses `JdbcTemplate` to acquire and release connections under the Spring-managed transaction:

```java
// demo/shop/ledger/LedgerProjector.java
package demo.shop.ledger;

import demo.shop.billing.InvoiceIssued;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class LedgerProjector {
    private final JdbcTemplate jdbc;

    public LedgerProjector(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @ApplicationModuleListener
    public void on(InvoiceIssued event) {
        jdbc.update(
            "insert into ledger_entries (invoice_id, description) values (?, ?)",
            event.invoiceId(), "Issued invoice"
        );
    }
}
```

`@ApplicationModuleListener` combines after-commit execution, asynchrony, and a separate transaction in Spring Modulith; the application must have appropriate async execution configured, such as `@EnableAsync` with a managed executor. Waiting for the committed ledger row only proves **functional correctness**. You still need resource assertions to catch connections that another code path might forget to close.

## 5. Test Detecting Connections Not Returned to HikariCP

Assume Spring Boot uses **HikariCP** as the real datasource and test dependencies include JUnit 5, AssertJ, Awaitility, and Spring Modulith Test. Place the test in `demo.shop.ledger` so `@ApplicationModuleTest` boots `ledger` along with its direct dependency `billing`.

```java
// demo/shop/ledger/LedgerResourceLeakTest.java
package demo.shop.ledger;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariPoolMXBean;
import demo.shop.billing.InvoiceService;
import java.time.Duration;
import java.util.Objects;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class LedgerResourceLeakTest {

    @Autowired InvoiceService invoices;
    @Autowired JdbcTemplate jdbc;
    @Autowired HikariDataSource hikari;

    @Test
    void returnsConnectionsAfterRepeatedEventFlows() {
        // Initialize the datasource before accessing the MXBean.
        assertThat(jdbc.queryForObject("select 1", Integer.class)).isEqualTo(1);
        HikariPoolMXBean pool =
            Objects.requireNonNull(hikari.getHikariPoolMXBean());

        // Start only from an idle state in an isolated test environment.
        await().atMost(Duration.ofSeconds(5))
            .untilAsserted(() ->
                assertThat(pool.getActiveConnections()).isZero());

        for (int i = 0; i < 30; i++) {
            UUID id = UUID.randomUUID();
            invoices.issue(id);

            // Independent query sees data once the listener commits.
            await().pollInterval(Duration.ofMillis(20))
                .atMost(Duration.ofSeconds(5))
                .untilAsserted(() ->
                    assertThat(ledgerCount(id)).isEqualTo(1));
        }

        // Work is finished yet connections remain borrowed => test fails.
        await().pollInterval(Duration.ofMillis(20))
            .atMost(Duration.ofSeconds(5))
            .untilAsserted(() -> {
                assertThat(pool.getActiveConnections()).isZero();
                assertThat(pool.getThreadsAwaitingConnection()).isZero();
            });

        // Verify pool limits/config; do not demand total == 0.
        assertThat(pool.getTotalConnections())
            .isLessThanOrEqualTo(hikari.getMaximumPoolSize());
    }

    private int ledgerCount(UUID id) {
        return jdbc.queryForObject(
            "select count(*) from ledger_entries where invoice_id = ?",
            Integer.class, id
        );
    }
}
```

The test triggers and observes **30 consecutive event flows** without needing high concurrency; the goal is catching connections retained across iterations. `JdbcTemplate` inside the check also borrows a connection, returning it before `ledgerCount()` exits. Thus, the final assertion runs *after* the query completes.

**Limitation:** asserting `active = 0` fits an isolated test database with no concurrent health checks or background jobs sharing the pool. If the application continuously performs valid DB work, pick a different quiescence point or track resources tagged by owner/correlation ID. Data from the 30 iterations should be cleaned afterward via fixture cleanup or a dedicated test database destroyed when the class ends.

## 6. Catching Leaks Caused by Test Code Opening JDBC Connections Directly

A common culprit is a test writing a “quick verification query” and forgetting to close resources:

```java
// Wrong: each call can leave a borrowed connection open.
Connection connection = hikari.getConnection();
PreparedStatement statement =
    connection.prepareStatement("select count(*) from ledger_entries");
ResultSet rows = statement.executeQuery();
// Missing close() for ResultSet, PreparedStatement, and Connection.
```

When using raw JDBC, close every resource even if an assertion throws:

```java
try (Connection connection = hikari.getConnection();
     PreparedStatement statement =
         connection.prepareStatement("select count(*) from ledger_entries");
     ResultSet rows = statement.executeQuery()) {

    assertThat(rows.next()).isTrue();
    assertThat(rows.getInt(1)).isGreaterThanOrEqualTo(0);
}
```

Standard imports are `java.sql.Connection`, `PreparedStatement`, and `ResultSet`. This suits independent JDBC reads in tests; inside `@Transactional` services or listeners, prefer `JdbcTemplate` or Spring-managed data APIs so connections bind cleanly to transactions.

When suspecting a connection leak, try running the test **without publishing events** while repeating the probe function itself. If active connections still climb, the bug likely resides in test code. If they only climb when the listener runs, focus on exception paths, manual JDBC calls, and non-transactional APIs inside the consumer.

## 7. Checking the Event Flow Executor and Threads

`@ApplicationModuleListener` can use an executor for async processing. After events finish processing, **the exact executor's** queue and active task count must return to a valid idle state:

```java
// Inside the test class, when the application actually uses bean "taskExecutor".
@Autowired
@Qualifier("taskExecutor")
ThreadPoolTaskExecutor taskExecutor;

@Test
void eventExecutorEventuallyBecomesIdle() {
    UUID id = UUID.randomUUID();
    invoices.issue(id);

    await().atMost(Duration.ofSeconds(5))
        .untilAsserted(() -> assertThat(ledgerCount(id)).isEqualTo(1));

    await().atMost(Duration.ofSeconds(5))
        .untilAsserted(() -> {
            assertThat(taskExecutor.getActiveCount()).isZero();
            assertThat(taskExecutor.getThreadPoolExecutor().getQueue())
                .isEmpty();
        });
}
```

This additional check goes in the same test class from section 5; import `org.springframework.beans.factory.annotation.Qualifier` and `org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor`. Apply this only after confirming the listener's `@Async` actually routes to `taskExecutor`: an application may configure a different bean name or executor routing. An empty queue and zero active tasks **do not prove** there are no thread leaks in custom tasks spawned outside that executor.

**Idle threads inside a pool are not leaks.** Never demand `getPoolSize() == 0` after each test when the executor is a shared Spring bean. Instead, track pool/queue sizes across runs, ensure the pool does not grow past configured bounds, and verify shutdown when the owning context actually closes.

## 8. Closing Resources Owned by JUnit Tests

JUnit invokes `@AfterEach` even when test assertions fail, making it the right place to close an executor created by **the test itself**. Standalone example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class TestOwnedExecutorLifecycleTest {
    private ExecutorService worker;

    @BeforeEach
    void createWorker() {
        worker = Executors.newFixedThreadPool(2);
    }

    @Test
    void executesWork() throws Exception {
        assertThat(worker.submit(() -> 42).get()).isEqualTo(42);
    }

    @AfterEach
    void closeWorker() throws InterruptedException {
        worker.shutdown();
        if (!worker.awaitTermination(3, TimeUnit.SECONDS)) {
            worker.shutdownNow();
            assertThat(worker.awaitTermination(3, TimeUnit.SECONDS)).isTrue();
        }
    }
}
```

Never call `shutdown()` on a Spring-managed `ThreadPoolTaskExecutor` inside `@AfterEach`: subsequent tests may reuse the same application context and need that executor alive. Ownership rules apply equally to other resources:

- Self-opened files/streams: use `try-with-resources`; JUnit-managed temporary directories: use `@TempDir`.
- Testcontainers: use `@Testcontainers` / `@Container` lifecycles or a shared container with a clear policy; avoid calling `new` and `start()` per test without `stop()`.
- Test-created servers, sockets, or subscriptions: close them in teardown, and verify background callbacks/tasks genuinely stop before the test exits.

Never use `@DirtiesContext` as a default “fix” for resource leaks: it closes and reloads the context, potentially masking resource-retention bugs while slowing down the suite. Use it only when a test intentionally alters Spring context state beyond safe reuse.

## 9. Distinguishing Leaks from Backlogs, Caches, and Measurement Noise

In Spring Modulith, the event publication registry may retain **incomplete** records when listeners fail or await retry. Such records do not equal a connection leak, yet an ever-growing incomplete count after load stops signals something to investigate. Inspect publication age, target listener, correlation ID, latest error, and retry policy; exact APIs or table schemas depend on your event publication repository configuration and version.

Read signals in combination instead of jumping to conclusions from one metric:

| Observation after the flow completes | Diagnostic direction |
| --- | --- |
| Active connections climb 0 → 1 → 2 across iterations and never drop | Look for directly borrowed connections missing `close()`, or exception paths skipping cleanup |
| Active = 0, idle/total stay at a few connections | Pool retains connections for reuse; normal steady state |
| High active connections, rising awaiting threads, listener timeouts | Pool exhaustion, slow queries/DB locks, or leaked connections; inspect stack traces and slow queries |
| Executor queue grows even while DB is idle | Producer outpaces consumer, wedged tasks, or overly tight concurrency settings |
| Event publication remains incomplete while executor is idle | Listener failed, retry hasn't fired, or registry wasn't marked completed |
| Thread count rises during test run then plateaus | Likely JVM/framework warmup; treat as a leak only if it grows unboundedly or survives owner shutdown |

To cut false alarms, run warmup iterations, measure without competing DB/executor tests, and keep HikariCP, JVM, container, and iteration counts uniform across builds. When measuring heap, examine trends **post-GC across multiple cycles**, since heavy object allocation in tests does not automatically indicate a memory leak.

## 10. CI Quality Gates and Completion Criteria

Wire resource checks into the module's verification chain:

1. **Architecture:** `ApplicationModules.of(ShopApplication.class).verify()` (where `ShopApplication` is the `@SpringBootApplication` class in `demo.shop`) to catch reverse dependencies or module boundary violations.
2. **Functionality:** `@ApplicationModuleTest` must create the expected ledger entry after `InvoiceIssued`; timeouts waiting on events or state count as functional failures.
3. **Resources:** after multiple iterations with background work drained, active connections and connection-awaiting threads must return to 0 in an isolated test environment; the executor queue must be empty when checking the active event executor.
4. **Test lifecycle:** fixtures close resources they own, and test data plus Testcontainers are cleaned up per policy; tests remain order-independent.
5. **Performance tracking:** record duration, peak active/awaiting connections, queue depth, timeout counts, and iteration counts; compare trends instead of enforcing arbitrary millisecond thresholds on noisy CI runners.

Standalone architecture gate example:

```java
import demo.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {
    @Test
    void hasValidDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

On pull requests, prefer short tests verifying resources return cleanly within their lifecycles; schedule higher-iteration runs and trend analysis in stable CI jobs. Whenever a resource assertion fails, log **correlation ID, flow state, metrics at failure time, and relevant thread dumps/stack traces** to identify the owner rather than simply bumping timeouts.

This exercise is complete when tests drive the event flow properly, detect abnormal connection or task retention, distinguish idle pooled connections from leaks, and prove JUnit-owned resources close even when assertions fail. Together, these form a practical defense against performance regressions and lifecycle bugs in Spring Modulith applications.
