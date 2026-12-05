# Running a Testcontainers Test Suite and Load Benchmarking by Access Pattern

## 1. Practice Objectives

**Spring Data Cassandra** provides entity mapping, repositories, `CassandraTemplate`, and CQL queries to access Apache Cassandra. Yet a passing `repository.save()` test does not prove the table design fits the query or that the system performs well under load. Cassandra is designed around **access patterns**, partition keys, clustering keys, consistency, paging, and distributed cluster behavior.

This exercise requires completing two groups of tasks:

1. **Integration testing:** use **Testcontainers** to start real Cassandra, create the schema, verify Spring Data mapping, test key-based lookups, and verify properly ordered pagination.
2. **Controlled load measurement:** prepare representative data, run distinct query profiles, measure throughput, error rates, and P50/P95/P99 latency, and explain the differences.

**Deliverables:** functional test code, data-seeding and load-measurement code, a report documenting experimental conditions, real metric tables, and analysis grounded in access patterns. Examples use Java 17+, Spring Boot 3.x, Spring Data Cassandra, Java Driver 4.x, and standard Testcontainers 1.x APIs. If your project uses Testcontainers 2.x, adapt dependency coordinates and imports accordingly.

> Testcontainers with **a single Cassandra node** is great for testing correctness, query shapes, and measurement methodology. Throughput or consistency figures obtained here **must not be treated as production capacity of a multi-replica cluster**.

## 2. Problem Statement: Two Tables Serving Three Access Patterns

Suppose an order management service must support:

| Code | Access Pattern | Data Retrieval | Technical Requirement |
|---|---|---|---|
| **AP1** | Look up one order by ID | `WHERE order_id = ?` | Locate exactly one partition by ID. |
| **AP2** | List a customer's newest orders within a day | `WHERE customer_id = ? AND order_day = ?` | Partition by customer/day, sorted descending by time. |
| **AP3** | Many requests concentrated on one customer/day | Same CQL as AP2 | Measure hot-partition behavior, not just uniform distribution. |

Create the CQL schema:

```sql
CREATE KEYSPACE IF NOT EXISTS practice_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

-- AP1: lookup by order_id.
CREATE TABLE IF NOT EXISTS practice_lab.order_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    status text,
    created_at timestamp,
    amount_cents bigint
);

-- AP2/AP3: fetch newest orders in a day bucket.
CREATE TABLE IF NOT EXISTS practice_lab.order_by_customer_day (
    customer_id uuid,
    order_day date,
    created_at timestamp,
    order_id uuid,
    status text,
    amount_cents bigint,
    PRIMARY KEY ((customer_id, order_day), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
```

In `order_by_customer_day`, `(customer_id, order_day)` is a **composite partition key**, and `(created_at, order_id)` is the clustering key. Descending `created_at` reads the newest orders first. `order_id` distinguishes orders sharing the same timestamp.

**Design trade-off:** a customer placing hundreds of thousands of orders in one day can still form a wide or hot partition. Switching to hourly buckets or adding shards shrinks partition size, though the application must read more buckets/shards to assemble history. Load testing supplies data for that decision.

Writing a new order normally updates **both tables**. Cassandra does not provide a general atomic transaction across two tables spanning multiple partitions. Real applications need stable order IDs, safe retries, missing-write reconciliation, and clear write ordering. This exercise focuses on testing read query paths and load benchmarking reads.

## 3. Preparing the Environment

You need JDK 17+, a running Docker Engine/Desktop, Gradle/Maven, JUnit Jupiter, and Spring Boot Test. Containerized Cassandra consumes significant memory and takes a while to boot; CI environments need adequate CPU, RAM, and startup timeouts.

Example Gradle dependencies (Groovy DSL) for Testcontainers 1.x, with versions managed by your project BOM/dependency management:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:cassandra'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

With Testcontainers 2.x, artifacts/modules and packages may differ. Never force incompatible Java Driver versions into the dependency tree managed by Spring Data Cassandra.

Illustrative Java files learners create inside their own project:

```text
src/main/java/.../PracticeApplication.java
src/main/java/.../OrderById.java
src/main/java/.../OrderByIdRepository.java
src/test/java/.../CassandraPracticeIntegrationTest.java
```

All paths here are lab implementation guides, **not instructions to alter the repository hosting this documentation**.

## 4. Starting Cassandra and Creating the Schema Before the Spring Context

When Spring Data is configured with `keyspace-name=practice_lab` before the keyspace exists, creating `CqlSession` can fail. Here, the container starts and the schema is created **before the Spring context begins connecting**. `@DynamicPropertySource` passes the container's random host/port to the application.

Example header for `CassandraPracticeIntegrationTest.java`:

```java
import java.time.Duration;

import com.datastax.oss.driver.api.core.CqlSession;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.CassandraContainer;

@SpringBootTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class CassandraPracticeIntegrationTest {

    static final CassandraContainer<?> cassandra =
        new CassandraContainer<>("cassandra:4.1")
            .withStartupTimeout(Duration.ofMinutes(5));

    static {
        cassandra.start();

        try (CqlSession bootstrap = CqlSession.builder()
                .addContactPoint(cassandra.getContactPoint())
                .withLocalDatacenter(cassandra.getLocalDatacenter())
                .build()) {

            bootstrap.execute("""
                CREATE KEYSPACE IF NOT EXISTS practice_lab
                WITH replication = {
                    'class': 'SimpleStrategy', 'replication_factor': 1
                }
                """);

            bootstrap.execute("""
                CREATE TABLE IF NOT EXISTS practice_lab.order_by_id (
                    order_id uuid PRIMARY KEY,
                    customer_id uuid,
                    status text,
                    created_at timestamp,
                    amount_cents bigint
                )
                """);

            bootstrap.execute("""
                CREATE TABLE IF NOT EXISTS
                    practice_lab.order_by_customer_day (
                    customer_id uuid,
                    order_day date,
                    created_at timestamp,
                    order_id uuid,
                    status text,
                    amount_cents bigint,
                    PRIMARY KEY ((customer_id, order_day),
                                 created_at, order_id)
                ) WITH CLUSTERING ORDER BY
                    (created_at DESC, order_id DESC)
                """);
        } catch (Exception e) {
            cassandra.stop();
            throw new ExceptionInInitializerError(e);
        }
    }

    @DynamicPropertySource
    static void cassandraProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.cassandra.contact-points",
            cassandra::getHost);
        registry.add("spring.cassandra.port",
            () -> cassandra.getMappedPort(9042));
        registry.add("spring.cassandra.local-datacenter",
            cassandra::getLocalDatacenter);
        registry.add("spring.cassandra.keyspace-name",
            () -> "practice_lab");
        registry.add("spring.cassandra.schema-action",
            () -> "NONE");
    }

    @Autowired CqlSession session;
    @Autowired CassandraTemplate template;
    @Autowired OrderByIdRepository repository;

    @BeforeEach
    void cleanData() {
        session.execute("TRUNCATE practice_lab.order_by_id");
        session.execute(
            "TRUNCATE practice_lab.order_by_customer_day");
    }

    @AfterAll
    static void stopContainer() {
        cassandra.stop();
    }

    // @Test methods below are added to this class.
}
```

This example uses **manual container lifecycle management** to make startup and keyspace creation order explicit. Other projects may use `@Testcontainers`/`@Container`, `@ServiceConnection`, or init scripts depending on framework versions. Either way, the schema must exist before repositories touch it.

Important notes:

- `SimpleStrategy` with replication factor 1 is strictly for a single-node lab. Multi-replica consistency tests require a dedicated cluster design.
- `getHost()` and `getMappedPort(9042)` handle Docker port mapping. Never hardcode `localhost:9042`.
- `TRUNCATE` works for isolating sequential tests inside one class. Never run parallel tests sharing a table while truncating concurrently.
- `@DirtiesContext` prevents Spring from reusing this class's context after the container stops.
- If the app already defines Cassandra properties, verify they do not override the test endpoint or keyspace.

## 5. Testing Entity Mapping, Repository, and CassandraTemplate

Create `OrderById.java`:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("order_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    private UUID id;

    @Column("customer_id")
    private UUID customerId;

    private String status;

    @Column("created_at")
    private Instant createdAt;

    @Column("amount_cents")
    private Long amountCents;

    protected OrderById() {}

    public OrderById(UUID id, UUID customerId, String status,
                     Instant createdAt, Long amountCents) {
        this.id = id;
        this.customerId = customerId;
        this.status = status;
        this.createdAt = createdAt;
        this.amountCents = amountCents;
    }

    public UUID getId() { return id; }
    public UUID getCustomerId() { return customerId; }
    public String getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public Long getAmountCents() { return amountCents; }
}
```

Create `OrderByIdRepository.java`:

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {
}
```

Both classes sit inside the Spring Boot component-scan package and target the session's configured keyspace. For this table, the valid query is `findById(orderId)`. Do not declare `findByCustomerId(...)` on `order_by_id` without a matching partition key.

Add a test to the integration class:

```java
import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

import static org.junit.jupiter.api.Assertions.*;

@Test
void repositoryAndTemplateShouldReadTheSameOrder() {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    Instant when = Instant.parse("2026-11-25T08:15:00Z");

    repository.save(new OrderById(
        orderId, customerId, "NEW", when, 12900L));

    OrderById fromRepository =
        repository.findById(orderId).orElseThrow();

    assertEquals("NEW", fromRepository.getStatus());
    assertEquals(customerId, fromRepository.getCustomerId());
    assertEquals(12900L, fromRepository.getAmountCents());

    Query byPrimaryKey =
        Query.query(Criteria.where("order_id").is(orderId));

    OrderById fromTemplate =
        template.selectOne(byPrimaryKey, OrderById.class);

    assertNotNull(fromTemplate);
    assertEquals(orderId, fromTemplate.getId());
    assertEquals(when, fromTemplate.getCreatedAt());
}
```

This test hits **real Cassandra**, verifying writes and reads across both Spring Data APIs. It catches keyspace mistakes, mapping annotation errors, and real driver interaction issues—none of which mocked repositories can verify.

## 6. Testing AP2: Partition-Scoped Queries and Pagination

CQL for access pattern AP2:

```sql
SELECT order_id, created_at, status
FROM practice_lab.order_by_customer_day
WHERE customer_id = ?
  AND order_day = ?
LIMIT 50;
```

The query specifies the exact `(customer_id, order_day)` partition key and returns rows in clustering order. `LIMIT 50` caps total live rows returned by the query; driver `setPageSize(5)` only requests 5 rows per fetch round-trip. The two concepts are distinct.

Add a 13-row test forcing the driver to fetch across multiple pages:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

@Test
void readAllPagesWithoutMissingOrDuplicateKeys()
        throws Exception {

    UUID customer = UUID.randomUUID();
    LocalDate day = LocalDate.of(2026, 11, 25);
    Instant base = day.atStartOfDay(ZoneOffset.UTC).toInstant();

    for (int i = 0; i < 13; i++) {
        session.execute(SimpleStatement.newInstance("""
            INSERT INTO practice_lab.order_by_customer_day
                (customer_id, order_day, created_at,
                 order_id, status, amount_cents)
            VALUES (?, ?, ?, ?, ?, ?)
            """, customer, day, base.plusSeconds(i),
                UUID.randomUUID(), "NEW", 100L));
    }

    SimpleStatement read = SimpleStatement.builder("""
            SELECT order_id, created_at
            FROM practice_lab.order_by_customer_day
            WHERE customer_id = ? AND order_day = ?
            """)
        .addPositionalValues(customer, day)
        .setPageSize(5)
        .build();

    AsyncResultSet page = session.executeAsync(read)
        .toCompletableFuture().get(30, TimeUnit.SECONDS);

    List<UUID> ids = new ArrayList<>();
    List<Instant> timestamps = new ArrayList<>();

    while (true) {
        for (Row row : page.currentPage()) {
            ids.add(row.getUuid("order_id"));
            timestamps.add(row.getInstant("created_at"));
        }
        if (!page.hasMorePages()) {
            break;
        }
        page = page.fetchNextPage()
            .toCompletableFuture().get(30, TimeUnit.SECONDS);
    }

    assertEquals(13, ids.size());
    assertEquals(13, new HashSet<>(ids).size());

    for (int i = 1; i < timestamps.size(); i++) {
        assertFalse(timestamps.get(i)
            .isAfter(timestamps.get(i - 1)));
    }
}
```

`AsyncResultSet.currentPage()` and `fetchNextPage()` make page boundaries explicit. With synchronous `ResultSet`, the driver automatically fetches subsequent pages during iteration. Never consume just one page and assume the entire query finished.

When history spans multiple `order_day` buckets, the application must explicitly advance across buckets and maintain corresponding query/paging state. One CQL statement's paging state is not a cursor for scanning arbitrarily across other partitions.

### 6.1. Anti-Pattern to Avoid

```sql
-- Wrong design for AP2 against the order_by_id table:
SELECT order_id, status
FROM practice_lab.order_by_id
WHERE customer_id = ?
ALLOW FILTERING;
```

This statement lacks the `order_id` partition key; Cassandra may scan data far beyond any single partition. When a query lacks an appropriate key, never slap on `ALLOW FILTERING` as a default workaround. `order_by_customer_day` exists precisely to serve that query.

## 7. Preparing Data for Load Measurement

A test with a handful of rows verifies functionality, not load behavior. The dataset needs a clear distribution:

- **1,000 orders** with distinct IDs for AP1.
- Multiple `(customer_id, order_day)` pairs for uniform AP2.
- One "hot" customer with many orders on the same day for AP3.
- Consistent payload length, consistency level, and result consumption when comparing profiles.

Use deterministic IDs in test data so runs share consistent logical keys:

```java
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

