# Layering Business Logic, Mapping, and Cassandra Integration Tests

An application using **Spring Data Cassandra** has at least three distinct sources of bugs: business rules calculating incorrectly, entities/repositories mapping to the wrong table or key, and CQL statements behaving differently than expected when executed against a real Apache Cassandra instance. Lumping everything into tests that boot the entire application makes testing slow, difficult to diagnose, and prone to missing the characteristics of a distributed data system.

In the **Testing** chapter, the goal is to build a layered testing strategy: **unit tests for business calculations**, **mapping and repository tests for data contracts**, and **integration tests with real Cassandra for queries, consistency, paging, and behavior under contention**. Spring Data Cassandra provides entity mapping, `CassandraRepository`, `CassandraTemplate`, and CQL execution mechanisms; each tool needs to be tested at the appropriate boundary.

## 1. Deciding What to Test Based on Risk

Consider a feature that creates an equipment rental quote. A customer enters the number of days, and the system reads the unit price and discount rate, calculates the amount, and saves a quote with the key `(tenant_id, request_id)`.

```mermaid
flowchart TD
    A[HTTP / Use case] --> B[Pure pricing function]
    A --> C[Read and write ports]
    C --> D[Spring Data Repository / CassandraTemplate]
    D --> E[(Apache Cassandra)]
    B -.-> F[Unit test: calculates correctly]
    A -.-> G[Orchestration test: calls correctly]
    D -.-> H[Mapping test: data goes in and comes back correctly]
    E -.-> I[Integration test: CQL and distributed behavior]
```

| Test Layer | Key Question | Typical Tools | Real Cassandra Needed? |
| --- | --- | --- | --- |
| Pure business logic | Given the same input, is the calculation result accurate and deterministic? | JUnit 5, AssertJ | No |
| Use case orchestration | Does it read data, validate conditions, write, and handle errors in the right order? | JUnit 5, fakes or Mockito | No |
| Entity and repository mapping | Do Java types convert properly to `uuid`, `decimal`, column names, partition keys, and back? | `@DataCassandraTest`, Testcontainers | Recommended |
| CQL and storage adapter | Does the query use the right keys, does `IF NOT EXISTS` prevent duplicate writes, and does paging keep the right position? | Driver, `CassandraTemplate`, Testcontainers | Yes |
| Application flow | Do the controller, validation, service, and adapter coordinate properly? | `@SpringBootTest` with Cassandra container | Yes, for critical flows |
| Load and fault tolerance | Do partitions grow too large, what are p95/p99 latencies, timeouts, retries, and node failures? | Load/chaos scenarios in an appropriate environment | Yes, representative topology needed |

**Principle:** business logic tests should be numerous and fast; tests with Cassandra should be fewer, focusing on verifying the properties that only a real database can prove. Mocking `CassandraRepository` can verify which method a service calls, but **it cannot prove that the CQL is valid, the mapping is correct, or LWT works**.

## 2. Unit Tests for Business Rules

Extract total price calculation into a function that does not depend on Spring, repositories, clocks, or the network. The following example assumes the daily rate is the price per day, the discount rate is within `[0, 1]`, rounding uses two decimal places with `HALF_UP`, and the rental duration is limited to 1 through 90 days.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

record QuotePrice(BigDecimal gross, BigDecimal discount, BigDecimal total) {}

final class QuoteCalculator {
    private QuoteCalculator() {}

