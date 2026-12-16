# Separating Test Seed Data from Product Migrations

## 1. The Problem: Why a Database That "Starts Up" Is Not Enough

A Spring Boot integration test can spin up PostgreSQL via Testcontainers, boot the application context, run Flyway migrations, and then have JUnit send HTTP requests to the API. Yet if test-only data gets stuffed into product migrations, misleading outcomes follow:

- CI already has customer `C-TEST` and product `SKU-DEMO`, so tests always pass without creating their own fixtures.
- Staging and production also receive unwanted `TEST` records if they run the same migrations.
- A test passes when run alone but fails when the suite concurrently modifies or deletes shared seed records.
- On every run, it becomes unclear which data came from migrations and which was left behind by a previous test case.
- Developers edit an already-deployed migration just to tweak a fixture, breaking Flyway/Liquibase checksums.

This is a **data separation-of-concerns mistake**, not merely a file-placement issue. Migrations are responsible for bringing **the schema and mandatory product data** to a versioned, deployable state. Test seeds/fixtures are responsible for creating **the initial conditions specific to a test**, with a short lifecycle and strict isolation.

This lesson belongs to the **Schema and Migration** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. We study integration testing of real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to produce stable CI suites.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **schema migrations**, **product reference data**, **data backfills**, and **test seeds/fixtures**.
2. Decide which data belongs in Flyway/Liquibase migrations and which should only be created inside tests.
3. Design the lifecycle: fresh container → migrate schema → seed test → execute/verify → rollback or cleanup.
4. Organize `@Sql`, JUnit setup, `JdbcTemplate`, repository fixtures, and Testcontainers without polluting product migrations.
5. Distinguish rollback in `@DataJpaTest`/`@JdbcTest` from committed data over HTTP `RANDOM_PORT`.
6. Test migrations on both a clean database **and** an upgrade path from an older schema/dataset.
7. Handle colliding fixture keys, parallel execution, data ownership, Kafka/outbox, and CI cleanup.
8. Review PRs and reject "quick seeding" shortcuts that compromise production safety or test reliability.

## 2. Four Categories of Data Changes That Must Not Be Conflated

| Category | Owner | When Does It Exist? | Examples | Where Does It Live? |
|---|---|---|---|---|
| **Schema migration** | Product / DB team | Persists after deployment | Create `orders` table, add indexes, FK constraints | Product Flyway/Liquibase migrations |
| **Required reference data** | Product / domain | Needed in every applicable environment | Status codes `CREATED`, `PAID`, `CANCELLED` if truly domain reference data | Versioned migrations or agreed reference-data management |
| **Data migration / backfill** | Product / operations | Transforms existing data | Populate `normalized_email` from `email`, map old status codes | Planned migration/backfill safe for existing data |
| **Test seed / fixture** | Individual test or suite | Only during test lifecycle | Customer `IT-...`, specific SKU, pre-existing order for a test | `src/test/resources`, JUnit setup, or test fixture factory |

**Reference data** does not automatically mean "test seed." If `order_status_codes` is required for the production application to run, inserting stable business codes can be a **valid product migration**. If a sample order `ORD-TEST-001` only supports a JUnit assertion, it must never be mandatory product data.

Some systems keep reference data in a dedicated configuration service or independently operated catalog rather than seeding via migrations. What matters is **ownership and lifecycle**, not forcing all reference data into SQL.

### Quick Decision Questions

Ask in order:

1. **Does production with zero tests running need this record?** If no, it does not belong in product migrations.
2. **Does the record carry fake IDs, emails, amounts, customers, or API tokens strictly for testing?** That is a fixture.
3. **Would changing this record alter the business contract across all environments?** Likely reference data, requiring product versioning/review.
4. **Does it exist to convert legacy data into a new structure?** That is a backfill, not a fixture.
5. **Must it be reset between two JUnit methods?** If yes, it almost certainly belongs under test management.

## 3. Correct Lifecycle Diagram: Migrations Do Not Own Fixtures

~~~mermaid
flowchart TD
    A["JUnit/CI starts"] --> B["PostgreSQL Testcontainers"]
    B --> C["Flyway / Liquibase: product migrations"]
    C --> D["Schema + required reference data"]
    D --> E["Test-owned fixtures"]
    E --> F["Real API/service/repository"]
    F --> G["Assert DB, HTTP, outbox, Kafka per scope"]
    G --> H["Rollback / owner-scoped cleanup / destroy DB"]
    H --> I["Test ends"]
    X["Production deployment"] --> Y["Same product migrations"]
    Y --> Z["Production schema + product data"]
    E -. "Never enters" .-> Z
~~~

Production and test paths **share the product migration source**, because the real schema is exactly what integration tests must verify. Yet they **do not share test-only fixture sources**.

Mental model:

~~~text
Reliable test result
= (real, versioned product migrations)
+ (mandatory, explicitly managed domain data)
+ (isolated fixtures set up by the test)
+ (real API/service invocations under verification)
+ (post-transaction assertions and lifecycle-accurate cleanup)
~~~

Replacing real migrations with `hibernate.hbm2ddl.auto=create` in every test misses versioned migration defects; conversely, putting fake data into migrations to avoid writing fixtures loses environment control and creates hidden state dependencies.

## 4. Running Example: An Order System

A Spring Boot application handles:

~~~mermaid
flowchart LR
    H["POST /orders"] --> S["OrderService"]
    S --> P[("PostgreSQL: products, orders")]
    S --> O[("outbox_events")]
    O --> K["Outbox publisher → Kafka"]
    S --> E["Shipping HTTP client"]
    E --> W["Shipping stub in test"]
~~~

Assumptions:

- On `POST /orders`, the service checks inventory in `products`.
- In a single PostgreSQL transaction, it inserts `orders` and `order_items`, decrements stock, and writes `outbox_events`.
- A publisher reads the outbox to send an `OrderCreated` event to Kafka.
- Shipping cost comes from a real HTTP client or is swapped at an appropriate test boundary.
- Every test generates its own `sku` and `requestKey` to avoid colliding with other fixtures.

**Schema**, foreign keys, check constraints, unique request keys, and business statuses are product elements. A product `IT-SKU-...`, fake customer `C-IT`, or an existing order for a retry test is a fixture for **one test**, not a migration.

## 5. Resource Layout Separating Flyway and Fixtures

Logical layout of a project using Flyway:

~~~text
src/
  main/
    resources/
      db/
        migration/
          V1__create_order_tables.sql
          V2__seed_order_status_codes.sql
          V3__add_order_request_index.sql
  test/
    resources/
      fixtures/
        order-repository-seed.sql
        order-repository-extra-cases.sql
      application-it.yml
  test/
    java/
      example/
        OrderRepositoryIT.java
        OrderApiIT.java
~~~

Meaning:

- `src/main/resources/db/migration/`: versioned migrations that production must execute.
- `src/test/resources/fixtures/`: test-only data applied **explicitly** via `@Sql` or JUnit setup.
- `application-it.yml`: test configuration such as profiles and flags; contains no real passwords or dangerous default "shared database."
- JUnit classes decide which fixtures are created and when they are cleaned up.

This is strictly a **project organization template**, not an instruction to create these files right now. When applied, directory names may vary, but **never put test fixtures into a location scanned by Flyway as product migrations**. If Flyway is configured to scan `classpath:db/migration`, adding `src/test/resources/db/migration/V99__seed_test.sql` lets it execute in tests, blurring ownership or masking schema bugs. Worse, if test files ever slip into a product artifact, test seeds could deploy into production.

### Initialization Order to Guarantee

~~~text
1. PostgreSQL container starts and becomes ready.
2. Spring obtains JDBC URL/user/password from container.
3. Flyway/Liquibase runs all configured product migrations.
4. Test infrastructure initializes.
5. Test fixtures are inserted under appropriate transaction/lifecycle rules.
6. JUnit invokes repository or HTTP API and asserts.
7. Test rolls back, deletes owned data, or destroys its dedicated database.
~~~

A `@BeforeAll` calling `jdbc.update(...)` might run too late, too early, or in the wrong transaction depending on setup; never assume it is always the best place to seed. Choose `@Sql`, `@BeforeEach`, or a fixture factory with a verified lifecycle.

## 6. Product Migrations: Only Required Schema and Reference Data

### 6.1. Example V1 Creating Real Tables and Constraints

A hypothetical product migration `V1__create_order_tables.sql` for PostgreSQL:

~~~sql
CREATE TABLE order_status_codes (
    code VARCHAR(20) PRIMARY KEY,
    label VARCHAR(100) NOT NULL
);

CREATE TABLE products (
    sku VARCHAR(100) PRIMARY KEY,
    price NUMERIC(14, 2) NOT NULL CHECK (price >= 0),
    stock INTEGER NOT NULL CHECK (stock >= 0)
);

CREATE TABLE orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    request_key VARCHAR(120) NOT NULL UNIQUE,
    customer_id VARCHAR(60) NOT NULL,
    status VARCHAR(20) NOT NULL
        REFERENCES order_status_codes(code),
    total_amount NUMERIC(14, 2) NOT NULL CHECK (total_amount >= 0)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(id),
    sku VARCHAR(100) NOT NULL REFERENCES products(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, sku)
);

