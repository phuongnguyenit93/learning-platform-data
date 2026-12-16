# Integration Testing Data, Transactions, and Framework Configuration

A declarative application frequently relies on mechanisms executed by frameworks and infrastructure: object-relational mappings to database tables, SQL or repository queries, transaction managers, dependency injection, environment-specific configuration, message brokers, and external services. Unit tests can verify an individual function or rule, yet cannot prove these components collaborate properly when wired together.

Integration testing verifies behavior at boundaries between real components. For data, we need to know whether queries actually run accurately on the target database. For transactions, we need to know whether commits, rollbacks, and isolation match the contract. For framework configuration, we need to know whether properties are bound, validated, overridden, and injected into the right beans.

This is essential in declarative programming: annotations, mappings, queries, transaction boundaries, and configuration describe what the framework must do. Integration tests verify that the runtime interprets those declarations the way the application expects.

## 1. What Does Integration Testing Verify?

An integration test typically exercises several real components in a single flow:

~~~text
Test
 |
 v
Application Service
 |
 +----> Repository / ORM
 |             |
 |             v
 |          Database
 |
 +----> Transaction Manager
 |
 +----> Framework Configuration
 |
 +----> External Adapter / Message Broker
~~~

For example, an order-creation use case may:

1. Receive a request in an application service.
2. Validate policies and input data.
3. Persist the order via a repository.
4. Write an outbox event in the same transaction.
5. Commit the transaction.
6. Have a publisher read the outbox and send a message.

Unit tests can mock the repository and publisher to verify orchestration logic. Integration tests must verify mappings, transactions, and outbox persistence actually work on a compatible database.

### 1.1. Distinguishing Unit, Integration, and End-to-End Tests

| Test Type | Scope | Key Question |
|---|---|---|
| Unit test | A single function, class, or rule | Is local logic correct? |
| Integration test | A group of components and real boundaries | Do components cooperate properly? |
| End-to-end test | User flows across multiple systems | Does the full system meet requirements? |

Integration tests do not always need to boot the entire system. A repository test against a real database or a Spring ApplicationContext configuration test already qualifies as an integration test.

### 1.2. Choosing Boundaries to Test

Select boundaries based on risk:

- Repository and database: SQL, mappings, constraints, pagination.
- Transaction manager and database: commit, rollback, propagation, isolation.
- Framework and configuration: binding, validation, profiles, overrides.
- Application service and adapters: call ordering, errors, retries.
- Outbox publisher and broker: message delivery, duplicates, acknowledgments.

Do not turn every unit test into an integration test. Use real components at boundaries whose behavior must be verified.

## 2. Testing Against a Real Database or Compatible Engine

Repositories and ORMs often rely on database-specific characteristics. A test passing on a different database can still fail in production.

### 2.1. Why Can Substitute Databases Produce Different Results?

Database engines can differ in:

- SQL dialects and syntax.
- Data types, JSON, UUIDs, and timestamps.
- Collation rules, case sensitivity, and accent sensitivity.
- NULL and expression handling.
- Sequences, identities, and generated keys.
- Unique constraints, foreign keys, and check constraints.
- Locking, deadlocks, and isolation.
- Indexes, execution plans, and query limits.
- Transactional DDL and migration behavior.

For example, a query using PostgreSQL-specific JSON operators may fail or behave differently on H2. An H2 test chosen for convenience can miss production bugs.

### 2.2. Choosing a Database Testing Strategy

| Strategy | When Appropriate | Limitations |
|---|---|---|
| Shared real database | Managed test environment | Data collisions if not isolated |
| Database container per suite | Need exact engine and version | Startup overhead |
| H2 or in-memory DB | Testing simple mappings/logic independent of dialect | Does not faithfully represent production DB |
| Mock repository | Testing service logic | Does not test real SQL, mappings, or transactions |

If production runs PostgreSQL, critical integration tests should run on the same or a supported PostgreSQL version. The same applies to MySQL, SQL Server, or any other database.

### 2.3. Testcontainers

Testcontainers lets tests launch a containerized database and connect the application to that instance. Example with Java, JUnit 5, and PostgreSQL:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
class OrderRepositoryIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16.6-alpine")
            .withDatabaseName("orders_test")
            .withUsername("test")
            .withPassword("test");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void contextStartsWithRealPostgres() {
        // Assertions are added by each repository test.
    }
}
~~~

