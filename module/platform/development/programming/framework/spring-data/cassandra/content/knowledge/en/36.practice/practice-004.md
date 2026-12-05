# Practice: Implementing Parameterized CQL Queries via @Query or CqlTemplate

In **Spring Data Cassandra**, parameterized CQL queries separate **statement structure** from **runtime values**. Instead of concatenating customer IDs, UUIDs, or statuses into a CQL string, the application uses bind markers and lets the framework/Java Driver pass values with the proper data types. This approach prevents syntax errors, reduces CQL injection risks, can leverage prepared statements, and clarifies which parameters belong to which query.

This exercise belongs to the **Practice** chapter of the `SPRING_DATA_CASSANDRA` module. Learners will build a query-driven table, map an entity, implement parameterized queries using **`@Query` on `CassandraRepository`** and **`CqlTemplate`**, and write integration tests running against real Cassandra. The exercise also explains Cassandra-specific constraints: querying properly by partition key, understanding pagination and consistency, and never using bind markers to replace table/column names or mask an unsuitable data model.

> **Example scope:** Java 17, Spring Boot 3.x, Spring Data Cassandra using Java Driver 4.x, JUnit Jupiter, and Testcontainers 1.x for illustration. Some dependency names or APIs differ across version branches. Pick consistent versions via your project BOM and check APIs if using newer Spring Boot/Testcontainers releases.

## 1. Objectives and Expected Outcomes

Upon completion, you will be able to:

1. Write CQL with `?` placeholders for **values** supplied by callers.
2. Use `@Query` with Spring Data Cassandra's positional syntax `?0`, `?1`.
3. Use `CqlTemplate` with `?` bind markers, map `Row` to a read-only DTO, and run parameterized updates.
4. Understand the differences between `CqlTemplate`, `CassandraTemplate`, and `CqlSession`.
5. Verify CQL queries include partition key predicates, avoiding `ALLOW FILTERING` just to make a query execute.
6. Write tests confirming both query paths return identical data and handle missing-row cases.
7. Spot risks such as `UPDATE` creating unintended rows, fetching excessive columns, or concatenating raw input strings.

The deliverable of this practice is a small feature for an order service:

- Fetch an order by `order_id` from a repository using `@Query`.
- Fetch an order summary using `CqlTemplate`.
- Change `order_state` via parameterized CQL.
- Provide integration tests proving data is actually persisted to and read from Cassandra.

## 2. Problem Statement and Query-First Table Design

Suppose an API requirement states: "given an order's ID, read the order's state and total amount." The Cassandra table must directly serve lookup by `order_id`:

~~~sql
CREATE KEYSPACE IF NOT EXISTS shop
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS shop.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    order_state text,
    total_cents bigint
);
~~~

In this example:

- `order_id` is the **partition key**. The query `WHERE order_id = ?` targets one partition.
- `customer_id`, `order_state`, and `total_cents` are regular data columns.
- `bigint` maps cleanly to Java `Long`; store monetary totals in the smallest currency unit to avoid floating-point rounding.
- `SimpleStrategy` with RF=1 is only for a single-node practice environment. Multi-datacenter production clusters require an appropriate replication strategy such as `NetworkTopologyStrategy` and a tailored replication factor.

**Do not use this table to list all orders of a customer with `WHERE customer_id = ?`.** Because `customer_id` is not the partition key, that query does not fit this table. If the application needs "customer orders by day," design an additional query-driven table such as `orders_by_customer_day` with an appropriate composite partition key and clustering key.

### Allowed vs. Unsuitable CQL

~~~sql
-- Good: targets exactly one partition.
SELECT order_id, order_state, total_cents
FROM shop.orders_by_id
WHERE order_id = ?;

-- Unsuitable for this table: customer_id is not part of the primary key.
SELECT order_id, order_state
FROM shop.orders_by_id
WHERE customer_id = ?;
~~~

Parameterization does not alter Cassandra's partition selection rules. A properly typed bound CQL statement can still be invalid or perform poorly if the table does not support the access pattern.