UUID orderId = UUID.nameUUIDFromBytes(
    "order-42".getBytes(StandardCharsets.UTF_8));

UUID customer = UUID.nameUUIDFromBytes(
    "customer-7".getBytes(StandardCharsets.UTF_8));

LocalDate day = LocalDate.of(2026, 11, 25);
Instant createdAt = day.atStartOfDay(ZoneOffset.UTC)
    .toInstant().plusSeconds(42);
```

Seeding stays **outside** the measurement window. Run a controlled warm-up before benchmarking so the JVM, connection pool, and caches stabilize. When comparing cold vs. warm cache, document how both states were prepared—never label a post-warm-up run as a cold benchmark.

## 8. Designing Load Profiles Around Access Patterns

| Profile | CQL | Key Selection | What Is Measured |
|---|---|---|---|
| `by-id-uniform` | AP1 | Uniform random across many `order_id`s | Direct lookup distributed across partitions. |
| `by-day-uniform` | AP2 | Uniform random across customer/day pairs | Bucket-scoped query returning up to 20 orders. |
| `by-day-hot` | AP3 | Always picks the same customer/day | Request concentration hitting one partition. |
| `mixed-70-30` | 70% AP1, 30% AP2 | Probabilistic selection | Closer to realistic application traffic mix. |

Each profile must measure:

- **attempts**, **successes**, **errors**, and **error rate**;
- **throughput** (operations per second, stating clearly whether errors are included or success-only);
- **P50/P95/P99 latency** from before invoking the query until all required rows are consumed;
- concurrency, rows/partition, rows returned, page size, consistency level, and key distribution;
- when diagnosing causes: CPU, I/O, heap/GC, SSTable count, tombstones scanned, in-flight requests, and driver retries.

P99 means roughly 99% of measured samples did not exceed that threshold. With small sample counts or noisy environments, P99 fluctuates sharply; run multiple rounds and report variance.

## 9. Load Measurement Helper with Bounded Concurrency

Have multiple threads share a single `CqlSession`: the driver designs sessions to be thread-safe and reused concurrently. Each worker issues multiple requests, records timings with `System.nanoTime()`, and starts simultaneously from a barrier.

Add this helper to your test class or a utility class:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

record LoadResult(
    String profile,
    int attempts,
    int errors,
    double seconds,
    double attemptsPerSecond,
    double p50Ms,
    double p95Ms,
    double p99Ms
) {}

static LoadResult measure(
        String profile, int workers, int requests,
        Runnable operation) throws Exception {

    if (workers <= 0 || requests <= 0) {
        throw new IllegalArgumentException("Invalid load size");
    }

    ExecutorService pool = Executors.newFixedThreadPool(workers);
    CountDownLatch ready = new CountDownLatch(workers);
    CountDownLatch start = new CountDownLatch(1);
    ConcurrentLinkedQueue<Long> durations =
        new ConcurrentLinkedQueue<>();
    AtomicInteger errors = new AtomicInteger();
    List<Future<?>> tasks = new ArrayList<>();

    try {
        for (int worker = 0; worker < workers; worker++) {
            final int workerIndex = worker;
            tasks.add(pool.submit((Callable<Void>) () -> {
                ready.countDown();
                if (!start.await(30, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Start timed out");
                }
                for (int i = workerIndex; i < requests; i += workers) {
                    long began = System.nanoTime();
                    try {
                        operation.run();
                    } catch (RuntimeException failure) {
                        errors.incrementAndGet();
                    } finally {
                        durations.add(System.nanoTime() - began);
                    }
                }
                return null;
            }));
        }

        if (!ready.await(30, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Workers not ready");
        }

        long startedAt = System.nanoTime();
        start.countDown();
        for (Future<?> task : tasks) {
            task.get(120, TimeUnit.SECONDS);
        }

        double elapsed =
            (System.nanoTime() - startedAt) / 1_000_000_000.0;

        List<Long> sorted = new ArrayList<>(durations);
        Collections.sort(sorted);

        if (sorted.size() != requests) {
            throw new IllegalStateException("Incomplete samples");
        }

        return new LoadResult(
            profile, requests, errors.get(), elapsed,
            requests / elapsed,
            percentileMs(sorted, 0.50),
            percentileMs(sorted, 0.95),
            percentileMs(sorted, 0.99)
        );
    } finally {
        start.countDown();
        pool.shutdownNow();
    }
}

static double percentileMs(List<Long> sortedNanos, double p) {
    int index = Math.max(0, Math.min(sortedNanos.size() - 1,
        (int) Math.ceil(p * sortedNanos.size()) - 1));
    return sortedNanos.get(index) / 1_000_000.0;
}
```

