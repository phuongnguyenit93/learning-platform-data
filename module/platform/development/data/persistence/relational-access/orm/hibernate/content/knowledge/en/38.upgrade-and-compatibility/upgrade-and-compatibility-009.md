# Running Regression Tests for Data, SQL, Concurrency, and Performance in Hibernate

## 1. Why Does Upgrading Hibernate Require Multi-Layer Regression Testing?

Upgrading Hibernate, Spring Boot, the JDBC driver, or the database can leave an application starting up cleanly and unit tests green while persistence behavior subtly changes in hard-to-spot ways:

- An enum is stored by ordinal instead of string, or a converter alters data representation.
- Hibernate-generated SQL changes `JOIN`s, predicates, pagination, or bind types.
- An association previously fetched in one query now triggers extra `SELECT`s.
- A transaction hits an optimistic-lock conflict at a different point.
- A query runs fast on H2 yet runs slowly or fails on production PostgreSQL/MySQL.
- Timestamps are rounded to a different precision, UUIDs change representation, or sequence allocation produces different ID intervals.
- A bulk update bypasses entity lifecycle hooks and leaves audit/version/cache state out of sync.
- Response latency climbs even though returned results remain accurate.

Therefore, Hibernate regression testing must verify **data, SQL, concurrency, and performance** per use case. Merely checking whether the application compiles or whether a repository returns a single entity is not enough.

A good regression suite answers four questions:

1. Does data keep its exact business meaning after writing and reading?
2. Does Hibernate emit SQL and interact with the database as the application expects?
3. When multiple transactions run concurrently, is data consistent and are contention errors handled properly?
4. Do query cost, latency, and resource consumption stay within acceptable limits?

### 1.1. Learning Outcomes

After this lesson, you can:

1. Establish before-and-after baselines when upgrading Hibernate/driver/database.
2. Test data round-trips, schema migrations, converters, enums, timestamps, UUIDs, and numeric precision.
3. Test SQL semantics without coupling to a specific Hibernate version's aliases or whitespace.
4. Distinguish query executions, JDBC statement executions, batch operations, and database round trips.
5. Verify transaction boundaries, flush/commit/rollback, and generated values.
6. Write concurrency tests for optimistic locking, pessimistic locking, and isolation behavior.
7. Measure query counts, N+1, latency, throughput, row counts, memory, and connection pool usage.
8. Use Testcontainers to test against production-like databases and drivers.
9. Design CI regression gates with sensible thresholds while avoiding flaky tests.
10. Prepare rollout and rollback when upgrading an ORM in a system holding existing data.

## 2. Scope of a Regression Suite

Do not lump every check into one giant test class. Each test layer protects a different kind of contract.

| Test layer | Question to answer | Common tools |
|---|---|---|
| Domain unit tests | Are business rules correct? | JUnit, AssertJ, Mockito |
| Repository integration tests | Are mappings and queries right against the database? | Spring Boot Test, `EntityManager` |
| Data migration tests | Do old schemas and data migrate properly? | Flyway/Liquibase, Testcontainers |
| SQL regression tests | Are query shape, bind types, and row counts reasonable? | Hibernate `Statistics`, datasource proxy |
| Transaction tests | Are flush, commit, and rollback accurate? | `TransactionTemplate`, database |
| Concurrency tests | Are conflicts and isolation handled right? | Multiple threads/transactions, latches |
| Performance tests | Do latency/throughput/resources meet targets? | Suitable JMH, Gatling, k6, profilers |
| API integration tests | Do serialization and endpoints trigger unintended SQL? | `MockMvc`/`WebTestClient` |
| Compatibility matrix | Do supported ORM/driver/database combinations work? | CI matrix, Testcontainers |

Some tests may check multiple aspects together, yet keep assertions focused. For example, an integration test can verify monetary values after round-trip and the read service's query count; do not turn it into a whole-system benchmark.

### 2.1. How Do Regression Tests Differ from New Feature Tests?

Regression tests guard behavior confirmed prior to a change. They typically feature:

- A concrete use case.
- A reproducible fixture.
- Predefined expected outputs.
- Measurable metrics or invariants.
- A clear reason why an incorrect change fails the test.

For example: "When loading an Order detail page with 100 lines, the `SELECT` count does not grow by one query per line." That is a verifiable contract.

By contrast, "the repository runs fast" is not a concrete assertion.

## 3. Establishing a Baseline Before Upgrading

Before changing the Hibernate version, JDBC driver, or database engine, record the current behavior of critical use cases.

### 3.1. Record Dependencies and Environment

The baseline should capture:

- Java runtime and JVM flags.
- Spring Boot version.
- Hibernate ORM Core version.
- Hibernate Envers version if used.
- Jakarta Persistence API version.
- JDBC driver name/version.
- Database engine/version and dialect.
- Connection pool and pool configuration.
- Default transaction isolation.
- Schema migration version.
- Cache provider and L1/L2/query cache config.
- Hibernate properties affecting SQL, batching, fetching, and schemas.
- Active logging/metrics instrumentation.

Baseline table example:

| Component | Before upgrade | After upgrade |
|---|---|---|
| Java | 21.x | 21.x |
| Spring Boot | 3.x.y | 3.x.z |
| Hibernate ORM | 6.x.y | 6.x.z |
| JDBC driver | 42.x | 42.x |
| Database | PostgreSQL 16.x | PostgreSQL 16.x |
| Schema | migration V42 | migration V42 |
| Batch size | 32 | 32 |
| L2 cache | enabled | enabled |

These versions only illustrate the recording format. Projects must fill in actual versions from dependency locks/BOMs and deployment environments.

### 3.2. Fix the Workload

Before/after comparisons are meaningful only under equivalent workloads:

- Identical fixture data or anonymized snapshot.
- Identical counts of orders/customers/lines.
- Identical query filters and page sizes.
- Identical concurrent users/threads.
- Identical warm/cold cache states.
- Identical connection pool limits.
- Identical database resource allocations.
- Identical JVM heap/GC settings.

If pre-upgrade tested 1,000 rows and post-upgrade tested 10 rows, latency cannot be compared directly.

### 3.3. Pick Representative Use Cases

You do not need to benchmark every repository method. Select critical or ORM-high-risk flows:

1. Paginated and sorted list loading.
2. Aggregate detail loading with to-one and to-many associations.
3. Searches with multiple predicates and optional filters.
4. Creating an aggregate with multiple children.
5. Updating an entity with `@Version`.
6. Soft delete or cascading delete.
7. Reports with aggregations/grouping.
8. Batch imports/updates.
9. Reading Envers history if used.
10. Transactions with multiple writers updating the same record.

Each use case can keep its own baseline for results, SQL counts, latency, and concurrency.

## 4. Testing Data After Upgrading

The goal is verifying that stored and retrieved values keep their exact meaning. Do not inspect only the Java object before `persist`.

### 4.1. Round-Trip Test

`Product` entity example:

```java
@Entity
@Table(name = "products")
public class Product {
    @Id
    private Long id;

    @Column(nullable = false, precision = 18, scale = 4)
    private BigDecimal price;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 24)
    private ProductStatus status;

    @Column(nullable = false)
    private Instant createdAt;

    protected Product() {}

    public Product(
            Long id,
            BigDecimal price,
            ProductStatus status,
            Instant createdAt) {
        this.id = id;
        this.price = price;
        this.status = status;
        this.createdAt = createdAt;
    }

    // getters...
}
```

Test:

```java
@Test
void persistsAndReadsProductValues() {
    Instant createdAt = Instant.parse("2026-01-15T10:20:30Z");
    BigDecimal price = new BigDecimal("123.4500");

    Long id = transactionTemplate.execute(status -> {
        Product product = new Product(
            101L, price, ProductStatus.ACTIVE, createdAt
        );
        entityManager.persist(product);
        entityManager.flush();
        return product.getId();
    });

    Product reloaded = transactionTemplate.execute(status ->
        entityManager.find(Product.class, id)
    );

    assertThat(reloaded.getPrice())
        .isEqualByComparingTo("123.4500");
    assertThat(reloaded.getStatus())
        .isEqualTo(ProductStatus.ACTIVE);
    assertThat(reloaded.getCreatedAt())
        .isEqualTo(createdAt);
}
```

This assumes fixtures and a transaction manager are configured. When using `TransactionTemplate`, ensure the write transaction completes before opening the read transaction. If an outer test transaction wraps everything, `find` may return the object from the L1 cache rather than proving database retrieval.

### 4.2. Comparing BigDecimal Properly

`BigDecimal.equals` checks both value and scale:

```java
new BigDecimal("10.0").equals(new BigDecimal("10.00"))
// false
```

`compareTo` compares numeric value:

```java
new BigDecimal("10.0").compareTo(new BigDecimal("10.00"))
// 0
```

For `DECIMAL`/`NUMERIC` columns, the database may normalize scale per schema or dialect. Tests must define the contract:

- Is the numeric value accurate?
- Is scale a required part of the business representation?
- Is there a rounding policy?
- Is there overflow or truncation when precision exceeds bounds?

Do not default to `compareTo` if scale is business-critical; nor use `equals` if the database does not preserve scale and business cares only about numeric value.

### 4.3. Timestamp, Timezone, and Precision

Temporal types must be verified individually:

- `Instant`: a point on the UTC timeline.
- `LocalDateTime`: local date-time without a timezone.
- `OffsetDateTime`: date-time with an offset.
- `LocalDate`: calendar date without time.

Database columns may store timestamps at microsecond/millisecond precision rather than nanoseconds. For instance, an `Instant` with nanoseconds `123456789` may be stored at lower precision.

Tests should define the precision contract. If the database preserves only microseconds, fixtures should use aligned values or assert within supported precision. Do not paper over differences with overly wide tolerances that can hide timezone bugs.

### 4.4. Enum Mapping

If using:

```java
@Enumerated(EnumType.ORDINAL)
private ProductStatus status;
```

enum values are stored by ordinal. Adding or reordering enum constants alters the meaning of existing data.

Usually, when schema permits, `EnumType.STRING` is more resilient to ordering:

```java
@Enumerated(EnumType.STRING)
private ProductStatus status;
```

However, changing from `ORDINAL` to `STRING` is a data migration, not just an annotation edit. Regression tests must read records created under the old representation and verify the migration converts them accurately.

If using `AttributeConverter`, test both directions Java ↔ database representation, including `null`, unknown values, and backward compatibility.

### 4.5. UUID, Boolean, JSON, and Binary Types

These types depend on dialect/driver:

- UUIDs may be stored as native UUID, binary, or `varchar`.
- Booleans may be represented as `BOOLEAN`, `BIT`, `CHAR`, or numbers.
- JSON may be native `JSON`/`JSONB` or text.
- Binary/LOB types may have different size limits and streaming semantics.

Write round-trip tests on the project's real database, checking empty values, `null`, Unicode, nested JSON, and reasonably large sizes.

### 4.6. Unicode and Collation

Test accented characters, supplementary Unicode characters, case folding, and accent-sensitive comparisons. Equality queries can produce different results depending on database collation. H2 does not fully represent production collation. Use Testcontainers with the real database when comparing semantics.

## 5. Testing Schema Migrations and Legacy Data

An application may work on a freshly created schema yet fail when upgrading a database holding years of existing data.

### 5.1. Test from a Previous Schema Version

Process:

1. Create the database using the older migration version.
2. Seed representative data using the old schema.
3. Run Flyway/Liquibase migrations.
4. Boot the application with Hibernate schema validation.
5. Read old records through the new entity mappings.
6. Write new records.
7. Verify constraints, indexes, defaults, and relationships.
8. Verify no data was lost or silently altered in meaning.

Do not create only the latest schema from scratch and call it a migration regression test.

### 5.2. Testing Expand-and-Contract

In rolling deployments, old and new application versions can run concurrently. Migrations should be phased if schema changes are not immediately compatible:

- **Expand:** add new columns/tables/indexes so legacy code still works.
- **Deploy compatible code:** new code reads/writes during the transition phase.
- **Backfill:** migrate old data in controlled batches.
- **Switch reads/writes:** move logic to the new schema once data is ready.
- **Contract:** remove old columns/constraints once no writers use them.

Regression tests should verify intermediate states between phases, not just the final state.

### 5.3. Checking Defaults and Nullability

When adding `deleted BOOLEAN NOT NULL DEFAULT FALSE`, tests must verify:

- Old rows are backfilled properly.
- Inserts from the new app set the right indicator.
- Inserts from legacy writers during transition do not produce `NULL`.
- `NOT NULL` constraints are enforced properly.
- Query predicates do not accidentally drop `NULL` rows.

SQL `NULL` uses three-valued logic. A `deleted = false` predicate does not return rows where `deleted` is `NULL`.

### 5.4. Checking Unique Constraints and Indexes

Migrations may create partial unique indexes, composite indexes, or change collations. Test:

- Duplicate active keys are rejected.
- Archived/soft-deleted records follow business rules.
- Restores do not create duplicate active records.
- Query filters can use indexes per the expected execution plan.
- Migrations do not accidentally drop old constraints.

### 5.5. Baseline Data and Audit History

If enabling Envers or soft deletes on a table with existing data, history does not retroactively appear for changes prior to enablement. Migration tests must verify baseline policy, revision metadata, and reading history after cutover. Do not claim a complete audit trail since entity creation unless a baseline was generated.

## 6. SQL Regression Testing: Check Semantics, Do Not Pin Aliases

Hibernate can change SQL text across versions without changing results. For instance, alias `p1_0` may change to `p0_`, and whitespace or column ordering may shift.

### 6.1. Avoid Snapshotting Full SQL Without a Reason

Assertions comparing exact full SQL strings break easily whenever Hibernate changes aliases, quoting, column order, or formatting even though semantics stayed identical.

Instead, test meaningful contracts:

- Queries return the right rows and ordering.
- Tenant/status predicates are not lost.
- Pagination includes `LIMIT`/`OFFSET` or equivalent syntax accurately.
- Queries do not produce N+1.
- Statement counts stay within budget.
- Bind types match column types.
- DML affects the exact expected row count.
- Native SQL remains schema-compatible.