## 3. Preparing the Spring Boot Project

Basic Gradle Groovy DSL dependencies:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:cassandra'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

The example uses **Testcontainers 1.x** with the `org.testcontainers:cassandra` module and `org.testcontainers.containers.CassandraContainer` import. In Testcontainers 2.x, Cassandra modules/imports changed; use a consistent dependency set for your actual version. Projects not using the Spring Boot BOM must lock compatible versions explicitly.

Cassandra configuration when running against an external cluster outside Docker tests:

~~~yaml
spring:
  cassandra:
    contact-points:
      - localhost:9042
    local-datacenter: datacenter1
    keyspace-name: shop
    schema-action: NONE
~~~

Host/port values and datacenter name are examples; in the integration tests below, Testcontainers provides the runtime endpoint and datacenter. `schema-action: NONE` indicates the schema is managed via scripts/migrations rather than letting the application auto-create or drop tables.

You need a Spring Boot application class with all classes in the same package or subpackages for component scanning to work:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

When running tests, you need a Docker Engine or Testcontainers-supported container runtime with enough CPU/RAM for Cassandra to start.

## 4. Entity Mapping for the orders_by_id Table

Create `CustomerOrder.java`:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class CustomerOrder {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    @Column("order_state")
    private String orderState;

    @Column("total_cents")
    private Long totalCents;

    public CustomerOrder() {
    }

    public CustomerOrder(UUID orderId, UUID customerId,
                         String orderState, Long totalCents) {
        this.orderId = orderId;
        this.customerId = customerId;
        this.orderState = orderState;
        this.totalCents = totalCents;
    }

    public UUID getOrderId() {
        return orderId;
    }

    public void setOrderId(UUID orderId) {
        this.orderId = orderId;
    }

    public UUID getCustomerId() {
        return customerId;
    }

    public void setCustomerId(UUID customerId) {
        this.customerId = customerId;
    }

    public String getOrderState() {
        return orderState;
    }

    public void setOrderState(String orderState) {
        this.orderState = orderState;
    }

    public Long getTotalCents() {
        return totalCents;
    }

    public void setTotalCents(Long totalCents) {
        this.totalCents = totalCents;
    }
}
~~~

Full mapping enables the repository to read and write the entity. For an API returning only state and total amount, we can read **fewer columns** via `CqlTemplate` and map a dedicated DTO.

Never fetch a partially populated entity and then pass it to `save()` as if it were complete: unloaded fields may be `null`, and the effect of writing `null` depends on query/write options. A read-only DTO reduces the risk of accidentally overwriting data.

## 5. Approach 1: @Query in CassandraRepository

Create `CustomerOrderRepository.java`:

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface CustomerOrderRepository
        extends CassandraRepository<CustomerOrder, UUID> {

    @Query("SELECT * FROM orders_by_id WHERE order_id = ?0")
    Optional<CustomerOrder> findViaCql(UUID orderId);
}
~~~

Explanation:

- `@Query` specifies explicit CQL rather than having Spring Data derive a query from the method name.
- `?0` refers to the Java method parameter at **position 0**, here `orderId`. Spring Data handles this marker and binds the value at execution time.
- The UUID value is bound as a CQL value; **do not wrap `?0` in single quotes**.
- `Optional<CustomerOrder>` represents the case where no row is found.
- If the sole goal is primary-key lookup, `findById(orderId)` already exists on `CassandraRepository`. `@Query` is used here to practice custom CQL queries, not because default CRUD cannot do it.

Example service call:

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class OrderLookupService {

    private final CustomerOrderRepository repository;

    public OrderLookupService(CustomerOrderRepository repository) {
        this.repository = repository;
    }

    public Optional<CustomerOrder> findFullOrder(UUID orderId) {
        return repository.findViaCql(orderId);
    }
}
~~~

### Adding a Second Parameter When the Schema Has a Composite Key

The basic exercise uses a single `order_id` key, so one parameter suffices. For a different table with primary key `((customer_id), order_id)`, the positional parameter syntax would be:

~~~java
// Separate example for a composite-key table, not directly applicable
// to the orders_by_id schema above.
@Query("""
    SELECT * FROM orders_by_customer
    WHERE customer_id = ?0 AND order_id = ?1
    """)
List<CustomerOrderByCustomer> findByCustomerAndOrder(
    UUID customerId, UUID orderId);
~~~

In this illustrative snippet, `CustomerOrderByCustomer` is an entity mapped to **another table** with its corresponding key; define that class if implementing the extension. Positional numbering `?0` and `?1` matches method parameter order, unlike `CqlTemplate`'s plain CQL `?` marker.

Never replace `?0` with string interpolation from a controller like `"... WHERE order_id = " + input`. Beyond security risks, doing so makes type binding hard to control.

## 6. Approach 2: CqlTemplate for Reading a Lean DTO

`CqlTemplate` resides in package `org.springframework.data.cassandra.core.cql`. It provides an API to execute CQL and map directly from `Row`, rather than always requiring a full entity.

Create a read-only DTO:

~~~java
import java.util.UUID;

public record OrderSummary(
    UUID orderId,
    String orderState,
    Long totalCents
) {}
~~~

Create the `OrderSummaryReader.java` component:

~~~java
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.CqlTemplate;
import org.springframework.stereotype.Component;

@Component
public class OrderSummaryReader {

    private static final String FIND_BY_ID = """
        SELECT order_id, order_state, total_cents
        FROM shop.orders_by_id
        WHERE order_id = ?
        """;

    private final CqlTemplate cqlTemplate;

    public OrderSummaryReader(CqlTemplate cqlTemplate) {
        this.cqlTemplate = cqlTemplate;
    }

    public Optional<OrderSummary> findSummary(UUID orderId) {
        List<OrderSummary> rows = cqlTemplate.query(
            FIND_BY_ID,
            (row, rowNum) -> new OrderSummary(
                row.getUuid("order_id"),
                row.getString("order_state"),
                row.isNull("total_cents")
                    ? null
                    : row.getLong("total_cents")
            ),
            orderId
        );

        return rows.stream().findFirst();
    }
}
~~~

In this call:

- `?` in the CQL string is a **bind marker**.
- The `orderId` argument at the end of `query(...)` is bound positionally to the marker.
- `RowMapper` reads only the three selected columns, matching `OrderSummary`.
- `row.isNull("total_cents")` distinguishes an unset column from `0L` when business logic cares about the difference.
- When there are no results, the method returns `Optional.empty()`.

This variant is beneficial when only a summary is needed for a response. It avoids creating a partially populated entity that might later be misused as a write object.

### If the Project Does Not Yet Have a CqlTemplate Bean

Depending on how Spring Data Cassandra is configured, a `CqlTemplate` bean may already be registered. If not, you can configure a shared bean from the Spring-managed `CqlSession`:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.cql.CqlTemplate;

@Configuration
class CqlAccessConfiguration {

    @Bean
    CqlTemplate cqlTemplate(CqlSession session) {
        return new CqlTemplate(session);
    }
}
~~~

**Only add this configuration if genuinely needed.** Registering a duplicate bean alongside auto-configuration can cause dependency injection ambiguity. Never instantiate a new `CqlSession` per repository call; the session should be shared and closed with the Spring context lifecycle.

### How Does CqlTemplate Differ from CassandraTemplate?

| API | Strengths | Mapping Level |
| --- | --- | --- |
| `CassandraRepository` and `@Query` | Repository interface, CRUD, and CQL queries declared on methods | Spring Data entity / projection mapping |
| `CassandraTemplate` | Entity operations and Spring Data query/update APIs | Typically uses entity mapping, conversions, and table metadata |
| `CqlTemplate` | Lower-level CQL execution, bind parameters, RowMapper | You decide how rows are mapped |
| `CqlSession` | Direct Java Driver API, prepared/bound statements, detailed paging | Manual management of CQL, rows/results, and options |

Within one application, you can use repositories for standard operations and `CqlTemplate` for specialized read paths. Choose the simplest abstraction that satisfies the access pattern and required level of control.