This example illustrates configuration; projects must declare the corresponding Testcontainers dependencies and pick an organization-supported image version. In CI, pin specific image tags or digests and upgrade intentionally for reproducibility.

### 2.4. Tests Must Manage Container Lifecycles

Containers may start once per class or per suite depending on setup. Clarify:

- Is the container reused across test classes?
- Is the database reset before each test?
- Is the schema built by migrations or ORM auto-create?
- Do parallel tests share a database?
- Are container logs retained on test failure?

Reusing containers is faster yet requires clean data and schema isolation. Dedicated containers per test offer higher isolation at higher runtime cost.

With Spring Test, ApplicationContext may be cached across test classes. If JUnit stops a static container after one class while the cached context is reused in the next class, the DataSource may point to a stopped container. Design container lifecycles compatible with context caching—such as a singleton container lasting the entire test suite or matching context/container lifecycles.

## 3. Testing Repositories and Declarative Queries

Repositories hide SQL queries and ORM details. Integration tests must confirm queries return the right data, including edge cases.

### 3.1. Testing with Intentional Fixtures

Suppose a repository exposes a method finding paid orders for a customer:

~~~java
interface OrderRepository extends JpaRepository<Order, Long> {
    List<Order> findByCustomerIdAndStatus(
        Long customerId,
        OrderStatus status
    );

    long countByCustomerIdAndStatus(
        Long customerId,
        OrderStatus status
    );
}
~~~

Tests need data sufficient to distinguish predicates:

- A PAID order for the target customer.
- A PENDING order for the same customer.
- A PAID order for another customer.
- A case with zero orders.

Example:

~~~java
@Test
void returnsOnlyPaidOrdersForRequestedCustomer() {
    Long customerId = 10L;
    Long otherCustomerId = 20L;

    orderRepository.save(order(customerId, OrderStatus.PAID));
    orderRepository.save(order(customerId, OrderStatus.PENDING));
    orderRepository.save(order(otherCustomerId, OrderStatus.PAID));

    List<Order> result =
        orderRepository.findByCustomerIdAndStatus(
            customerId,
            OrderStatus.PAID
        );

    assertThat(result).hasSize(1);
    assertThat(result.get(0).getCustomerId()).isEqualTo(customerId);
    assertThat(result.get(0).getStatus()).isEqualTo(OrderStatus.PAID);
}
~~~

This test verifies both customerId and status predicates. Creating only one matching record and checking size == 1 fails to catch a dropped predicate.

### 3.2. Testing NULLs and Missing Data

If queries involve nullable conditions, create NULL data to verify real semantics:

~~~sql
SELECT *
FROM orders
WHERE discount_code <> 'VIP';
~~~

In SQL, comparing against NULL produces UNKNOWN. Rows with NULL discount_code are excluded automatically. If business logic intends to include NULLs, the query must state so explicitly:

~~~sql
WHERE discount_code <> 'VIP'
   OR discount_code IS NULL
~~~

Integration tests should include NULL cases instead of only complete records.

### 3.3. Testing Duplicates and Joins

One-to-many joins can duplicate an entity across multiple rows. When repositories return DTOs or aggregates, verify:

- Actual row counts and object counts.
- Whether duplicates are preserved or removed per contract.
- Whether aggregates count accurately across multi-table joins.
- Whether pagination applies before or after joins per intended semantics.

Do not slap on DISTINCT just to make a test pass if business rules need valid duplicate rows preserved.

### 3.4. Pagination and Sorting

Pagination tests should create more records than the page size and check:

- Total element count.
- Page count.
- No duplicate or missing records across pages.
- Stable sort order.

When sorting on a non-unique column, add a tie-breaker key for deterministic order, such as createdAt DESC, id DESC. Otherwise two rows sharing createdAt can swap places across queries.

### 3.5. Flush and Clear the Persistence Context

ORMs keep entities inside a persistence context. Reading back the same entity from the context does not prove data was flushed and read cleanly from the database.

In JPA, flush and clear before re-querying:

~~~java
entityManager.flush();
entityManager.clear();

Order reloaded = orderRepository.findById(orderId).orElseThrow();
assertThat(reloaded.getStatus()).isEqualTo(OrderStatus.PAID);
~~~

flush() pushes changes to the database; clear() detaches managed entities so the next read fetches fresh data. This catches mapping and constraint errors masked by first-level caches.

