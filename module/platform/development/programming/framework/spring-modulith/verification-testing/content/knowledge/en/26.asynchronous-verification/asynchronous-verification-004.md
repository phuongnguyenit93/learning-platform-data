# Choosing Timeouts for the Test Environment

> **Chapter:** Async verification  
> **Curriculum:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Scope:** Choosing timeouts for asynchronous verification across Spring Modulith application modules; practicing `@ApplicationModuleTest`, post-commit event checks, databases, integration tests, architecture checks, and CI quality gates.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **condition-wait timeout**, **HTTP timeout**, **transaction/database timeout**, **JUnit timeout**, **Testcontainers timeout**, and **CI job timeout**.
2. Define the measurement start and end points: from request submission, from producer transaction commit, or from the start of Awaitility.
3. Choose justified timeouts based on **risk**, **environment**, **measured latency**, and **retry policy**, instead of copying a single number across all tests.
4. Use `await().atMost(...).pollInterval(...).untilAsserted(...)` to wait for after-commit listener side effects.
5. Separate **Spring context/container startup time** from **event processing time**.
6. Distinguish **observation timeouts** from terminal `FAILED` outcomes and properly handle non-occurrence checks.
7. Design CI quality gates that preserve sound evidence across modules, events, JPA, HTTP, and reliability without inflating execution time needlessly.

**Principle:** There is no single “best value” for timeouts across all systems. Too short causes flaky tests; too long delays defect detection and can hide performance regressions. A number is useful only when tied to **the contract under verification and actually measured timing**.

## 2. Timeout Is an Observation Budget, Not a Business Guarantee

Example application: `orders` creates an order and publishes `OrderPlaced`; the `fulfillment` module creates a task after commit.

~~~java
UUID orderId = orders.place("CUS-101");

await()
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() ->
                assertThat(fulfillment.hasTask(orderId)).isTrue());
~~~

This test only proves:

> “After `orders.place(...)` returns, the task for this order was observed within at most 10 seconds **in this specific test environment**.”

It does **not prove** that production meets an SLO of “99.9% of tasks finish under 10 seconds”, nor does it verify event persistence across restarts, exactly-once delivery, or that an external carrier finished its work.

| Concept | Question answered | Example |
| --- | --- | --- |
| **Completion criterion** | What must be true to count as done? | Task committed, query returns READY |
| **Test deadline** | How long at most to wait for that condition? | Awaitility atMost 10 seconds |
| **Business SLA/SLO** | What speed must hold under defined load/config? | p99 under a product threshold |
| **Timeout failure** | Test did not see condition before deadline | Assertion timeout |
| **Business terminal failure** | Server decided workflow cannot proceed | State FAILED |

**Timeout does not equal FAILED.** The workflow might finish right after the test deadline expires. Conversely, if the server already returned terminal `FAILED`, the test should stop early rather than waiting the full 10 seconds to learn what is already known.

## 3. Which Slice of Time Are You Measuring?

An integration test spans multiple phases:

~~~mermaid
flowchart LR
    A["Gradle / JUnit"] --> B["Spring TestContext"]
    B --> C["DB / container / migration"]
    C --> D["Call producer T1"]
    D --> E["Publish + commit"]
    E --> F["Executor / listener T2"]
    F --> G["Consumer commit"]
    G --> H["Query / assertion"]
~~~

Different intervals carry different meanings.

| Measurement start | Measurement end | Metric measured |
| --- | --- | --- |
| Running `./gradlew test` | Build finishes | Total Gradle/JVM/test wall-clock time |
| Initializing test context | Context ready | Spring bootstrap and related infrastructure |
| Beginning `orders.place(...)` | Consumer READY | Entire flow from Java call to outcome |
| After `orders.place(...)` returns | Consumer READY | Downstream wait after producer |
| After event recorded in registry | Publication completed | Registry-measured delivery latency |
| Listener starts | Side effect committed | Consumer processing time |
| Before HTTP POST | Status endpoint READY | Full HTTP journey experienced by client |

**Common mistake:** Placing `await().atMost(10s)` **after** `orders.place(...)` does not bound the producer's execution time. A producer taking 8 seconds and polling taking 9 seconds could still pass even though the overall flow took 17 seconds.

Always document the **clock start point** in test names, docs, or measurement reports before debating whether “a 10-second timeout is enough”.

## 4. Map of Timeout Types

| Layer | Scope | Illustrative tool | When misconfigured |
| --- | --- | --- | --- |
| Awaitility | Total wait for oracle | `atMost(Duration)` | Flaky or late error reporting |
| Poll interval | Gap between queries | `pollInterval(Duration)` | Excessive polling load or slow response |
| HTTP connect | Time to open a connection | HTTP client config | Request fails on slow network |
| HTTP read | Wait for response per request | HTTP client config | Single poll hangs or times out |
| Database query | SQL execution/wait time | JDBC, JPA, driver | Cannot read state even though consumer wrote it |
| Transaction | Processing limit for one tx | Spring transaction manager | Consumer rolls back before commit |
| Container readiness | DB/broker startup time | Testcontainers wait strategy | Test context fails to start |
| JUnit method | Limit on test body execution | `@Timeout` | Can interrupt before Awaitility |
| CI job | Limit for entire job/suite | CI platform | Loses entire report if job is killed |

**Raising the Awaitility timeout does not make containers start faster**, does not fix DB schema errors, and does not resolve infinitely blocked HTTP calls. Always pinpoint the actual layer timing out.

### Budgets Should Normally Follow a Hierarchy

~~~text
Timeout of a single HTTP GET or DB query
        < Overall Awaitility deadline
        < Outer JUnit method timeout
        < CI job limit sufficient for full suite and setup