## 7. Updating Values Using CqlTemplate with Parameters

Consider the scenario where an order already exists and needs its state changed. Add a method in a write-focused component or dedicated write service:

~~~java
import java.util.Set;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.CqlTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderStateWriter {

    private static final Set<String> ALLOWED_STATES =
        Set.of("NEW", "CONFIRMED", "CANCELLED");

    private final CqlTemplate cqlTemplate;

    public OrderStateWriter(CqlTemplate cqlTemplate) {
        this.cqlTemplate = cqlTemplate;
    }

    public void changeState(UUID orderId, String newState) {
        if (orderId == null || !ALLOWED_STATES.contains(newState)) {
            throw new IllegalArgumentException("Invalid order or state");
        }

        cqlTemplate.execute(
            "UPDATE shop.orders_by_id " +
            "SET order_state = ? WHERE order_id = ?",
            newState,
            orderId
        );
    }
}
~~~

Here there are **two `?` markers**: the first receives `newState`, and the second receives `orderId`. Parameter positions must match CQL order exactly. Concatenating two **developer-controlled constant strings** for formatting does not inject user data into CQL syntax; avoid concatenating runtime variables into CQL strings.

**Important limitation:** Cassandra `UPDATE` has **upsert** semantics. If `orderId` does not yet exist, the statement above can create a new partition/row containing only `order_state`. Consequently, an API that must "update only if the order exists" requires an explicit business contract, or an appropriate conditional update checking the `[applied]` column of a lightweight transaction (LWT) when atomicity is genuinely needed. A separate `SELECT` followed by `UPDATE` **does not** prevent race conditions between concurrent requests.

In the baseline exercise, we will call `changeState` **only on orders that have already been created**. Do not assume this method enforces existence or valid state transitions merely because it uses parameter binding.

## 8. Why Direct String Concatenation Is Unsuitable

Example to avoid:

~~~java
String cql = "SELECT * FROM shop.orders_by_id " +
    "WHERE order_id = " + userSuppliedId;
~~~

Besides the risk of injecting untrusted input into the query structure, this easily causes syntax errors, confuses UUIDs with text literals, and turns every distinct value into a different CQL string.

Proper way with `CqlTemplate`:

~~~java
cqlTemplate.query(
    "SELECT order_id FROM shop.orders_by_id WHERE order_id = ?",
    (row, rowNum) -> row.getUuid("order_id"),
    orderId
);
~~~

Or with `@Query`:

~~~java
@Query("SELECT * FROM orders_by_id WHERE order_id = ?0")
Optional<CustomerOrder> findViaCql(UUID orderId);
~~~

**Never write** `WHERE order_id = '?0'` or `WHERE order_id = '?'`. Quotes turn the marker into a literal string rather than a bind placeholder, or cause the query parser to behave unexpectedly.

### Markers Only Replace Values, Never Identifiers

Wrong idea:

~~~sql
SELECT * FROM ? WHERE order_id = ?;
SELECT ? FROM shop.orders_by_id WHERE order_id = ?;
~~~

Bind markers cannot arbitrarily parameterize **table names** or **column names**. Those identifiers are part of CQL syntax.

If the application must choose among several valid tables, it must use a **predefined allowlist**:

~~~java
String table = switch (view) {
    case "by-id" -> "shop.orders_by_id";
    case "by-customer-day" -> "shop.orders_by_customer_day";
    default -> throw new IllegalArgumentException("Unsupported view");
};
// The second table is only an example of a separately created read model.
// Values passed to WHERE must still use bind markers.
~~~

Never use a raw `view` parameter from a request as a table name. In Cassandra, selecting a table also directly ties to partition keys and access patterns, not merely validating a string name.

### Bind Markers Do Not Replace Business Authorization

Parameter binding does not verify whether the HTTP caller is allowed to view that order. In a multi-tenant service, enforce tenant/access checks in the business layer or design tables with tenant IDs in the partition key as appropriate. A syntactically safe query can still leak data if authorization is skipped.