### 6.2. When Should SQL Shape Be Checked?

There are cases where SQL shape is an important part of the regression contract:

- No large collection joins in paginated queries.
- Tenant predicate must be present.
- Queries must use the proper keyset predicate.
- No per-association `SELECT` statements emitted.
- Parameter placeholders must be used instead of literal concatenation.
- Bulk operations must target the exact intended scope.

When inspecting SQL, normalize irrelevant parts like aliases/whitespace carefully. Do not treat a naive regex as a general SQL parser.

### 6.3. SQL Text and Bind Parameters

SQL logs with `?` show query shape, not values. To verify bind types, use JDBC instrumentation or test driver behavior on synthetic data. Avoid enabling bind `TRACE` on production data because emails, tenant IDs, account identifiers, or secrets can leak into logs.

### 6.4. Native Queries and Stored Procedures

Native SQL is not rewritten by Hibernate like HQL. When upgrading dialects or drivers, check:

- Table/column names and quoting.
- Named/positional parameter binding.
- `ResultSet` mapping.
- Scalar type conversion.
- Pagination syntax.
- Stored procedure result sets/update counts.
- Generated keys and output parameters.

A native query may compile in Java yet fail at runtime when the driver or database changes.

## 7. Testing Ordering, Pagination, and Null Semantics

### 7.1. Ordering Must Be Deterministic

If a query uses:

```hql
select o
from PurchaseOrder o
order by o.createdAt desc
```

multiple rows sharing the same `createdAt` can reorder across runs or after a database upgrade. If the API needs stable ordering, add a tie-breaker:

```hql
select o
from PurchaseOrder o
order by o.createdAt desc, o.id desc
```

Regression tests should assert contract ordering, not rely on incidental database row order.

### 7.2. Pagination Boundaries

Check:

- First page, middle page, last page.
- Empty page.
- Page size 1 and maximum limit.
- Records with duplicate sort keys.
- Concurrent inserts/deletes between two page fetches.
- Count queries and content queries.
- Collection fetches not triggering in-memory pagination.

If using keyset pagination, test boundary values, duplicate sort keys, and both `ASC`/`DESC` directions.

### 7.3. NULL Semantics

Databases can differ in default null ordering and function behavior. If null ordering is part of the API, specify it explicitly via query/`CASE` expressions or appropriate dialect support, then test on the production database.

Also check:

- `IS NULL`/`IS NOT NULL`.
- Optional associations.
- `LEFT JOIN` and predicates in `WHERE` vs `ON`.
- Aggregates `COUNT`, `SUM`, `AVG` when zero rows match.
- Empty `IN` collections.
- Null parameter binding.

### 7.4. Page Count Queries

Spring Data `Page` can run separate data and count queries. After upgrading, the query parser or generated count query may change. Verify `totalElements`, `totalPages`, content, and consistent filters. With `GROUP BY`/`HAVING` or joins, consider declaring an explicit count query.

## 8. Testing Mappings and Lifecycle

### 8.1. Identifier Generation

Verify strategies:

- `IDENTITY`.
- `SEQUENCE`.
- `TABLE`.
- UUID/application-assigned IDs.

With `SEQUENCE`, `allocationSize` and the database sequence increment must be compatible. Changing generators can affect sequence fetch counts and ID ranges. Do not assume contiguous IDs; rollbacks or pooled allocation create gaps.

### 8.2. Optimistic Version

For `@Version` attributes, tests verify:

- `INSERT` sets the initial version per provider.
- Successful `UPDATE` increments the version.
- Stale-version `UPDATE` is rejected.
- Rollback does not commit the new state/version.
- Bulk JPQL DML does not automatically perform optimistic locking like individual managed entity updates do.
- Custom SQL updates/deletes keep version predicates and row-count semantics.

Do not hardcode initial version values unless required by the provider contract; assert monotonic/change behavior appropriately.

### 8.3. Cascade and Orphan Removal

Write tests for each aggregate operation:

- Persist parent with children.
- Add child to collection and sync owning side.
- Remove child when `orphanRemoval` is enabled.
- Remove parent with `CascadeType.REMOVE`.
- Mutate owning side/inverse side.
- Roll back mid-transaction.
- Soft delete if mapped accordingly.

Hibernate upgrades can expose previously flawed mappings. Inspect both database rows and the object graph after flush/reload.

### 8.4. Entity Callbacks and Listeners

If the app uses `@PrePersist`, `@PreUpdate`, `@PreRemove`, Hibernate event listeners, or Envers, test side effects:

- Callbacks run for the intended operations.
- They do not run when bulk DML bypasses the lifecycle.
- Timestamp/actor fields are recorded accurately.
- Listeners do not access lazy associations causing N+1.
- Exceptions in callbacks roll back transactions as expected.
- Revision metadata aligns with audit events.

### 8.5. Generated Columns and Database Defaults

When the database generates columns or triggers update values, check how Hibernate reads back generated values after `INSERT`/`UPDATE`. `insertable=false`, `updatable=false`, `@Generated`, or provider-specific generated properties can affect refresh behavior.

Tests must re-read from the database, not just assert Java objects prior to flush.

## 9. Testing Transactions, Flush, Commit, and Rollback

### 9.1. Flush Is Not Commit

```java
@Transactional
public void updateName(Long id, String name) {
    Product product = entityManager.find(Product.class, id);
    product.rename(name);
    entityManager.flush();
    // SQL has been sent, yet the transaction can still roll back.
}
```

Regression tests must distinguish:

- State inside the persistence context.
- State flushed to the transaction.
- State committed and visible from another transaction.
- State after rollback.

### 9.2. Test Rollback Using a New Transaction to Re-Read

Example using `TransactionTemplate`:

```java
transactionTemplate.executeWithoutResult(status -> {
    Product product = entityManager.find(Product.class, productId);
    product.rename("Temporary");
    entityManager.flush();
    status.setRollbackOnly();
});

String persistedName = transactionTemplate.execute(status ->
    entityManager.find(Product.class, productId).getName()
);

assertThat(persistedName).isEqualTo("Original");
```

This assumes each `execute` runs a fresh transaction with no outer test transaction wrapping it. When using Spring's `EntityManager` proxy, each transaction gets its own persistence context.

### 9.3. Transaction Propagation

If services use `REQUIRES_NEW`, `NESTED`, or `MANDATORY`, regression tests should verify exact propagation:

- Does an inner committed transaction survive an outer rollback?
- Does an exception mark rollback-only?
- Does `UnexpectedRollbackException` occur?
- Do audit/outbox records share the same transaction as business data?

Do not infer transaction behavior solely from annotations; invoke beans through Spring proxies and check the database after the transaction finishes.

### 9.4. Isolation Levels

Isolation affects repeatable reads, phantom rows, lost updates, and locking. Different databases have different default semantics. If business logic depends on isolation, declare it and test on the real database rather than relying on H2.

## 10. Concurrency Testing: Optimistic Locking

