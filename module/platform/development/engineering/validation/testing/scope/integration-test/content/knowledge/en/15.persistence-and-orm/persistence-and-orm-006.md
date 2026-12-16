# Constraints, Nullability, and Data Integrity Errors

> **Chapter:** Persistence and ORM  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn how to design integration tests verifying real interactions among APIs, services, databases, messaging, and external dependencies. This lesson practices JUnit, Spring TestContext, Testcontainers, fixtures, and transactions to verify whether data is genuinely accepted or rejected by the database.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish API/domain/ORM validation from constraints enforced in the database; identify which layer is the ultimate guarantee of data integrity.
2. Read and design common constraints: `NOT NULL`, `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`, `CHECK`, composite constraints, partial/functional unique indexes, and deferred constraints.
3. Understand SQL `NULL` and three-valued logic; avoid writing `CHECK` expressions intended to reject nulls that actually allow them.
4. Distinguish `save`, `saveAndFlush`, `EntityManager.flush()`, and transaction commit; understand why constraint errors may surface at flush or only at commit.
5. Use PostgreSQL Testcontainers and real migrations to verify database behavior instead of relying on H2 or mocked repositories.
6. Write JUnit/Spring TestContext integration tests verifying constraint violations, SQLSTATE codes, constraint names, transaction rollbacks, and committed rows.
7. Verify unique constraint race conditions when two transactions insert concurrently, without relying on `existsBy...` pre-checks.
8. Map data integrity errors into meaningful API errors without leaking SQL, table/column names, or internal details.
9. Distinguish ORM cascades, database `ON DELETE`, Bean Validation, and database constraints; understand the limits of test-managed transactions.

## 2. The Problem: The Application Says Valid, Yet the Database Rejects the Write

An Order API receives a create-order request:

~~~json
{
  "customerId": "e8c1dfb4-9d3b-41f6-a9ad-2b66d06b5f18",
  "externalRef": "WEB-2026-073",
  "totalMinorUnits": 125000,
  "items": [
    {"sku": "BOOK-73", "quantity": 2}
  ]
}
~~~

Suppose the application has these rules:

- Every order must reference an existing customer.
- `externalRef` must be unique per customer.
- Total amount must be non-negative.
- Each line item must have quantity greater than 0.
- An order cannot carry a status outside the supported set.

An error can surface at several layers:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Request validation]
    B -->|Invalid input| X[400 / 422]
    B -->|Valid| C[Domain service]
    C --> D[JPA / Hibernate]
    D --> E[SQL statement]
    E --> F[Database constraints]
    F -->|Accepted| G[Transaction commit]
    F -->|Rejected| H[SQLSTATE / constraint error]
    H --> I[Spring exception translation]
    I --> J[Domain/API error mapping]
    G --> K[201 Created]
~~~

For example, quantity zero may be rejected by request validation before SQL ever executes. Yet if a batch importer, scheduled job, native SQL, or another service bypasses API validation, the database must still block invalid quantities. **Validation gives fast feedback; database constraints protect data across every write path.**

### 2.1. Central Questions for Integration Tests

Do not only ask "did the repository throw an exception?". Determine:

- Was real SQL sent to the right database?
- Which constraint rejected it and what is the SQLSTATE?
- Did the error occur at statement execution, flush, or commit?
- Did the transaction roll back all changes?
- Were any partial rows persisted?
- Which HTTP status/code does the API return, and does the response avoid leaking database internals?
- Under two competing requests, does the database preserve invariants?

## 3. Constraints Are the Integrity Guardrail in the Database

Database constraints are checked for every transaction writing to the table, whether the caller is JPA, JDBC, a migration, a batch job, or another application. That is why tests must connect to a real database running the matching schema/migrations.

| Constraint | Guarantee | Example |
|---|---|---|
| `PRIMARY KEY` | Every row has a unique, non-null identity | `orders.id` |
| `NOT NULL` | Required column holds a value | `orders.customer_id` |
| `UNIQUE` | No duplicate values/keys per index rule | `(customer_id, external_ref)` |
| `FOREIGN KEY` | Referenced value exists per match rule | `orders.customer_id -> customers.id` |
| `CHECK` | Expression does not evaluate to FALSE | `quantity > 0` |
| `EXCLUSION` | Two rows cannot conflict per operator/range | No two overlapping bookings for same resource/time |
| Unique/partial index | Unique on an expression or subset of rows | `lower(email)` or active users |

### 3.1. Constraints Differ from Validation Annotations

`@NotNull`, `@Size`, and `@Positive` from Jakarta Bean Validation can reject objects before SQL runs. `@Column(nullable = false)` describes mapping/schema metadata and may be used when Hibernate generates DDL. Yet when production schemas are managed by Flyway/Liquibase, putting an annotation in Java **does not prove** the database column has `NOT NULL`.

Consider native SQL:

~~~sql
insert into orders(id, customer_id, total_minor_units)
values ('00000000-0000-0000-0000-000000000001',
        null, 1000);
~~~

If the database lacks `NOT NULL`, this statement succeeds even though the entity carries `@NotNull`. Likewise, another service that skips Bean Validation could write invalid rows.

### 3.2. Choosing Where to Enforce Rules

- Request shape, message format, and field-level feedback: API/contract validation.
- Domain rules spanning multiple objects or states: domain services/policies.
- Invariants requiring protection against all writers and race conditions: database constraints.
- Mapping exceptions into business/API errors: application boundary.

These layers complement one another; never drop database constraints merely because controllers validate inputs.

## 4. SQL NULL and Three-Valued Logic

SQL does not only evaluate to `TRUE` and `FALSE`; expressions can return `UNKNOWN` when an operand is `NULL`. This is a frequent trap when writing `CHECK` constraints.

### 4.1. `CHECK` Does Not Automatically Forbid `NULL`

Suppose:

~~~sql
create table products (
    id uuid primary key,
    price_minor_units bigint check (price_minor_units > 0)
);
~~~

Inserting `price_minor_units = NULL` can succeed: `NULL > 0` evaluates to `UNKNOWN`, and PostgreSQL only rejects a row when `CHECK` evaluates to `FALSE`. To require both presence and positivity, declare both:

~~~sql
create table products (
    id uuid primary key,
    price_minor_units bigint not null,
    constraint ck_products_price_positive
        check (price_minor_units > 0)
);
~~~

**Rule:** `CHECK (x > 0)` is not equivalent to `NOT NULL CHECK (x > 0)`.

### 4.2. `UNIQUE` and `NULL`