The helper measures **attempted throughput** and latencies including failed attempts. It counts errors without classifying exceptions to keep the practice snippet concise; in real benchmarks, classify exception types and log sanitized exception samples.

**Methodological limit:** this is a **closed-loop generator**: each worker issues its next request only after the previous one completes. When Cassandra slows down, the request emission rate drops automatically, masking queuing effects compared to fixed arrival-rate traffic. To evaluate SLOs under realistic arrival rates, use an **open-loop/constant-arrival-rate** generator and report your methodology.


## 10. Seeding Data and Running the Four Profiles

Enable the load-measurement test **explicitly** via the `RUN_CASSANDRA_LOAD_TEST=true` environment variable. This keeps routine functional tests fast and clean.

Required imports:

```java
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

import static org.junit.jupiter.api.Assertions.assertEquals;
```

Place the helper record and test inside `CassandraPracticeIntegrationTest`:

```java
record CustomerDay(UUID customerId, LocalDate day) {}

@Test
@Tag("load")
@EnabledIfEnvironmentVariable(
    named = "RUN_CASSANDRA_LOAD_TEST", matches = "true")
void measureByAccessPattern() throws Exception {

    LocalDate day = LocalDate.of(2026, 11, 25);
    Instant base = day.atStartOfDay(ZoneOffset.UTC).toInstant();

    UUID hotCustomer = UUID.nameUUIDFromBytes(
        "hot-customer".getBytes(StandardCharsets.UTF_8));

    PreparedStatement insertById = session.prepare("""
        INSERT INTO practice_lab.order_by_id
            (order_id, customer_id, status,
             created_at, amount_cents)
        VALUES (?, ?, ?, ?, ?)
        """);

    PreparedStatement insertByDay = session.prepare("""
        INSERT INTO practice_lab.order_by_customer_day
            (customer_id, order_day, created_at,
             order_id, status, amount_cents)
        VALUES (?, ?, ?, ?, ?, ?)
        """);

    List<UUID> ids = new ArrayList<>();
    LinkedHashSet<CustomerDay> daySet = new LinkedHashSet<>();

    // 1,000 rows, with 200 rows in a single hot partition.
    for (int i = 0; i < 1000; i++) {
        UUID orderId = UUID.nameUUIDFromBytes(
            ("order-" + i).getBytes(StandardCharsets.UTF_8));

        UUID customer = i < 200
            ? hotCustomer
            : UUID.nameUUIDFromBytes(
                ("customer-" + i / 10)
                    .getBytes(StandardCharsets.UTF_8));

        Instant createdAt = base.plusSeconds(i);

        session.execute(insertById.bind(
            orderId, customer, "NEW", createdAt, 1000L));

        session.execute(insertByDay.bind(
            customer, day, createdAt,
            orderId, "NEW", 1000L));

        ids.add(orderId);
        daySet.add(new CustomerDay(customer, day));
    }

    List<CustomerDay> customerDays = new ArrayList<>(daySet);

    PreparedStatement readById = session.prepare("""
        SELECT order_id, status
        FROM practice_lab.order_by_id
        WHERE order_id = ?
        """);

    PreparedStatement readByDay = session.prepare("""
        SELECT order_id, created_at, status
        FROM practice_lab.order_by_customer_day
        WHERE customer_id = ? AND order_day = ?
        LIMIT 20
        """);

    Runnable byId = () -> {
        UUID order = ids.get(
            ThreadLocalRandom.current().nextInt(ids.size()));
        Row found = session.execute(readById.bind(order)).one();

        if (found == null) {
            throw new IllegalStateException("Missing order");
        }
    };

    Runnable byDayUniform = () -> {
        CustomerDay key = customerDays.get(
            ThreadLocalRandom.current()
                .nextInt(customerDays.size()));

        int count = 0;
        for (Row ignored : session.execute(readByDay.bind(
                key.customerId(), key.day()))) {
            count++;
        }

        if (count == 0) {
            throw new IllegalStateException("Missing customer day");
        }
    };

    Runnable byDayHot = () -> {
        int count = 0;
        for (Row ignored : session.execute(
                readByDay.bind(hotCustomer, day))) {
            count++;
        }

        if (count != 20) {
            throw new IllegalStateException("Hot bucket incomplete");
        }
    };

    Runnable mixed = () -> {
        if (ThreadLocalRandom.current().nextInt(100) < 70) {
            byId.run();
        } else {
            byDayUniform.run();
        }
    };

    // Warm up before collecting latencies.
    for (int i = 0; i < 200; i++) {
        byId.run();
        byDayUniform.run();
        byDayHot.run();
    }

    // Same worker count and attempts for every profile.
    List<LoadResult> results = List.of(
        measure("by-id-uniform", 8, 2000, byId),
        measure("by-day-uniform", 8, 2000, byDayUniform),
        measure("by-day-hot", 8, 2000, byDayHot),
        measure("mixed-70-30", 8, 2000, mixed)
    );

    for (LoadResult r : results) {
        System.out.printf(
            "%s attempts=%d errors=%d throughput=%.1f/s "
                + "p50=%.2fms p95=%.2fms p99=%.2fms%n",
            r.profile(), r.attempts(), r.errors(),
            r.attemptsPerSecond(), r.p50Ms(),
            r.p95Ms(), r.p99Ms());
    }

    assertEquals(0, results.stream()
        .mapToInt(LoadResult::errors).sum());
}
```