    static QuotePrice calculate(BigDecimal dailyRate,
                                int days,
                                BigDecimal discountRate) {
        Objects.requireNonNull(dailyRate, "dailyRate");
        Objects.requireNonNull(discountRate, "discountRate");

        if (days < 1 || days > 90
                || dailyRate.signum() < 0
                || discountRate.compareTo(BigDecimal.ZERO) < 0
                || discountRate.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalArgumentException("Invalid quote data");
        }

        BigDecimal gross = dailyRate.multiply(BigDecimal.valueOf(days))
                .setScale(2, RoundingMode.HALF_UP);
        BigDecimal discount = gross.multiply(discountRate)
                .setScale(2, RoundingMode.HALF_UP);
        return new QuotePrice(gross, discount, gross.subtract(discount));
    }
}
```

The tests use `BigDecimal` to avoid monetary floating-point errors from `double` and compare **numeric values** rather than relying unnecessarily on scale:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class QuoteCalculatorTest {
    @Test
    void tinhGiaBaNgayGiamMuoiPhanTram() {
        QuotePrice result = QuoteCalculator.calculate(
                new BigDecimal("100.00"), 3, new BigDecimal("0.10"));

        assertThat(result.gross()).isEqualByComparingTo("300.00");
        assertThat(result.discount()).isEqualByComparingTo("30.00");
        assertThat(result.total()).isEqualByComparingTo("270.00");
    }

    @Test
    void tuChoiSoNgayBangKhong() {
        assertThatThrownBy(() -> QuoteCalculator.calculate(
                new BigDecimal("100.00"), 0, BigDecimal.ZERO))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void tongCongVoiGiamGiaPhaiBangTienGoc() {
        QuotePrice result = QuoteCalculator.calculate(
                new BigDecimal("13.33"), 7, new BigDecimal("0.15"));

        assertThat(result.total().add(result.discount()))
                .isEqualByComparingTo(result.gross());
    }
}
```

Beyond the basic examples, you should use **parameterized tests** for minimum/maximum rental days, discount rates of `0` and `1`, a daily rate of `0`, negative discount rates, and rates greater than `1`. Useful invariants include `total >= 0`, `discount <= gross`, and `total + discount = gross`; when the rounding policy changes, the tests must explicitly reflect the new rule.

**Do not start `@SpringBootTest` for the tests above.** The function's output depends solely on its arguments, so plain JUnit is sufficient and significantly faster.

## 3. Use Case Tests: Verifying I/O Orchestration

The use case reads the daily rate, calculates the price, and requests persistence. Place Cassandra access behind interfaces so behavior can be tested using fakes or mocks:

```java
interface RateReader {
    BigDecimal loadDailyRate(String tenantId, String sku);
}

interface QuoteWriter {
    boolean insertIfAbsent(String tenantId, UUID requestId, QuotePrice price);
}
```

The following example verifies the **interaction contract** with Mockito; an illustrative `CreateQuoteService` class receives the two ports via its constructor and executes `create(tenantId, requestId, sku, days, discountRate)`:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class CreateQuoteServiceTest {
    @Test
    void ghiKetQuaDuocTinhTuDonGiaDaDoc() {
        RateReader reader = mock(RateReader.class);
        QuoteWriter writer = mock(QuoteWriter.class);
        CreateQuoteService service = new CreateQuoteService(reader, writer);
        UUID id = UUID.randomUUID();

        when(reader.loadDailyRate("t1", "CAM-01"))
                .thenReturn(new BigDecimal("100.00"));
        when(writer.insertIfAbsent(eq("t1"), eq(id), any(QuotePrice.class)))
                .thenReturn(true);

        QuotePrice result = service.create(
                "t1", id, "CAM-01", 3, new BigDecimal("0.10"));

        assertThat(result.total()).isEqualByComparingTo("270.00");
        verify(writer).insertIfAbsent(eq("t1"), eq(id), argThat(
                price -> price.total().compareTo(new BigDecimal("270.00")) == 0));
    }
}
```

This is **illustrative test code for the use case contract**; `CreateQuoteService` is implemented by the application. Pay attention to the independent scenarios that should be covered: invalid input must not trigger a write, a failure when reading the rate must not trigger a write, `insertIfAbsent` returning `false` must handle an already existing key, and a write timeout must **not** lead to the definitive conclusion that the data was not saved. For idempotency, there should be tests verifying that resending the same `requestId` returns the saved quote and that a different request reusing the same ID is rejected.

Interaction tests should not verify every minor internal call unless it reflects a business requirement. Prioritize asserting return values, state, and meaningful calls such as "do not write on invalid input" or "perform only one conditional write request".

## 4. Testing Entity and Primary Key Mapping

In Cassandra, Java field names are not guaranteed to match CQL column names. Mistakes such as missing `@Column` annotations, wrong key ordering, unexpected `BigDecimal` type conversions, or forgetting the partition key structure often only surface when accessing the database.

For looking up a quote by `(tenant_id, request_id)`, an illustrative table is:

```sql
CREATE TABLE quote_by_id (
    tenant_id text,
    request_id uuid,
    sku text,
    days int,
    gross decimal,
    discount decimal,
    total decimal,
    PRIMARY KEY ((tenant_id, request_id))
);
```

Both components of the key are in the **partition key**. This supports lookups using both exact values, while requiring a separate table design if you need to list quotes by user or by month. You cannot automatically run `WHERE tenant_id = ?` on this table because it provides only part of the composite partition key.

The Spring Data Cassandra mapping can be declared as follows (each class placed in its own Java file):

```java
import java.io.Serializable;
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.*;