Suppose two users edit the same `Product`. Both read version 5. The first updates price and commits version 6. The second still writes based on version 5.

Hibernate uses `@Version` to prevent silent overwrites.

### 10.1. Entity and SQL

```java
@Entity
public class Product {
    @Id
    private Long id;

    @Version
    private long version;

    private BigDecimal price;

    public void changePrice(BigDecimal value) {
        this.price = value;
    }
}
```

When Hibernate updates, SQL normally has a predicate equivalent to:

```sql
UPDATE product
SET price = ?, version = ?
WHERE id = ? AND version = ?;
```

If the database version no longer matches, the affected row count is 0 and Hibernate reports an optimistic-lock failure per provider/Spring exception translation.

### 10.2. Tests Need Two Independent Transactions

Concurrency cannot be tested by two sequential service calls. You need two persistence contexts and two database transactions running on different threads.

Conceptual test pattern with latches:

```java
CountDownLatch bothLoaded = new CountDownLatch(2);
CountDownLatch allowCommit = new CountDownLatch(1);

Callable<Void> worker = () -> {
    transactionTemplate.executeWithoutResult(status -> {
        Product product = entityManager.find(Product.class, productId);

        bothLoaded.countDown();
        await(allowCommit);

        product.changePrice(new BigDecimal("150.00"));
    });
    return null;
};

Future<Void> first = executor.submit(worker);
Future<Void> second = executor.submit(worker);

bothLoaded.await();
allowCommit.countDown();

List<Future<Void>> results = List.of(first, second);
```

This illustrates synchronization; real tests must implement the `await` helper, manage executor lifecycle, and collect exceptions from `Future`s. Both workers must run with Spring's transaction-scoped `EntityManager` proxy or separate `EntityManager` instances; never share one `EntityManager` instance across threads.

### 10.3. Expected Assertions

With two transactions reading the same version and both writing:

- One transaction commits successfully.
- The other transaction hits an optimistic-lock conflict.
- The final price belongs to the winning transaction.
- Version increments match the committed updates.
- Zero silent overwrites occur.
- Exceptions may surface at flush or commit, so inspect `Future.get()`.

Do not assert which specific transaction wins; thread scheduling is non-deterministic.

### 10.4. Testing Retries

If the application retries optimistic locks:

1. Verify retries run only for matching exceptions.
2. Retried transactions must reload fresh state/version.
3. No infinite retries.
4. No duplicate external side effects such as emails or payments.
5. Use idempotency keys/outboxes where external effects must be protected.

Do not retry inside a transaction already marked rollback-only.

## 11. Testing Pessimistic Locking

For operations needing serialized writers, you can use:

```java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("select p from Product p where p.id = :id")
Optional<Product> findForUpdate(@Param("id") Long id);
```

The database may issue a lock equivalent to `SELECT ... FOR UPDATE`, depending on dialect.

Tests must verify:

- Transaction A acquires the lock.
- Transaction B attempts to acquire the same lock.
- B blocks or times out per lock timeout policy.
- Once A commits/rolls back, B proceeds or fails appropriately.
- Locks release when the transaction ends.
- Deadlocks are handled per policy rather than hanging requests indefinitely.

### 11.1. Do Not Write Tests Based on Fixed Sleeps

`Thread.sleep(100)` does not prove transaction B waited on the lock. Use latches/barriers and database-observable state to synchronize; bound timeouts so tests cannot hang CI.

### 11.2. Lock Timeouts and Dialects

JPA lock timeout hints, Hibernate settings, and database lock timeouts are not supported identically everywhere. Testcontainers should run the production-like engine/version. Verify actual timeout behavior rather than just checking an annotation exists.

### 11.3. Pessimistic Locks Do Not Replace Invariants

If business rules require non-negative quantities, you still need conditional updates, constraints, or suitable validation. Locking reduces races, yet does not replace every data-protection layer.

## 12. Testing Isolation Anomalies

Depending on business rules, regression tests can simulate:

- **Lost update:** two writers overwrite each other.
- **Non-repeatable read:** the same transaction reads a row twice and sees different values.
- **Phantom read:** the same predicate query sees added/removed rows.
- **Write skew:** two transactions check an invariant across multiple rows and update different rows, violating the invariant.
- **Dirty read:** reading uncommitted data if isolation allows it.

### 12.1. Inventory Invariant Example

Suppose total reservations must not exceed inventory. Two transactions both read `available = 1` and each places 1 reservation. Without locks/atomic conditional updates/constraints, both could succeed.

A possible solution:

```sql
UPDATE inventory
SET available = available - 1
WHERE product_id = ?
  AND available >= 1;
```

Only count success when the affected row count equals 1. This is an atomic conditional update avoiding the single-row read-then-write race.

### 12.2. Testing Races with Barriers

Both transactions read/reach a barrier and then execute the operation concurrently. Assert that only one succeeds when initial inventory is 1. Afterward:

- `available` is non-negative.
- Only one reservation exists.
- No transaction succeeded without a reservation or vice versa.
- Rollback leaves no partial state.

### 12.3. Isolation Behavior Is Database-Specific

Do not copy isolation test conclusions from H2 to PostgreSQL/MySQL/SQL Server. `READ_COMMITTED`, `REPEATABLE_READ`, and `SERIALIZABLE` have different semantics and locking implementations. Test on the real engine and record exact isolation config.

## 13. Testing SQL Counts and Detecting N+1 in Regression Suites

A Hibernate upgrade can alter fetch behavior or SQL generation. Set query budgets for critical use cases.

### 13.1. Hibernate Statistics

Test configuration:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
spring.jpa.open-in-view=false
```

Measure:

```java
Statistics stats = entityManagerFactory
    .unwrap(SessionFactory.class)
    .getStatistics();

stats.setStatisticsEnabled(true);
stats.clear();

OrderDetailDto result = orderQueryService.getDetail(orderId);