**What the test actually performs:**

- AP1 samples randomly across 1,000 `order_id`s, spreading lookups across many partitions even when some IDs belong to the same customer.
- AP2 samples randomly from **the unique set of customer/day pairs**. It avoids repeating the hot customer 200 times in the sample list, which would skew the "uniform" profile.
- AP3 queries a single partition holding 200 orders while returning only the 20 newest, simulating concentrated requests on one key.
- The mixed profile picks **probabilistically**, so each run may not hit exactly 70.00% AP1. If an exact ratio is needed, pre-build a seeded schedule and shuffle it.
- Metrics record failed attempts as well; if errors occur, the final assertion fails the test. When analyzing fault tolerance, replace the zero-error assertion with explicit error thresholds and root-cause reporting.

Because profiles run sequentially, results are affected by **cache warming and execution order**. Run multiple iterations, rotate profile order, or reset state between major comparisons. Do not assume AP3 is always slower than AP2: on a single node, a hot partition may stay hot in cache and answer fast, whereas on a multi-replica cluster concentrated load can saturate a replica set.

## 11. Running Tests with Gradle and Writing the Report

Command to run functional tests on Linux/macOS:

```bash
./gradlew test --tests '*CassandraPracticeIntegrationTest'
```

On Windows PowerShell:

```powershell
.\gradlew.bat test --tests '*CassandraPracticeIntegrationTest'
```

The load test has `@EnabledIfEnvironmentVariable`, so it is skipped by default. To execute the load profiles:

```powershell
$env:RUN_CASSANDRA_LOAD_TEST = "true"
.\gradlew.bat test --tests '*CassandraPracticeIntegrationTest'
```

Run these commands **inside a practice project where you added the Java files** with Docker running. This Markdown guide provides instructions and does not execute Gradle by itself.

Write a report including at least:

```text
Run ID: cassandra-practice-local-001
Cassandra image: 4.1 / 1 node / replication factor 1
JDK / Spring Boot / Spring Data / Java Driver / Testcontainers: ...
OS, Docker CPU/RAM, disk, and other resources: ...
Dataset: 1,000 orders; 200 rows in hot customer/day
Consistency: ... (record the actual level applied by the driver)
Concurrency: 8
Attempts/profile: 2,000
Warm-up: 200 calls/profile before measurement
Query/page size, rows consumed: ...
Results: throughput, P50/P95/P99, errors/error rate
```

The table below shows **simulated placeholder data to illustrate reporting format, not measured results**:

| Profile | Throughput (req/s) | P50 (ms) | P95 (ms) | P99 (ms) | Error rate |
|---|---:|---:|---:|---:|---:|
| by-id-uniform | 420 | 8 | 16 | 24 | 0% |
| by-day-uniform | 365 | 10 | 21 | 31 | 0% |
| by-day-hot | 450 | 7 | 15 | 22 | 0% |
| mixed-70-30 | 402 | 9 | 18 | 28 | 0% |

Draw conclusions strictly from **actually collected numbers**. The same query can yield different latencies between a laptop and CI due to Docker CPU throttling, disk I/O, JIT, caches, Garbage Collection, network, and concurrent workloads.

### 11.1. Why Not Hardcode P99 Assertions in Unit Tests?

An assertion like "P99 must stay under 20 ms" in Testcontainers is notoriously **flaky**: results depend more on host hardware noise than code quality. Functional tests should assert correctness, row counts, ordering, unique keys, and absence of errors. For performance testing, compare against baselines on stable infrastructure or verify SLO budgets using multi-round benchmarks with warm-up and representative data.

## 12. Controlled Experiment Extensions

After establishing your baseline, change only one variable at a time to isolate causes.

### 12.1. Row Count and Partition Size

Create AP2 partitions at three scales: ~20–100 rows/partition, 1,000 rows/partition, and tens of thousands of rows/partition in an adequately resourced environment. Keep `LIMIT 20` fixed and measure P95/P99, bytes returned, actual pages fetched, and SSTable/cell metrics. Even a query returning 20 rows may scan far more data if the partition accumulates tombstones, overwrites, or TTL-expired cells.