@PrimaryKeyClass
class QuoteKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "request_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID requestId;

    protected QuoteKey() {}

    QuoteKey(String tenantId, UUID requestId) {
        this.tenantId = tenantId;
        this.requestId = requestId;
    }

    String getTenantId() { return tenantId; }
    UUID getRequestId() { return requestId; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof QuoteKey key)) return false;
        return java.util.Objects.equals(tenantId, key.tenantId)
                && java.util.Objects.equals(requestId, key.requestId);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(tenantId, requestId);
    }
}

@Table("quote_by_id")
class QuoteRow {
    @PrimaryKey
    private QuoteKey key;

    @Column("sku")
    private String sku;

    @Column("days")
    private int days;

    @Column("gross")
    private BigDecimal gross;

    @Column("discount")
    private BigDecimal discount;

    @Column("total")
    private BigDecimal total;

    protected QuoteRow() {}

    QuoteRow(QuoteKey key, String sku, int days, QuotePrice price) {
        this.key = key;
        this.sku = sku;
        this.days = days;
        this.gross = price.gross();
        this.discount = price.discount();
        this.total = price.total();
    }

    QuoteKey getKey() { return key; }
    String getSku() { return sku; }
    int getDays() { return days; }
    BigDecimal getGross() { return gross; }
    BigDecimal getDiscount() { return discount; }
    BigDecimal getTotal() { return total; }
}
```

Corresponding repository:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

interface QuoteRepository extends CassandraRepository<QuoteRow, QuoteKey> {}
```

**Mapping tests need to verify both the write path and the read path.** A `save` that does not throw an exception does not prove the columns were written correctly. You should `save`, `findById`, and then assert the entire key, `sku`, number of days, `gross`, `discount`, and `total`. If using `CassandraTemplate`, also test `insert`/`selectOneById` and conditional queries written by the application. Custom converters (enum, `Instant`, UDT, `LocalDate`, collection) need tests for round-trip, null handling, and backward-compatible data from older versions.

## 5. Integration Testing with Testcontainers and `@DataCassandraTest`

Apache Cassandra has its own protocol, data types, partitioning, and execution semantics. **H2, HSQLDB, or a mocked `CqlSession` cannot replace Cassandra integration tests**. Testcontainers provides a real Cassandra instance running in Docker with an intentionally chosen version.

Depending on the build tool, add the corresponding test dependencies: `spring-boot-starter-test`, `spring-boot-test-autoconfigure`, `org.testcontainers:cassandra`, Testcontainers/JUnit Jupiter integration, and the Cassandra driver used by the project. Group/artifact names as well as dependency management depend on the Spring Boot and Testcontainers versions; align the BOM rather than manually mixing incompatible versions.

Create an illustrative file `src/test/resources/cassandra/schema.cql` for the container:

```sql
CREATE KEYSPACE IF NOT EXISTS learning_test
WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

USE learning_test;

CREATE TABLE IF NOT EXISTS quote_by_id (
    tenant_id text,
    request_id uuid,
    sku text,
    days int,
    gross decimal,
    discount decimal,
    total decimal,
    PRIMARY KEY ((tenant_id, request_id))
);
```

The following example uses Spring Boot with support for `@DataCassandraTest`, driver 4.x, and Testcontainers. `@DataCassandraTest` only initializes the Spring Data Cassandra slice needed for the test, without loading all controllers and services. The schema file prepares the keyspace and table before Spring connects. The configuration properties use `spring.cassandra.*` as in Spring Boot 3.x; if using another version, verify the corresponding property names.