## 9. Preparing Schema and Sample Data

Save the following script in **`src/test/resources/cassandra/schema.cql`**:

~~~sql
CREATE KEYSPACE IF NOT EXISTS shop
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS shop.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    order_state text,
    total_cents bigint
);
~~~

Test directly in `cqlsh` if Cassandra is running:

~~~sql
INSERT INTO shop.orders_by_id (
    order_id, customer_id, order_state, total_cents
) VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    'NEW',
    125000
);

SELECT order_state, total_cents
FROM shop.orders_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111;
~~~

The value `125000` represents **125,000 minor units** (e.g., cents for currencies with decimal subdivisions); do not infer a currency unit when the data carries no currency field.

In a practice environment with Testcontainers, we do not need manual `cqlsh` inserts: tests create rows with random UUIDs, read them back, and delete them after each test case.

## 10. Writing Integration Tests on Real Cassandra

A unit test mocking `CqlTemplate` only confirms the method was called; it does not prove the CQL matches the schema or that bind markers use compatible types. To verify the whole flow, use `CassandraContainer` to launch real Cassandra in Docker.

Example `ParameterizedCqlIT.java`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest(properties = "spring.cassandra.schema-action=NONE")
class ParameterizedCqlIT {

    @Container
    static final CassandraContainer<?> CASSANDRA =
        new CassandraContainer<>(
            DockerImageName.parse("cassandra:4.1")
        ).withInitScript("cassandra/schema.cql");

    @DynamicPropertySource
    static void cassandraProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.cassandra.contact-points",
            CASSANDRA::getHost);
        registry.add("spring.cassandra.port",
            () -> CASSANDRA.getMappedPort(9042));
        registry.add("spring.cassandra.local-datacenter",
            CASSANDRA::getLocalDatacenter);
        registry.add("spring.cassandra.keyspace-name",
            () -> "shop");
    }

    @Autowired
    CustomerOrderRepository repository;

    @Autowired
    OrderSummaryReader summaryReader;

    @Autowired
    OrderStateWriter stateWriter;

    @Test
    void queryAndTemplateReturnSameOrder() {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        repository.save(
            new CustomerOrder(orderId, customerId, "NEW", 125000L)
        );

        try {
            CustomerOrder fromRepository =
                repository.findViaCql(orderId).orElseThrow();

            OrderSummary fromTemplate =
                summaryReader.findSummary(orderId).orElseThrow();

            assertThat(fromRepository.getOrderId())
                .isEqualTo(orderId);
            assertThat(fromTemplate.orderId())
                .isEqualTo(orderId);
            assertThat(fromTemplate.orderState())
                .isEqualTo("NEW");
            assertThat(fromTemplate.totalCents())
                .isEqualTo(125000L);

            stateWriter.changeState(orderId, "CONFIRMED");

            assertThat(repository.findViaCql(orderId)
                .orElseThrow().getOrderState())
                .isEqualTo("CONFIRMED");
        } finally {
            repository.deleteById(orderId);
        }
    }

    @Test
    void missingOrderReturnsEmpty() {
        UUID missingId = UUID.randomUUID();

        assertThat(repository.findViaCql(missingId)).isEmpty();
        assertThat(summaryReader.findSummary(missingId)).isEmpty();
    }
}
~~~

What the test verifies:

1. `repository.save(...)` writes data via Spring Data Cassandra.
2. `@Query` reads the right row by partition key.
3. `CqlTemplate` accepts parameters, reads three columns, and maps them to a DTO.
4. `UPDATE ... SET order_state = ? WHERE order_id = ?` updates the target field.
5. Querying with a non-existent UUID returns `Optional.empty()` on both paths.
6. Test data is deleted by ID even if assertions fail.

Cassandra startup time can be noticeable. `@Container static` allows a test class to reuse the container across test methods. Do not assume other test classes automatically share the same container, and mind Spring context caching if changing how containers are shared across classes.