### 12.2. Concurrency and Saturation Point

Hold dataset/query fixed and sweep worker counts such as 1, 4, 8, 16, and 32. For each level, record throughput, error rate, and P99. Once throughput stops climbing while P99 or timeouts spike, the system has likely passed saturation. Inspect CPU/GC, in-flight requests, compactions, and network before blaming the partition alone.

General illustrative expectation (not actual run output):

```text
workers:     1 -> 4 -> 8 -> 16 -> 32
throughput:  rises, then may plateau
P99:         may spike sharply once queues fill
errors:      may rise if timeouts/overload occur
```

### 12.3. Page Size and Total Consumed Data

Compare `setPageSize(10)`, `50`, and `100` on the same query and target row count. Measure until **all required rows are consumed**, not just the first page. Use both page fetch count and live rows returned to evaluate; page size is a fetch hint and does not guarantee every page is full when tombstones or server limits intervene.

### 12.4. Consistency Levels in Multi-Node Clusters

With RF=1 in a single-node container, switching between `LOCAL_ONE` and `LOCAL_QUORUM` does not simulate multi-replica coordination costs. To evaluate latency, availability, and consistency trade-offs, use a multi-node cluster with proper replication, realistic network conditions, and node-failure scenarios. Consistency levels **never substitute** for proper partition key design.

### 12.5. Distinguishing Cold Cache from Warm Cache

Run two separate measurements with controlled cache states and document the exact steps taken before each run. Never assume the first read right after seeding hits a cold cache: newly written data may still reside in memtables/caches. Genuine cache experiments require understanding Cassandra's read path and how the OS/container manages memory.

## 13. Limitations of Testcontainers vs. Production Benchmarks

A single Testcontainers node verifies **syntax, mapping, CQL, paging, real data, and test logic** very well. It does not simulate:

| Single-Node Lab | What Is Needed for Production-Like Evaluation |
|---|---|
| RF=1, no multi-replica coordination | Multi-node cluster with architecture-appropriate consistency. |
| Small dataset, likely fits in cache | Realistic data distribution: cardinality, hot partitions, tombstones, TTLs, large partitions. |
| Client and server share Docker host | Separate load-generator CPU/network or explicit resource-contention tracking. |
| Short runs of a few thousand requests | Warm-up, steady state, soak tests, and controlled arrival rates. |
| No network or replica failures | Fault injection, node loss, packet loss, timeouts, retries, and reconnects. |
| Only a few read APIs | Realistic read/write mix, payload sizes, paging, and full workflows. |

Never extrapolate production throughput guarantees from local benchmarks. When near-production testing is needed, use an isolated staging environment with synthetic or authorized data, ensuring zero user impact and controlled load management.

### 13.1. Combining Metrics from Driver, Cassandra, and JVM

- **Java Driver:** request latency, in-flight requests, pool utilization, timeouts/retries, speculative executions if enabled.
- **Cassandra:** read latency, SSTable counts, tombstones scanned, compaction backlog, dropped messages, CPU/I/O.
- **Spring Boot/Micrometer:** endpoint latency, error rates, executor usage, heap/GC.
- **Container/OS:** CPU quota, throttling, RAM, disk IOPS, network.

Combining metrics distinguishes whether a query suffers from a **hot partition**, expired data/tombstones, cache misses, compaction overhead, or client-side saturation.

## 14. Common Mistakes Running This Practice

| Symptom | Likely Cause | Fix |
|---|---|---|
| Docker fails to run | Testcontainers cannot start Cassandra | Start Docker, verify daemon permissions and resources. |
| Cassandra not ready before timeout | Image slow to boot, insufficient CPU/RAM | Inspect container logs, increase startup timeout/resources. |
| `Invalid keyspace` during context startup | Spring connects before keyspace exists | Run bootstrap and create schema before context startup. |
| Driver cannot find node | Wrong mapped port or local datacenter | Use `getHost()`, `getMappedPort(9042)`, and `getLocalDatacenter()`. |
| Repository throws unknown column | Mapping annotations mismatch CQL | Verify `@PrimaryKey`, `@Column`, and schema. |
| AP2 returns 0 rows | Wrong customer/day or timezone mismatch | Seed and query using the same UTC bucket. |
| Paging test reads 5 instead of 13 rows | Forgot to call `fetchNextPage()` | Loop until `hasMorePages() == false`. |
| Load test has erratic P99 | JVM/Docker/cache/concurrency variance | Warm up, run multiple rounds, document environment conditions. |
| High error rate yet high reported throughput | Counting attempted sends while ignoring errors | Report error rate and exception classes; compare success throughput where appropriate. |
| Two tests wipe each other's data | Concurrent `TRUNCATE` on shared table | Isolate keyspaces or run sequentially. |
| AP2 query requires `ALLOW FILTERING` | Primary key does not support the query | Redesign table/access pattern instead of relying on table scans. |