By default PostgreSQL permits multiple `NULL` values in a unique constraint/index because nulls are treated as distinct under default semantics. For example:

~~~sql
create table external_accounts (
    id uuid primary key,
    external_id text unique
);

insert into external_accounts values
 ('00000000-0000-0000-0000-000000000001', null),
 ('00000000-0000-0000-0000-000000000002', null);
~~~

Both rows can coexist. If business rules require an external ID, add `NOT NULL`. If nulls should also be treated as a single unique value, PostgreSQL 15+ supports `UNIQUE NULLS NOT DISTINCT` (verify production version).

### 4.3. Foreign Keys and Null

Under default `MATCH SIMPLE`, a composite foreign key where one or more components are null may not require a matching parent row. Hence, mark FK columns `NOT NULL` whenever the relationship is mandatory.

~~~sql
customer_id uuid not null
    references customers(id)
~~~

`FOREIGN KEY` only ensures a valid reference when a key is supplied; it does not implicitly require the key to be non-null.

### 4.4. `IS NULL`, `IS NOT NULL`, and Comparisons

Wrong:

~~~sql
where deleted_at = null
~~~

Right:

~~~sql
where deleted_at is null
~~~

In tests, never use `column = null` to find rows or check optional fields. SQL equality against `NULL` never yields `TRUE`; the predicate will match zero rows.

## 5. Illustrative Schema Design for the Order Service

The PostgreSQL migration below defines invariants to test:

~~~sql
create table customers (
    id uuid primary key,
    email varchar(320) not null,
    created_at timestamptz not null default now()
);

create unique index uq_customers_email_normalized
    on customers (lower(email));

create table orders (
    id uuid primary key,
    customer_id uuid not null,
    external_ref varchar(100) not null,
    total_minor_units bigint not null,
    status varchar(24) not null,
    created_at timestamptz not null default now(),

    constraint fk_orders_customer
        foreign key (customer_id)
        references customers(id)
        on delete restrict,

    constraint uq_orders_customer_external_ref
        unique (customer_id, external_ref),

    constraint ck_orders_total_nonnegative
        check (total_minor_units >= 0),

    constraint ck_orders_status
        check (status in (
            'PENDING', 'CONFIRMED',
            'CANCELLED', 'REJECTED'
        ))
);

create table order_lines (
    id uuid primary key,
    order_id uuid not null,
    sku varchar(120) not null,
    quantity integer not null,

    constraint fk_order_lines_order
        foreign key (order_id)
        references orders(id)
        on delete cascade,

    constraint ck_order_lines_quantity_positive
        check (quantity > 0)
);
~~~

This migration enforces non-null lowercase-unique customer emails; orders referencing existing customers; unique external references per customer; non-negative totals; allowlisted statuses; order lines attached to an order with positive quantity; and database FK cascading from order deletion to its lines.

### 5.1. Functional Unique Index

`uq_customers_email_normalized` indexes `lower(email)`, so `Alice@example.com` and `alice@example.com` conflict. A plain `@Column(unique = true)` annotation on `email` does not describe this functional index. Migrations are the actual source of truth.

Even if the application normalizes emails before saving, verify the index by submitting differently cased variants. Application normalization and database uniqueness must agree on collation/case folding.

### 5.2. Composite Unique Constraint

`UNIQUE (customer_id, external_ref)` lets two different customers use the same external reference while forbidding one customer from reusing a reference.

A test inserting two orders for different customers does not test this constraint. Scenarios must submit the **same customer ID and same `externalRef`**, asserting one insert is rejected.

### 5.3. Partial Unique Index for Soft Deletes

If only active customers require unique emails:

~~~sql
create unique index uq_active_customer_email
    on customers (lower(email))
    where deleted_at is null;
~~~

This assumes a migration added a `deleted_at` column (e.g. nullable `timestamptz`) to `customers`; that column is not part of the base DDL earlier.

Tests must prove:

1. Two active rows with the same normalized email cannot coexist.
2. One active row and one soft-deleted row can coexist if the contract permits.
3. Restoring a soft-deleted row is rejected if an active row already holds that email.

This is partial-index behavior; it cannot be verified properly through a simple `@Column(unique = true)`.

## 6. ORM Mapping Does Not Replace Database Schema

Illustrative entity:

~~~java
import jakarta.persistence.*;
import java.util.UUID;

@Entity
@Table(name = "orders",
       uniqueConstraints = @UniqueConstraint(
           name = "uq_orders_customer_external_ref",
           columnNames = {"customer_id", "external_ref"}))
class OrderEntity {

    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private CustomerEntity customer;

    @Column(name = "external_ref",
            nullable = false, length = 100)
    private String externalRef;

    @Column(name = "total_minor_units", nullable = false)
    private long totalMinorUnits;

    @Column(name = "status", nullable = false, length = 24)
    private String status;

    protected OrderEntity() {}

    OrderEntity(UUID id, CustomerEntity customer,
                String externalRef, long totalMinorUnits,
                String status) {
        this.id = id;
        this.customer = customer;
        this.externalRef = externalRef;
        this.totalMinorUnits = totalMinorUnits;
        this.status = status;
    }
}
~~~

The mapping conveys object-model intent:

- `optional = false` expresses a mandatory association.
- `nullable = false` describes column mapping.
- `@UniqueConstraint` describes composite uniqueness for schema generation/metadata.
- Primitive `long` cannot hold `null` in Java, yet the database still needs constraints against other writers.

### 6.1. Entity Mappings and Migrations Must Match

When production uses migrations for DDL, never rely on `ddl-auto=create` in tests to generate a substitute schema. Hibernate `validate` detects certain mapping/schema mismatches, yet it **does not prove every check, partial/functional index, or trigger** exists and behaves accurately.

Integration tests should boot the database with real migrations (matching the exact version/path used in production) and insert invalid rows to prove the DB rejects them.

### 6.2. Bean Validation vs. Database Exceptions Are Different Error Types

For example:

~~~java
@NotNull
@Positive
@Column(name = "quantity", nullable = false)
private Integer quantity;
~~~

`@NotNull`/`@Positive` can fire before Hibernate emits SQL, depending on lifecycle/configuration. When that happens, the test verifies the validation layer—**not database `NOT NULL`/`CHECK` constraints**. To test DB constraints, use JDBC/native SQL or configure controlled test paths bypassing Bean Validation to emit invalid SQL intentionally.

### 6.3. Distinguishing Two `ConstraintViolationException` Classes

Identical simple class names cause confusion:

- `jakarta.validation.ConstraintViolationException`: Bean Validation violation; typically holds property paths/messages and can fire before SQL.
- `org.hibernate.exception.ConstraintViolationException`: Hibernate wrapper around a database constraint violation; typically carries the underlying SQL exception and constraint name.
- `org.springframework.dao.DataIntegrityViolationException`: Spring's translated abstraction for integrity errors.

Tests must verify **the exact originating layer** rather than asserting a generic simple class name or checking whether a message contains the word "constraint".

## 7. Using PostgreSQL Testcontainers to Verify Real Schemas

In-memory H2 is helpful for quick checks, yet constraint behavior, indexes, SQL dialects, `NULLS NOT DISTINCT`, partial indexes, deferred constraints, and SQLSTATEs can differ from PostgreSQL. When production runs PostgreSQL, integration tests should run matching PostgreSQL.

### 7.1. Illustrative Dependencies

With Gradle Groovy DSL and Spring Boot dependency management:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'org.springframework.boot:spring-boot-starter-validation'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:postgresql'

    testRuntimeOnly 'org.postgresql:postgresql'
}
~~~

Manage versions through compatible Spring Boot/Testcontainers BOMs rather than picking mismatched versions manually.

### 7.2. Spring-Managed PostgreSQL Container

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class PostgresITConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

A repository integration test can import this config:

~~~java
import org.springframework.boot.test.autoconfigure.jdbc
    .AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;

@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(PostgresITConfig.class)
class OrderConstraintIT {
    // Repositories, EntityManager, JdbcTemplate...
}
~~~

`@ServiceConnection` requires supporting Spring Boot/Testcontainers versions and `spring-boot-testcontainers`. For older versions, use `@DynamicPropertySource` reading `getJdbcUrl()`, username, and password from the container. `Replace.NONE` ensures tests do not substitute an embedded database for the configured datasource.

### 7.3. Running Real Migrations

When the application uses Flyway/Liquibase, the test context must execute migrations to create the real schema. Letting tests generate tables via entity annotations or Hibernate `create-drop` risks skipping partial indexes, checks, triggers, and constraints defined in production migrations.

Log the PostgreSQL image/version and migration version on test failures. Floating image tags can shift over time; pin versions or digests for long-term reproducibility.

## 8. Flush, Commit, and When Constraints Are Checked

JPA uses a persistence context; calling `repository.save(entity)` does not guarantee SQL was emitted immediately.

~~~java
OrderEntity saved = repository.save(order);
// SQL may still not be flushed here.
entityManager.flush();
// Hibernate sends SQL to the database; immediate constraints may fail.
~~~

### 8.1. Four Milestones to Distinguish

| API / Operation | What Happens | Can Constraints Trigger? |
|---|---|---|
| `repository.save()` | Attaches entity to persistence context | SQL might not be sent yet |
| `saveAndFlush()` | Saves and requests flush | Typically catches immediate constraints |
| `EntityManager.flush()` | Synchronizes persistence context with DB | Immediate constraints are checked |
| Transaction commit | Commits transaction | Deferred constraints and commit failures can appear |

### 8.2. Why Tests Must Not Merely Call `save`

Wrong:

~~~java
assertThatThrownBy(() -> repository.save(invalidOrder))
    .isInstanceOf(DataIntegrityViolationException.class);
~~~

If SQL has not flushed, no exception fires on that line. A test with weak assertions or missing transaction completion checks can pass falsely.

Right for immediate constraints:

~~~java
assertThatThrownBy(() -> repository.saveAndFlush(invalidOrder))
    .isInstanceOf(DataIntegrityViolationException.class);
~~~

When testing commit behavior, call the `@Transactional` service from a test not wrapped by a test-managed transaction and inspect outcomes past the transaction boundary.

### 8.3. Constraint Errors Can Mark a Transaction Rollback-Only

After an SQL integrity error, a PostgreSQL transaction enters an aborted state until rollback. Never run further queries/inserts in that same transaction expecting normal results. Let the transaction roll back, then open a new transaction/connection to verify data.

## 9. Testing `NOT NULL` and `CHECK` Constraints

Use one test per scenario so one failure never corrupts the transaction for subsequent assertions.

### 9.1. `NOT NULL` via JDBC

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.junit.jupiter.api.Test;
import java.util.UUID;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.beans.factory.annotation.Autowired;

@SpringBootTest
@Import(PostgresITConfig.class)
class OrderNotNullIT {

    @Autowired JdbcTemplate jdbc;

    @Test
    void databaseRejectsNullCustomerId() {
        assertThatThrownBy(() ->
            jdbc.update("""
                insert into orders(
                    id, customer_id, external_ref,
                    total_minor_units, status
                ) values (?, ?, ?, ?, ?)
                """,
                UUID.randomUUID(),
                null,
                "it-null-" + UUID.randomUUID(),
                1000L,
                "PENDING"))
            .isInstanceOf(DataIntegrityViolationException.class);
    }
}
~~~

This is a Spring-managed test skeleton: it requires migration-built tables and a test context providing `JdbcTemplate`. Because the test lacks a test-managed `@Transactional`, the violating statement runs in its own JDBC transaction.

### 9.2. `CHECK quantity > 0`

~~~java
@Test
void databaseRejectsNonPositiveOrderLineQuantity() {
    UUID orderId = insertValidOrderAndReturnId();

    assertThatThrownBy(() ->
        jdbc.update("""
            insert into order_lines(id, order_id, sku, quantity)
            values (?, ?, ?, ?)
            """,
            UUID.randomUUID(), orderId, "IT-SKU", 0))
        .isInstanceOf(DataIntegrityViolationException.class);
}
~~~

`insertValidOrderAndReturnId()` is a fixture helper that must create a valid committed customer and order before inserting the invalid line. If the order fixture lived inside an uncommitted or rolled-back transaction, an FK violation could fire before `CHECK`, failing to test the intended constraint. That is why fixture setup must be explicit and ordered.

### 9.3. Test Both `NULL` and Boundary Values

For `quantity`:

- `NULL`: rejected by `NOT NULL`.
- `-1`: rejected by `CHECK (quantity > 0)`.
- `0`: rejected by `CHECK`.
- `1`: accepted.
- Maximum type/contract values: verify overflow or upper-bound constraints if any exist.

Never test only one bad input and conclude all invalid inputs are guarded.

## 10. Testing `UNIQUE` and Composite Uniqueness

### 10.1. Duplicate External Reference for the Same Customer