CREATE TABLE outbox_events (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(id),
    request_key VARCHAR(120) NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    published BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_events(published, id);
~~~

V1 holds production-meaningful DDL and constraints. An integration test running against real PostgreSQL can catch a service trying to write `quantity=0` or `stock=-1` being rejected by the DB—something mock repositories cannot verify.

### 6.2. V2 Adding Product-Owned Reference Data

Suppose status codes are modeled as a reference table that the production application **needs** in order to create orders:

~~~sql
-- V2__seed_order_status_codes.sql
INSERT INTO order_status_codes(code, label) VALUES
    ('CREATED', 'Created'),
    ('PAID', 'Paid'),
    ('CANCELLED', 'Cancelled');
~~~

This is a valid product migration **if** status codes and labels belong to the shared domain contract across all environments. If the application stores statuses via enum/check constraints or fetches catalogs from another source, do not create this table/seed just to follow the example.

A versioned migration is tracked in Flyway history and executed once per version. Never edit a deployed V2 file just to tweak a label or add a test case; create a new product migration when the real domain changes.

### 6.3. What Must Never Enter Product Migrations

~~~sql
-- ANTI-EXAMPLE: JUnit-only data, does not belong in production.
INSERT INTO products(sku, price, stock)
VALUES ('IT-ONLY-BOOK', 100000.00, 100);

INSERT INTO orders(
    request_key, customer_id, status, total_amount
)
VALUES ('IT-ORDER-001', 'CUSTOMER-TEST', 'CREATED', 100000.00);
~~~

If these statements appear in core migrations, production can end up with fake products and orders. Some systems ship demo data as an explicit product feature; when so, it must be governed as a controlled product/environment decision, **never** disguised as a JUnit fixture.

## 7. Test Fixtures: Must Belong to the Test Case with a Clear Oracle

Good fixtures describe necessary input preconditions and support independent assertions.

For example, the test "creating an order decrements stock and writes outbox" needs:

- An SKU with sufficient stock, price 100,000.
- A fresh request key not yet present in the DB.
- A valid synthetic customer ID per business contract.
- A controlled shipping quote via an HTTP stub or suitable test adapter.
- No matching outbox event prior to the request.

After a successful POST, assertions must verify:

- `orders` has exactly one row for the request key.
- `total_amount` matches expectations per pricing + shipping rules.
- `stock` decremented accurately.
- `order_items` has the right SKU/quantity.
- `outbox_events` has exactly one event with the right payload/correlation keys.

A fixture that already pre-populated the completed order via migration will **hide** a bug where "the request never actually created an order." If a test seed creates the expected output row itself, the test easily passes falsely.

### Classifying Fixtures by Lifecycle

| Data | Appropriate Lifecycle | How to Clean Up |
|---|---|---|
| Records created for simple repository tests | Inside test transaction | Rollback after method |
| Records for HTTP requests handled on server thread | Committed before HTTP call | Owner-scoped cleanup or dedicated DB |
| Rows expected to be created by the service | Test output, not input fixture | Assert then clean up |
| Kafka records published by test | Dedicated test case/event | Isolated topic/group, retention/cleanup |
| WireMock response mappings | Within test stub scope | Reset stub journal or dedicated stub |
| Product reference data | Persists post-migration | Do not clean up as a fixture |
| Historical backfill data | Dedicated migration test snapshot/setup | Destroy snapshot database when done |

A single test may rely on **both types of data** simultaneously: reference codes managed by product migrations and a test-specific SKU managed by JUnit. Never delete shared reference data during teardown simply because it was present while the test ran.

## 8. `@Sql`: Choosing Explicit Seed Scripts Instead of Migration Locations

For a small repository test, you can create `src/test/resources/fixtures/order-repository-seed.sql`:

~~~sql
INSERT INTO products(sku, price, stock)
VALUES ('IT-REPO-SKU-001', 150000.00, 7);

-- Add only the exact rows needed by the repository query,
-- rather than seeding an unused "entire system" dataset.
~~~

Then declare the script with `@Sql`:

~~~java
@Sql(
    scripts = "classpath:fixtures/order-repository-seed.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
~~~

`@Sql` is a Spring TestContext mechanism for running SQL within test execution; this script **is not a Flyway migration** and does not enter Flyway schema history.

### Do You Need a Separate `@Sql` Cleanup Script?

The answer depends on the test transaction:

- With default transactional `@DataJpaTest`/`@JdbcTest`, `@Sql` typically runs inside the test-managed transaction; upon rollback, both the fixture and method changes are undone. No cleanup SQL is needed for rolled-back rows.
- If the test disables transactions or uses `@Commit`, fixtures persist post-test and require cleanup.
- With `@SpringBootTest(RANDOM_PORT)`, the server handles HTTP requests in a different transaction; rolling back the test method **does not roll back side effects committed on the server**.
- With `@SqlConfig(transactionMode=ISOLATED)`, the script runs in its own transaction and commits; you can no longer rely on method transaction rollback.
- If fixtures involve Kafka messages, S3 files, or HTTP stub request journals, PostgreSQL rollback will not clean those external resources.

**Conclusion:** identify **which transaction** the script runs in rather than treating `@Sql` as "seed and auto-clean" regardless of context.

## 9. Repository Integration Test: Real Flyway, `@Sql` Seeded in Test Transaction

Goal: prove V1/V2 migrations create the right schema/reference data, while `@Sql` adds only the repository test fixture.

The example below assumes Spring Boot, Flyway, JDBC, JUnit Jupiter, AssertJ, PostgreSQL driver, and Testcontainers; the Spring Boot JDBC slice must genuinely enable Flyway auto-configuration. Setting `spring.flyway.enabled=true` takes effect only when the Flyway dependency and auto-configuration are present.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.jdbc.JdbcTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.jdbc.Sql;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@JdbcTest(properties = "spring.flyway.enabled=true")
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@Sql(
    scripts = "classpath:fixtures/order-repository-seed.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
class OrderSeedRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;

    @Test
    void productReferenceAndFixtureAreSeparated() {
        Integer statusCodes = jdbc.queryForObject(
            "SELECT COUNT(*) FROM order_status_codes",
            Integer.class
        );

        Integer fixtureCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM products WHERE sku = ?",
            Integer.class, "IT-REPO-SKU-001"
        );

        assertThat(statusCodes).isEqualTo(3);
        assertThat(fixtureCount).isEqualTo(1);
    }

    @Test
    void eachMethodStartsWithItsOwnFixture() {
        Integer stock = jdbc.queryForObject(
            "SELECT stock FROM products WHERE sku = ?",
            Integer.class, "IT-REPO-SKU-001"
        );
        assertThat(stock).isEqualTo(7);

        jdbc.update(
            "UPDATE products SET stock = 4 WHERE sku = ?",
            "IT-REPO-SKU-001"
        );

        assertThat(jdbc.queryForObject(
            "SELECT stock FROM products WHERE sku = ?",
            Integer.class, "IT-REPO-SKU-001"
        )).isEqualTo(4);
        // @JdbcTest test transaction rollback -> next method
        // does not keep stock=4 state from this method.
    }
}
~~~

### Interpreting Proof Scope Accurately

- Real PostgreSQL starts with a dynamic URL/port.
- Provided Flyway is auto-configured, V1/V2 run before tests begin; tests read both the reference table and the product fixture.
- `@Sql` applies the fixture before each test method inside the default test-managed transaction; rollback restores the DB to pre-method state.
- Each method defines its own expectations without depending on execution order across JUnit methods.
- `@DirtiesContext(AFTER_CLASS)` is a lifecycle choice preventing reuse of a cached Spring context pointing to a stopped class-scoped container; it carries startup cost and shouldn't be applied mechanically to every test.
- If the project uses another Flyway location, migrations must match application configuration. If Flyway is not auto-configured in the slice due to version/conditions, **the test must fail or explicitly trigger migrations**, never silently let Hibernate create the schema.

**Limitation:** the two tests above do not send HTTP requests and do not prove service commit transactions or Kafka. They guard the **migration → seed → JdbcTemplate/repository** boundary. Deeper integration paths require dedicated tests with live servers and dependencies.

## 10. Three Fixture Seeding Approaches and How to Choose

| Approach | Advantages | Risks | When to Use |
|---|---|---|---|
| `@Sql` script in test resources | Readable, repeatable, separate from migrations | Static keys collide easily on shared DBs | Repository slices, small fixtures, default rollback |
| JUnit `@BeforeEach` + `JdbcTemplate`/repository | Dynamic IDs/UUIDs, parameterized setup | Must understand transactions and cleanup | HTTP integration, parallel suites |
| Test factory/builder via domain APIs | Expressive relations and invariants, reusable | May trigger unwanted business side effects | Multi-table fixtures needing domain-valid rows |
| SQL snapshot/dedicated template DB | Efficient for large datasets | Stale snapshots; must version alongside schema | Migration upgrade tests, performance tests |
| Fresh container/schema per test | Strongest isolation, no per-row cleanup needed | High startup/memory overhead | Destructive data tests, migrations, hard-to-clean races |

**No single approach fits every case.** The guiding principle is "keep fixtures as close to the test as possible, keep lifecycles explicit, and never use product migrations to hide setup."

### What Should Fixture Factories Avoid?

- Using singleton/global counters to generate IDs that parallel tests contend over.
- Hardcoding `C-TEST`, `SKU-DEMO` on a database shared across multiple classes.
- Calling business APIs to create a fixture and accidentally emitting Kafka events/emails before the main assertions start.
- Copying real production data into `seed.sql` without scrubbing sensitive information.
- Creating a huge global dataset for every test when a few cases only need one row.
- Seeding expected business outputs as well, leaving the test unable to tell what the service itself produced.

## 11. HTTP Integration Tests: Seeds Must Commit Before Real Requests

With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, Spring Boot starts an HTTP server in the test process, yet requests are handled on a **server thread** separate from the JUnit thread. Any test-method transaction does not span transactions created by the server. Consequently:

- If JUnit inserts a fixture inside an **uncommitted** transaction, the HTTP service may **not see the data**.
- If the server creates an order and commits, `@Transactional` on the test method **does not roll back that order**.
- If JUnit reruns a test with static fixture keys, leftover rows from the prior run can trigger unique constraint errors.
- If a background Kafka publisher runs while teardown deletes outbox rows, races easily occur.

Solution: generate fixtures with **unique owner IDs**, ensure input data is committed before the HTTP call, then clean up in FK order; or use a dedicated database/container for the test.

### 11.1. Spring Boot + JdbcTemplate + PostgreSQL Testcontainers Example

The example assumes the application exposes `POST /orders`, using `products`, `orders`, `order_items`, and `outbox_events` from migration V1. Illustrative contract: two items priced at 125,000 each, fixed test shipping fee 0, order total 250,000. The outbox publisher is paused **only for this test** to prevent background task contention.

Property `app.outbox.publisher.enabled=false` and interface `ShippingQuoteClient` are **hypothetical app-defined configurations/types**, not built-in Spring Boot features. In a real project, substitute actual flags and adapters or an appropriate HTTP stub.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "spring.flyway.enabled=true",
        "spring.jpa.hibernate.ddl-auto=validate",
        "app.outbox.publisher.enabled=false"
    }
)
class OrderSeedHttpIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    // Only the out-of-scope external HTTP adapter is replaced.
    @MockitoBean ShippingQuoteClient shipping;

    private String sku;
    private String requestKey;

    @BeforeEach
    void seedCommittedFixture() {
        sku = "IT-SKU-" + UUID.randomUUID();
        requestKey = "IT-REQ-" + UUID.randomUUID();

        // No @Transactional on test method:
        // plain JdbcTemplate updates commit under JDBC auto-commit
        // when no surrounding transaction exists.
        jdbc.update(
            "INSERT INTO products(sku, price, stock) VALUES (?, ?, ?)",
            sku, new BigDecimal("125000.00"), 5
        );

        when(shipping.quote("HCM", 2))
            .thenReturn(BigDecimal.ZERO);
    }

    @Test
    void createsOrderAndOutboxFromItsOwnFixture() {
        HttpHeaders headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        var request = Map.of(
            "customerId", "C-IT",
            "destinationZone", "HCM",
            "items", List.of(
                Map.of("sku", sku, "quantity", 2)
            )
        );

        var response = http.exchange(
            "/orders",
            HttpMethod.POST,
            new HttpEntity<>(request, headers),
            String.class
        );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);

        Long orderCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        BigDecimal total = jdbc.queryForObject(
            "SELECT total_amount FROM orders WHERE request_key = ?",
            BigDecimal.class, requestKey
        );
        Integer remaining = jdbc.queryForObject(
            "SELECT stock FROM products WHERE sku = ?",
            Integer.class, sku
        );
        Long outboxCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events WHERE request_key = ?",
            Long.class, requestKey
        );

        assertThat(orderCount).isEqualTo(1L);
        assertThat(total).isEqualByComparingTo("250000.00");
        assertThat(remaining).isEqualTo(3);
        assertThat(outboxCount).isEqualTo(1L);
    }

    @AfterEach
    void cleanupOnlyOwnedData() {
        if (requestKey != null) {
            jdbc.update(
                "DELETE FROM outbox_events WHERE request_key = ?",
                requestKey
            );
            jdbc.update(
                "DELETE FROM order_items WHERE order_id IN " +
                "(SELECT id FROM orders WHERE request_key = ?)",
                requestKey
            );
            jdbc.update(
                "DELETE FROM orders WHERE request_key = ?",
                requestKey
            );
        }

        if (sku != null) {
            jdbc.update(
                "DELETE FROM products WHERE sku = ?",
                sku
            );
        }
    }
}
~~~