long statements = stats.getPrepareStatementCount();
long entityLoads = stats.getEntityLoadCount();
long collectionFetches = stats.getCollectionFetchCount();
```

Counters accumulate at the `SessionFactory` level. Read them immediately after the operation, isolate tests from other requests, and do not run tests in parallel when using global `stats.clear()`.

### 13.2. Seed First, Reset Afterward

Order:

1. Seed fixtures in a dedicated transaction and commit.
2. Start a fresh persistence context.
3. Evict L2/query caches if measuring cold cache.
4. Reset `Statistics`.
5. Call the use case via Spring proxy.
6. Capture counters after the service transaction completes.
7. Assert query budgets and outputs.

Resetting before seeding includes fixture `INSERT`/`SELECT` statements in the use case count. An outer test transaction holding the same `EntityManager` lets the L1 cache mask N+1s.

### 13.3. Fixtures Must Have Sufficient Cardinality

A 1-order fixture cannot distinguish 2 queries from N+1. Test 1, 10, and 100 parent records with distinct association targets:

| Cardinality | Fixed fetch plan | Typical to-one N+1 |
|---:|---:|---:|
| 1 | 1–2 statements | 2 |
| 10 | 1–2 statements | 11 |
| 100 | 1–2 statements | 101 |

With batch fetching, query counts can grow by number of batches. Regression assertions should check growth per design rather than requiring identical counts everywhere.

### 13.4. Measure SELECT and DML Separately

During create/update/delete, `INSERT`s proportional to child entities can be normal behavior. Do not use one combined query count to declare N+1. Use a JDBC proxy to classify `SELECT`, `INSERT`, `UPDATE`, `DELETE`, and batch executions when needed.

### 13.5. Low Query Count Does Not Guarantee Performance

A single `JOIN` can emit one statement while returning tens of thousands of duplicated rows. Combine query counts with result row counts, execution plans, DB time, memory, and request latency.

## 14. Performance Testing Comparable Before and After

### 14.1. Select Metrics

At minimum track:

- Throughput (requests/second or operations/second).
- Latency p50, p95, p99.
- Database execution time.
- Query/statement counts.
- Rows returned/affected.
- Connection pool active/idle/wait.
- CPU, heap, allocation, and GC.
- Lock waits, deadlocks, and transaction retries.
- Cache hits/misses.
- Error/timeout rates.

Mean latency alone hides tail latency. A few very slow requests degrade user experience even when the mean stays low.

### 14.2. Same Workload and Same Conditions

To compare before/after:

- Use identical hardware/container limits.
- Identical database dataset and indexes.
- Identical JVM heap and GC.
- Identical connection pool size.
- Identical concurrency, request mix, and think time.
- Identical warm-up and measurement duration.
- Identical cache state.
- Identical database statistics/maintenance state where possible.

If a database container hits CPU throttling in one run and not another, benchmarks cannot tell whether the new Hibernate version is faster or slower.

### 14.3. Warm Up Before Measuring

JVM JIT, class loading, connection pool initialization, and cache warm-up make initial requests slower. Run a long enough warm-up before measurement, and document whether warm-up includes cache warming.

Measure separately:

- Cold start/cold cache.
- Warm steady-state.
- Cache-miss workloads.
- Peak concurrency.

### 14.4. Repeat Multiple Runs and Report Distributions

Run multiple iterations, save raw results, and report p50/p95/p99 alongside variance. Never conclude from a single run. Use identical duration/iteration counts for baseline and candidate.

### 14.5. Set Regression Thresholds

Illustrative policy example:

- p95 latency increases by no more than 10% on a steady workload.
- Endpoint query count does not scale linearly with records.
- Error rate does not increase.
- Throughput does not drop beyond the agreed threshold.
- No deadlocks or timeouts beyond budget.

Thresholds must reflect application SLOs and environment noise. A shared CI runner is usually unsuitable for failing builds on 2–3 ms latency shifts; run strict query-count gates in CI and tighter latency benchmarks in dedicated performance environments.

### 14.6. Do Not Conflate ORM Benchmarks with Database Benchmarks

If a query slows down, separate:

- Hibernate generating different SQL.
- JDBC driver changing bind/execute behavior.
- Database query plan shifting.
- Index/statistics differences.
- Network or pool waits.
- CPU-heavy hydration/result mapping.
- Logging/metrics overhead.

Use tracing/metrics to locate the cost rather than blaming Hibernate for every change.

## 15. Testing Batching After Upgrading

Hibernate supports batching for `INSERT`/`UPDATE`/`DELETE`:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
```

Test:

- Create multiple entities in a single transaction.
- Flush at batch boundaries.
- Count batch executions and parameter sets.
- Verify generated IDs match the generator.
- Verify version columns and affected row counts.
- Measure memory and transaction duration.

### 15.1. IDENTITY Can Limit Insert Batching

The `IDENTITY` generator typically requires immediate `INSERT`s to retrieve generated keys, which can limit batching compared to `SEQUENCE` depending on Hibernate/dialect. Upgrades can alter batching details; measure on the real database.

### 15.2. Flush/Clear in Batches

Large batch imports can use:

```java
for (int i = 0; i < records.size(); i++) {
    entityManager.persist(map(records.get(i)));

    if ((i + 1) % 50 == 0) {
        entityManager.flush();
        entityManager.clear();
    }
}
```

`flush` sends pending SQL; `clear` detaches entities to bound persistence-context memory. If references to detached entities remain, do not keep mutating them as managed state. Tests must confirm associations/IDs stay intact across batches.

### 15.3. Batch Regressions Are Not Just INSERT Log Line Counts

The SQL logger may print one line per prepared statement while the driver batches executions. Use JDBC instrumentation to distinguish batch entries from `executeBatch` calls. Do not turn on bulk bind `TRACE` just to count.

## 16. Testing Connection Pools and Transaction Timeouts

Upgrading Hibernate/drivers can change how long connections are held, fetch behavior, or transaction durations.

Monitor:

- Active connections.
- Idle connections.
- Pending/waiting threads.
- Connection acquisition timeouts.
- Connection leak detection.
- Transaction duration.
- Query timeouts.
- Statement cancellation.

An N+1 endpoint holds connections longer due to many `SELECT`s; pools exhaust even when individual `SELECT`s look fast.

### 16.1. Stress Test a Small Pool

Run concurrency higher than pool size to verify:

- Requests wait within bounded limits.
- Timeouts fail cleanly.
- Connections return after exceptions/rollbacks.
- No leaks occur during lazy loading or result streaming.
- Batch transactions do not hold connections too long.

### 16.2. Streaming and Cursors

If using Spring Data `Stream` or JDBC cursors, verify streams are closed and consumed within an appropriate transaction. Do not pass open streams across controller responses or after transactions end if the provider requires an open cursor/connection.

## 17. Testcontainers for Real Databases and Drivers

H2 is useful for fast tests yet does not fully represent PostgreSQL, MySQL, SQL Server, or Oracle.

Testcontainers starts real databases in containers to test:

- SQL dialects.
- Timestamp/UUID/JSON mappings.
- Unique constraints and partial indexes.
- Locking/isolation.
- Pagination.
- Sequences/generated keys.
- JDBC batching.
- Native queries.
- Migration scripts.

### 17.1. PostgreSQL Container Example

```java
@Testcontainers
@SpringBootTest
class ProductRepositoryPostgresIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16")
            .withDatabaseName("app_test")
            .withUsername("test")
            .withPassword("test");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
```

This is a common configuration example; matching Testcontainers PostgreSQL/JUnit and Spring Boot dependencies are required. Pin image versions/digests for reproducible tests; do not use `latest`.

### 17.2. The Driver Version Must Be the Version Under Test

The database container does not determine the JDBC driver dependency. Run a matrix with old and new driver versions against the same database image to isolate driver impact.

### 17.3. Database Version Matrix

If the application supports multiple database versions, run the integration suite on versions within the support policy. You do not need the full performance suite on every cell; you can split smoke/data compatibility from performance-critical scenarios.

## 18. Testing the Hibernate Compatibility Matrix

When changing Hibernate major/minor versions, document supported combinations:

| Component | Matrix considerations |
|---|---|
| Java | Minimum JDK and production JDK |
| Spring Boot | Supported Boot versions |
| Hibernate ORM | Core versions before/after |
| Envers | Same compatible line as ORM Core |
| Jakarta Persistence | API version supported by stack |
| JDBC driver | Supported driver versions |
| Database | Engine and major versions |
| Cache provider | Provider/version and integration |
| Bytecode enhancement | Plugin/runtime configuration |
| Migration tool | Flyway/Liquibase version |

Do not upgrade Envers far away from Hibernate Core without confirming compatibility. The Spring Boot BOM typically manages a compatible dependency set; if overriding versions, inspect the entire dependency tree.

### 18.1. Major Upgrades Require Reading the Migration Guide

Changes that can affect behavior:

- `javax.persistence` to `jakarta.persistence`.
- Removed/deprecated APIs.
- HQL parser/semantic validation.
- SQL generation and dialect changes.
- Type system/JDBC type mappings.
- Identifier generator behavior.
- Fetch plans and pagination behavior.
- Event/listener APIs.
- Configuration property names/defaults.

The regression suite must target the areas the application actually uses, not just run one basic CRUD test.

### 18.2. Test Compile-Time and Runtime Separately

Compile success does not prove SQL/mapping accuracy. Runtime startup success does not prove data compatibility. You need all of:

- Compile/architecture tests.
- Application context startup.
- Schema validation/migrations.
- Integration tests.
- Concurrency/performance tests.

## 19. Testing Envers, Soft Delete, and Related Features

If the application uses Envers:

- `ADD`/`MOD`/`DEL` revision types are accurate.
- Revision metadata and timestamps are accurate.
- Association history is accurate.
- Rollbacks leave no committed audit rows.
- Bulk/native mutations follow policy.
- Audit table schema migrations are accurate.

If using soft delete:

- `remove` flips the indicator accurately.
- Default queries hide tombstones.
- Restore paths enforce authorization.
- Unique constraints for active records hold.
- Bulk DML does not bypass policy.
- Caches and association loads stay consistent.

Upgrading Hibernate can change SQL or event behavior. Test against business contracts and final persisted data, not just logger names or SQL aliases.

## 20. Testing Query Plan and Index Regressions

Identical SQL text does not guarantee identical execution plans. Database statistics, versions, parameter types, and index changes can make the optimizer choose a different plan.

### 20.1. Inspect EXPLAIN

On PostgreSQL, for example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, order_number
FROM purchase_orders
WHERE status = 'OPEN'
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

`EXPLAIN ANALYZE` executes the query; use it only in suitable data/environments, avoiding write queries or unexpected heavy workloads.

### 20.2. Do Not Snapshot Plan Text Verbatim

Plans change cost estimates, node order, row estimates, and timings with data and database versions. Check essential characteristics:

- Is the expected index used when predicates/selectivity fit?
- Is there an unexpected full table scan on a large table?
- Are estimated rows wildly off from actual rows?
- Are there sort/hash spills?
- Did buffer reads spike sharply?
- Does join order cause row explosions?

Do not require a plan to match line-for-line across database minor versions.

### 20.3. Use Realistic Cardinality and Statistics

Tiny fixtures cause the optimizer to pick sequential scans even when production uses indexes. Performance tests need sufficiently large/diverse data with updated database statistics.

## 21. SQL Regression Testing and Safe Logging

In test environments:

```properties
spring.jpa.show-sql=false
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=OFF
logging.level.org.hibernate.orm.jdbc.extract=OFF
spring.jpa.properties.hibernate.generate_statistics=true
```

SQL `DEBUG` reveals query shape; `Statistics` provides counts. Bind/extract `TRACE` is unnecessary for detecting N+1.

If investigating bind types, run local tests on synthetic data with the corresponding category enabled briefly. Never let parameter values, PII, tokens, or credentials enter CI artifacts.

### 21.1. Do Not Log Full SQL as a Metric Label

Use stable query keys such as `OrderRepository.findPage`, not raw SQL or parameter values as metric labels due to high cardinality and data leak risks.

### 21.2. SQL Comments

If enabling Hibernate SQL comments, include only static operation names. Never place request bodies, emails, tenant secrets, or sensitive identifiers inside comments.

## 22. Regression Tests for Special Repository Methods

### 22.1. Bulk JPQL Update/Delete

Bulk DML bypasses per-entity dirty checking/lifecycle callbacks per JPA semantics. Check:

- Rows affected.
- Whether the persistence context becomes stale.
- Whether `clear`/`refresh` is needed.
- Whether `@Version` is checked as required.
- Whether Envers/listeners/cascades are bypassed.

After bulk DML, test with a fresh `EntityManager` to read database state.

### 22.2. Native Queries

Check result mappings, scalar types, pagination, parameter binding, and dialect-specific syntax. Native SQL does not automatically apply all ORM filters or soft-delete restrictions like HQL entity queries do.

### 22.3. Stored Procedures

Check input/output parameters, cursors/result sets, transaction semantics, update counts, and driver compatibility. A database procedure may execute many internal statements while JDBC instrumentation sees only a single `CALL`.

### 22.4. Streaming Queries

Check stream lifecycle, transaction scope, connection release, and memory. Unclosed streams exhaust pools; eager stream materialization loads all data and spikes memory.

### 22.5. Locking Repository Methods

Test `@Lock` queries, lock timeouts, transaction requirements, and behavior on the production database. Do not just assert the method annotation.

## 23. Organizing Test Suites for Stable CI

A pipeline can split into:

**Pull request:**

- Unit tests.
- Fast repository integration tests.
- Migration smoke tests.
- Query-count regression tests.
- Deterministic concurrency tests.

**Main/nightly:**

- Full Testcontainers matrix.
- Concurrency stress scenarios.
- Performance comparisons in a controlled environment.
- Large data migration tests.
- Warm/cold cache scenarios.

**Pre-release:**

- Staging smoke tests.
- Rolling deployment compatibility.
- Read/write compatibility between old/new app versions.
- Backup/restore rehearsal.
- Performance soak tests.

### 23.1. Do Not Run Global Counters in Parallel

Hibernate `Statistics` is normally global per `SessionFactory`. When multiple tests clear and read counters concurrently, results are polluted. Run query-count tests sequentially or use a test/request-scoped JDBC listener.

### 23.2. Avoid Overly Sensitive Latency Thresholds on Shared CI

Shared runners experience CPU/network noise. Enforce strict query-count gates on PRs, and run latency gates on dedicated runners with multi-run baselines and justified tolerances.

### 23.3. Archive Useful Artifacts

Save:

- Test reports and failure details.
- Database engine/driver/Hibernate versions.
- Query keys and counts.
- Benchmark raw samples/percentiles.
- Migration versions/checksums.
- Container image versions.
- Scrubbed execution plans without sensitive data.

Never archive bind values or production PII in artifacts.

## 24. Testing Rolling Upgrades and Backward Compatibility

In rolling deployments, old nodes and new nodes run concurrently. The schema must support both during the transition.

### 24.1. Read Compatibility

- Can the old app read rows written by the new app?
- Can the new app read un-backfilled legacy rows?
- Does a new enum value break parsing in the old app?
- Do nullable/default columns preserve old semantics?
- Is JSON payload versioning backward-compatible?