~~~java
@Test
void rejectsDuplicateExternalReferenceForSameCustomer() {
    UUID customerId = insertCustomer("it-" + UUID.randomUUID());

    insertOrder(customerId, "WEB-73");

    assertThatThrownBy(() ->
        insertOrder(customerId, "WEB-73"))
        .isInstanceOf(DataIntegrityViolationException.class);
}
~~~

`insertCustomer` and `insertOrder` are illustrative JDBC helpers. For the assertion to verify composite uniqueness, preserve the **same customer ID** and same external reference. Using another customer is valid under the schema and does not test duplicate rejection.

### 10.2. Case-Insensitive Functional Unique Index

~~~java
@Test
void rejectsEmailDuplicateAfterLowercaseNormalization() {
    insertCustomerWithEmail("Alice@example.com");

    assertThatThrownBy(() ->
        insertCustomerWithEmail("alice@example.com"))
        .isInstanceOf(DataIntegrityViolationException.class);
}
~~~

If production databases use different collations or `citext` rules, test against that exact configuration. The `lower(email)` functional index only demonstrates PostgreSQL case folding; do not assume identical behavior across all locales/collations.

### 10.3. Nullable Unique and `NULLS NOT DISTINCT`

Under default unique constraints:

- Multiple `external_id = NULL` rows can succeed.
- Two rows with the same non-null `external_id` are rejected.
- If declared `UNIQUE NULLS NOT DISTINCT`, the second NULL insert is also rejected.

Tests must track the real DDL and PostgreSQL version rather than treating H2 behavior as canonical.

## 11. Testing `FOREIGN KEY` and Referential Integrity

### 11.1. Inserting a Child with a Nonexistent Parent

~~~java
@Test
void rejectsOrderForUnknownCustomer() {
    assertThatThrownBy(() ->
        jdbc.update("""
            insert into orders(
                id, customer_id, external_ref,
                total_minor_units, status
            ) values (?, ?, ?, ?, ?)
            """,
            UUID.randomUUID(),
            UUID.randomUUID(),
            "it-orphan-" + UUID.randomUUID(),
            500L,
            "PENDING"))
        .isInstanceOf(DataIntegrityViolationException.class);
}
~~~

If `customer_id` were both nonexistent and null, PostgreSQL would reject `NOT NULL` first; to test FK enforcement, pass a **non-null UUID with no parent row**. Each test should violate only its target constraint so outcomes do not depend on check evaluation order when multiple columns are invalid.

### 11.2. Deleting a Parent While Children Exist

With `ON DELETE RESTRICT`, attempting to delete a customer that has orders fails with an FK error. With `ON DELETE CASCADE`, deleting the parent deletes children per DB rule. With `ON DELETE SET NULL`, children remain with FK columns set to `NULL`—which cannot succeed if the FK column is simultaneously `NOT NULL`.

Never infer database behavior from JPA's `CascadeType.REMOVE`. They are two distinct mechanisms.

### 11.3. Composite Foreign Keys

When a child references `(tenant_id, customer_id)`, verify both columns belong to the same parent. Having `customer_id` exist under another tenant must not satisfy a composite FK requiring the matching pair.

## 12. SQLSTATE and Constraint Names: Assertions More Stable Than Error Messages

PostgreSQL reports standard SQLSTATE codes for error classes:

| SQLSTATE | Meaning | Typical Constraint |
|---|---|---|
| `23502` | `not_null_violation` | NOT NULL |
| `23503` | `foreign_key_violation` | FOREIGN KEY |
| `23505` | `unique_violation` | UNIQUE/unique index/PK |
| `23514` | `check_violation` | CHECK |
| `23P01` | `exclusion_violation` | EXCLUDE |

### 12.1. Extracting SQLSTATE from the Cause Chain

~~~java
import java.sql.SQLException;

static String findSqlState(Throwable failure) {
    for (Throwable current = failure;
         current != null;
         current = current.getCause()) {
        if (current instanceof SQLException sql) {
            return sql.getSQLState();
        }
    }
    return null;
}
~~~

For drivers that chain errors via `SQLException.getNextException()`, extend the helper to traverse `getNextException()` as well; the snippet above demonstrates a common Spring/Hibernate cause-chain walk rather than an exhaustive parser for every driver wrapper.

Example:

~~~java
assertThatThrownBy(() -> insertDuplicateOrder(customerId, ref))
    .satisfies(error -> {
        assertThat(findSqlState(error)).isEqualTo("23505");
    });
~~~

Never assert exact message strings like `duplicate key value violates...`; messages vary across driver versions, locales, schemas, and database releases.

### 12.2. Constraint Names Aid Diagnostics

PostgreSQL error details typically identify the violated constraint/index name. Hibernate wrappers can expose `getConstraintName()`. Logging the constraint name in test diagnostics helps pinpoint exactly which rule fired.

However, production API responses must never expose raw table, constraint, index names, or SQL. Internal tests may assert constraint names if migration contracts require stable names; most behavioral tests should focus on SQLSTATE and business outcomes.

### 12.3. Do Not Confuse Similarly Named Exceptions

`jakarta.validation.ConstraintViolationException` is not `org.hibernate.exception.ConstraintViolationException`. If a test expects SQLSTATE `23505` and instead receives a Jakarta validation exception, SQL never ran; the call stopped at the validation layer.

## 13. Deferred Constraints: Errors Surfacing Only at Commit

PostgreSQL supports deferring constraint checks until the end of a transaction:

~~~sql
create table deferred_parents (
    id uuid primary key
);

create table deferred_children (
    id uuid primary key,
    parent_id uuid not null,
    constraint fk_deferred_child_parent
        foreign key (parent_id)
        references deferred_parents(id)
        deferrable initially deferred
);
~~~

This example uses separate tables so an immediate FK on `orders` does not trigger first. With `DEFERRABLE INITIALLY DEFERRED`, inserting a child before its parent temporarily succeeds inside the transaction; the constraint is evaluated at commit or when calling `SET CONSTRAINTS ... IMMEDIATE`.

### 13.1. Why `flush` Is Insufficient

`EntityManager.flush()` sends SQL to the database, yet deferred constraints may not have been checked yet. A test asserting `flush()` succeeded does not prove transaction commit will succeed.

### 13.2. Testing Commit Failure with `TransactionTemplate`

This skeleton requires `PlatformTransactionManager`, `JdbcTemplate`, and a test method **without test-managed `@Transactional`**:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import org.springframework.transaction.support.TransactionTemplate;