~~~

This is a **design guideline**, not a strict inequality for every case. If each individual query takes 8 seconds while Awaitility only has 10 seconds, there is almost no budget left for retries; re-examine verification goals and query configuration.

## 5. Choosing Deadlines by Environment: Conditional Reference Table

The ranges below are **illustrative starting points for measurement**, not Spring Modulith defaults or performance guarantees.

| Test type / environment | Real infra required | Initial trial deadline | Trial poll interval | Notes |
| --- | --- | --- | --- | --- |
| Synchronous Java unit | No Spring | No Awaitility needed | N/A | Assert return/exception immediately |
| Async unit task with controlled executor | Internal thread/future | 1–5 seconds | 20–100 ms | Prefer latches/futures for exact checkpoints |
| Producer `@ApplicationModuleTest` + `PublishedEvents` | Producer module | Usually no consumer wait | N/A | Event publish differs from consumer completion |
| Cross-module integration H2 | Spring, T1/T2, H2 | 5–10 seconds | 50–200 ms | Match correlation ID |
| Cross-module PostgreSQL Testcontainers | Production-like DB | 5–15 seconds **post-startup** | 100–250 ms | Readiness has separate budget |
| HTTP E2E local server | `RANDOM_PORT`, HTTP | 10–20 seconds | 100–500 ms | Each HTTP call has its own timeout |
| Registry retry/resubmit | Persistent storage, policy | Per configured backoff | Match retry cadence | Do not guess default retries |
| External sandbox | Network/provider | Per provider contract | Respect backoff/rate limit | Classify transient vs. terminal errors |

Never apply a rigid rule like **“CI must wait twice as long as local”**. A multi-CPU CI runner can outperform a laptop; a constrained local machine can be slower than CI. Timeouts must follow measurements *of the specific environment and workflow*.

### What Makes Environments Differ?

- CPU/RAM, JVM forks, test parallelism, listener thread pools.
- Spring TestContext cache hits/misses, number of application modules/beans, and auto-configuration.
- JPA metadata, Flyway/Liquibase migrations, and connection pools.
- Cached vs. pulled container images, Docker networking, disk I/O.
- Database isolation, locking, native SQL, and replica lag.
- Brokers, registries, retry backoff, network hiccups, and provider rate limits.

When a test times out on CI, step one is **finding the root cause**, not raising the wait time.

## 6. How Do Local, CI, Testcontainers, and Staging Differ?

### Local Developer

Local machines may have warm JVMs and databases after a few runs, yet are affected by IDEs, Docker, and co-located apps. Separate **cold runs** from **warm runs**; do not compare a cold start with a warm cache hit and blame Awaitility for the difference.

### CI Pull Request

CI is affected by runner scheduling, memory limits, concurrent jobs, Docker services, and filesystems. When a test flakes, inspect executor queues and consumer logs before assuming the timeout was too short.

### Testcontainers

Image pulls, starting PostgreSQL/Kafka, waiting for readiness, and running migrations can cost more time than the event consumer itself. These are usually **setup costs** and belong under startup/container/job budgets, not crammed inside `await().atMost(...)` measuring the business task.

### Staging / Provider Sandbox

When tests call external services, DNS/TLS, rate limits, maintenance windows, and APIs returning `202 Accepted` for unfinished work come into play. Retries/backoff must follow the contract without tight-loop polling or ignoring all HTTP errors.

### Performance / Load Environments

Here thresholds may reflect a **product-approved SLO**. A functional test allowing up to 15 seconds cannot prove production p99 is under 1 second. Those are two separate verifications.

## 7. Choosing Timeouts Based on Real Latency Distributions

Practical workflow:

1. **Define the claim.** E.g., “after T1 commits, the task becomes readable”.
2. **Define clock start.** After `orders.place(...)` returns, or before calling the service?
3. **Measure repeatedly** in a representative environment with enough samples to observe tail latency.
4. **Separate startup from test method.** Do not treat Gradle task duration as event latency.
5. **Record p50, p95, p99 when sample size permits**, plus max, failures, timeout rate, and CI conditions.
6. **Investigate outliers.** Do they stem from executor queues, DB pools, GC, retries, networking, or bugs?
7. **Add justified headroom**, without exceeding SLOs if the test itself is a performance gate.
8. **Monitor after changes** to detect regressions hidden by wide deadlines.

### Hypothetical Numbers Example

Suppose 300 runs are measured on a relatively stable CI configuration:

| Metric | Illustrative value |
| --- | --- |
| Sample count | 300 |
| p50 | 180 ms |
| p95 | 550 ms |
| p99 | 1,250 ms |
| Slowest observed run | 1,700 ms |
| Current timeout | 2 seconds |

You might consider 3–5 seconds for a **functional test** to add headroom based on these numbers. However, if the business requires 99% under 1 second, relaxing the test to 5 seconds **does not make the system meet that requirement**.

**Do not compute p99 from five samples.** Tail percentiles are highly sensitive to sample size; report sample count, context, and variance. A heuristic like “p99 plus 20%” is just a heuristic, not a universal standard.

## 8. Spring Modulith Events: Key Sources of Latency

With `@ApplicationModuleListener`, a listener is typically invoked **after commit**, runs **asynchronously**, and uses its own transaction per compatible Spring Modulith configuration.

~~~mermaid
sequenceDiagram
    participant T as Test
    participant O as orders
    participant D1 as Orders DB
    participant E as Events
    participant L as fulfillment listener
    participant D2 as Fulfillment DB

    T->>O: place(customerId)
    O->>D1: INSERT in T1
    O->>E: publish OrderPlaced
    O->>D1: COMMIT T1
    O-->>T: orderId
    Note over T,L: Awaitility starts when called here
    E-->>L: Dispatch AFTER_COMMIT
    L->>D2: INSERT task in T2
    L->>D2: COMMIT T2
    T->>D2: Query task by orderId
    D2-->>T: READY