## 4. Testing Transactions: Commit and Rollback

A transaction is a boundary ensuring a group of data changes adheres to a contract. Integration tests must verify outcomes after the transaction actually completes.

### 4.1. Testing Commit

A test can invoke a transactional service and read back data in an independent transaction:

~~~java
@Test
void savesOrderWhenOperationSucceeds() {
    Long orderId = orderService.createOrder(validCommand());

    Order persisted = transactionTemplate.execute(status ->
        orderRepository.findById(orderId).orElseThrow()
    );

    assertThat(persisted.getStatus()).isEqualTo(OrderStatus.CREATED);
}
~~~

Exact transaction management depends on configuration. The key point is verifying persisted state after commit, not merely reading within the same persistence context or uncommitted transaction.

### 4.2. Testing Rollback on Failure

Suppose a service saves an order and a subsequent step throws an exception:

~~~java
@Transactional
public Long createOrderThenFail(CreateOrderCommand command) {
    Order order = orderRepository.save(toOrder(command));
    reserveInventory(order);
    throw new IllegalStateException("Simulated failure");
}
~~~

Tests must verify both the order and any transactionally managed reservation rolled back:

~~~java
@Test
void rollsBackDatabaseChangesWhenOperationFails() {
    Long testCustomerId = uniqueCustomerId();

    assertThatThrownBy(() ->
        orderService.createOrderThenFail(
            validCommandFor(testCustomerId)
        )
    ).isInstanceOf(IllegalStateException.class);

    Long count = transactionTemplate.execute(status ->
        orderRepository.countByCustomerIdAndStatus(
            testCustomerId,
            OrderStatus.CREATED
        )
    );

    assertThat(count).isZero();
}
~~~

This example assumes the repository and service share the same transaction manager and database transaction; uniqueCustomerId and validCommandFor are test helpers. Querying by a unique identifier isolates the test from data created by other tests. If inventory reservation calls an external service, database rollback cannot automatically undo that external call.

### 4.3. Spring Rollback Rules

Under Spring's common default rollback policy, transactions roll back when a RuntimeException or Error escapes a transactional method. Checked exceptions do not trigger rollback automatically under this default. Applications can configure global or per-method rollback rules; check your actual version and configuration before drawing conclusions.

If business logic requires rollback on a checked exception, configure it explicitly:

~~~java
@Transactional(rollbackFor = IOException.class)
public void importOrders() throws IOException {
    // Read and persist imported orders.
}
~~~

Tests must verify the chosen rollback policy. Never assume every exception behaves identically.

## 5. Pitfalls of Tests Wrapped in an Outer Transaction

Spring Test can automatically start a transaction per test method annotated with @Transactional. By default, test transactions roll back after the test finishes.

While convenient for cleanup, this can mask real transaction bugs.

### 5.1. Test Rollback at Cleanup Does Not Prove Service Rollback

Suppose a test invokes a service that fails to roll back on error, yet the outer test transaction rolls back afterward. No rows remain after the test, tricking the test into concluding the service rolled back properly.

To verify service transaction boundaries, observe state from a separate transaction after the service transaction concludes, or explicitly control test transactions to verify commit/rollback.

### 5.2. Test Transaction vs. Service Transaction

If a test method already has an active transaction, a service using propagation REQUIRED joins the existing transaction. The test then fails to verify the service's independent transaction boundary.

To test boundaries accurately:

- Avoid wrapping the test in an outer transaction when verifying service transaction behavior.
- Or use TestTransaction/TransactionTemplate to end the test transaction deliberately.
- Re-read data in a fresh transaction.
- Verify state after actual commit or rollback.

### 5.3. Other Threads Do Not Automatically Join the Test Transaction

Transactions are typically bound to threads or execution contexts managed by the transaction manager. Tasks running in an executor, @Async, or message consumer do not automatically participate in the test thread's transaction.

Tests using @Transactional cannot assume data written by background threads rolls back with the test. Use explicit cleanup or isolated databases/schemas.

## 6. Propagation and Transaction Boundaries

Spring defines propagation modes specifying how a method participates in existing transactions.