@Test
void deferredForeignKeyFailsAtCommit() {
    assertThatThrownBy(() ->
        transactionTemplate.execute(status -> {
            jdbc.update("""
                insert into deferred_children(id, parent_id)
                values (?, ?)
                """,
                UUID.randomUUID(), UUID.randomUUID());

            // No parent exists yet; deferred FK is not checked here.
            return null;
        }))
        .satisfies(error -> {
            assertThat(findSqlState(error)).isEqualTo("23503");
        });
}
~~~

`TransactionTemplate.execute` finishes its callback and commits before returning; deferred constraint violations surface during that commit phase. Exact exception wrappers depend on the Spring transaction manager and driver; look up SQLSTATE along the cause chain. If the test method itself runs inside a test-managed transaction, `TransactionTemplate` joins that outer transaction and commit will not occur when the callback returns.

### 13.3. Forcing Immediate Constraint Checks Mid-Transaction

You can run:

~~~sql
set constraints fk_deferred_child_parent immediate;
~~~

This instructs PostgreSQL to check the deferred constraint right away. It is useful when tests want to observe violations mid-transaction without waiting for commit; once set immediate, the constraint keeps that mode for the remainder of the transaction unless switched back.

## 14. Race Condition Testing: Pre-Checks Do Not Replace Unique Constraints

A bug-prone implementation:

~~~java
if (!repository.existsByCustomerIdAndExternalRef(
        customerId, externalRef)) {
    repository.save(order);
}
~~~

Two concurrent requests can both see `exists = false` and both attempt to insert. Pre-checks improve early feedback, **they do not guarantee uniqueness**. The database unique constraint is the final synchronization point.

### 14.1. Two Competing Transactions Scenario

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant B as Transaction B
    participant DB as PostgreSQL
    A->>DB: SELECT exists(ref) -> false
    B->>DB: SELECT exists(ref) -> false
    A->>DB: INSERT order(ref)
    B->>DB: INSERT order(ref)
    DB-->>A: INSERT accepted
    DB-->>B: waits/conflict
    A->>DB: COMMIT
    DB-->>B: SQLSTATE 23505
~~~

Exact scheduling order varies; the final invariant is that only one row exists for the unique key.

### 14.2. Concurrency Integration Test Using Independent Transactions

~~~java
@Test
void uniqueConstraintProtectsAgainstConcurrentInserts()
        throws Exception {
    String ref = "it-race-" + UUID.randomUUID();
    UUID customerId = insertCommittedCustomer();

    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(2);

    Callable<Boolean> insert = () -> {
        try {
            transactionTemplate.executeWithoutResult(status -> {
                ready.countDown();
                try {
                    if (!start.await(5, TimeUnit.SECONDS)) {
                        throw new AssertionError(
                            "start barrier timed out");
                    }
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(ex);
                }
                insertOrder(customerId, ref);
            });
            return true;
        } catch (DataIntegrityViolationException ex) {
            assertThat(findSqlState(ex)).isEqualTo("23505");
            return false;
        }
    };

    try {
        Future<Boolean> a = pool.submit(insert);
        Future<Boolean> b = pool.submit(insert);

        assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
        start.countDown();

        List<Boolean> results = List.of(
            a.get(10, TimeUnit.SECONDS),
            b.get(10, TimeUnit.SECONDS));

        assertThat(results.stream().filter(Boolean::booleanValue))
            .hasSize(1);
        assertThat(countOrders(customerId, ref)).isEqualTo(1L);
    } finally {
        start.countDown();
        pool.shutdownNow();
    }
}
~~~

This skeleton requires helpers, imports, and a committed customer fixture. The test method must not run inside a test-managed transaction so the two workers get independent transactions and the final count queries committed state. When one transaction inserts a key held uncommitted by another, PostgreSQL blocks the second until the first commits or rolls back.

### 14.3. Why Not Assert Which Thread Wins?

There is no guarantee Thread A always wins. Tests should assert only the invariant: **one insert commits, one receives a unique violation, and one row exists at the end**. Never assert thread ordering or millisecond timings unless specified by a business contract.

## 15. API Error Mapping: Never Return Raw Database Exceptions to Clients

The database reports unique/FK/check/not-null errors; the API must translate them into appropriate business errors. For example:

| DB Error | Possible Business Interpretation | API Response per Contract |
|---|---|---|
| Unique `23505` | External reference already exists | `409 Conflict` |
| FK `23503` | Missing customer/parent or deleted concurrently | `404`, `409`, or `422` per API contract |
| Check `23514` | Invalid state/value | `422 Unprocessable Content` or domain validation error |
| Not null `23502` | Required field missing on internal write path | `400/422` if user input; `500` if mapping/service bug |
| Deadlock `40P01` | Transient transaction conflict | Internal retry policy; not necessarily 409 |
| Serialization failure `40001` | Concurrent transaction needs retry | Bounded retry per policy |

Never blindly map every `DataIntegrityViolationException` to 409. A `NOT NULL` violation caused by an application mapping bug is fundamentally different from a valid business duplicate reference. Exception translators should understand constraint-to-domain mappings and maintain stable API responses.

### 15.1. Raising Domain Exceptions at the Service Boundary

~~~java
public Order createOrder(CreateOrderCommand command) {
    try {
        return repository.saveAndFlush(map(command));
    } catch (DataIntegrityViolationException ex) {
        if ("23505".equals(findSqlState(ex))) {
            throw new DuplicateExternalReferenceException(
                command.customerId(), command.externalRef(), ex);
        }
        throw ex;
    }
}
~~~

Illustrative example: in reality SQLSTATE `23505` could originate from any unique constraint; if a service table has several unique keys, inspect the constraint name or safely query business context. Never turn every arbitrary duplicate into a duplicate external reference error.

### 15.2. Controller Advice Returning a Stable Error Contract

~~~java
@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(DuplicateExternalReferenceException.class)
    ResponseEntity<ApiError> duplicate(
            DuplicateExternalReferenceException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError(
                "ORDER_REFERENCE_EXISTS",
                "External reference already exists"));
    }
}
~~~

`ApiError` is an application-defined DTO. Never expose SQLSTATE, SQL statements, table names, constraint names, DB hosts, or credentials in client responses; keep them in redacted internal logs/diagnostics.

### 15.3. API + DB Integration Testing

Tests via MockMvc/real HTTP must prove:

1. The first valid request creates the order and returns `201`.
2. A second request with the same customer/external reference is rejected per contract (e.g. `409` and code `ORDER_REFERENCE_EXISTS`).
3. The database still holds exactly one order for that owner/key.
4. No duplicate or spurious outbox/events are recorded on rejection.
5. Responses expose no SQL or constraint internals.