### 11.2. Conditions and Limitations of the Snippet

To execute in practice, the application needs `OrderController`, `ShippingQuoteClient.quote(zone, quantity)`, JPA entities, migrations, dependencies, and a Spring version supporting `@MockitoBean`. On older Spring Boot/Spring Framework versions, the test mock annotation may differ; use the API matching your project version.

- **Migrations create the schema**, while `@BeforeEach` creates **only the test-specific SKU**; there is no `IT-REQ-...` in product migrations.
- Do not annotate the test method with `@Transactional`; `JdbcTemplate` writes under normal auto-commit. If your datasource uses a custom transaction manager or setup, verify real commits rather than trusting comments.
- Other HTTP tests in the same class each use fresh `requestKey`/`sku` values.
- `@AfterEach` deletes outbox, items, order, and then product according to the sample schema's foreign key dependencies.
- Cleanup never deletes `order_status_codes` created by migrations.
- If the server emits Kafka events, runs async tasks, or triggers other side effects, wait for completion or isolate resources; deleting DB rows while a worker still uses them creates a race.
- `@AfterEach` is not guaranteed to run if the CI runner is killed, the JVM crashes, or Docker disconnects. With ephemeral containers, destroying the DB gives final cleanup; with shared DBs, add managed TTL/fallback cleanup.
- If the server fails before creating an order, cleanup should safely tolerate zero deleted rows. Real DB errors during cleanup should surface rather than being swallowed to fake a green build.