**Note:** With Testcontainers, never hardcode the mapped host port to `localhost:9042`. `getHost()` and `getMappedPort(9042)` return the actual endpoint accessed by the test JVM. `getLocalDatacenter()` ensures Spring/the driver uses the container's datacenter.

### Signs of Success

- The Spring Boot context starts and connects to the container.
- The init script creates the keyspace/table before repositories run.
- Read/write tests do not throw `InvalidQueryException`, mapping exceptions, or connection errors.
- Both read approaches return the same `orderId`, state, and total amount.
- After cleanup, the test record is gone from Cassandra.

If the test fails to run because the runner lacks Docker, that is an **environment condition error**, not proof that the CQL is wrong. Check the Docker daemon, permissions, resources, and image registry before modifying queries.

## 11. Query Error Handling and Exceptions

Possible errors:

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `InvalidQueryException` for unknown column | CQL column name mismatches schema | Compare DDL, mappings, and query |
| `InvalidQueryException` for missing primary key | Query lacks valid partition key restriction | Change access pattern or design a new table |
| Marker count mismatch | Number of `?`/`?0` mismatches argument count | Verify order and count of bind values |
| Type mismatch | Passing `String` instead of `UUID`/`Long` or wrong mapped type | Bind matching Java/CQL data types |
| Result fails to map | RowMapper reads a column absent from `SELECT` | Select required columns or fix the mapper |
| Row not found | Partition key mismatch or row absent | Return `Optional.empty()`, verify ID and business scope |
| `AllNodesFailedException` | Driver cannot connect/discover a valid node | Inspect per-node child errors: DNS, TCP, TLS, auth, datacenter |
| Permission error | Cassandra role lacks `SELECT`/`MODIFY` privileges | Grant least-privilege permissions on the target table |
| UPDATE creates unexpected rows | Cassandra upserts when key does not exist | Use existence condition / appropriate business logic |

When returning errors over an API, never expose credentials, sensitive CQL bind values, or internal topology. A **service** Cassandra authentication failure does not automatically mean the HTTP user needs to log in again.

## 12. Performance and Pagination Considerations for Parameterized Queries

Using bind markers alone does not guarantee performance. Simultaneously verify:

- **Partition key:** the query here uses `WHERE order_id = ?`, hitting one partition. If lookups by `customer_id` are required, create a suitable read model.
- **Projection:** `CqlTemplate` reads only the three columns needed for `OrderSummary`, avoiding transferring unnecessary payload.
- **Row count:** this exercise returns at most one row due to the primary key. For partition-keyed list tables, add a sensible `LIMIT` and use driver/Spring Data Cassandra paging state.
- **Prepared statements:** both Spring Data binding and `CqlTemplate` can leverage CQL preparation/execution mechanisms depending on API/version; avoid generating unboundedly many distinct statements with varying table names or predicates.
- **Consistency level:** must align with replication factor and business read/write guarantees. Single-node RF=1 in Testcontainers does not test production quorum/failover.
- **Timeouts and retries:** a write timeout does not prove the data was not written. When retrying, consider idempotency; never retry indefinitely on invalid CQL or permission errors.

When querying multiple rows, distinguish `LIMIT` from driver page size. `LIMIT 50` caps the total rows returned by the CQL query; page size governs how many rows the driver fetches per round trip. If code iterates over the entire `ResultSet`, the driver may fetch multiple pages, so page size alone does not cap HTTP response size.

## 13. Extending the Practice

### Exercise A — Add a Multi-Predicate Query Following Primary Key Rules

Requirement: find all orders for a customer **within one day**. Do not try writing `WHERE customer_id = ?` on `orders_by_id`.

Proposed separate table:

~~~sql
CREATE TABLE shop.orders_by_customer_day (
    customer_id uuid,
    order_day date,
    placed_at timestamp,
    order_id uuid,
    order_state text,
    total_cents bigint,
    PRIMARY KEY ((customer_id, order_day), placed_at, order_id)
) WITH CLUSTERING ORDER BY (placed_at DESC, order_id ASC);
~~~

Parameterized query:

~~~sql
SELECT placed_at, order_id, order_state, total_cents
FROM shop.orders_by_customer_day
WHERE customer_id = ?
  AND order_day = ?