Do not annotate the test with `@Transactional` if you want to prove both requests truly commit/roll back. Query the DB via an independent connection after each request.

## 16. ORM Cascades and Database `ON DELETE` Are Two Separate Mechanisms

| Mechanism | Controlled By | When It Runs | How to Observe in Tests |
|---|---|---|---|
| `CascadeType.REMOVE` | JPA provider | Deleting entity via `EntityManager` | ORM may emit child DELETEs before parent |
| `orphanRemoval = true` | JPA provider | Removing child from relationship collection | ORM deletes orphans per persistence lifecycle |
| `ON DELETE CASCADE` | Database FK | Any SQL writer deletes parent | DB deletes children, including native SQL |
| `ON DELETE RESTRICT/NO ACTION` | Database FK | Deleting parent while children exist | Database rejects delete |
| `ON DELETE SET NULL` | Database FK | Deleting parent | Child FK becomes NULL; column must be nullable |

### 16.1. Testing Database Cascades via Direct SQL

If the goal is `ON DELETE CASCADE`, delete the parent with JDBC/native SQL and query the child table after commit. Deleting the parent through JPA may fire ORM cascades and make the test pass even if the DB DDL lacks `ON DELETE CASCADE`.

Conversely, to verify `orphanRemoval`, test through entity relationships by removing the child from the collection and flushing. Two distinct tests verify two distinct contracts.

### 16.2. Bulk Deletes/Native SQL Bypass the ORM Lifecycle

JPQL bulk deletes and native SQL can bypass entity callbacks, cascade processing, and persistence context synchronization. When applications use bulk operations, tests must query with a fresh context/connection or clear the persistence context—never read a stale managed entity and assume the row still exists.

## 17. Composite Constraints, Exclusions, and Range Invariants

Beyond basic constraints, some domains require richer invariants.

### 17.1. Composite `CHECK`

~~~sql
alter table order_lines
    add constraint ck_line_discount_range
    check (
        discount_minor_units >= 0
        and discount_minor_units <= line_total_minor_units
    );
~~~

If either column can be `NULL`, the check can evaluate to `UNKNOWN`. If both are mandatory, declare `NOT NULL` separately. Test boundaries: discount = 0, discount = line total, negative, above line total, and null per schema.

### 17.2. Exclusion Constraints for Non-Overlapping Bookings

PostgreSQL supports ranges plus exclusion constraints; the example requires the `btree_gist` extension:

~~~sql
create extension if not exists btree_gist;

create table room_bookings (
    id uuid primary key,
    room_id uuid not null,
    during tstzrange not null,
    constraint ex_room_booking_overlap
        exclude using gist (
            room_id with =,
            during with &&
        )
);
~~~

Two bookings for the same room with overlapping time ranges are rejected. Tests should cover overlapping ranges, adjacent ranges per bound semantics (`[)` vs. `[]`), and separate rooms. Half-open `[)` and closed `[]` intervals yield different boundary behavior; specify the contract explicitly. PostgreSQL SQLSTATE for exclusion violations is `23P01`.

### 17.3. Invariant Tests Must Not Trigger Unintended Violations

If an exclusion test simultaneously passes a nonexistent room or null range, it can fail on FK/`NOT NULL` before checking overlap. Seed valid parent/reference rows and violate **only the single target invariant** per test.

## 18. Transaction Boundaries and Inspecting Data After Errors

A database constraint failure normally prevents the current transaction from continuing. On PostgreSQL, after a statement error, the transaction enters an aborted state until rollback.

~~~text
BEGIN
  INSERT valid customer
  INSERT invalid order -> SQLSTATE 23505
  SELECT ... -> transaction aborted
ROLLBACK
~~~

### 18.1. Do Not Catch Exceptions and Keep Querying in the Same Transaction

Wrong:

~~~java
@Transactional
void testDuplicate() {
    try {
        repository.saveAndFlush(duplicate);
    } catch (DataIntegrityViolationException ignored) {
        // Transaction may already be rollback-only/aborted.
    }
    repository.findAll(); // Not a valid way to verify post-error state.
}
~~~

Let the test transaction end/roll back, then open a fresh transaction to query. Or run a non-transactional test calling a separate transactional service and query after the service returns/throws.

### 18.2. Test Setup Must Commit If Application Threads Need to Read It

If a test inserts a customer fixture inside a test-managed transaction and then calls a real HTTP server on another thread, the server cannot see the uncommitted customer. The request fails with an FK violation, misleading the test into blaming the API/service when setup simply never committed.

For API/async integration tests, seed fixtures in a separate committed transaction before invoking the boundary, and clean up after assertions finish.

### 18.3. Savepoints Are Not Full Workflow Rollbacks

Some JDBC flows use savepoints to recover part of a transaction, yet JPA/Hibernate persistence contexts and transaction managers have separate lifecycle rules. Never swallow a constraint error in a service and keep mutating an inconsistent entity graph. When recovering from unique conflicts, roll back the transaction and open a fresh one per explicit idempotency/retry design.

## 19. Constraint Tests with JPA Repositories: Flush, Clear, and Assert DB Truth

A focused `@DataJpaTest` example:

~~~java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(PostgresITConfig.class)
class CustomerRepositoryConstraintIT {

    @Autowired CustomerRepository customers;
    @Autowired EntityManager entityManager;
    @Autowired JdbcTemplate jdbc;

    @Test
    void persistsValidCustomerAndReadsDatabaseRowAfterFlushWithinTestTx() {
        CustomerEntity customer =
            new CustomerEntity(UUID.randomUUID(),
                "valid-" + UUID.randomUUID() + "@example.test");

        customers.saveAndFlush(customer);
        entityManager.clear();

        Integer count = jdbc.queryForObject(
            "select count(*) from customers where id = ?",
            Integer.class, customer.getId());

        assertThat(count).isEqualTo(1);
    }
}
~~~

`@DataJpaTest` wraps tests in a transaction and rolls back afterward by default. This example proves the insert/flush is accepted by the database inside the test transaction; it **does not** prove data commits durably after the test ends. `EntityManager.clear()` avoids the first-level cache; JDBC queries within the same test transaction still observe its uncommitted changes.

### 19.1. When Do You Need Non-Transactional Tests?

Use `@SpringBootTest` or a setup without `@Transactional` on the test class/method when you must prove:

- Service transactions commit/roll back before returning.
- API responses reflect real commits.
- Another connection can read the row post-commit.
- Deferred constraints trigger at commit.
- Async consumer threads see committed fixtures.
- `REQUIRES_NEW` or specific propagation semantics behave accurately.