| Propagation | General Meaning | What to Test |
|---|---|---|
| REQUIRED | Join existing transaction or start a new one | Do both operations commit/roll back together? |
| REQUIRES_NEW | Suspend current transaction and start an independent one | Does the new transaction commit independently? |
| SUPPORTS | Join if present, otherwise run non-transactionally | Behavior in both cases |
| MANDATORY | Require an active transaction | Calling without a transaction must fail |
| NOT_SUPPORTED | Suspend current transaction and run non-transactionally | Which changes persist if the outer transaction rolls back? |
| NEVER | Require no active transaction | Calling inside a transaction must fail |
| NESTED | Can use a savepoint inside current transaction if supported by manager | Does nested rollback keep changes outside the savepoint? |

Exact behavior depends on transaction managers and databases. In particular, NESTED support varies across managers.

### 6.1. Testing REQUIRES_NEW

An audit operation may need to commit independently of business logic. When the outer transaction rolls back, an audit transaction with REQUIRES_NEW can still commit.

Tests should:

1. Start an outer transaction.
2. Call the REQUIRES_NEW audit operation.
3. Mark the outer transaction for rollback.
4. Read from a fresh transaction.
5. Verify the audit record exists while business data rolled back.

Run this against a real transaction manager/database because mocks cannot verify suspend/resume and real commit semantics.

### 6.2. Self-Invocation and Proxies

Spring typically applies @Transactional via proxies. When one method in the same class directly calls another @Transactional method on `this`, the internal call bypasses the proxy and the callee's transaction annotation may not take effect as expected.

Real context tests uncover proxy and boundary misconfigurations. Design services with clear transaction boundaries instead of relying on self-invocation to start new transactions.

## 7. Isolation and Concurrency Testing

Isolation defines how concurrent transactions observe each other's changes. Single-threaded tests cannot verify race conditions.

### 7.1. Anomalies to Understand

- Dirty read: reading uncommitted data from another transaction.
- Non-repeatable read: reading the same row twice yields different values because another transaction committed.
- Phantom read: re-running the same condition returns different rows because another transaction inserted or deleted matching rows.
- Lost update: two transactions update based on the same stale value and one overwrites the other.

Isolation levels and exact behavior vary across databases. Some engines use MVCC; others combine locking differently.

### 7.2. Testing Race Conditions

For example, two requests try to buy the last item in stock. Both read stock = 1 before either decrements it. Without atomic updates, locks, or proper constraints, both may succeed.

Tests should coordinate two concurrent transactions with barriers or latches instead of Thread.sleep():

~~~text
Transaction A              Transaction B
     |                          |
     v                          v
Read stock = 1             Read stock = 1
     |                          |
     +------ rendezvous --------+
     |                          |
     v                          v
Attempt reserve             Attempt reserve
     |                          |
     +------ database ----------+
                |
                v
        Exactly one succeeds
~~~

Expected outcomes depend on design, yet with one unit remaining, two reservations must never succeed.

### 7.3. Never Use Sleep for Test Synchronization

Thread.sleep() merely pauses for an estimated duration; it never guarantees another transaction reached the desired checkpoint. Use CountDownLatch, CyclicBarrier, Phaser, or explicit synchronization hooks to enforce test interleavings.

Concurrent tests can still be sensitive to schedulers and databases. Set bounded timeouts, clean up reliably, and avoid uncoordinated thread ordering assumptions.

## 8. Testing Framework Configuration

Framework configuration is part of the program. A property with the wrong type, missing value, or unexpected override can break the app even when domain unit tests stay green.

### 8.1. Testing Property Binding

In Spring Boot, @ConfigurationProperties maps config into typed objects:

~~~java
@ConfigurationProperties(prefix = "checkout")
@Validated
public record CheckoutProperties(
    @NotNull Duration timeout,
    @Min(1) int maximumItems,
    @NotNull BigDecimal minimumAmount
) {}
~~~

This example uses Java records (Java 16+), Jakarta Bean Validation, and Spring Boot. Imports include ConfigurationProperties, Validated, NotNull, Min, Duration, and BigDecimal; projects also need validation dependencies and configuration-properties registration.

Tests must verify:

- Properties bind to the right fields.
- Data types convert accurately.
- Declared defaults apply when values are absent.
- Missing required properties fail startup.
- Out-of-range values fail validation.
- Prefix and property names match properly.

Example:

~~~java
@SpringBootTest(properties = {
    "checkout.timeout=2s",
    "checkout.maximum-items=20",
    "checkout.minimum-amount=100000"
})
class CheckoutPropertiesIntegrationTest {

    @Autowired
    CheckoutProperties properties;