~~~

The wait time from producer return to visible task includes:

- Dispatching onto the thread pool.
- Executor queueing if workers are busy.
- Transaction T2 and database access.
- Post-commit query/visibility.
- Retries/backoff if the test intentionally triggers failures.

**Never use `PublishedEvents` to measure consumer completion.** That collection observes the publisher and does not verify consumer commit.

### Different Starting Point, Different Meaning

~~~text
A: before orders.place()
B: orders.place() returns after T1
C: task READY becomes readable

A ---- producer/commit ---- B ---- consumer/wait ---- C
          A -> C: total workflow elapsed
                                B -> C: post-producer wait
~~~

If the test targets total elapsed time from when the client starts the request, do not measure only `B → C`.

## 9. Code Example: Two Application Modules

Illustrative structure:

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderCommands.java              # Public API
│   ├── OrderPlaced.java                # Public event
│   └── internal/
│       ├── OrderApplicationService.java
│       └── persistence/
│           ├── OrderEntity.java
│           └── OrderRepository.java
└── fulfillment/
    ├── FulfillmentQueries.java         # Public API
    ├── PreparationState.java
    └── internal/
        ├── OrderPlacedListener.java
        ├── FulfillmentQueryService.java
        └── persistence/
            ├── FulfillmentTask.java
            └── FulfillmentTaskRepository.java
~~~

Under Spring Modulith's default model, `orders` and `fulfillment` are application modules. `OrderPlaced` in `orders`'s root package is part of the default API, whereas classes under `internal` must not be imported by other modules.

**Example completion criterion:** Task preparation finishes when `fulfillment` has committed the task and `FulfillmentQueries.statusFor(orderId)` returns `READY`. This is not a claim that the parcel was delivered to the customer.

## 10. Producer: Creating Orders and Publishing Events Inside a Transaction

### 10.1. Application Entry Point

**`src/main/java/com/example/shop/ShopApplication.java`**

~~~java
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
~~~

`@EnableAsync` allows Spring to use the configured async executor. Production requires checking queue capacity, rejected executions, and exception handling; this annotation alone does not provide durable queues or retry guarantees.

### 10.2. API and Event

**`src/main/java/com/example/shop/orders/OrderCommands.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderCommands {
    UUID place(String customerId);
}
~~~

**`src/main/java/com/example/shop/orders/OrderPlaced.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
~~~

Use immutable records carrying required IDs; do not put JPA entities or internal repositories into public events.

### 10.3. JPA Entity and Repository

**`src/main/java/com/example/shop/orders/internal/persistence/OrderEntity.java`**

~~~java
package com.example.shop.orders.internal.persistence;

import java.util.UUID;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer_orders")
public class OrderEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(nullable = false)
    private String customerId;

    protected OrderEntity() {}

    public OrderEntity(String customerId) {
        this.customerId = customerId;
    }

    public UUID getId() {
        return id;
    }
}
~~~

**`src/main/java/com/example/shop/orders/internal/persistence/OrderRepository.java`**

~~~java
package com.example.shop.orders.internal.persistence;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {}
~~~

This illustrative code uses Java 17+ and JPA supporting `GenerationType.UUID`. Swap the ID strategy to match other database engines/versions.

### 10.4. Application Service Publishing the Event

**`src/main/java/com/example/shop/orders/internal/OrderApplicationService.java`**

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.orders.OrderCommands;
import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.internal.persistence.OrderEntity;
import com.example.shop.orders.internal.persistence.OrderRepository;

@Service
class OrderApplicationService implements OrderCommands {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher publisher) {
        this.orders = orders;
        this.publisher = publisher;
    }

    @Override
    @Transactional
    public UUID place(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Invalid customerId");
        }

        var entity = orders.save(new OrderEntity(customerId));
        UUID id = entity.getId();

        publisher.publishEvent(new OrderPlaced(id));
        return id;
    }
}
~~~

`publishEvent` occurs **inside T1**. When invoked via the Spring transaction proxy with no outer transaction, `place(...)` finishes after T1 commits. The consumer listener may still not have started yet.

## 11. Consumer: Oracle Owned by the Data-Owning Module

### 11.1. Public Query API

**`src/main/java/com/example/shop/fulfillment/PreparationState.java`**

~~~java
package com.example.shop.fulfillment;

public enum PreparationState {
    NOT_OBSERVED,
    READY
}
~~~

**`src/main/java/com/example/shop/fulfillment/FulfillmentQueries.java`**

~~~java
package com.example.shop.fulfillment;

import java.util.UUID;

public interface FulfillmentQueries {
    PreparationState statusFor(UUID orderId);
}
~~~

`NOT_OBSERVED` deliberately means only “task not yet seen”; it cannot distinguish pending, failed, lost event, or non-existent order ID.

### 11.2. Entity and Repository of fulfillment

**`src/main/java/com/example/shop/fulfillment/internal/persistence/FulfillmentTask.java`**

~~~java
package com.example.shop.fulfillment.internal.persistence;

import java.util.UUID;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "fulfillment_tasks")
public class FulfillmentTask {

    @Id
    private UUID orderId;

    protected FulfillmentTask() {}

    public FulfillmentTask(UUID orderId) {
        this.orderId = orderId;
    }
}
~~~

**`src/main/java/com/example/shop/fulfillment/internal/persistence/FulfillmentTaskRepository.java`**

~~~java
package com.example.shop.fulfillment.internal.persistence;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface FulfillmentTaskRepository
        extends JpaRepository<FulfillmentTask, UUID> {}