```java
import static org.assertj.core.api.Assertions.assertThat;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.cassandra.DataCassandraTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.cassandra.CassandraContainer;
import org.testcontainers.utility.DockerImageName;

@DataCassandraTest
class QuoteRepositoryIT {
    private static final CassandraContainer CASSANDRA =
            new CassandraContainer(DockerImageName.parse("cassandra:4.1"))
                    .withInitScript("cassandra/schema.cql");

    static {
        CASSANDRA.start(); // Start before Spring creates the context.
    }

    @DynamicPropertySource
    static void connect(DynamicPropertyRegistry registry) {
        registry.add("spring.cassandra.contact-points", CASSANDRA::getHost);
        registry.add("spring.cassandra.port", () -> CASSANDRA.getMappedPort(9042));
        registry.add("spring.cassandra.local-datacenter", CASSANDRA::getLocalDatacenter);
        registry.add("spring.cassandra.keyspace-name", () -> "learning_test");
        registry.add("spring.cassandra.schema-action", () -> "NONE");
    }

    @Autowired
    QuoteRepository repository;

    @Test
    void luuVaDocLaiDungKhoaVaGiaTriDecimal() {
        QuoteKey key = new QuoteKey("tenant-a", UUID.randomUUID());
        QuotePrice price = new QuotePrice(
                new BigDecimal("300.00"),
                new BigDecimal("30.00"),
                new BigDecimal("270.00"));

        repository.save(new QuoteRow(key, "CAM-01", 3, price));

        QuoteRow actual = repository.findById(key).orElseThrow();
        assertThat(actual.getKey().getTenantId()).isEqualTo("tenant-a");
        assertThat(actual.getKey().getRequestId()).isEqualTo(key.getRequestId());
        assertThat(actual.getSku()).isEqualTo("CAM-01");
        assertThat(actual.getDays()).isEqualTo(3);
        assertThat(actual.getGross()).isEqualByComparingTo("300.00");
        assertThat(actual.getDiscount()).isEqualByComparingTo("30.00");
        assertThat(actual.getTotal()).isEqualByComparingTo("270.00");
    }
}
```

**Prerequisites to copy and run the example:** place the entity and repository within the appropriate scan scope and ensure the Testcontainers Cassandra library matches the declared version. In some Testcontainers version lines, the `CassandraContainer` package may differ; use the import corresponding to your actual dependency. Choose a Cassandra image whose version is compatible with the driver and Spring Boot version in use. The container requires a ready Docker environment; tests should not depend on Cassandra being pre-installed on the developer's machine.

If the project uses `@SpringBootTest` for flows spanning controllers and services, the same approach can be used to supply connection properties, but this should only be done in scenarios that need to verify multiple layers simultaneously. Setting `schema-action=NONE` is useful when you want to test a schema managed by migrations/init scripts; it helps detect drift between entities and the database instead of silently recreating tables from entities.

## 6. Testing CQL, Conditional Writes, and Idempotency

`CassandraRepository.save(entity)` is an **upsert** operation. It cannot enforce the business rule "one `requestId` creates only one quote." If this invariant is required, the adapter must use an `IF NOT EXISTS` conditional statement and integration tests must verify `wasApplied()`.

```java
import static org.assertj.core.api.Assertions.assertThat;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

// Method placed inside an integration test class configured with a Cassandra container.
@Autowired CqlSession session;

@Test
void lenhInsertIfNotExistsChiDuocApDungMotLan() {
    String cql = """
        INSERT INTO quote_by_id
        (tenant_id, request_id, sku, days, gross, discount, total)
        VALUES (?, ?, ?, ?, ?, ?, ?) IF NOT EXISTS
        """;
    PreparedStatement insert = session.prepare(cql);
    UUID id = UUID.randomUUID();

    boolean first = session.execute(insert.bind(
            "tenant-a", id, "CAM-01", 3,
            new BigDecimal("300.00"), new BigDecimal("30.00"),
            new BigDecimal("270.00"))).wasApplied();

    boolean second = session.execute(insert.bind(
            "tenant-a", id, "CAM-01", 3,
            new BigDecimal("300.00"), new BigDecimal("30.00"),
            new BigDecimal("999.00"))).wasApplied();

    assertThat(first).isTrue();
    assertThat(second).isFalse();
}
```

The next test should read the record back and verify that **`total` is still `270.00`**, not overwritten to `999.00` by the second write. The application needs to distinguish two cases: a retry of the same request with identical data returns the saved result; a different request reusing the same key reports a conflict. `wasApplied() == false` only means the write condition was not satisfied, **it does not automatically mean the request succeeded from a business perspective**.