**Academic takeaway:** this is an HTTP → service → PostgreSQL and outbox integration test; the shipping gateway is mocked so the test **does not yet** prove real HTTP mapping of the shipping adapter. A separate test can keep that adapter real against an HTTP stub.

## 12. `@Sql` Can Be Used for HTTP Tests, But Choose Transaction Mode Explicitly

Sometimes fixtures are static data and you want `@Sql` instead of `@BeforeEach`. With `@SpringBootTest(RANDOM_PORT)`, the setup script must **commit** before the HTTP request. One option is `@SqlConfig(transactionMode = ISOLATED)`:

~~~java
@Sql(
    scripts = "classpath:fixtures/order-http-seed.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD,
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    )
)
@Sql(
    scripts = "classpath:fixtures/order-http-cleanup.sql",
    executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD,
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    )
)
~~~

This example requires corresponding imports for `@Sql` and `@SqlConfig`, plus a transaction manager/DataSource recognized by Spring TestContext. The setup script runs in its own transaction and commits; the teardown script also commits independently.

**Do not copy this pattern mechanically:**

1. If scripts hardcode `IT-ORDER-001`, two classes running in parallel against the same DB will collide.
2. Cleanup scripts must delete **only the test's rows**, never `TRUNCATE` shared tables.
3. If setup commits and the HTTP request fails prior to cleanup, fallback teardown is needed.
4. `@Sql AFTER_TEST_METHOD` with the default transaction mode is not guaranteed to clean server-committed data if it executes inside a rolled-back test transaction or an unexpected transaction context.
5. Dynamic UUIDs in Java fixture factories are generally safer than static SQL scripts for parallel HTTP tests.

When tests run against dedicated non-parallel databases/containers, SQL scripts can be concise. In shared environments or multi-worker runs, prefer fixtures with dynamic owner keys and visible transaction boundaries.

## 13. Why Not Use Hibernate DDL "Instead of Migrations"?

In Spring Boot/JPA, `spring.jpa.hibernate.ddl-auto` offers modes like `validate`, `none`, `create`, and `create-drop`. They do not serve the same purpose:

| Setting | Meaning | Risk in Migration Integration Tests |
|---|---|---|
| `validate` | Compares entity mappings against current DB schema within Hibernate's supported scope | Does not check all indexes, triggers, grants, or data migrations |
| `none` | Prevents Hibernate from creating/altering schema | Relies on migrations actually creating all tables |
| `create` | Hibernate generates schema from mappings | Tests can pass even when Flyway DDL is missing or wrong |
| `create-drop` | Creates and drops schema per ORM lifecycle | Does not reflect real production migrations |
| `update` | Hibernate attempts to alter schema to match mappings | Can mask migration drift; not a versioned deployment strategy |

For tests verifying schemas/migrations, typically use:

~~~properties
spring.flyway.enabled=true
spring.jpa.hibernate.ddl-auto=validate
~~~

Or `ddl-auto=none` if not using JPA or if migration validation is controlled differently. **Never** expect `validate` to guarantee the production schema is completely right; it mainly catches mismatches between ORM mappings and the schema visible to Hibernate. Indexes, data backfills, and several constraints still require SQL/integration assertions.

A `@DataJpaTest` backed by embedded H2 and `ddl-auto=create-drop` runs very fast, yet proves nothing about real PostgreSQL migrations. For schema-focused tests, use `@AutoConfigureTestDatabase(replace = NONE)` with PostgreSQL Testcontainers and run the actual deployment migrations.

## 14. Migrations Must Be Tested Along Two Paths: Clean DB and Upgrades

If you only boot a blank PostgreSQL Testcontainers instance and run **all** migrations, you have only verified "from empty to new schema." Production also takes another path: "from schema Vn holding real data to schema Vn+1."

### 14.1. Path A: Bootstrapping from an Empty Database

~~~text
New PostgreSQL container
    → Flyway migrate V1...Vn
    → inspect schema_history and constraints
    → seed dedicated test fixtures
    → run repository/API tests
    → drop DB/container
~~~

Assertions to include:

- Migrations complete cleanly with no checksum/version errors.
- Critical tables/indexes/constraints exist on real PostgreSQL.
- Product-required reference data is properly present.
- **No** test-only `IT-...` SKUs/customers/orders exist right after migrations finish and **before** fixtures are seeded.
- INSERT/UPDATE statements from real services/repositories obey the schema.

A simple smoke check right after migration:

~~~sql
-- Before applying test fixtures:
SELECT COUNT(*) FROM products;
-- Expect 0 if product migrations do not supply an actual catalog.

SELECT COUNT(*) FROM order_status_codes;
-- Expect 3 per the product reference data example.

SELECT COUNT(*) FROM orders;
-- Expect 0 on a fresh database.
~~~

In systems where a product catalog is legitimately imported at startup, `products=0` is not required; tests must reflect system ownership rather than enforcing an arbitrary universal count across all applications.

### 14.2. Path B: Upgrading from an Older Version with Data

~~~mermaid
flowchart TD
    A["Clean database"] --> B["Apply migrations only up to Vn-1"]
    B --> C["Seed historical data matching schema Vn-1"]
    C --> D["Run upgrade migration to Vn"]
    D --> E["Assert legacy data preserved/transformed properly"]
    E --> F["Assert Vn application/repository can read/write"]
    F --> G["Verify rollback plan and Vn-1/Vn compatibility"]
~~~

Crucial point: "historical data" is created by the **test harness after schema Vn−1 is in place**. It is never a fake product migration inserting fixtures. Only real backfills belong in the migration plan.

Conceptual example using Flyway API on PostgreSQL Testcontainers:

~~~java
// Pseudocode: steps inside a test with its own DB/container.
Flyway toOld = Flyway.configure()
    .dataSource(jdbcUrl, username, password)
    .locations("classpath:db/migration")
    .target("2")
    .load();
toOld.migrate();

// INSERT historical order matching schema V2;
// this is test setup, never written as V2__test_fixture.sql.

Flyway toCurrent = Flyway.configure()
    .dataSource(jdbcUrl, username, password)
    .locations("classpath:db/migration")
    .load();
toCurrent.migrate();

// Verify pre-upgrade rows still exist, backfill is right,
// new constraints and Vn app work on the upgraded schema.
~~~

This snippet is **structural pseudocode**: it requires Flyway imports, connections/SQL, actual versions, and appropriate migration permissions. If the project enables Spring Boot auto-Flyway, prevent the context from automatically migrating to latest before the test can set up schema Vn−1. For upgrade tests like this, control the Flyway lifecycle directly in a dedicated harness/DB or explicitly configure target versions per stage.

### 14.3. Expand → Migrate → Contract

When production uses rolling deployments, old and new app versions run concurrently against one database. Do not rename or drop a column still used by Vn−1 just because Vn tests pass.

~~~text
EXPAND   : add nullable columns/tables or structures compatible with old app
MIGRATE  : deploy dual-supporting code, backfill, reconcile data
CONTRACT : remove legacy columns/logic once no old readers/writers remain
~~~

Test paths should include **old-app SQL against expanded schemas**, new-app SQL against historical rows, and when NOT NULL/drop may safely run. Per-test data fixtures construct historical scenarios accurately without polluting product migrations.

## 15. Flyway, Liquibase, and Migration History Management

### 15.1. Flyway Versioned Migrations

Migrations like `V1__...sql`, `V2__...sql` form deployment history. Once executed in shared environments, editing old contents usually triggers Flyway checksum validation failures.

**Never run `flyway repair` or disable validation just to make a PR tweaking a test fixture pass.** That hides schema history tampering. If a product change is valid, create a new migration. If tests need different data, update **test fixtures** in test resources/factories.

Repeatable migrations (`R__...sql`) rerun whenever their checksum/content changes, so they should likewise never hold arbitrary seed data for individual test methods. Reference data managed via repeatable migrations (if adopted by the project) must be idempotent with clear deployment semantics, independent of test execution order.

### 15.2. Liquibase Changesets

Liquibase tracks changelogs/changesets with history and checksums in `DATABASECHANGELOG`. The same principles apply:

- Production product changesets belong to a stable, reviewed history.
- JUnit-only data should not be embedded in product changelogs.
- Liquibase contexts/labels can scope execution, yet **are not the sole safety barrier** if production artifacts/configs might accidentally activate test contexts.
- If a separate changelog is ever used for test schema setup, configure location/classpath explicitly and verify production packaging/CI never bundles it accidentally. A simpler pattern is running the real product changelog and seeding via `@Sql`/JUnit.

### 15.3. Clean, Baseline, and Reset

- `flyway clean` wipes objects in configured schemas and can destroy data. **Use only on disposable databases with verified ownership**, never as a reset trick for shared or production DBs.
- `baseline` is a mechanism to adopt pre-existing history, not a way to skip failed migrations.
- In integration tests, spinning up a fresh PostgreSQL container and migrating from scratch is usually more transparent than cleaning a shared database.
- For migration rollbacks, never assume every DDL/data backfill reverses automatically. Assess deployment safety and data recovery plans.

## 16. Running Suites in Parallel: Seed by Owner, Not Generic "Test" Names

Suppose CI runs two jobs or parallel JUnit classes sharing one PostgreSQL test instance. If both seed `SKU-TEST`, customer `C-TEST`, and request key `REQ-001`:

- One job hits duplicate primary/unique key errors.
- Test A reads or updates stock created by Test B.
- Test A's cleanup deletes fixtures Test B is actively using.
- An outbox/Kafka publisher emits events from another case, breaking assertions.
- A method passes standalone yet fails when suite order shifts.

**Solution:** encode data ownership in IDs/namespaces.

~~~java
String runKey = "IT-" + UUID.randomUUID();
String sku = runKey + "-SKU";
String requestKey = runKey + "-REQ";