~~~

### 11.3. After-Commit Listener

**`src/main/java/com/example/shop/fulfillment/internal/OrderPlacedListener.java`**

~~~java
package com.example.shop.fulfillment.internal;

import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

import com.example.shop.orders.OrderPlaced;
import com.example.shop.fulfillment.internal.persistence.FulfillmentTask;
import com.example.shop.fulfillment.internal.persistence.FulfillmentTaskRepository;

@Component
class OrderPlacedListener {

    private final FulfillmentTaskRepository tasks;

    OrderPlacedListener(FulfillmentTaskRepository tasks) {
        this.tasks = tasks;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        if (!tasks.existsById(event.orderId())) {
            tasks.save(new FulfillmentTask(event.orderId()));
        }
    }
}
~~~

The handler above illustrates the happy path only. Two duplicate events processed concurrently can both pass `existsById` and cause a unique constraint violation. That is an idempotency risk requiring dedicated tests; raising timeouts will not fix it.

### 11.4. Query Service Observing Post-Commit State

**`src/main/java/com/example/shop/fulfillment/internal/FulfillmentQueryService.java`**

~~~java
package com.example.shop.fulfillment.internal;

import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.fulfillment.FulfillmentQueries;
import com.example.shop.fulfillment.PreparationState;
import com.example.shop.fulfillment.internal.persistence.FulfillmentTaskRepository;

@Service
class FulfillmentQueryService implements FulfillmentQueries {

    private final FulfillmentTaskRepository tasks;

    FulfillmentQueryService(FulfillmentTaskRepository tasks) {
        this.tasks = tasks;
    }

    @Override
    @Transactional(readOnly = true)
    public PreparationState statusFor(UUID orderId) {
        return tasks.existsById(orderId)
                ? PreparationState.READY
                : PreparationState.NOT_OBSERVED;
    }
}
~~~

Tests read via `FulfillmentQueries`, without importing another module's `fulfillment.internal` repository. Each poll via the Spring bean opens a fresh read transaction and can observe the committed task.

## 12. Producer Tests Do Not Need to Wait for the Consumer

The claim **“the producer emits the right event”** should be tested independently, quickly, and within scope:

**`src/test/java/com/example/shop/orders/OrderPublicationTest.java`**

~~~java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.TestPropertySource;

@ApplicationModuleTest
@TestPropertySource(properties = {
        "spring.datasource.url=jdbc:h2:mem:orders-pub;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.jpa.hibernate.ddl-auto=create-drop"
})
class OrderPublicationTest {

    @Autowired
    OrderCommands orders;

    @Test
    void publishes_order_id(PublishedEvents events) {
        var id = orders.place("CUS-PUB");

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(id));
    }

    @Test
    void rejects_invalid_input_without_event(
            PublishedEvents events) {

        assertThatThrownBy(() -> orders.place(" "))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }
}
~~~

`PublishedEvents` observes **published** events; it does not prove the consumer ran. `anySatisfy` proves **at least one matching event**, not exactly one. Therefore, **do not add Awaitility waiting for tasks** to a test that only checks the producer contract.

When cardinality must be protected, add an event-count assertion using the API appropriate for your Spring Modulith version.

## 13. Integration Test with Scenario-Configurable Deadlines

Consumer tests require both modules, a real database, and real transactions. To tune test budgets without modifying production services, an example reads a JVM system property:

~~~java
private static Duration awaitBudget() {
    long milliseconds =
            Long.getLong("verification.await.ms", 10_000L);

    if (milliseconds <= 0) {
        throw new IllegalArgumentException(
                "verification.await.ms must be positive");
    }

    return Duration.ofMillis(milliseconds);
}
~~~

**`src/test/java/com/example/shop/OrderFulfillmentIntegrationTest.java`**

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.TestPropertySource;

import com.example.shop.orders.OrderCommands;
import com.example.shop.fulfillment.FulfillmentQueries;
import com.example.shop.fulfillment.PreparationState;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
@TestPropertySource(properties = {
        "spring.datasource.url=jdbc:h2:mem:fulfillment-async;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.jpa.hibernate.ddl-auto=create-drop"
})
class OrderFulfillmentIntegrationTest {

    @Autowired
    OrderCommands orders;

    @Autowired
    FulfillmentQueries fulfillment;

    private static Duration awaitBudget() {
        long millis = Long.getLong("verification.await.ms", 10_000L);
        return Duration.ofMillis(millis);
    }

    @Test
    void task_appears_after_consumer_commit() {
        UUID orderId = orders.place(
                "CUS-" + UUID.randomUUID());

        await()
                .atMost(awaitBudget())
                .pollInterval(Duration.ofMillis(100))
                .untilAsserted(() ->
                        assertThat(fulfillment.statusFor(orderId))
                                .isEqualTo(PreparationState.READY));
    }
}
~~~

The `Long.getLong` call above reads a **JVM system property**, not an environment variable. To supply values from CI, pass the property to the test JVM via your build tool. Validate positive budgets as shown in the earlier helper in real code.

### What Is Proven

- Producer was invoked via a Spring bean and its transaction was processed for real.
- Consumer listener was bootstrapped and had the opportunity to run after T1 committed.
- The task for the exact `orderId` became readable after T2 committed.
- Timeout bounds only **the polling phase after `place(...)`**.

### What Is Not Proven

- Total elapsed time from `place(...)` start to READY staying within budget.
- Event durability across restarts or external brokers.
- Exactly-once delivery.
- Production SLO under load.

### Why Not Put @Transactional on the Test?