LWT (*lightweight transaction*) uses conditional coordination across the relevant data; it consumes more resources than normal writes and **does not provide general ACID transactions across multiple partitions**. LWT tests must run against real Cassandra. When configuring serial consistency, such as `LOCAL_SERIAL`, evaluate both the operation's regular consistency and the datacenter topology; a single-node integration test only proves the CQL statement and simple contention cases, not the guarantees of a multi-node cluster.

## 7. Testing Consistency, Timeouts, and Paging

### 7.1 Consistency and Distributed Failures

Reading immediately after a successful write in a **single-node** container is a useful smoke test, but it is not enough to conclude that a multi-node cluster satisfies consistency commitments. To verify requirements such as reading with `LOCAL_QUORUM`, retrying when a coordinator loses connection, or handling unresponsive replicas, you need a multi-node environment/representative topology and controlled failure scenarios.

| Scenario | What to Verify | Appropriate Scope |
| --- | --- | --- |
| Read after write in the same partition | Mapped values and data are written accurately | Single-node Testcontainers |
| Multiple calls with the same `requestId` | Only one LWT is applied; stored data is consistent for the key | Integration test with concurrent requests |
| Timeout after sending a write command | Do not infer definitive failure; reconcile state before retrying | Adapter/use case test with simulated error, then real error test |
| A replica or node is unresponsive | Consistency behavior, timeouts, retries, and recovery capability | Multi-node cluster or staging |
| Writing to multiple tables/partitions | Do not assume writes form a single shared transaction | Process integration scenario, checking intermediate states |

At the use case layer, you can use a fake `QuoteWriter` that throws a timeout to verify the "unknown outcome" error policy or reconciliation read flow. At the integration layer, intentionally shutting down a node is only meaningful when the topology has enough replicas and the corresponding consistency level. Do not attach expensive chaos tests to every unit test run.

### 7.2 Paging Tied to the Partition Key

Cassandra uses **paging state / continuation tokens**, rather than offering constant-cost general offset paging like `OFFSET n` in relational SQL. To list quotes by customer and month, you can add a dedicated read table, for example:

```sql
CREATE TABLE quote_by_customer_month (
    tenant_id text,
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    request_id uuid,
    total decimal,
    PRIMARY KEY ((tenant_id, customer_id, month_bucket), created_at, request_id)
) WITH CLUSTERING ORDER BY (created_at DESC, request_id ASC);
```

Queries must supply the complete `(tenant_id, customer_id, month_bucket)`. Partitions are bucketed by month to prevent unbounded growth; bucket size still needs to be measured under real traffic. `CassandraTemplate`, repositories returning `Slice`, or the driver can support paging through the paging mechanism; the API choice depends on the Spring Data Cassandra version.

Integration tests for paging should verify:

1. Create 25 records belonging to **one partition** with `created_at` and `request_id` in the expected order; choose a page size of 10.
2. Iterate through three consecutive pages using the paging state returned by the driver/framework; verify item counts are 10, 10, and 5 respectively.
3. Combine the results and ensure there are no duplicates or missing records when **there are no concurrent writes**; verify descending order of `created_at` and secondary order of `request_id`.
4. Query a different partition (different tenant/customer/month) and verify data is not mixed.
5. Verify that reusing a token with a different query or parameters is prevented at the API layer; tokens should be bound to the query/partition and treated as untrusted input.

Note: if data changes between pages, paging state **does not automatically create an isolated snapshot** of the entire result set. Tests should separate static-data cases from concurrent-write cases and clearly define the API contract (such as accepting churn or using a cutoff timestamp to anchor the list).

## 8. Performance and Stability Testing

A syntactically valid CQL statement can still put pressure on a cluster if partitions grow too large, the fetch size is inappropriate, or a service issues multiple queries in a loop. Do not turn performance tests into a hard assertion like "must run under 20 ms" on shared CI runners because results are usually noisy. Instead, prepare tests with representative data sizes and measure:

- **p50/p95/p99 latency** for key queries across load levels, while recording throughput and error rates.
- Number of CQL statements per request, retry counts, timeouts, rows/pages read, and payload sizes returned.
- Partition size and distribution, hot partition effects, and storage limits by `month_bucket` or tenant.
- Latency and load when enabling `LOCAL_QUORUM`/LWT, accounting for differences between a single-node test and production topology.
- Whether prepared statement usage, fetch size, and concurrency fit the application's memory budget and backpressure limits.

Load tests require data and environments close enough to production for results to be meaningful, followed by comparing against a **baseline** across runs. A single-node Testcontainers setup is suitable for verifying CQL functionality, but **does not represent the performance of distributed Cassandra**.

## 9. Organizing the Test Suite and Operational Rules

Tests can be organized by role rather than strictly by class name:

```text
src/test/java/
  .../domain/QuoteCalculatorTest.java         # Pure unit tests
  .../application/CreateQuoteServiceTest.java # Fake/mock ports
  .../persistence/QuoteRepositoryIT.java      # Mapping + queries on container
  .../persistence/QuoteLwtIT.java             # LWT and idempotency
  .../api/CreateQuoteFlowIT.java              # Critical integration flows
src/test/resources/
  cassandra/schema.cql                        # Schema for integration tests
```

Several rules help keep the test suite reliable:

- **Fix input data when needed:** use `Clock.fixed(...)` for time, and explicit test fixtures for money and ordering; do not compare against `Instant.now()` hoping for exact matches.
- **Keep tests independent:** use unique random or per-test fixed IDs to avoid shared state that causes order-dependent results. If cleaning up, weigh the cost and impact of `TRUNCATE` on Cassandra; each test should proactively isolate its own keys.
- **Single source of truth for schema:** use production-compatible migrations or the exact same controlled CQL structure; do not let tests accidentally run against auto-generated tables that differ from production.
- **Avoid arbitrary timing dependencies:** replace long `Thread.sleep(...)` calls with condition checks that have a bounded timeout when the system is genuinely asynchronous.
- **Verify data after side effects:** an `insert` that does not throw does not prove reads work properly. Assert columns, keys, data versions, and invariants across retries.
- **Separate pipelines:** run unit tests on every commit, Docker-based integration tests in an appropriate pipeline; run performance and chaos tests on a schedule or before major changes.

### Which Test to Look at When Something Fails?

| Symptom | Layer to Inspect First | Reason |
| --- | --- | --- |
| Total price is wrong while inputs are right | `QuoteCalculator` unit test | Isolates formula and rounding |
| Service writes when request is invalid | Use case test | Checks orchestration order and conditions |
| `InvalidQueryException`, missing column, or type conversion error | Mapping/CQL integration test | Entity, schema, and CQL are out of sync |
| `save` overwrites an existing quote | Conditional write test | `save` is an upsert; LWT is needed if unique creation is required |
| Paging duplicates/drops data or mixes tenants | Query/paging integration test | Checks partition, ordering, and paging token |
| Timeouts increase under heavy load | Load and topology tests | Need to inspect partitions, consistency, retries, and latency |

## 10. Checklist Before Considering a Cassandra Feature Tested

1. Critical business rules have unit tests for standard cases, edge cases, and invariants; Cassandra does not need to be started to verify calculations.
2. Use cases have orchestration tests confirming no writes occur on invalid data and clear behavior on retries/key conflicts.
3. Entities, `@PrimaryKey`/`@PrimaryKeyClass`, column names, `decimal`/`uuid`/`timestamp` types, and custom converters have round-trip tests.
4. Repositories, `CassandraTemplate`, and critical CQL queries run against real Cassandra with a project-controlled schema.
5. Idempotency requirements are verified using `IF NOT EXISTS`/LWT and reading data back, not merely mocking `save` results.
6. Queries using exact partition keys, paging state, partition bounds, and handling of data changes between pages are verified.
7. Consistency levels, retries, timeouts, and fault tolerance are tested in an environment with a representative topology when required by business needs.
8. Load and performance metrics are compared against an appropriate baseline; do not extrapolate production performance from a single-node container.

**Key takeaway:** business logic tests answer "does it calculate right?", mapping tests answer "is data mapped right?", and Cassandra integration tests answer "do CQL and distributed mechanisms fulfill the contract?". Clear layering catches bugs in the right place, keeps the unit suite fast, and ensures critical decisions about partition keys, consistency, paging, LWT, and performance are proven on the appropriate storage system.