### 24.2. Write Compatibility

- Does the old app omit new columns and insert invalid `NULL`s?
- Does the new app write representations the old app cannot understand?
- Are sequence/default behaviors compatible?
- Do new triggers alter old writer behavior?
- Do old nodes physically `DELETE` soft-deleted rows?

### 24.3. Expand-Contract Testing

Test at least three states:

1. Schema expanded, old app still runs.
2. New app runs on expanded schema while old app still coexists.
3. Once all old instances drain, contract migration drops legacy structures.

If mixed-version writers cannot be supported, deployment requires a cutover/downtime window or explicit database safeguards.

## 25. Troubleshooting Failing Regression Tests

### 25.1. Data Differs Before/After

Inspect:

- Column precision/scale.
- Timestamp timezone/precision.
- Enum representation.
- `AttributeConverter`.
- Null/default values.
- Collation/case sensitivity.
- Generated columns/triggers.
- Schema migration/backfill.
- Whether L1/L2 caches return stale state.

### 25.2. SQL Count Increased

Inspect:

- A `LAZY` association newly accessed by a mapper.
- Changed fetch graph/query method.
- `EAGER` association emitting secondary `SELECT`s.
- `Page` count queries.
- Auto-flush before query execution.
- Sequence/identifier generation.
- Filters/interceptors/listeners.
- L2/query cache differing from baseline.
- JSON serialization and OSIV.

### 25.3. SQL Fails After Upgrade

Inspect:

- Hibernate dialect and database version.
- Reserved keywords/quoting.
- Native SQL.
- Type mappings/JDBC bind types.
- HQL parser/semantic changes.
- Column names/physical naming strategy.
- Schema migrations and database permissions.
- Driver compatibility.

### 25.4. Flaky Concurrency Tests

Inspect:

- Are the two transactions truly independent?
- Is an `EntityManager` shared?
- Do latches/barriers synchronize reads at the right moment?
- Does an outer test transaction wrap the test?
- Do exceptions occur at flush or commit?
- Do database isolation/lock timeouts match real environments?
- Is the thread pool shut down and are futures collected?

Never replace concurrency tests with `Thread.sleep` assuming a race occurred.

### 25.5. Performance Dropped While Query Count Stayed Flat

Possible causes:

- SQL plan changed.
- `JOIN` returns more rows.
- JDBC driver behavior/batching changed.
- Hydration/type conversion uses more CPU.
- Connection pool waits.
- Lock contention.
- GC/memory pressure.
- Logging/metrics overhead.
- Different database statistics/indexes.

A stable query count does not prove stable performance.

## 26. Combined Test Example for a Read Use Case

Suppose Order detail returns `Customer` and 50 `OrderLine`s with `Product`. Service is invoked via Spring proxy, OSIV disabled, fixtures committed.

```java
@SpringBootTest(properties = {
    "spring.jpa.open-in-view=false",
    "spring.jpa.properties.hibernate.generate_statistics=true"
})
class OrderDetailRegressionIT {

    @Autowired
    private OrderQueryService service;

    @Autowired
    private EntityManagerFactory emf;

    @Test
    void loadsDetailWithinQueryBudget() {
        Long orderId = seedCommittedOrderWithDistinctProducts(50);

        SessionFactory sessionFactory =
            emf.unwrap(SessionFactory.class);

        Statistics stats = sessionFactory.getStatistics();
        stats.setStatisticsEnabled(true);
        stats.clear();

        OrderDetailDto result = service.getDetail(orderId);

        long statementCount = stats.getPrepareStatementCount();
        long collectionFetches = stats.getCollectionFetchCount();

        assertThat(result.lines()).hasSize(50);
        assertThat(result.customerName()).isNotBlank();
        assertThat(statementCount).isLessThanOrEqualTo(3);
        assertThat(collectionFetches).isLessThanOrEqualTo(1);
    }
}
```

The budget exemplifies a fetch plan covering header/customer and lines/product. The fixture helper must commit before resetting; the test must not run in parallel with other tests sharing `Statistics`. If the service method legitimately runs a count query/filter, adjust the budget with a documented explanation.

## 27. Optimistic-Lock Regression Test Example

Conceptual test pattern:

```java
@Test
void concurrentUpdatesAllowOnlyOneWriter() throws Exception {
    Long id = seedCommittedProduct();

    CountDownLatch loaded = new CountDownLatch(2);
    CountDownLatch proceed = new CountDownLatch(1);

    Callable<Void> update = () -> {
        transactionTemplate.executeWithoutResult(status -> {
            Product product = entityManager.find(Product.class, id);
            loaded.countDown();
            await(proceed);
            product.changePrice(new BigDecimal("150.00"));
        });
        return null;
    };

    ExecutorService pool = Executors.newFixedThreadPool(2);
    try {
        Future<Void> first = pool.submit(update);
        Future<Void> second = pool.submit(update);

        assertThat(loaded.await(10, TimeUnit.SECONDS)).isTrue();
        proceed.countDown();

        int successes = 0;
        int optimisticFailures = 0;

        for (Future<Void> future : List.of(first, second)) {
            try {
                future.get(10, TimeUnit.SECONDS);
                successes++;
            } catch (ExecutionException ex) {
                if (hasOptimisticLockCause(ex)) {
                    optimisticFailures++;
                } else {
                    throw ex;
                }
            }
        }

        assertThat(successes).isEqualTo(1);
        assertThat(optimisticFailures).isEqualTo(1);
    } finally {
        proceed.countDown();
        pool.shutdownNow();
    }
}
```

This is an illustrative structure requiring `await` and `hasOptimisticLockCause` helpers, injected `TransactionTemplate`, and a transaction-scoped `EntityManager` proxy. Each thread gets an independent transaction and persistence context. Do not put `@Transactional` on the test method itself, because an outer transaction breaks worker isolation.

Depending on configuration, the exception may be wrapped by Spring exception translation or sit deeper in the cause chain. The test should recognize both provider exceptions and matching Spring wrappers.

## 28. Pre-Release Upgrade Regression Checklist

### Data

- Critical round-trip values accurate.
- `BigDecimal` precision/scale accurate.
- Timestamp/timezone/precision accurate.
- Enum/converter/UUID/JSON mappings accurate.
- Unicode/collation accurate.
- Null/default/generated values accurate.
- Legacy data readable after migration.
- Foreign keys, unique constraints, and indexes intact.

### SQL and ORM

- Repository queries return right rows and ordering.
- Pagination/count queries accurate.
- Native SQL/stored procedures work.
- Query budgets do not exceed expectations.
- No N+1 in associations/serialization.
- Batch fetching/DML batching measured.
- Bulk DML and lifecycle/audit semantics accurate.
- No sensitive SQL literals or bind values in logs.

### Transactions and Concurrency

- Flush/commit/rollback accurate.
- Optimistic-lock conflicts detected.
- Pessimistic locks/timeouts accurate.
- Invariants hold under races.
- Isolation levels match database expectations.
- Retries do not duplicate external side effects.
- Connections/transactions release on errors.

### Performance and Operations