**Never retry infinitely on timeouts.** A single `session.execute()` may already be retried by the Java Driver per its retry policy; total attempts reaching Cassandra can exceed the load generator's call count. Document retry policies and consistency levels when comparing results.

## 15. Acceptance Criteria

A complete submission must demonstrate:

1. Real Cassandra running via Testcontainers; Spring context connects using the dynamic host, mapped port, and keyspace.
2. Repository and `CassandraTemplate` accurately write/read entities by `order_id`.
3. Queries by `(customer_id, order_day)` return data in order, with multi-page tests showing zero missing or duplicate keys.
4. Seed dataset defines cardinality, row counts, hot partition size, and UTC timestamp conventions clearly.
5. Runs at least AP1 and AP2 profiles; ideally includes AP3 and mixed profiles.
6. Collects throughput, P50/P95/P99, error rate, concurrency, request counts, rows returned, and environment specs.
7. Includes analysis grounded in **the measured numbers**, explaining sources of variance and single-node limitations.
8. Load tests are opt-in only; functional tests run regularly without heavy benchmark overhead.

Post-practice report template:

```text
Environment:
  JDK: ...
  Spring Boot / Spring Data / Driver: ...
  Cassandra image / Testcontainers: ...
  CPU / RAM / Disk / Docker limits: ...

Data:
  total orders: ...
  distinct customers: ...
  partition sizes: ...
  hot customer/day: ...

Profiles:
  AP1 uniform: ... req/s, P50/P95/P99 ..., errors ...
  AP2 uniform: ... req/s, P50/P95/P99 ..., errors ...
  AP3 hot: ... req/s, P50/P95/P99 ..., errors ...
  mixed: ... req/s, P50/P95/P99 ..., errors ...

Findings:
  - Which access pattern had the highest P99?
  - Any evidence of hot partitions / caching / compaction effects?
  - Should bucket width, page size, or concurrency change?

Next experiment:
  - Change only one variable and re-run on the same dataset.
```

## 16. Extension Exercises

### Exercise A — Replace Daily Buckets with Hourly Buckets

A customer generates 80,000 orders/day. Design a table keyed by `(customer_id, order_hour)`, add logic to read across multiple consecutive buckets, and compare partition query counts, partition sizes, and P99 against daily buckets. Detail the trade-offs of narrower buckets.

### Exercise B — Add Write Profiles and Idempotency

Use stable IDs to measure `INSERT`/`UPDATE` assigning fixed values on `order_by_id`. Distinguish successful writes from unique row count. Explain why switching the operation to `counter = counter + 1` makes post-timeout retries dangerous.

### Exercise C — TTL, Tombstones, and Time-Range Reads

In a separate test table, write rows with short TTLs, wait for expiration, and measure read queries scanning through expired cells. Compare returned rows, latency, and tombstones scanned if tracing/metrics support it. Never assume disk space immediately shrinks upon TTL expiration.

### Exercise D — Consume Exactly the Rows the API Needs

An API returns only 50 items, yet code iterates the entire `ResultSet` without `LIMIT`. Adjust both the statement and consumption logic so unnecessary pages are never fetched. Measure page count, latency, and memory before/after.

### Exercise E — Multi-Node Experiments

Set up a multi-replica Cassandra environment and compare `LOCAL_ONE` vs. `LOCAL_QUORUM` when one replica goes down. Measure latency, error rate, availability, and retry behavior. Explain why single-node tests cannot yield these conclusions.

## 17. Key Takeaways

- **Testcontainers** verifies mappings, schemas, CQL, and paging against real Cassandra without depending on a shared cluster.
- **Access patterns drive table design**: AP1 and AP2 each require a partition key serving their query directly.
- **Measure profiles separately**: ID-distributed, bucket-distributed, and hot-partition workloads produce distinct signals; never report a single combined throughput number.
- **Latency and errors go together**: P50/P95/P99, error rate, concurrency, consistency, dataset, and page size form an inseparable context.
- **Functional tests differ from benchmarks**: keep logic tests fast and deterministic; gate load benchmarks intentionally on controlled environments.
- **One node does not represent a distributed cluster**: replication, node failures, consistency, and production SLOs require separate multi-replica testing.

Completing this practice means you have not only proved **Spring Data Cassandra connects and queries cleanly**, but also built an empirical method to answer: **which access patterns perform well, where hot partitions form, and what evidence justifies changing schemas or load bounds?**