If the test is wrapped in an outer transaction managed by Spring Test, `place(...)` can join that transaction and the framework rolls it back at test end. `AFTER_COMMIT` listeners may not fire. For after-commit consumer testing, **the producer service must commit for real**, and test fixtures/cleanup must be designed separately.

## 14. Configuring per Environment Without Fragmenting Contexts

### 14.1. JVM Property Used Only for Waiting

Illustrative Gradle Kotlin DSL:

~~~kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    val awaitMs = providers.gradleProperty("asyncAwaitMs")
            .orElse("10000")

    systemProperty("verification.await.ms", awaitMs.get())
}
~~~

Can be invoked with:

~~~bash
./gradlew test -PasyncAwaitMs=12000
~~~

Use a different number only when backed by CI timing data; never set “CI = 2 × local” blindly.

**Advantage:** Adjusts test budgets without altering Spring bean configuration.  
**Caution:** Calling `System.setProperty` inside individual test methods is unsafe under parallel execution. Configure it at the launcher/build level, record the value in reports, and prevent tests from mutating global properties.

### 14.2. Spring Test Properties / Profiles

You can define separately:

~~~yaml
# application-test.yml, configuration example
verification:
  await:
    timeout: PT10S
    interval: PT0.1S
~~~

~~~yaml
# application-ci.yml, values are illustrative only
verification:
  await:
    timeout: PT15S
    interval: PT0.2S
~~~

If tests bind Spring `Duration` properties, ensure appropriate binding/conversion; keep **test** wait properties separate from **production business logic** timeouts.

**Caution:** Different `@ActiveProfiles` and `@TestPropertySource` combinations produce distinct **Spring TestContext cache keys**, causing repeated cold context startups. Never create a dedicated profile per test just to tweak polling by 100 ms.

| Configuration method | When suitable | Risks to watch |
| --- | --- | --- |
| Constant in test | Small suite, stable environment | Harder to vary |
| JVM system property | Test-only await budget | Global mutable state if mutated in tests |
| Spring test profile | Budget tied to a suite context | Context fragmentation if configs diverge |
| Explicit per-test | Reliability scenarios with distinct retry/backoff | Many magic numbers |
| CI runner configuration | Distinguishing job/infra groups | Must not hide regressions behind overly wide thresholds |

## 15. Measuring the Entire Workflow: Subtracting Producer Time

To assert **“from calling place to READY in at most 12 seconds”**, start the clock **before** calling the producer.

~~~java
@Test
void finishes_within_total_workflow_budget() {
    Duration totalBudget = Duration.ofSeconds(12);

    long startedNanos = System.nanoTime();
    UUID orderId = orders.place(
            "CUS-TOTAL-" + UUID.randomUUID());

    Duration alreadySpent = Duration.ofNanos(
            System.nanoTime() - startedNanos);

    Duration remaining = totalBudget.minus(alreadySpent);

    assertThat(remaining)
            .as("Producer exhausted total workflow budget")
            .isGreaterThan(Duration.ZERO);

    await()
            .atMost(remaining)
            .pollInterval(Duration.ofMillis(100))
            .untilAsserted(() ->
                    assertThat(fulfillment.statusFor(orderId))
                            .isEqualTo(PreparationState.READY));
}
~~~

`System.nanoTime()` is suitable for measuring elapsed time (immune to wall-clock adjustments). If the producer already consumed the entire budget, the test fails before polling; **it does not grant another full 12 seconds** to the consumer.

This remains a functional integration test, not an automatic production p99 benchmark. To measure HTTP latency, start the clock before the HTTP POST.

## 16. Retry / Backoff: The Deadline Must Accommodate a Valid Recovery Path

Suppose a test intentionally triggers a transient failure:

~~~text
T0:       attempt 1 -> fails
T0 + 1s:  attempt 2 -> fails
T0 + 4s:  attempt 3 -> succeeds and commits
~~~

Setting `atMost(2s)` will fail **before** a valid policy retry even runs. The test must know the retry schedule when its goal is proving recovery.

### Budgeting Around the Real Mechanism

~~~text
Retry observation budget
  ≈ total possible backoff in the scenario
    + duration of attempts
    + database/network/visibility margin
~~~

This is only a decomposition model; actual values depend on jitter, parallelism, retry caps, and infrastructure.

| Claim | How to choose timeout |
| --- | --- |
| Happy path without errors | Measured normal latency + margin |
| Retry once then succeed | Enough time for failure + backoff + success |
| Max retries then terminal FAILED | Enough for termination policy, yet fail fast on FAILED |
| Publication survives restart | Separate startup/recovery and time-to-READY |
| Latency SLO under load | Product threshold, never relaxed to hide regressions |

Spring Modulith includes an Event Publication Registry and adapters; **do not assume** every `@ApplicationModuleListener` automatically retries forever. Tests must align with the configured dependencies, adapter, version, and resubmission policy.

## 17. Terminal Failure Must Stop Early; Timeout Means UNKNOWN

A complete workflow often has explicit states:

~~~java
public enum WorkflowState {
    ACCEPTED,
    PROCESSING,
    RETRY_WAIT,
    READY,
    FAILED
}
~~~

This is an **illustrative extended model**, not built into the `PreparationState` code above. If the server recorded terminal `FAILED`, the test should stop and report the reason rather than waiting until the deadline.

~~~text
state = query(workflowId)

READY                     -> success
FAILED                    -> fail immediately, display reason
ACCEPTED/PROCESSING/
RETRY_WAIT                -> keep polling within deadline
Non-terminal at deadline  -> timeout/unknown
~~~

With Awaitility, use fail-fast / exception handling supported by your current version. **Do not ignore all HTTP/database exceptions**, since HTTP 401, schema mismatches, or JSON deserialization failures are not normal pending states.