// Every fixture and assertion uses its own sku/requestKey.
// Cleanup deletes strictly by those two keys, never the whole table.
~~~

When object IDs are database-generated, read back the ID after INSERT/SAVE; never hardcode ID=1 or assume identity sequences roll back with transactions.

| Resource | How to Isolate | What Not to Do |
|---|---|---|
| PostgreSQL rows | Test-owned unique SKU/request key/customer key | `DELETE FROM products` without WHERE |
| Schema/database | Dedicated DB or schema for structural tests | `flyway clean` on a shared DB |
| Flyway schema history | Single migration owner per disposable DB | Two workers migrating the same DB uncoordinated |
| Kafka events | Dedicated `eventId`/topic/group ID | Assert "any" message from a shared topic |
| WireMock/HTTP stubs | Dedicated stub or correlation header | Reset shared journal mid-parallel requests |
| Transactions | Explicit commit/rollback per test | Rely on another method's thread/transaction |
| CI teardown | Disposable container or owner-scoped cleanup | Rely solely on `@AfterEach` when runners can die |

Certain tests such as migration upgrades or DDL concurrency **should use a dedicated DB/container** rather than chasing maximum parallelism on a shared database. Fast runs are good, but never at the expense of isolation and diagnosability.

## 17. Specifically Testing That "Seeds Never Leak into Production"

An important design check is **asserting test data does not exist before the fixture setup step**.

### 17.1. Post-Migration, Pre-Seed Schema Smoke Check

On a disposable database immediately after running migrations:

~~~sql
SELECT COUNT(*) FROM products
WHERE sku LIKE 'IT-%';

SELECT COUNT(*) FROM orders
WHERE request_key LIKE 'IT-%';
~~~

For applications without built-in test data, both queries must return 0 **before JUnit seeds**. Still, this does not replace code review: a migration could hold fake data not prefixed with `IT-`, or delete real data undetected by these queries.

### 17.2. Asserting History Contains No Test Fixture Migrations

Inspect the source tree, runtime configuration, or Flyway metadata using appropriate build/CI checks: versioned migrations in production locations must contain only product changes. Never assume a single query completely proves "zero fixtures."

A review policy can require:

1. PRs adding `V...sql`/changesets document product purpose, compatibility, and upgrade plan.
2. PRs adding JUnit seeds place them under test resources or test helper packages.
3. CI runs migrations on an empty PostgreSQL container **before seeding**.
4. CI runs behavioral tests with class/method-owned fixtures.
5. Artifact builds verify test resources are not unintentionally packaged into production runtime artifacts.

**Never use a production database URL to verify these rules.** All schema/seed checks must run against dedicated test endpoints or disposable containers.

## 18. When Fixtures Become a Source of False Positives

A common example: a test calls the order creation API and asserts a row exists in `orders`, yet a migration had already seeded `request_key='REQ-TEST'`.

~~~sql
-- Anti-example overly weak assertion:
SELECT COUNT(*) FROM orders;
-- Returns 1 from migration: test still passes even if API wrote nothing.
~~~

Better:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE request_key = :test_owned_request_key;
~~~

And the test fixture **must not pre-create the output row** carrying that request key.

Similarly, checking only HTTP `201` allows a mock controller to return success without a real transaction. In API → DB integration tests, verify:

- Data **before the request** (only valid input fixtures).
- Data **after the request** scoped by owner key.
- Permitted side effects: order, stock, outbox, Kafka when in scope.
- **Forbidden** side effects: no extra orders, no duplicate outbox rows, no unintended messages sent.
- For mid-transaction failures, verify real rollback rather than just HTTP status.

A fixture factory should construct minimal initial state, never the service's expected output. When testing idempotency with an existing row, that is a specific scenario that must explicitly seed **that existing row** as its precondition, rather than relying on an accidental row from a migration.

## 19. Failure and Diagnosis Matrix

| Symptom | Common Cause | How to Check / Fix |
|---|---|---|
| Passes locally, fails in CI missing SKU | Seed data lived in local DB, not in fixtures | Have tests create fixtures on a fresh DB |
| `C-TEST` appears in staging/production | Test data was put into product migrations | Separate fixtures from migrations; clean released data safely |
| Flyway reports checksum mismatch | Old versioned migration edited to tweak test data | Restore migration history; add new migration if product change |
| JPA mapping passes despite missing table | Hibernate `ddl-auto=create` created schema | Run real migrations, `validate`/`none` |
| HTTP test cannot see fixture | Seed uncommitted in test transaction | Commit setup before sending request |
| HTTP data lingers after test | Only JUnit method rolled back | Owner-scoped cleanup or disposable DB |
| `@Sql` with same keys fails in parallel | Static shared fixtures on shared DB | Unique UUID/namespace or separate DB |
| Cleanup deletes another test's rows | Unbounded `TRUNCATE`/`DELETE` | WHERE by owner key and right FK order |
| Upgrade migration fails on old data | Only fresh schemas were tested | Test upgrades from Vn−1 with historical fixtures |
| Repeated test hits unique constraint | Missing teardown or non-idempotent seed | Unique fixture IDs, cleanup, and clear lifecycle |
| Outbox event appears before test | Seed called business API creating side effects | Setup via appropriate layer or isolate publisher |
| Kafka test receives wrong message | Shared event ID/group/topic | Unique correlation IDs, consumer isolation |
| Spring context points to stopped DB | Cached context outlived per-class container | Align context and container lifecycles |
| Prod migration has data test tries to delete | Confusing product reference data with fixtures | Document ownership; never clean up reference catalogs |
| H2 misses PostgreSQL bugs | Different dialect, DDL, JSONB/constraints | PostgreSQL Testcontainers |

### How to Trace Root Cause When CI Fails