    @Test
    void bindsTypedProperties() {
        assertThat(properties.timeout())
            .isEqualTo(Duration.ofSeconds(2));
        assertThat(properties.maximumItems()).isEqualTo(20);
        assertThat(properties.minimumAmount())
            .isEqualByComparingTo("100000");
    }
}
~~~

This example assumes configuration properties scanning or explicit registration is enabled.

### 8.2. Testing Configuration Validation

Do not test only valid configs. Verify the context refuses to start on bad config:

- Zero or negative timeout.
- Zero maximum items.
- Negative amounts.
- Malformed URIs.
- Conflicting options, such as min exceeding max.

ApplicationContextRunner lets you verify context startup/failure in a smaller scope than the full app. @SpringBootTest verifies wiring closer to the real app at a higher runtime cost.

### 8.3. Property Source Precedence

Spring Boot merges config sources: config files, profile-specific files, environment variables, system properties, command-line args, and test properties. Precedence decides the winning value.

Tests should verify key overrides:

~~~java
@SpringBootTest(properties = {
    "checkout.maximum-items=15"
})
class CheckoutOverrideTest {
    @Autowired
    CheckoutProperties properties;

    @Test
    void testPropertyOverridesBaseConfiguration() {
        assertThat(properties.maximumItems()).isEqualTo(15);
    }
}
~~~

Do not guess precedence rules from memory. Consult your framework version's docs and verify against the real context.

### 8.4. Profiles

Profiles can swap beans or settings:

~~~java
@Configuration
@Profile("test")
class TestClockConfiguration {
    @Bean
    Clock clock() {
        return Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC
        );
    }
}
~~~

Tests must verify the intended profile activates and the right bean is injected. Also verify test configurations never leak into production profiles.

## 9. Testing Dependency Injection and Auto-Configuration

Frameworks assemble beans dynamically based on classpath, properties, profiles, or conditions. Integration tests verify the real bean graph.

Questions to verify:

- Is the expected implementation injected?
- Are any beans missing or duplicated?
- Do qualifiers and `@Primary` pick the right bean?
- Is the transaction manager bound to the right DataSource?
- Are repositories scanned from the right packages?
- Was auto-configuration unexpectedly disabled by a condition?
- Does a profile replace the intended bean?

Suppose there are two DataSources, one for business data and one for audits. Tests should confirm the business repository uses its matching transaction manager and datasource. Misconfiguration here escapes unit tests that mock repositories.

### 9.1. Slice Context Tests vs. Full Context Tests

| Approach | Scope | When Appropriate |
|---|---|---|
| ApplicationContextRunner | A group of auto-configurations or beans | Testing conditions and properties |
| @DataJpaTest | Repository/JPA slice | Mappings, queries, and persistence |
| @WebMvcTest | MVC slice | Controllers, binding, and HTTP validation |
| @SpringBootTest | Nearly full application context | Wiring, transactions, multi-layer integration |

Slice tests run faster yet omit other production beans. Full context tests check broader wiring at slower speeds and coarser failure isolation. Pick scope according to the boundary under test.

### 9.2. Testing Transaction Manager Wiring

With multiple databases or transaction managers, verify:

- `@Transactional` selects the right manager.
- Repositories and services share the same resource when atomicity is required.
- Explicit `transactionManager` or qualifier names are accurate.
- A transaction manager does not accidentally manage the wrong DataSource.

Atomicity holds only across resources managed by the same transaction manager. Two independent DataSources do not become one atomic transaction merely by sitting in the same Java method.

## 10. Testing Schema Migrations

Applications commonly use Flyway, Liquibase, or similar tools to evolve schemas. Integration tests should run migrations from a clean schema state.

Verify:

- Migrations run in the intended order.
- Final schema contains expected tables, columns, indexes, and constraints.
- Legacy data converts accurately.
- Migrations succeed on the target database engine.
- Application reads/writes cleanly against the new schema.
- Rollback or recovery works per deployment policy if supported by the tool.

Do not rely solely on Hibernate `ddl-auto=create` when production runs migration scripts. The two schema-generation paths can diverge.

### 10.1. Testing Upgrades from Older Schemas

Beyond clean-database tests, test upgrading from the previous schema version. This exposes migrations assuming tables are always empty or mishandling existing data.

Upgrade fixtures should represent legacy data, including NULLs, edge values, and foreign-key relationships.

## 11. Transactions and External Calls