LIMIT 20;
~~~

This table bounds partitions by **`(customer_id, order_day)`**. Implement a matching composite-key entity, use `@Query` with `?0`/`?1` or `CqlTemplate` with two `?` markers, and write a test with two customers proving data does not mix.

To span multiple days, the application must query multiple partitions and paginate/merge bounded results; never assume a single query missing the partition key with `LIMIT 20` is sufficient.

### Exercise B — Checking Binding Order

Intentionally swap the two arguments in `changeState`:

~~~java
// Wrong: parameter types do not match the markers.
cqlTemplate.execute(
    "UPDATE shop.orders_by_id " +
    "SET order_state = ? WHERE order_id = ?",
    orderId,
    newState
);
~~~

Run the test to observe the CQL data type error. Fix the order back to `newState, orderId` and confirm the test passes.

### Exercise C — Adding an Existence Condition

Requirement: change state **only if the order exists**. Explore the CQL statement:

~~~sql
UPDATE shop.orders_by_id
SET order_state = ?
WHERE order_id = ?
IF EXISTS;
~~~

This is a **lightweight transaction (LWT)**. Use an API returning a result where you can read the `[applied]` column and verify it before reporting success. `IF EXISTS` increases cost and latency compared to normal updates; use it only when the business contract truly requires conditional atomicity.

### Exercise D — Evaluating Column Projection

Add a very long `shipping_note text` column to the table. Measure and compare response/payload sizes when:

1. Repository returns the full entity via `SELECT *`.
2. `CqlTemplate` returns only `order_id`, `order_state`, and `total_cents`.

Understand that selecting fewer columns definitely reduces data **returned over the wire**, while server-side disk I/O savings in Cassandra also depend on storage structure, caches, and column sizes; measure on a representative workload.

## 14. Self-Assessment Criteria

| Criterion | Passing Standard |
| --- | --- |
| Parameterized CQL | Request data is never concatenated directly into queries |
| `@Query` | Uses `?0` positionally, returns `Optional<CustomerOrder>` |
| `CqlTemplate` | Uses `?` and RowMapper, returns a DTO with only needed fields |
| Schema | Partition key matches `WHERE` predicates |
| Data reads | Both repository and template return matching values |
| Data writes | Updates bind arguments in exact order; tests verify state |
| Absent rows | Does not throw null errors when ID is missing |
| Isolation | Separate test UUIDs; cleanup by primary key |
| Security | No arbitrary identifier/input concatenation; business authorization enforced |
| Operations | Query bounds, timeouts, and retries match operational semantics |

## 15. Completion Checklist

- [ ] Schema `shop.orders_by_id` is created with the correct `order_id` partition key.
- [ ] `CustomerOrder` entity mapping and `CustomerOrderRepository` work against real Cassandra.
- [ ] `@Query` uses `?0` properly without enclosing markers in single quotes.
- [ ] `CqlTemplate.query(...)` uses `?` bind markers and mapper reads exact columns.
- [ ] `CqlTemplate.execute(...)` updates `order_state` and `order_id` properly.
- [ ] Understand that unconditional `UPDATE` can upsert when a row does not yet exist.
- [ ] Bind markers are never used for table/column names, nor `ALLOW FILTERING` to compensate for partition key errors.
- [ ] Integration tests executed in a Docker environment testing both existing and missing IDs.
- [ ] `CqlSession` is not created per request; Testcontainers endpoints are resolved dynamically.
- [ ] When reads by `customer_id` are needed, an appropriate query-driven table/read model is planned.
- [ ] Consistency levels, paging, and production performance are verified separately on a representative cluster.

**Takeaway:** `@Query` and `CqlTemplate` both execute **parameterized CQL**, at two different levels of abstraction: `@Query` attaches queries to repositories, while `CqlTemplate` gives you direct control over reading columns and mapping results. In Cassandra, a valid query also requires an appropriate **partition key, data bounds, and business contract**. Verify both read and write paths using real data and tests.