First confirm **the DB endpoint matches the right container**, not a dev database configured in a profile. Next inspect migration history and latest version, checking in which phase and transaction fixtures were inserted. Finally, use owner keys to compare before/after data, log non-sensitive IDs, and check whether background workers are still active.

Never print full `Environment`, JDBC URLs with credentials, real user data, Kafka payloads containing PII, or secrets into CI logs just to debug fixtures.

## 20. Practical Exercise: Separating Entangled Seeds from Migrations

A project currently has:

~~~text
src/main/resources/db/migration/
    V1__create_order_tables.sql
    V2__insert_demo_customer_and_sku.sql
    V3__add_outbox_table.sql
src/test/java/.../OrderApiIT.java
~~~

V2 both inserts shared product statuses and adds customer `CUSTOMER-TEST` and SKU `SKU-TEST` for JUnit. `OrderApiIT` creates no data of its own, calls `POST /orders`, and asserts total rows in `orders` > 0. The pipeline works briefly until two parallel jobs fail while cleaning data simultaneously.

### Requirements

1. Classify each statement in V2: **product reference data** or **test fixture**?
2. If V2 **has not been deployed yet**, describe how to restructure before release without shipping test fixtures in product artifacts.
3. If V2 **has already been deployed**, explain why the old file must not be silently edited. What cleanup plan is needed for fake data already in product environments?
4. Design a `@Sql` fixture for a repository test and explain default rollback behavior.
5. Design `@BeforeEach` with UUID + `@AfterEach` cleanup for an HTTP `RANDOM_PORT` test.
6. Scope assertions by `requestKey` instead of table-wide `COUNT(*)`.
7. Use PostgreSQL Testcontainers to test both the fresh schema and the V2-to-V3 upgrade.
8. If a Kafka/outbox publisher exists, explain how to isolate or await side effects.
9. Propose a CI guard preventing product migrations from accidentally including `IT-...` rows.
10. Design a failure case mid-way between writing `orders` and `outbox_events`, proving transaction rollback on real PostgreSQL.

### Suggested Solution Guide

| Issue | Resolution |
|---|---|
| Domain statuses | Keep in product migrations if production needs stable codes |
| Fake customer/SKU | Move to test resources or Java fixture factories |
| Undeployed V2 | Safe to amend PR before deployment history is locked; run fresh/upgrade tests |
| Deployed V2 | Never rewrite V2; create controlled migration/cleanup if production data needs removal |
| Repository test | `@Sql` inside test transaction, rolls back after method |
| HTTP integration | Unique UUIDs, committed seed, owner-scoped cleanup post-response |
| Assertions | `WHERE request_key = ?`, verify forbidden side effects too |
| Migration tests | Fresh DB and V2 DB with historical data upgraded to V3 |
| Kafka/outbox | Controlled publisher lifecycle, unique event IDs, assert broker when in scope |
| CI | Test on fresh DB container, inspect packaged resources and migration history |

**Reasoning check:** If a JUnit test uses `@Sql` to insert an SKU while also setting `spring.jpa.hibernate.ddl-auto=create-drop` and disabling Flyway, does it prove product PostgreSQL migrations work? **No.** It only proves the Hibernate-generated schema satisfies that test. To verify migrations, execute the actual product migrations and assert schema, constraints, and data changes by real version.

## 21. Checklist Before Approving Migration and Seed Integration Tests

- [ ] Every product migration has a real schema/reference/backfill purpose, with no JUnit fixtures.
- [ ] Reference data is clearly separated from test inputs and test outputs.
- [ ] Deployed migration files are never edited just to fix tests.
- [ ] Fixtures reside outside Flyway/Liquibase production scan locations.
- [ ] `@Sql` or Java fixture setups are explicitly invoked by tests with clear lifecycles.
- [ ] PostgreSQL Testcontainers uses runtime JDBC URL/port rather than hardcoded endpoints.
- [ ] Flyway/Liquibase genuinely executes product migrations before fixtures.
- [ ] JPA does not auto-create schemas to mask missing migrations when migration testing is the goal.
- [ ] Tests cover migrations from a clean DB, schema history, and reference data.
- [ ] Upgrade tests from legacy schemas/data exist for risky changes.
- [ ] Fixtures set up minimal preconditions, never pre-creating expected business outputs.
- [ ] For repository slices, rollback and `@Commit` behavior are explicitly understood.
- [ ] For HTTP `RANDOM_PORT`, fixtures are committed; test-method rollback is not relied on for server cleanup.
- [ ] Cleanup deletes by owner key in proper FK order; product reference data is never deleted.
- [ ] Tests pass standalone, repeatedly, and within suites regardless of method execution order.
- [ ] Parallel tests use isolated ID namespaces; no shared truncates or colliding fixtures.
- [ ] Kafka/outbox/HTTP stubs are isolated or have clear wait lifecycles.
- [ ] No production endpoints are called and no real credentials are committed to the repository.
- [ ] CI never logs tokens, passwords, or personal data.
- [ ] Teardown errors or dead containers never produce false green pipeline runs.
- [ ] Critical tests assert DB post-commit state, rollbacks, and side effects, not just HTTP status.
- [ ] `flyway clean`, `baseline`, or `repair` are never applied blindly to shared DBs.
- [ ] Expand–migrate–contract and old/new app compatibility are evaluated when schemas change.

**Core principle:** product migrations define **the structure and mandatory data of deployment environments**; test seeds define **short-lived, test-owned inputs for individual checks**. Both may execute on the same PostgreSQL Testcontainers instance, yet they must remain distinct in source, execution timing, versioning, and cleanup. Keeping that boundary sharp enables JUnit/Spring TestContext to verify real schemas, transactions, outboxes, and outputs without contaminating production with fixtures or letting CI depend on leftover state.