A database transaction does not automatically cover HTTP APIs, emails, filesystems, or standard message brokers.

Example:

~~~text
BEGIN DATABASE TRANSACTION
    Insert order
    Call payment API
    Send confirmation email
COMMIT
~~~

If the payment API accepts payment and then the database rolls back, the external payment does not vanish automatically. Integration tests must verify how the app handles this boundary.

### 11.1. Fake Servers or Containers for External Services

For HTTP APIs, use mock servers like WireMock or compatible service containers to test:

- Request method, path, headers, and body.
- Timeouts and retries.
- Error codes and malformed responses.
- Idempotency keys.
- Dropped connections.

Mock servers test protocols and adapter behavior. They do not prove production external services work properly; API contracts still require separate governance.

### 11.2. Outbox and Message Brokers

When persisting data and emitting events, the outbox pattern writes business data and an outbox record inside one database transaction:

~~~text
Database transaction
    |
    +--> Insert order
    |
    +--> Insert outbox event
    |
    +--> COMMIT
             |
             v
       Outbox publisher
             |
             v
        Message broker
~~~

Integration tests should verify:

- Order and outbox record commit together.
- Both roll back when the transaction fails.
- Publisher emits messages after commit.
- Delivery failures retry per policy.
- Duplicate messages can occur and consumers handle them idempotently.

When running against a real broker in tests, verify acknowledgments, serialization, routing keys/topics, and consumer groups using near-production config.

## 12. Test Data and Isolation Between Tests

Integration tests become flaky when tests share data or depend on run order.

### 12.1. Create Clear Fixtures

Fixtures should express business intent:

- Builder names reflect states.
- Related records are created completely.
- Defaults never obscure critical fields.
- IDs or keys are managed to avoid collisions.

For instance, `paidOrderFor(customer)` is far clearer than a builder taking a dozen Boolean parameters.

### 12.2. Cleanup

Isolate data via:

- Transaction rollback when all work runs inside the test transaction.
- Deleting data in foreign-key dependency order.
- Dedicated schemas or databases per test.
- Dedicated containers.
- Unique namespaces per test.

End-of-test rollback fails to clean up when tests use REQUIRES_NEW, separate threads, async workers, or non-transactional side effects.

### 12.3. Independence from Test Execution Order

Every test must prepare its own data without relying on preceding tests. Suites must support running a single test, running in parallel, or re-running after failures without leftover state interference.

### 12.4. Time and Nondeterministic Data

If logic depends on time, inject Clock so tests use fixed timestamps. If logic uses randomness, inject reproducible generators or seeds. Avoid waiting for real wall-clock time or relying on unpinned database `NOW()`.

## 13. Testing Configuration Safely

Configurations can hold passwords, tokens, private keys, or internal URLs.

Testing principles:

- Use dummy secrets dedicated solely to tests.
- Never commit production secrets into repositories.
- Never print secret values in assertion failures or logs.
- Verify missing required secrets fail fast per contract.
- Verify test profiles never load production secrets.
- Check that endpoints or credentials inject from expected sources.

Tests may verify that a bean binds from the right secret provider or environment property, without ever requiring production credentials to run CI.

## 14. Testing Framework Upgrades

Framework upgrades can alter property binding, bean creation, transaction handling, or repository scanning.

When upgrading:

- Run integration tests against the target framework version.
- Check deprecated or renamed properties.
- Verify auto-configuration conditions.
- Verify transaction propagation and exception rollback rules.
- Verify ORM dialects and generated SQL.
- Verify migrations and schema validation.
- Verify context startup across all key profiles.

Never rely solely on compile success. A syntactically valid configuration can shift semantics when frameworks change.

## 15. Organizing the Test Suite

One helpful directory layout:

~~~text
src/test
  unit/
    domain/
    policy/
  integration/
    repository/
    transaction/
    configuration/
    messaging/
  e2e/
    checkout/
~~~

Directory names and execution setups depend on build tools. What matters is allowing CI to select the right suites and supply needed dependencies.

### 15.1. Tiered CI Pipelines

A pipeline can run:

1. Fast unit tests on every change.
2. Integration tests with databases/containers.
3. Migration tests.
4. Contract tests with external adapters.
5. End-to-end tests in an integration environment.

Tests essential for confidence should never be dropped merely for speed. Run them in parallel or split jobs, keeping them as gates at appropriate pipeline stages.

### 15.2. Capturing Diagnostics on Failure