Do not remove `@DataJpaTest`'s default transaction when your goal is merely mapping/repository immediate constraints; match the harness to the claim being verified.

## 20. SQL Migrations and Schema Drift

Constraint tests are only trustworthy when the schema comes from the authoritative migration path. Verify:

- Flyway/Liquibase migrations actually run on the PostgreSQL container.
- `ddl-auto=create` is not silently replacing the production schema.
- Constraint/index names and expressions match migrations.
- Partial index predicates match (e.g. `deleted_at is null`).
- Column nullability, precision, collations, and FK actions match.
- The production database version supports every constraint syntax used.
- Test profiles do not disable migrations or swap the datasource to H2.

### 20.1. Limits of Hibernate Schema Validation

`spring.jpa.hibernate.ddl-auto=validate` catches certain table/column mapping mismatches. Yet it cannot prove every database constraint exists. Intentional integration tests must submit **invalid inserts/updates/deletes** and observe the database rejecting them per invariant.

### 20.2. Migration Upgrade Paths Can Also Be Tested

If a migration adds `NOT NULL` to an existing column, it can fail when production holds legacy `NULL` values. A migration test can:

1. Create the schema at the previous version.
2. Seed legacy rows including edge cases.
3. Apply the upgrade migration.
4. Verify backfill/defaults and new constraints.
5. Attempt invalid writes after migration.

This is a migration integration test; it does not replace repository/service behavior tests, yet it protects schema evolution.

## 21. Test Matrix for Constraints and ORM Integrity

| ID | Given / When | Expected Outcome | Evidence |
|---|---|---|---|
| DBI-01 | Insert NULL into `NOT NULL` column | Rejected | SQLSTATE `23502` |
| DBI-02 | Insert `quantity = 0` | Rejected by `CHECK` | SQLSTATE `23514` |
| DBI-03 | Insert negative total | Rejected by `CHECK` | SQLSTATE `23514` |
| DBI-04 | Duplicate primary key | Rejected | SQLSTATE `23505` |
| DBI-05 | Duplicate external ref for same customer | Rejected | SQLSTATE `23505` |
| DBI-06 | Same external ref for different customers | Accepted | Two rows for distinct customers |
| DBI-07 | Email differing only by case | Rejected by functional index | SQLSTATE `23505` |
| DBI-08 | Multiple NULLs in nullable unique | Allowed under default PostgreSQL | Query rows / DDL version |
| DBI-09 | FK pointing to nonexistent parent | Rejected | SQLSTATE `23503` |
| DBI-10 | Delete parent with children under `RESTRICT` | Rejected | SQLSTATE `23503` |
| DBI-11 | Delete parent under `ON DELETE CASCADE` | Children deleted | SQL query post-commit |
| DBI-12 | `CHECK` receives NULL | Allowed if `NOT NULL` is absent | NULL row persists |
| DBI-13 | Deferred FK flushes, then commits | Fails at commit | `TransactionTemplate` / SQLSTATE |
| DBI-14 | Two transactions insert same unique key | One commits, one conflicts | Exactly one final row |
| DBI-15 | Native SQL bypasses Bean Validation | DB still rejects | SQLSTATE from database |
| DBI-16 | JPA `orphanRemoval` | ORM deletes orphan | Flush + query in fresh context |
| DBI-17 | Native `DELETE` with FK cascade | DB deletes children | JDBC query |
| DBI-18 | API duplicate reference | API returns business conflict | HTTP status/code + one row |
| DBI-19 | API constraint error | No SQL/constraint names leaked | Response contract |
| DBI-20 | Upgrade migration adds constraint | Legacy data handled cleanly | Migration + invalid write test |
| DBI-21 | Partial unique on active rows | Active duplicate fails; deleted allowed per policy | Query and SQLSTATE |
| DBI-22 | Exclusion range overlap | Overlap fails | SQLSTATE `23P01` |

Not every suite needs all 22 cases. Pick the constraints present in your real schema, ensuring both positive and negative cases for each critical invariant. Never test only rejections; also verify valid inputs still succeed.

## 22. Anti-Patterns That Undermine Constraint Tests

### 22.1. Testing Annotations Only, Skipping the Database

`@NotNull` validation failing does not prove the database enforces `NOT NULL`. Add a JDBC/native SQL path to prove DB enforcement.

### 22.2. Calling `save` Without Flush/Commit

Constraints never reach the DB, so tests never see errors. Use `saveAndFlush` for immediate constraints or real commits for deferred constraints.

### 22.3. Substituting H2 for Production PostgreSQL

Dialects, NULL uniqueness, partial indexes, SQLSTATEs, deferrable constraints, and functional indexes can all differ. Run PostgreSQL Testcontainers matching the target major version/configuration.

### 22.4. Asserting Verbatim Exception Messages

Messages shift across drivers, versions, and locales and can expose schema details. Assert exception families, SQLSTATEs, constraint names where relevant, and business error codes.

### 22.5. Violating Multiple Constraints Simultaneously

A row with a bad FK, null column, and bad `CHECK` may fail on a different constraint than intended. Keep all unrelated fields valid so each scenario tests one rule.

### 22.6. Treating `exists` Pre-Checks as Uniqueness Guarantees

Two requests can both observe absence. Only database unique constraints and concurrency tests prove invariants under race conditions.

### 22.7. Catching Exceptions and Querying in the Same Transaction

The PostgreSQL transaction is aborted or marked rollback-only by Spring. End the transaction and query in a fresh connection/transaction.

### 22.8. Mistaking ORM Cascades for DB Cascades

JPA deleting children before the parent makes tests pass even when FKs lack `ON DELETE CASCADE`. Use JDBC/native SQL when verifying database behavior.

### 22.9. Mistaking Test Rollback for Verified Commit

`@DataJpaTest` rolling back after each method does not prove API services commit. Separate repository transaction tests from committed-state service/API tests.

### 22.10. Test DDL Diverging from Production Migrations

Hibernate auto-created schemas miss functional/partial indexes and migration rules. Run real migrations and submit invalid data to verify.

## 23. Practice Exercises and Interview Scenarios

### Exercise A — `CHECK` and `NULL`

Schema defines `quantity integer check (quantity > 0)` without `NOT NULL`. An insert with `quantity = NULL` succeeds.

**Question:** Is this a database bug? Fix the DDL and design tests.

**Solution:** Not a PostgreSQL bug; `NULL > 0` evaluates to `UNKNOWN`, and `CHECK` does not reject `UNKNOWN`. Add `NOT NULL`, then test `NULL` and `0` in separate scenarios asserting their corresponding SQLSTATEs.