| Signal | Interpretation |
| --- | --- |
| READY | Completion criterion met |
| FAILED | Terminal business failure |
| PROCESSING | Can continue polling |
| HTTP 429/503 per policy | Can back off and retry |
| HTTP 401/403 | Access error; stop and diagnose |
| HTTP 404 for missing ID | Must not poll forever |
| Awaitility timeout | Terminal state not observed within deadline |

## 18. Negative Assertions Cannot Use the Same Success-Waiting Rule

If you expect **no task** after a producer rollback, the following test is weak:

~~~java
await()
        .atMost(Duration.ofSeconds(5))
        .until(() -> fulfillment.statusFor(orderId)
                == PreparationState.NOT_OBSERVED);
~~~

The condition can be true on the very first poll before the listener runs, letting the test pass even if an erroneous async task creates the row afterward.

### Better Negative Testing Strategy

1. Confirm T1 rolled back via producer database state.
2. Confirm the listener uses the `AFTER_COMMIT` phase with no out-of-transaction fallback.
3. If needed, control executor/transaction synchronization to know relevant tasks passed the decision point.
4. If the contract is “must not appear within X time”, observe that the condition **holds throughout a finite window** and state that bound explicitly.
5. Never conclude “never” merely because you waited an arbitrary duration.

Modern Awaitility provides `during(Duration)` when a condition must remain true continuously over a window:

~~~java
await()
        .during(Duration.ofMillis(500))
        .atMost(Duration.ofSeconds(2))
        .until(() -> fulfillment.statusFor(orderId)
                == PreparationState.NOT_OBSERVED);
~~~

This test **only proves absence during the observation window**; it does not prove all listeners finished or that the event will never be processed.

### Using CountDownLatch When Checkpoints Must Be Controlled

For races/ordering, a test fixture can use `CountDownLatch` to record that a listener entered a gateway and block before writing to the database. The test confirms the listener started while state is not yet READY; only after release does Awaitility wait for READY. Always release in `finally` to avoid deadlocking the executor.

This yields far stronger evidence than guessing `Thread.sleep(300)` means the listener “must have entered”.

## 19. PostgreSQL Testcontainers: Setup Timeout Differs from Processing Timeout

When verifying PostgreSQL transactions/constraints instead of H2, you can use:

~~~java
package com.example.shop;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class FulfillmentPostgresIntegrationTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    // Inject OrderCommands and FulfillmentQueries;
    // use the same READY oracle, with budget measured after startup.
}
~~~

This is a configuration skeleton with no test method yet. It requires Spring Boot Testcontainers, Testcontainers Jupiter/PostgreSQL, a JDBC driver, and a container runtime. `@ServiceConnection` is available from Spring Boot 3.1+; use a compatible version.

### Costs to Measure Separately

- Image pull, container start, readiness.
- Spring context and datasource bootstrap.
- Flyway/Liquibase migrations if used in production.
- Producer T1, listener T2, and read visibility.
- Cleanup and container shutdown.

**Do not increase `atMost` to mask containers failing to start or schema migration errors.** Those are setup failures and should be reported separately.

### Context Cache Differs from Container Lifecycle

Spring's TestContext cache reuses application contexts by configuration within the same test JVM. Testcontainers manages container lifecycles by annotation/pattern. They **do not automatically guarantee identical lifecycles**.

If a context is cached while the previous test class's container stopped, the datasource can point at a dead container. Raising timeouts cannot fix that; design consistent container reuse/lifecycle management.

## 20. Database Polling Must Be Able to See Committed Data

A test can time out even when the task exists if reads keep seeing an old snapshot.

**Do not** wrap an entire after-commit integration test in a default rollback transaction:

~~~java
@Transactional
@Test
void wrong_test_transaction_boundary() {
    UUID id = orders.place("CUS-TX");
    // Producer may join the test transaction;
    // AFTER_COMMIT listener never triggers due to rollback.
}
~~~

Other issues to watch:

- Isolation levels keeping an old snapshot across polls.
- JPA persistence context caching unrefreshed entities.
- Queries hitting a lagging read replica.
- Connection pool starvation during parallel test execution.
- Querying the wrong UUID or wrong DB instance.

**Polling only repeats the observation.** If every observation reads the same stale snapshot, raising the deadline from 5 to 50 seconds will not make it succeed. Use short read transactions, public query APIs, isolated test data, and verify isolation settings.

## 21. HTTP Polling: Bounding Each Request and the Entire Workflow

For HTTP E2E, there are at least two timeouts:

- Overall deadline from the order-creation request until `READY`.
- Connect/read timeout for each status HTTP GET.

If each GET can hang for 30 seconds while the Awaitility budget is 10 seconds, expecting Awaitility to abort the blocking network call cleanly at second 10 is unsafe. Configure **dedicated HTTP client timeouts**, as well as status classification policies.

### E2E Skeleton Example

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderHttpPollingTest {

    @Autowired
    TestRestTemplate http;

    @Test
    void client_observes_ready() {
        var accepted = http.postForEntity(
                "/api/orders",
                Map.of("customerId", "CUS-" + UUID.randomUUID()),
                JsonNode.class);

        assertThat(accepted.getStatusCode())
                .isEqualTo(HttpStatus.ACCEPTED);
        assertThat(accepted.getBody()).isNotNull();

        String id = accepted.getBody().path("orderId").asText();

        await()
                .atMost(Duration.ofSeconds(15))
                .pollInterval(Duration.ofMillis(200))
                .untilAsserted(() -> {
                    var state = http.getForEntity(
                            "/api/fulfillments/{id}/preparation",
                            JsonNode.class, id);

                    assertThat(state.getStatusCode())
                            .isEqualTo(HttpStatus.OK);
                    assertThat(state.getBody()).isNotNull();
                    assertThat(state.getBody()
                            .path("state").asText())
                            .isEqualTo("READY");
                });
    }
}
~~~