Useful integration test diagnostics include:

- Sanitized SQL or query logs with sensitive fields masked.
- Database/container logs.
- Application context failure reports.
- Transaction statuses and exception chains.
- Message broker test logs.
- Active profiles and loaded config sources, excluding secrets.

Diagnostics should suffice to reproduce failures without leaking production data.

## 16. Typical Integration Test Examples

### 16.1. Repositories and Constraints

Test inserting a record with a nonexistent foreign key and verify the database rejects it. This proves constraints are enforced in the database, not just in Java validation.

### 16.2. Transaction Rollback

Invoke a service creating two records and intentionally fail midway. Read from a fresh transaction and verify neither uncommitted write exists.

### 16.3. Configuration Binding

Boot the context with `checkout.maximum-items=0` and confirm startup fails validation. Then boot with valid values and confirm beans receive exact types and values.

### 16.4. Transaction Propagation

Start an outer transaction, call a `REQUIRES_NEW` service, and roll back the outer transaction. Read from an independent transaction to confirm the inner transaction's data persisted per contract.

### 16.5. Outbox

Invoke an order-creation service and confirm both order and outbox event appear after commit. Then simulate publisher failure and confirm the event remains for retry.

## 17. Process for Designing an Integration Test

1. Identify the integration boundary to verify.
2. Pick real dependencies, containers, or fake servers appropriately.
3. Use a production-compatible database engine for critical SQL/transaction tests.
4. Prepare fixtures discriminating correct from wrong results.
5. Boot the framework with target configs/profiles.
6. Act through public application boundaries.
7. Flush/commit where needed to verify real persisted state.
8. Read back through an independent transaction or context.
9. Verify results, constraints, side effects, and error states.
10. Clean up data and resources.
11. Run tests standalone, in parallel, and in CI.
12. Retain diagnostic logs without exposing secrets.

## 18. Common Mistakes

**Using a different database than production for all tests.** Misses dialect, locking, or constraint differences.

**Checking only result counts.** A query with a missing predicate can still return the expected count on overly simple fixtures.

**Reading entities from the persistence context and assuming the DB persisted them.** ORM caches hide flush or mapping errors.

**Letting test transaction rollbacks hide service rollback bugs.** Outer test transactions roll back even when the service failed to roll back per contract.

**Assuming checked exceptions always roll back in Spring.** Common defaults focus on RuntimeException and Error.

**Assuming async threads join the test transaction.** Separate threads or consumers generally run in separate transactions.

**Using sleep to test concurrency.** Sleep does not synchronize concurrent transactions reliably.

**Skipping property validation and precedence tests.** Misconfigurations may surface only at deployment.

**Testing only one profile.** Bean graphs and properties differ across test, staging, and production.

**Using mocks to prove transactions or SQL.** Mocks execute neither real database transactions nor real queries.

**Failing to clean up REQUIRES_NEW and async data.** Leftover records make subsequent tests fail randomly.

**Using production secrets in CI.** Reduces reproducibility and introduces credential-leak risks.

## 19. Perspective from Declarative Programming

Mappings, queries, transaction annotations, and framework configuration are all declarations of how an application should behave. Integration tests confirm the runtime combines these declarations properly:

- Repositories map data accurately and query with the right semantics.
- Transaction managers commit or roll back at the exact boundaries.
- Isolation and propagation behave safely under concurrency.
- Frameworks bind and validate config from the right sources.
- Dependency injection wires the right beans and resources.
- External side effects are handled safely via outboxes, retries, or compensation.

Good integration tests observe state across real boundaries—reading from a new transaction after commit, enforcing database constraints, or booting ApplicationContext with real property sources. They uncover bugs unit tests and mocks can never prove absent.

## 20. Conclusion

Integration testing data, transactions, and framework configuration verifies how components actually collaborate rather than checking functions in isolation. Production-compatible databases validate SQL, mappings, constraints, and isolation; transaction tests observe commits and rollbacks across real boundaries; configuration tests verify binding, validation, profiles, precedence, and bean wiring.

Major pitfalls include in-memory databases differing from production engines, persistence contexts masking unflushed writes, outer test transactions hiding rollback failures, async work escaping test transactions, and external side effects bypassing database rollback. With clear fixtures, isolated dependencies, and independent boundary reads, integration tests deliver trustworthy evidence that framework declarations execute faithfully under contract.