### Exercise B — Nullable Unique

An `external_id` column has a unique constraint, yet two `NULL` rows insert successfully.

**Question:** Why? What if nulls must also be unique?

**Solution:** PostgreSQL defaults to treating NULLs as distinct in unique constraints. Add `NOT NULL` if the field is required, or use `UNIQUE NULLS NOT DISTINCT` on PostgreSQL 15+ if null should count as a single unique value.

### Exercise C — `save()` Does Not Throw

A repository test calls `save(duplicate)` without failing, while the application fails at commit.

**Question:** Explain the lifecycle and fix the test.

**Solution:** `save` may only register the entity in the persistence context; flush sends SQL where immediate constraints fail, while deferred constraints wait until commit. Use `saveAndFlush` for immediate constraints, and non-test-transactional `TransactionTemplate` tests when verifying commit behavior.

### Exercise D — Two Requests with the Same External Reference

Two requests for the same customer/externalRef both call `existsBy...`, see `false`, and insert concurrently.

**Question:** What protects data integrity, and what test should you write?

**Solution:** The database unique constraint. Write a barrier-synchronized two-transaction test: one commits, one catches SQLSTATE `23505`, and exactly one row persists. Never assert which thread wins.

### Exercise E — FK Failure from Uncommitted Setup

A test creates a customer fixture inside `@Transactional` and calls an HTTP server thread. The server throws an FK violation.

**Question:** Why couldn't the server see the fixture? How do you fix it?

**Solution:** The fixture is uncommitted inside the test thread's transaction; the HTTP server runs on its own connection/transaction. Commit the fixture before calling HTTP and clean up afterward by owner key.

### Exercise F — Bean Validation vs. DB Constraint

`saveAndFlush` throws `jakarta.validation.ConstraintViolationException` with no SQLSTATE.

**Question:** Was database `NOT NULL` verified?

**Solution:** No; Bean Validation stopped the call before SQL ran. Use JDBC/native SQL or a controlled bypass path, then assert SQLSTATE `23502`.

### Exercise G — ORM Cascade vs. Database Cascade

JPA removes a parent and the child disappears, yet migrations omit `ON DELETE CASCADE`.

**Question:** What did the test prove? Write a real DB cascade test.

**Solution:** The test only proved ORM cascade. Seed committed parent/child rows, delete the parent via JDBC/native SQL, and query the child table on a fresh connection to test true DB cascading.

### Exercise H — Deferred Constraints

`flush()` succeeds, yet commit fails with an FK violation.

**Question:** Why? How do you test this without a test-managed transaction masking it?

**Solution:** A `DEFERRABLE INITIALLY DEFERRED` FK is evaluated at commit. Run a test without `@Transactional` and use `TransactionTemplate.execute` to force a real commit, asserting the SQLSTATE along the cause chain.

### Exercise I — API Error Mapping

Database raises a unique constraint error. The API returns `500` with a stack trace leaking table and constraint names.

**Question:** Design a better contract.

**Solution:** Translate the constraint violation into a domain exception (e.g. `DuplicateExternalReferenceException`), handle it in controller advice to return `409` with a stable error code/message, and suppress SQL/constraint internals. Verify both the HTTP response and DB state (exactly one row).

### Exercise J — Upgrade Migration

A migration adds `NOT NULL` to `tenant_id`, yet production holds legacy rows with `NULL`.

**Question:** Design a safe migration and test.

**Solution:** Define backfill/default/business mapping rules, seed legacy data on the prior schema version, run the upgrade migration, assert every row has a valid tenant, and then verify invalid inserts are rejected.

## 24. Checklist Before Accepting Constraint Integration Tests

- [ ] Tests use the target DB engine/version close to production (e.g. PostgreSQL Testcontainers) rather than H2 when dialect semantics matter.
- [ ] Schemas come from real migrations, never silently replaced by Hibernate `create-drop`.
- [ ] Constraints have stable names aligned with invariants.
- [ ] `NOT NULL` is tested separately from `CHECK`; never assume `CHECK` blocks `NULL`.
- [ ] Unique behavior with `NULL`, composite keys, and functional/partial indexes is understood and tested properly.
- [ ] Foreign key nullability, match rules, and delete actions fit the domain.
- [ ] Positive cases are tested alongside negative cases; never test rejections only.
- [ ] Each test violates only its target constraint; all other fields are valid.
- [ ] `save`, `saveAndFlush`, `flush`, and commit are clearly distinguished.
- [ ] Deferred constraints are verified at commit or via `SET CONSTRAINTS IMMEDIATE`.
- [ ] Tests assert SQLSTATE/constraint names instead of brittle driver message text.
- [ ] Jakarta Bean Validation exceptions are distinguished from Hibernate DB constraint exceptions.
- [ ] Native SQL/JDBC paths are used when proving DB enforcement independent of the ORM.
- [ ] Concurrency tests use separate transactions/connections and verify unique invariants.
- [ ] Never relies on `existsBy...` as the sole race protection.
- [ ] Test-managed transactions never mask commits or hide fixtures from server/consumer threads.
- [ ] After an SQL error, roll back before querying in a new transaction.
- [ ] ORM cascades and database `ON DELETE` rules are verified with layer-appropriate oracles.
- [ ] APIs return stable status/error codes without leaking SQL, constraints, tables, or credentials.
- [ ] Queries assert by owner key/ID and fixtures clean up in FK order.
- [ ] CI runs compatible Docker/Testcontainers and logs image and migration versions on failure.
- [ ] Failure diagnostics capture SQLSTATE, constraint, transaction boundary, and redacted correlation/owner IDs.
- [ ] Never marks a test PASS merely because *some* exception was thrown; verify exact constraint and outcome.

## 25. Summary

**Constraints are the last line of defense keeping data valid across all writers and race conditions.** Bean Validation and domain validation catch invalid requests early with helpful feedback; database `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, `CHECK`, and specialized indexes/constraints protect invariants when concurrent requests, batch jobs, native SQL, or external services write concurrently.

A meaningful integration test runs on a real database with real migrations, builds valid fixtures, violates only the target rule, observes exact flush/commit timing, and checks SQLSTATEs and side effects across transaction boundaries. Using JUnit, Spring TestContext, PostgreSQL Testcontainers, and JDBC/JPA, you can prove constraints work independently of the ORM, transactions roll back cleanly, APIs map errors stably, and unique invariants hold under concurrent inserts. **Never confuse `save` with commit, annotations with DDL, ORM cascades with DB cascades, or pre-checks with constraints.**