- p95/p99 and throughput within SLO.
- Query counts, rows, DB time, and execution plans reasonable.
- Connection pool does not exhaust.
- Memory/GC do not spike abnormally.
- Test matrix matches Java/Hibernate/driver/database versions.
- Rolling deployments compatible.
- Backup/restore and rollback plans rehearsed.

## 29. Practice Exercises

**Exercise 1 — Baseline.** Pick an Order list endpoint; record Hibernate/driver/database versions, fixture cardinality, query count, and p50/p95/p99 before upgrading.

**Exercise 2 — Data Round-Trip.** Write tests for `BigDecimal`, `Instant`, enum, UUID, Unicode, and JSON on a real database.

**Exercise 3 — Migration.** Create a database on the previous schema version, seed legacy data, run Flyway/Liquibase, and confirm new mappings read it.

**Exercise 4 — SQL Semantics.** Verify predicates, tenant conditions, ordering, and pagination without snapshotting aliases/whitespace of the full SQL string.

**Exercise 5 — Query Budget.** Measure `SELECT` statements for 1/10/100 Orders with distinct Customers; detect N+1.

**Exercise 6 — Fetch Regression.** Compare `JOIN FETCH`, `EntityGraph`, DTO projections, and batch fetching; record both statement counts and returned row counts.

**Exercise 7 — Transaction Rollback.** Flush an update then roll back; re-read in a new transaction and verify the database retains old state.

**Exercise 8 — Optimistic Locking.** Two transactions read the same version and both update; confirm only one commits.

**Exercise 9 — Pessimistic Locking.** Use `PESSIMISTIC_WRITE` and test waiting/timeouts on a Testcontainers database.

**Exercise 10 — Inventory Race.** Two requests reserve a product simultaneously when `available = 1`; verify only one reservation succeeds.

**Exercise 11 — Isolation.** Simulate non-repeatable reads or write skew per supported database isolation levels.

**Exercise 12 — JDBC Batching.** Insert 1,000 records across different batch sizes; measure batch executions, throughput, and memory.

**Exercise 13 — Query Plans.** Compare `EXPLAIN ANALYZE` before/after upgrading with identical datasets and indexes.

**Exercise 14 — Driver Matrix.** Run the same integration tests with old and new JDBC driver versions against the same database image.

**Exercise 15 — Rolling Compatibility.** Run old/new application versions against an expanded schema and verify read/write compatibility.

**Exercise 16 — CI Gate.** Separate query-count regression tests from dedicated performance benchmarks; define thresholds and failure reports.

## 30. Self-Check Questions

**1. Why does a Hibernate upgrade require testing data after a round-trip?**

Because type mappings, converters, precision, enum representations, generated values, and dialect behavior can change even when code compiles.

**2. Why should you not snapshot full SQL text?**

Aliases, whitespace, column order, and formatting can change without altering semantics. Assert query behavior and meaningful SQL shape instead.

**3. Is `getPrepareStatementCount()` the number of network round trips?**

Not necessarily. It is a Hibernate `Statistics` counter; JDBC batches, driver protocols, and database calls have their own semantics.

**4. Why seed and commit fixtures before resetting counters?**

So fixture creation is excluded from the use-case count and the measured operation runs in a fresh persistence context.

**5. Why do concurrency tests need two independent `EntityManager`s/transactions?**

One persistence context cannot simulate two concurrent writers; `EntityManager` is not thread-safe and must not be shared across threads.

**6. What does optimistic locking protect against?**

It detects updates based on stale versions, preventing lost updates per the mapping/version strategy.

**7. Why must pessimistic locking be tested on a real database?**

Lock syntax, timeouts, isolation, and lock behavior depend on the dialect/engine.

**8. Why can't H2 replace Testcontainers with the production database?**

H2 has different dialect, type, collation, locking, pagination, and driver behavior from real databases.

**9. What can slow an endpoint down when query counts did not increase?**

Execution plans, rows returned, hydration, driver, pool waits, locks, CPU, memory, or GC.

**10. Why must migration tests start from an old schema?**

Because creating the newest schema from scratch does not test backfills, defaults, nullability, or compatibility with existing data.

**11. Why can a `Page` query emit two `SELECT`s without being N+1?**

One query fetches content and one fetches count, which is normal Spring Data `Page` behavior.

**12. Why shouldn't bind `TRACE` be enabled in production for benchmarking?**

It can log PII/secrets, generate massive log volume, and distort the execution cost being measured.

**13. How does bulk JPQL update differ from managed entity updates?**

Bulk DML bypasses per-entity dirty checking/lifecycle callbacks and can make the persistence context stale.

**14. When is an expand-and-contract migration needed?**

When old and new application versions must coexist during a rolling deployment or schema changes cannot apply atomically.

**15. What should a good regression gate protect?**

Business correctness, data compatibility, SQL/query budgets, concurrency invariants, and performance SLOs with justified thresholds.

## 31. Takeaways

- Regression testing during a Hibernate upgrade must cover **data, SQL, concurrency, and performance**, not just compilation/startup.
- Establish baselines for versions, schemas, workloads, query counts, latency, caches, and pools before upgrading.
- Verify data via round-trip tests for numeric precision, timestamp/timezone, enums, UUIDs, JSON, Unicode, converters, and generated values.
- Migration tests must start from an older schema populated with representative data, not only build the newest schema.
- Assert SQL semantics, ordering, pagination, predicates, and query budgets; avoid locking onto aliases/whitespace from a single Hibernate version.
- Distinguish Hibernate query executions, prepared statements, JDBC executions, batch entries, and database round trips.
- Flush is not commit; use a fresh transaction to verify state after commit/rollback.
- Concurrency tests need independent transactions/persistence contexts and synchronization via latches/barriers; do not rely on sleeps.
- Test optimistic/pessimistic locking, isolation anomalies, retries, and business invariants on a real database.
- A flat query count does not prove flat performance; measure rows, plans, p95/p99, throughput, memory, GC, and connection pools.
- Testcontainers verifies real dialects/drivers/databases; pin versions for reproducible results.
- CI should run stable data/query/concurrency regression gates alongside performance benchmarks in controlled environments.
- Rolling upgrades need read/write compatibility and expand-contract migrations when old/new versions coexist.
- Conclude the upgrade only when regression evidence proves data accuracy, sound SQL, safe concurrency, and performance within SLO.

### References

- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html)
- [Hibernate ORM 6.6 Migration Guide](https://docs.hibernate.org/orm/6.6/migration-guide/)
- [Hibernate ORM 6.6 JavaDoc — Statistics](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/stat/Statistics.html)
- [Hibernate ORM 6.6 JavaDoc — LockOptions](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/LockOptions.html)
- [Jakarta Persistence 3.1 Specification](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
- [Spring Boot Reference — Testing](https://docs.spring.io/spring-boot/reference/testing/index.html)
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/)
- [Flyway Documentation](https://documentation.red-gate.com/flyway)
- [Liquibase Documentation](https://docs.liquibase.com/)
- [Testcontainers for Java](https://java.testcontainers.org/)
- [PostgreSQL Documentation — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL Documentation — EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html)