This snippet assumes the application **already implements the corresponding REST controllers**, JSON contract, and test datasource; the `orders`/`fulfillment` source earlier did not define those two endpoints yet. Configure HTTP client connect/read timeouts when building real integration tests.

Do not ignore HTTP 500 or 401 as a “still waiting” state unless the contract explicitly permits it. If the API returns `Retry-After`, consider honoring it per policy instead of polling aggressively.

## 22. JUnit Method and CI Job Timeouts: Outer Guards

A test can have layered budgets:

~~~text
Container startup:      per Testcontainers
Spring context:         context setup / startup
Producer + Awaitility:  at most 12 seconds per claim
JUnit method timeout:   e.g., 25 seconds
CI job limit:           sufficient for entire suite and setup
~~~

JUnit 5 example:

~~~java
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

@Test
@Timeout(value = 25, unit = TimeUnit.SECONDS)
void verifies_completion() {
    // Test body uses Awaitility atMost lower than 25 seconds.
}
~~~

**Never place `@Timeout(5s)` around a test using `await().atMost(12s)`** and expect Awaitility to have time to report its error. The outer guard can interrupt first.

`@Timeout` guards the test method scope per JUnit rules, not context startup management or the whole CI job. Thread interruption does not guarantee every blocking network/DB call cancels immediately, so lower-layer timeouts are still required.

## 23. Timeouts in CI: Need Both Functional Gates and Latency Signals

If before a change a task routinely reached READY in 300–600 ms, and after a change it takes 6–8 seconds, an `atMost(10s)` test still passes. Yet that may be a **severe performance regression**.

Track simultaneously:

| Metric | Issue detected |
| --- | --- |
| time-to-READY p50/p95/p99 | Consumer latency and tail |
| Timeout rate by environment | Flakiness and real faults |
| Executor queue depth | Listeners backing up |
| Connection-pool wait time | Database contention |
| Container readiness time | Infrastructure startup |
| Retry attempts/pending publications | Event reliability |
| Spring TestContext cache hit/miss | Duplicate context startups |
| Full CI wall-clock | Pull request feedback cost |

You can split two gates:

**Functional correctness gate:** Final side effect is accurate within a deadline tight enough to catch failures.

**Latency regression / SLO gate:** Latency distribution in a standardized environment and workload meets approved thresholds.

Do not turn a functional test into a p99 benchmark merely by looping samples a few times in one JVM. Proper environments/loads and sufficient sample sizes are needed.

## 24. Troubleshooting Timeouts by Layer

| Symptom | Possible cause | Investigation path |
| --- | --- | --- |
| `PublishedEvents` has event, Awaitility times out | Listener not registered or errored | Check context, listener, and logs |
| `@Transactional` test always waits until deadline | T1 rolled back; no AFTER_COMMIT | Let producer commit for real |
| Test fails before running body | Container/context/migration | Measure startup, do not tweak Awaitility |
| Task committed yet query misses it | Stale snapshot, wrong UUID, replica lag | Check read transaction/DB |
| CI slower than local | CPU/memory/executor contention | Measure latency distribution and queues |
| Test passes but always takes many seconds | Uses `Thread.sleep` or huge poll delay | Wait on condition with deadline |
| Deadline shorter than retry backoff | Conflicting policies | Calculate real retry schedule |
| Terminal FAILED still waits to timeout | Missing fail-fast | Read state and stop early |
| HTTP GET hangs past total budget | Missing per-request timeout | Configure HTTP client |
| Negative test passes immediately | `until(!condition)` | Fix negative assertion strategy |
| Unique key triggers continuous retries | Non-idempotent handler | Concurrency/replay tests |
| Raised timeout yet still fails | Logic bug, DB schema, wrong event | Diagnose rather than extending wait |
| E2E green yet module architecture red | Importing internal implementation | Keep `ApplicationModules.verify()` |

**Investigation workflow:** Pinpoint timeout milestone → confirm producer commit → event published → listener started → T2 committed → query matches ID → retry/registry → environment resources. Only afterward decide if the deadline needs adjustment.

## 25. Keeping Spring Modulith Architecture in CI Quality Gates

The `fulfillment` module may use the public event:

~~~java
import com.example.shop.orders.OrderPlaced;
~~~

But must not freely import `orders`'s internal repositories or entities:

~~~java
import com.example.shop.orders.internal.persistence.OrderEntity;
~~~

An independent architectural test:

**`src/test/java/com/example/shop/ModuleArchitectureTest.java`**

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void module_boundaries_remain_valid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` checks module API boundaries, dependency cycles, and declared dependency constraints. It does **not** wait for events; consumer integration tests likewise **cannot** replace architecture verification.

~~~mermaid
flowchart LR
    PR["Pull request"] --> UNIT["Unit + slice"]
    UNIT --> ARCH["ApplicationModules.verify()"]
    ARCH --> PUB["Publisher module tests"]
    PUB --> CONS["Consumer after-commit"]
    CONS --> REL["Retry / registry / DB"]
    REL --> E2E["Critical HTTP E2E"]
    E2E --> G{"Required gates green?"}
    G -- "Yes" --> M["Merge / release"]
    G -- "No" --> F["Fix defects"]
~~~

Do not drop Testcontainers when a claim needs PostgreSQL isolation; do not replace consumer integration with a mock event publisher just because it is faster. **Choose good timeouts to protect evidence, not to discard evidence.**

### Template for Reviewing a Timeout Decision

~~~text
Test: OrderFulfillmentIntegrationTest
Claim: Fulfillment task READY after producer commit
Start clock: After orders.place(...) returns
Oracle: statusFor(orderId) == READY
Environment: CI runner, PostgreSQL Testcontainers
Measured samples: [...]
p50 / p95 / p99: [...]
Chosen timeout: [...] and rationale
Poll interval: [...]
Retry/backoff assumptions: [...]
Outer JUnit timeout: [...]
CI job limit: [...]
Negative control: Remove listener => test fails
Not proven: Durable restart, production SLO
~~~

Documenting assumptions helps reviews catch PRs that bump a timeout from 5 to 60 seconds just to turn a test green without data or architectural justification.

## 26. Practice Exercises

### Exercise A — Analyze Two Environments

Suppose local has p50 = 150 ms, p95 = 430 ms, p99 = 950 ms; CI has p50 = 250 ms, p95 = 800 ms, p99 = 1,900 ms across 500 measurements. Choose an initial timeout with margin for each environment and explain why you should neither use p99 as a hard deadline nor pick 60 seconds arbitrarily.

### Exercise B — Separate Startup from Completion

Measure container startup, Spring context startup, producer T1, and time-to-READY separately. Create a comparison table between H2 and PostgreSQL Testcontainers. Do not fold image pull time into the Awaitility deadline when the claim being proven is consumer latency.

### Exercise C — Two Different Budgets

Write test 1 with `atMost(10s)` after `place(...)`; write test 2 with a 10-second total budget starting **before** `place(...)`. Simulate a slow producer and explain why test 1 can pass while test 2 fails.

### Exercise D — Retry Backoff

Assume an exercise-specific policy: retry after 1 and 3 seconds, where each attempt may take 500 ms. Design an appropriate timeout and add a terminal `FAILED` case that exits early. Do not claim this is Spring Modulith's default retry schedule.

### Exercise E — Testing Publisher and Listener Faults

Temporarily remove `publishEvent` and verify `OrderPublicationTest` fails. Restore it, then remove `@ApplicationModuleListener` and verify the producer test can still pass while consumer integration times out. Diagnose via logs rather than simply raising the budget.

### Exercise F — Negative Test After Rollback

Use `TransactionTemplate` to create T1, publish, and roll back. Prove producer data did not commit and design a check that the after-commit listener does not create unintended side effects. Explain why `await().until(!hasTask(id))` can pass falsely.

### Exercise G — Layered HTTP Timeouts

Create an HTTP polling flow with a 15-second overall limit, a 2-second per-GET read timeout, and a sensible poll interval. Define distinct handling policies for 401/403, 404, 429, 500, and READY. Avoid ignoring all errors and waiting for one shared timeout.

### Exercise H — CI Quality Gate

Move consumer integration to PostgreSQL Testcontainers, keep `ApplicationModules.verify()`, and add a duplicate-delivery reliability test. Measure which tests dominate startup and which are consumer-bound; adjust only the corresponding timeout layer.

### Self-Assessment Questions

1. Why does `atMost(10s)` after `place(...)` not bound the duration of `place(...)`?
2. How do a container timeout and a `READY`-task wait timeout differ?
3. Why are just a few runs insufficient to estimate a trustworthy p99?
4. When do functional tests and latency/SLO tests need different thresholds?
5. Why should you not wrap a 12-second Awaitility wait in `@Timeout(5s)`?
6. Why must HTTP read timeouts be defined separately?
7. Should a terminal `FAILED` state wait until the deadline expires?
8. Does `until(!hasTask(id))` prove “a task will never exist”?
9. When must retry backoff be included in the budget?
10. Why are architecture tests still necessary even when event integration tests pass?

## 27. Checklist Before Finalizing a Timeout

- [ ] Claim and completion criterion are clearly defined.
- [ ] Measurement start and end points are documented.
- [ ] JVM/context/container startup is separated from consumer latency.
- [ ] Latency metrics or retry policy justify the number.
- [ ] Timeout matches the measured environment, not just a generic “CI” label.
- [ ] Poll interval neither overloads the target nor drags tests out needlessly.
- [ ] Assertions verify the exact `orderId` and real business state.
- [ ] Awaitility, HTTP/DB, transaction, JUnit, and job timeouts are managed at their proper layers.
- [ ] Terminal `FAILED` stops early; timeout is not mislabeled as business `FAILED`.
- [ ] Negative assertions do not pass immediately on a negated condition.
- [ ] After-commit tests are not rolled back by an outer test transaction.
- [ ] Duplicates/retries/recovery are tested when part of the contract.
- [ ] Production-like database is used when isolation/constraints are a risk.
- [ ] TestContext cache and Testcontainers lifecycles are controlled.
- [ ] Negative controls verify producer/consumer tests fail when target behavior is removed.
- [ ] `ApplicationModules.verify()` guards dependencies/packages in CI.
- [ ] Adjusting timeouts never masks latency regressions or drops coverage.

## 28. Key Takeaways

**Choosing timeouts for the test environment** means determining **which behavior's latency**, in **which environment**, backed by **which evidence and data**. An Awaitility timeout is a budget for awaiting a condition, not a substitute for HTTP, transaction, container startup, JUnit, or CI job timeouts. Waiting from producer return to `READY` differs from total elapsed time starting at the client's initial request.

In Spring Modulith, use `@ApplicationModuleTest` + `PublishedEvents` for producer contracts; integration tests + `@ApplicationModuleListener` + Awaitility for post-commit side effects; and add reliability tests when retries, duplicates, or restarts matter. Keep `ApplicationModules.verify()` in CI quality gates to prevent illegal dependencies. **Well-chosen timeouts catch regressions promptly without sacrificing boundaries or asynchronous flow evidence.**
