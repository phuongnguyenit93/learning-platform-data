# Testing Constraints, NULLs, Decimals, and Temporal Types in JPA

An entity may persist without issue in a test environment yet fail or return corrupted data on the production database. Subtle discrepancies usually cluster around four areas: **integrity constraints**, **NULLs**, **decimals**, and **temporal types**.

Example:

```java
@Column(
    name = "total_amount",
    precision = 14,
    scale = 2
)
private BigDecimal totalAmount;
```

This annotation describes mapping metadata, yet **does not prove that values with more than two decimal places will be rejected**. PostgreSQL can round values when writing into `NUMERIC(14,2)`. Similarly, `@Column(nullable = false)` in Java does not prove the production schema actually has `NOT NULL`, and an `Instant` stored in a timestamp column can lose nanoseconds beyond the database's precision.

A proper test must answer all four questions:

1. Does the **application** validate input and business invariants as intended?
2. Does the **JPA provider** map values and emit appropriate SQL?
3. Does the **real database** enforce constraints, NULL semantics, numeric precision/scale, and temporal types properly?
4. After **commit**, when read back with a fresh persistence context, does the data satisfy the contract?

This lesson belongs to **Data Persistence Relational Access ORM JPA**, chapter **JPA Testing**, titled **“Testing Constraints, NULLs, Decimals, and Temporal Types in JPA.”**

After completing this lesson, you will be able to:

- Design integration tests verifying `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, and `CHECK` on a real database.
- Distinguish Bean Validation from SQL constraint violations and errors at `persist`, `flush`, and `commit`.
- Test three distinct states: `null`, empty strings, and whitespace-only strings.
- Understand SQL three-valued logic, `IS NULL`, and cases where `UNIQUE` permits multiple NULLs.
- Use `BigDecimal` with clear `precision`, `scale`, `@Digits`, rounding policies, and boundary values.
- Distinguish `LocalDate`, `LocalDateTime`, `Instant`, `OffsetDateTime`, and database column types.
- Design temporal tests spanning time zones, Daylight Saving Time (DST) transitions, microsecond precision, and time-range queries.
- Verify real outcomes with a fresh `EntityManager` after commit, avoiding tests masked by L1 cache or default test transaction rollbacks.
- Use JUnit 5, Testcontainers, PostgreSQL, and JPA `RESOURCE_LOCAL`, and adapt patterns to Spring Data JPA.

**Core principle:** *Do not merely inspect a Java object after `persist()` or `flush()`. Define conditions at both the Java and database layers, commit the transaction, and read back in a fresh context to verify actual values and constraints.*

---

## 1. Four Layers to Test

A write operation may pass through:

```text
DTO / request validation
         |
         v
Domain invariant
         |
         v
Bean Validation + JPA mapping
         |
         v
Provider / JDBC / SQL execution
         |
         v
Database constraints + column types
         |
         v
Transaction COMMIT
         |
         v
NEW EntityManager
         |
         v
Assert committed state
```

Each layer can fail at a different stage.

### 1.1. Do Not Equate JPA Metadata With the Database Schema

| Java Declaration | Purpose | What Is **Not** Proven |
| --- | --- | --- |
| `@Column(nullable=false)` | Nullability metadata | Production column is actually `NOT NULL` |
| `@Column(unique=true)` | Uniqueness metadata | Constraint/index was properly migrated |
| `@Table(uniqueConstraints=...)` | Declares unique constraint in metadata | Uniqueness behavior of the target database |
| `@JoinColumn(nullable=false)` | Join column metadata | Physical FK and `NOT NULL` exist properly |
| `@Digits(integer=12,fraction=2)` | Bean Validation digit bounds | Database rejects direct SQL with invalid scale |
| `@DecimalMin("0.00")` | Bean Validation minimum | DB has `CHECK (amount >= 0)` |
| `@Column(precision=14,scale=2)` | Numeric column metadata | Rounding policy is applied before SQL |
| `Instant` | Java instant on UTC timeline | DB column preserves every nanosecond |
| `LocalDate` | Calendar date without time | All clients share the same time zone when converting dates |

**A test suite should have two independent groups:** tests for application-level validation and tests enforcing database constraints.

### 1.2. Do Not Wait for the Database to Do Domain Validation's Job

The database typically protects foundational invariants: foreign keys, uniqueness, non-nullability, and value ranges. The domain layer must enforce **semantics**: whether an email is valid, whether an amount may be rounded, whether a payment date may be in the future, or whether an order may transition states.

Not every business rule can or should be expressed as a DB constraint.

### 1.3. Tests Must State Specific Hypotheses

Example:

> Within the same tenant, two invoices must not share the same `invoiceNumber`. Across different tenants, they may share the same `invoiceNumber`.

This is a far stronger test contract than:

> Call `save` and expect no exception.

It forces the test to construct **at least two scenarios**: a same-tenant duplicate is rejected, and a cross-tenant duplicate is accepted.

---

# Part I — Modeling Data for Testing

## 2. Problem Domain: `Customer` and `Invoice`

We use two tables:

```text
customers
   id (PK)
   full_name (NOT NULL)

invoices
   id (PK)
   tenant_id (NOT NULL)
   invoice_number (NOT NULL)
   customer_id (FK, NOT NULL)
   external_ref (NULL allowed)
   total_amount NUMERIC(14,2) (NOT NULL)
   status (CHECK)
   issue_date DATE (NOT NULL)
   created_at TIMESTAMPTZ (NOT NULL)
   paid_at TIMESTAMPTZ (NULL allowed)
```

Business rules:

1. An `Invoice` must belong to a tenant.
2. `(tenant_id, invoice_number)` must be unique.
3. An invoice must reference an existing customer.
4. Amounts are non-negative and must be resolved to at most two decimal places, **without unintended automatic rounding**.
5. `issueDate` is a calendar date; `createdAt`/`paidAt` are instants in time.
6. `paidAt` may be null prior to payment.
7. `status` must belong to the defined enum values.

Examples use Java 17+, `jakarta.persistence`, Bean Validation, and PostgreSQL. PostgreSQL-specific behaviors are noted explicitly rather than treated as portable JPA specifications.

---

## 3. Enum `InvoiceStatus`

```java
package com.example.invoice;

public enum InvoiceStatus {
    DRAFT,
    ISSUED,
    PAID,
    CANCELLED
}
```

In the entity, use:

```java
@Enumerated(EnumType.STRING)
private InvoiceStatus status;
```

### 3.1. Why Prefer `STRING` Over `ORDINAL` in This Lesson?

With `ORDINAL`, reordering enum constants silently alters the meaning of existing persisted rows. With `STRING`, constant names are stored explicitly, though renaming enum constants still requires a migration strategy.

### 3.2. DB `CHECK` Must Stay Synchronized With the Enum

If Java adds `REFUNDED` before the database `CHECK` allows it, the provider parses the enum and the Java object appears valid, yet `INSERT`/`UPDATE` gets rejected by the DB. Tests must run against real migrations to expose mismatches.

---

## 4. `Customer` Entity

```java
package com.example.invoice;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.validation.constraints.NotBlank;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NotBlank
    @Column(name = "full_name", nullable = false)
    private String fullName;

    protected Customer() {
    }

    public Customer(String fullName) {
        if (fullName == null || fullName.isBlank()) {
            throw new IllegalArgumentException(
                "fullName is required"
            );
        }
        this.fullName = fullName;
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }
}
```

Here, `@NotBlank` protects data via Bean Validation when enabled; database `NOT NULL` still requires independent verification.

**Do not conclude DB `NOT NULL` is tested merely because `new Customer(null)` is rejected by the constructor.**

---

## 5. `Invoice` Entity

```java
package com.example.invoice;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.NotNull;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;

@Entity
@Table(
    name = "invoices",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_invoices_tenant_number",
        columnNames = {"tenant_id", "invoice_number"}
    )
)
public class Invoice {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NotNull
    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @NotNull
    @Column(name = "invoice_number", nullable = false)
    private String invoiceNumber;

    @NotNull
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(name = "external_ref")
    private String externalRef;

    @NotNull
    @DecimalMin("0.00")
    @Digits(integer = 12, fraction = 2)
    @Column(
        name = "total_amount",
        nullable = false,
        precision = 14,
        scale = 2
    )
    private BigDecimal totalAmount;

    @NotNull
    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private InvoiceStatus status;

    @NotNull
    @Column(name = "issue_date", nullable = false)
    private LocalDate issueDate;

    @NotNull
    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "paid_at")
    private Instant paidAt;

    protected Invoice() {
    }

    public Invoice(
            Long tenantId,
            String invoiceNumber,
            Customer customer,
            BigDecimal totalAmount,
            LocalDate issueDate,
            Instant createdAt) {

        this.tenantId = tenantId;
        this.invoiceNumber = invoiceNumber;
        this.customer = customer;
        this.totalAmount = totalAmount;
        this.issueDate = issueDate;
        this.createdAt = createdAt;
        this.status = InvoiceStatus.DRAFT;
    }

    public Long getId() {
        return id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public String getInvoiceNumber() {
        return invoiceNumber;
    }

    public String getExternalRef() {
        return externalRef;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public InvoiceStatus getStatus() {
        return status;
    }

    public LocalDate getIssueDate() {
        return issueDate;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Instant getPaidAt() {
        return paidAt;
    }

    public Customer getCustomer() {
        return customer;
    }

    public void assignExternalRef(String value) {
        externalRef = value;
    }

    public void markPaid(Instant when) {
        if (when == null) {
            throw new IllegalArgumentException(
                "Payment time is required"
            );
        }
        if (status != InvoiceStatus.ISSUED) {
            throw new IllegalStateException(
                "Invoice must be issued before payment"
            );
        }
        paidAt = when;
        status = InvoiceStatus.PAID;
    }

    public void issue() {
        if (status != InvoiceStatus.DRAFT) {
            throw new IllegalStateException(
                "Only drafts may be issued"
            );
        }
        status = InvoiceStatus.ISSUED;
    }
}
```

### 5.1. Constructors in Examples Are Intentionally Simple

This entity is structured for mapping tests. A production domain should use factories/commands to strictly validate `tenantId`, invoice numbers, monetary scale, and tenant ownership.

### 5.2. `@Digits` Does Not Define a Rounding Policy

This Bean Validation annotation restricts the integer and fractional digit counts of the Java value, whereas the database can silently round values written to `NUMERIC(14,2)`. If **zero rounding** is required, enforce a business guard before SQL is issued.

### 5.3. `@Column` Does Not Replace Migrations

Having `@Column(precision=14,scale=2)` on an entity does not prove the live column is `NUMERIC(14,2)`. Always verify actual migrations/schema.

---

## 6. PostgreSQL DDL Used in Integration Tests

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT
        AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(255) NOT NULL
);

CREATE TABLE invoices (
    id BIGINT GENERATED BY DEFAULT
        AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    invoice_number VARCHAR(80) NOT NULL,
    customer_id BIGINT NOT NULL,
    external_ref VARCHAR(100),
    total_amount NUMERIC(14,2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    issue_date DATE NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    paid_at TIMESTAMPTZ,

    CONSTRAINT uk_invoices_tenant_number
        UNIQUE (tenant_id, invoice_number),

    CONSTRAINT fk_invoices_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(id),

    CONSTRAINT ck_invoices_amount
        CHECK (total_amount >= 0),

    CONSTRAINT ck_invoices_status
        CHECK (
            status IN (
                'DRAFT',
                'ISSUED',
                'PAID',
                'CANCELLED'
            )
        )
);

CREATE UNIQUE INDEX uk_invoices_tenant_external_ref
    ON invoices (tenant_id, external_ref);
```

### 6.1. Role of Each Constraint

| Constraint / Column | Contract |
| --- | --- |
| `customers.full_name NOT NULL` | Column rejects SQL NULL |
| `invoices.tenant_id NOT NULL` | Invoice must have a tenant |
| `uk_invoices_tenant_number` | No duplicate invoice numbers within a tenant |
| `fk_invoices_customer` | Customer ID must reference an existing row |
| `total_amount NUMERIC(14,2)` | Up to 14 total digits including 2 fractional digits in PostgreSQL |
| `ck_invoices_amount` | Post-conversion value must be non-negative |
| `ck_invoices_status` | Stores only permitted status values |
| `issue_date DATE` | Calendar date |
| `created_at TIMESTAMPTZ` | Point in time with timezone interpretation |
| `paid_at TIMESTAMPTZ NULL` | Unpaid invoices may lack a timestamp |
| Unique index on `external_ref` | Tenant-scoped uniqueness under PostgreSQL NULL semantics |

### 6.2. This DDL Is the Source of Truth in Tests

If tests aim to verify production migrations, execute the actual migration scripts (e.g., Flyway/Liquibase) rather than letting Hibernate auto-generate the schema and calling that a migration test.

### 6.3. `NUMERIC(14,2)` Does Not Mean Scale-3 Inputs Are Rejected

PostgreSQL can **round** the value before storing it. Thus an assertion expecting “INSERT 1.235 must fail” will be wrong if relying solely on the numeric column and CHECK above.

### 6.4. FK Does Not Automatically Enforce Same-Tenant Ownership

`customer_id REFERENCES customers(id)` checks that the row exists, **not** whether the customer belongs to the invoice's tenant. Multi-tenant systems must enforce domain/authorization checks or appropriate constraints such as tenant-inclusive composite keys/FKs.

---

# Part II — Distinguishing Bean Validation From Database Constraints

## 7. Two Kinds of `ConstraintViolationException`

Two exceptions are very easy to confuse:

**Bean Validation:**

```java
jakarta.validation.ConstraintViolationException
```

**Hibernate ORM database constraint:**

```java
org.hibernate.exception.ConstraintViolationException
```

Both share the **same simple class name**, yet have different packages and semantics.

### 7.1. Bean Validation Can Run Before SQL

If a property has:

```java
@NotNull
private BigDecimal totalAmount;
```

and Bean Validation integration is active, the entity may be rejected during persistence lifecycle validation before any `INSERT`/`UPDATE` reaches the DB.

That does not prove database `NOT NULL` or `CHECK` enforcement.

### 7.2. The Database Remains the Final Guardrail

A native SQL query or external writer bypasses Java entity Bean Validation. Database constraints protect shared data across all writers.

### 7.3. Do Not Catch Everything and Return One Generic Error

Spring's `DataIntegrityViolationException` can wrap `UNIQUE`, `FK`, `NOT NULL`, or `CHECK`. Inspect SQLSTATE / constraint name to return the accurate business error.

---

## 8. Direct Bean Validation Tests

Creating a `Validator`:

```java
ValidatorFactory factory =
    Validation.buildDefaultValidatorFactory();

Validator validator = factory.getValidator();
```

Validating an invalid entity:

```java
Invoice invoice = new Invoice(
    1L,
    "INV-001",
    validCustomer,
    new BigDecimal("-0.01"),
    LocalDate.of(2026, 7, 1),
    Instant.parse("2026-07-01T00:00:00Z")
);

Set<ConstraintViolation<Invoice>> violations =
    validator.validate(invoice);

assertFalse(violations.isEmpty());
```

Imports:

```java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import java.util.Set;
```

### 8.1. Validator Tests Need No Database

They are fast and verify annotation constraints. They **do not verify** DB schema, `@Column` precision, SQL CHECKs, or physical constraint names.

### 8.2. Assert the Property Path

Rather than only `!violations.isEmpty()`, stronger tests verify:

```java
boolean totalAmountInvalid =
    violations.stream().anyMatch(
        violation ->
            "totalAmount".equals(
                violation.getPropertyPath().toString()
            )
    );

assertTrue(totalAmountInvalid);
```

### 8.3. Separate Bean Validation From Constructor Validation

If the constructor throws before creating an entity, that test verifies domain validation; to test Bean Validation annotations specifically, instantiate an invalid state (via a suitable factory or test-only path) so the validator actually executes.

Never weaken production domain APIs merely to fabricate invalid inputs for a unit test.

---

# Part III — JPA Integration Test Harness

## 9. Why Use the Target Database?

H2 is convenient, yet the following behaviors can diverge from PostgreSQL:

- `UNIQUE` + `NULL`.
- Numeric scale and rounding.
- Timestamp precision.
- `TIMESTAMPTZ` type behavior.
- Enum / SQL `CHECK` enforcement.
- SQLSTATE and constraint metadata.
- Constraint deferral.
- Timezone and collation rules.
- Transaction isolation.
- Native SQL dialect syntax.

If production runs PostgreSQL, run schema-semantics tests against PostgreSQL. Testcontainers spins up an isolated instance cleanly.

---

## 10. Test Dependencies

Required components:

- Jakarta Persistence API / JPA provider (e.g., Hibernate).
- PostgreSQL JDBC driver.
- Jakarta Bean Validation provider (e.g., Hibernate Validator).
- JUnit Jupiter.
- Testcontainers PostgreSQL and JUnit Jupiter integration.
- Flyway or corresponding migration tool if testing migrations.

This lesson focuses on test design rather than pinning specific library versions; use compatible versions from your project's dependency management.

### 10.1. Do Not Assume JPA Automatically Validates Every Annotation

If no Bean Validation provider is on the classpath or validation mode disables it, `@NotNull` and `@Digits` behave differently prior to SQL. Tests should reflect the target deployment configuration.

---

## 11. JUnit 5 + Testcontainers + Flyway + `RESOURCE_LOCAL`

Test fixture outline:

```java
package com.example.invoice;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import java.util.HashMap;
import java.util.Map;

@Testcontainers
class InvoicePersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    private static EntityManagerFactory emf;

    @BeforeAll
    static void setup() {
        Flyway.configure()
            .dataSource(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword()
            )
            .locations("classpath:db/migration")
            .load()
            .migrate();

        Map<String, Object> properties = new HashMap<>();

        properties.put(
            "jakarta.persistence.jdbc.driver",
            "org.postgresql.Driver"
        );
        properties.put(
            "jakarta.persistence.jdbc.url",
            postgres.getJdbcUrl()
        );
        properties.put(
            "jakarta.persistence.jdbc.user",
            postgres.getUsername()
        );
        properties.put(
            "jakarta.persistence.jdbc.password",
            postgres.getPassword()
        );

        // Hibernate-specific: verify migrated schema.
        properties.put(
            "hibernate.hbm2ddl.auto",
            "validate"
        );

        emf = Persistence.createEntityManagerFactory(
            "invoice-it",
            properties
        );
    }

    @AfterAll
    static void tearDown() {
        if (emf != null) {
            emf.close();
        }
    }
}
```

In this setup, place the migration SQL from Section 6 at `src/test/resources/db/migration/V1__invoice_schema.sql` or follow your Flyway path conventions.

### 11.1. Persistence Unit for Tests

`src/test/resources/META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">

    <persistence-unit
        name="invoice-it"
        transaction-type="RESOURCE_LOCAL">

        <provider>
            org.hibernate.jpa.HibernatePersistenceProvider
        </provider>

        <class>com.example.invoice.Customer</class>
        <class>com.example.invoice.Invoice</class>

        <exclude-unlisted-classes>true</exclude-unlisted-classes>
    </persistence-unit>
</persistence>
```

The persistence unit name and packages must match the project classes. Hibernate's `hibernate.hbm2ddl.auto=validate` checks certain schema expectations, **yet does not prove all constraints/indexes exist properly**; SQL-level tests remain necessary.

### 11.2. Never Point Tests at Production

Testcontainers uses ephemeral container credentials. Never use production `DB_PASSWORD` values in integration tests or PR CI.

### 11.3. Do Not Use `create-drop` to Claim Migrations Work

If Hibernate generates the entire schema from entity metadata, tests can hide missing migrations, missing CHECKs, missing UNIQUE constraints, or mismatched temporal types.

---

## 12. Transaction Helper Performing Real Commits

Inside the test class:

```java
private static <T> T tx(
        java.util.function.Function<EntityManager, T> body) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        T result = body.apply(em);

        // SQL/validation errors may surface on flush.
        em.flush();

        // Deferred constraints may fail on commit.
        em.getTransaction().commit();

        return result;

    } catch (RuntimeException primary) {
        try {
            if (em.getTransaction().isActive()) {
                em.getTransaction().rollback();
            }
        } catch (RuntimeException rollbackFailure) {
            primary.addSuppressed(rollbackFailure);
        }

        throw primary;

    } finally {
        em.close();
    }
}
```

### 12.1. Why Wrap Both `flush` and `commit`?

A constraint violation can trigger at `persist` (especially with generated IDs), `flush`, or `commit` (e.g., deferred constraints). Wrapping the **entire transaction attempt** keeps tests independent of exact SQL timing.

### 12.2. Do Not Continue Using a Context After a SQL Exception

After a DB constraint failure, the transaction may be rollback-only or aborted. Tests must roll back, close, and inspect the DB with a fresh EM.

### 12.3. `commit()` Can Fail

Never conclude a transaction succeeded solely because `em.flush()` did not throw. Report success only after the transaction boundary completes.

---

## 13. Read Helper With a Fresh `EntityManager`

```java
private static <T> T readFresh(
        java.util.function.Function<EntityManager, T> body) {

    EntityManager em = emf.createEntityManager();

    try {
        return body.apply(em);
    } finally {
        em.close();
    }
}
```

A fresh context prevents L1 cache from returning stale managed entities or uncommitted pending changes.

### 13.1. Read Consistency Still Depends on Transaction Isolation

A new context does not alter database isolation settings on its own. When snapshot consistency is required, configure transaction/isolation policies explicitly; our tests commit transactions prior to verification to eliminate ambiguity.

### 13.2. Never Call `em.find` on a Failed Attempt's EM

After a failed flush, the persistence context is unsafe; verify outcomes through a new context or connection after cleanup.

---

## 14. Creating Fixtures With Valid References

```java
private static Long createCustomer(String name) {
    return tx(em -> {
        Customer customer = new Customer(name);
        em.persist(customer);
        em.flush();
        return customer.getId();
    });
}
```

Creating an invoice:

```java
private static Long createInvoice(
        Long tenantId,
        String invoiceNumber,
        Long customerId,
        BigDecimal amount,
        LocalDate issueDate,
        Instant createdAt) {

    return tx(em -> {
        Customer customer =
            em.find(Customer.class, customerId);

        if (customer == null) {
            throw new IllegalArgumentException(
                "Customer fixture missing"
            );
        }

        Invoice invoice = new Invoice(
            tenantId,
            invoiceNumber,
            customer,
            amount,
            issueDate,
            createdAt
        );

        em.persist(invoice);
        em.flush();

        return invoice.getId();
    });
}
```

### 14.1. Generate a Unique `invoiceNumber` Per Test

```java
String number =
    "INV-" + java.util.UUID.randomUUID();
```

Never reuse the same hardcoded invoice number across tests when sharing a DB/container or running in parallel.

### 14.2. Never Use Invalid Fixtures in Positive Tests

A numeric rounding test should not fail accidentally due to a missing customer FK. Keep unrelated fields valid so failures isolate strictly to the aspect under test.

### 14.3. `IDENTITY` Can Issue Early INSERTs

Here the provider may send an INSERT during `persist()` to retrieve the ID. The helper calls `flush()` before returning the ID, though errors can still occur earlier.

---

# Part IV — Testing Integrity Constraints

## 15. Testing Same-Tenant `UNIQUE`

```java
@Test
void rejectsDuplicateInvoiceNumberInSameTenant() {
    Long customerId = createCustomer("Customer A");
    Long tenantId = 101L;

    String invoiceNumber =
        "INV-" + UUID.randomUUID();

    createInvoice(
        tenantId,
        invoiceNumber,
        customerId,
        new BigDecimal("10.00"),
        LocalDate.of(2026, 6, 1),
        Instant.parse("2026-06-01T00:00:00Z")
    );

    RuntimeException error = assertThrows(
        RuntimeException.class,
        () -> createInvoice(
            tenantId,
            invoiceNumber,
            customerId,
            new BigDecimal("20.00"),
            LocalDate.of(2026, 6, 2),
            Instant.parse("2026-06-02T00:00:00Z")
        )
    );

    assertTrue(
        hasSqlState(error, "23505")
    );
}
```

`23505` is PostgreSQL's `unique_violation`. `hasSqlState` is shown later.

### 15.1. Assert the Specific Cause

If you only run `assertThrows(RuntimeException.class, ...)`, the test can pass on a connection drop or missing table. Inspect SQLSTATE or constraint names directly.

### 15.2. Verify Row Count After Rollback

```java
Long count = readFresh(em ->
    em.createQuery(
        """
        SELECT COUNT(i)
        FROM Invoice i
        WHERE i.tenantId = :tenant
          AND i.invoiceNumber = :number
        """,
        Long.class
    )
    .setParameter("tenant", tenantId)
    .setParameter("number", invoiceNumber)
    .getSingleResult()
);

assertEquals(1L, count);
```

This confirms only the first invoice persisted, rather than trusting exception types alone.

### 15.3. The Physical Constraint Is a Composite Key

If the unique constraint omitted `tenant_id`, two tenants could not share an invoice number; if unique applied only to tenant, same-tenant duplicates would slip through. Positive and negative tests should cover both directions.

---

## 16. Testing the Same Invoice Number Across Two Tenants

```java
@Test
void sameInvoiceNumberIsAllowedInDifferentTenants() {
    Long customerId = createCustomer("Shared Test Customer");
    String number =
        "INV-" + UUID.randomUUID();

    Long firstId = createInvoice(
        201L,
        number,
        customerId,
        new BigDecimal("1.00"),
        LocalDate.of(2026, 7, 1),
        Instant.parse("2026-07-01T00:00:00Z")
    );

    Long secondId = createInvoice(
        202L,
        number,
        customerId,
        new BigDecimal("2.00"),
        LocalDate.of(2026, 7, 1),
        Instant.parse("2026-07-01T00:00:01Z")
    );

    assertNotEquals(firstId, secondId);
}
```

This tests the scope of `UNIQUE (tenant_id, invoice_number)`.

**Note:** In this simplified example, `Customer` is not tenant-scoped. If production requires customers to belong to a specific tenant, add tenant ownership to fixtures and schema so you don't normalize cross-tenant references.

---

## 17. Testing Database `NOT NULL` Without Bean Validation Blocking First

If the constructor or `@NotNull` rejects null before SQL executes, DB `NOT NULL` enforcement remains unproven.

A dedicated DB test using constant SQL in the test environment:

```java
@Test
void databaseRejectsNullCustomerName() {
    RuntimeException error = assertThrows(
        RuntimeException.class,
        () -> tx(em -> {
            em.createNativeQuery(
                """
                INSERT INTO customers(full_name)
                VALUES (NULL)
                """
            ).executeUpdate();
            return null;
        })
    );

    assertTrue(
        hasSqlState(error, "23502")
    );
}
```

`23502` is PostgreSQL's `not_null_violation`.

### 17.1. Why Is Native SQL Appropriate Here?

It deliberately targets the **database layer** directly without passing through Bean Validation or constructor guards, verifying the physical constraint.

### 17.2. Never Use Native SQL to Bypass Validation in Production

Tests isolate individual layers. Production code should still run input and domain validation before issuing INSERTs.

### 17.3. Checking NULL vs. Blank

`NOT NULL` blocks SQL NULL, yet does not block:

```text
""
" "
"   "
```

`@NotBlank` catches empty or whitespace-only strings at Bean Validation. If the database must block them too, add an explicit CHECK constraint and test it separately.

---

## 18. Testing `FOREIGN KEY`

Create a valid invoice, then try assigning a nonexistent `customer_id` via native SQL:

```java
@Test
void databaseRejectsUnknownCustomerReference() {
    Long customerId = createCustomer("Original Customer");

    Long invoiceId = createInvoice(
        301L,
        "INV-" + UUID.randomUUID(),
        customerId,
        new BigDecimal("15.00"),
        LocalDate.of(2026, 8, 1),
        Instant.parse("2026-08-01T00:00:00Z")
    );

    RuntimeException error = assertThrows(
        RuntimeException.class,
        () -> tx(em -> {
            em.createNativeQuery(
                """
                UPDATE invoices
                SET customer_id = ?
                WHERE id = ?
                """
            )
            .setParameter(1, -999999999L)
            .setParameter(2, invoiceId)
            .executeUpdate();

            return null;
        })
    );

    assertTrue(hasSqlState(error, "23503"));
}
```

`23503` is PostgreSQL's `foreign_key_violation`.

### 18.1. Why Use a Native `UPDATE`?

Calling `em.getReference(Customer.class, missingId)` can cause the provider to throw `EntityNotFoundException` on certain access paths before the DB checks the FK value. Native SQL isolates **whether the database enforces the FK constraint**.

### 18.2. Verify the Old Data Still Exists

After the failed UPDATE and rollback, a fresh EM read must show the invoice still points to its original `customerId`.

### 18.3. FK Does Not Mean Authorization

Even when an FK is valid, the referenced Customer might belong to another tenant. Cross-tenant isolation requires domain authorization, composite FKs, or RLS.

---

## 19. Testing `CHECK` Constraints

Seed a valid invoice with `totalAmount=10.00`, then attempt a negative SQL update:

```java
@Test
void databaseRejectsNegativeAmount() {
    Long customerId = createCustomer("Check Customer");

    Long invoiceId = createInvoice(
        401L,
        "INV-" + UUID.randomUUID(),
        customerId,
        new BigDecimal("10.00"),
        LocalDate.of(2026, 9, 1),
        Instant.parse("2026-09-01T00:00:00Z")
    );

    RuntimeException error = assertThrows(
        RuntimeException.class,
        () -> tx(em -> {
            em.createNativeQuery(
                """
                UPDATE invoices
                SET total_amount = -1
                WHERE id = ?
                """
            )
            .setParameter(1, invoiceId)
            .executeUpdate();

            return null;
        })
    );

    assertTrue(hasSqlState(error, "23514"));

    BigDecimal persisted = readFresh(em ->
        em.find(Invoice.class, invoiceId).getTotalAmount()
    );

    assertEquals(
        0,
        new BigDecimal("10.00").compareTo(persisted)
    );
}
```

`23514` is PostgreSQL's `check_violation`.

### 19.1. DB `CHECK` Supplements Rather Than Replaces `@DecimalMin`

Both defense layers complement one another. A native SQL write bypassing entity Bean Validation must still be rejected by the DB.

### 19.2. Verify Rolled-Back State

The final assertion proves the negative UPDATE did not commit; the original value remains intact.

### 19.3. Do Not Equate Every Integrity Error With `UNIQUE`

The same Spring wrapper can wrap `CHECK`, `UNIQUE`, or `FK` errors. Classify failures by SQLSTATE or constraint name.

---

## 20. Testing `CHECK` Constraints for Enum States

Native SQL can bypass `@Enumerated(EnumType.STRING)`:

```java
RuntimeException error = assertThrows(
    RuntimeException.class,
    () -> tx(em -> {
        em.createNativeQuery(
            """
            UPDATE invoices
            SET status = 'NOT_A_REAL_STATE'
            WHERE id = ?
            """
        )
        .setParameter(1, invoiceId)
        .executeUpdate();

        return null;
    })
);

assertTrue(hasSqlState(error, "23514"));
```

Without a matching DB CHECK, a native writer can store a string unsupported by the Java enum, crashing Hibernate later when materializing the entity.

### 20.1. When Adding a New Enum Constant

Migration tests must ensure both Java code and the DB CHECK accept the supported set of values, especially during rolling upgrades.

### 20.2. Do Not Rely Solely on Hibernate Schema Validation

Schema validation does not catch every discrepancy in CHECK constraints, indexes, or privileges. Direct integration tests give stronger proof for specific invariants.

---

## 21. Helper to Inspect `SQLSTATE`

A simple helper:

```java
private static boolean hasSqlState(
        Throwable throwable,
        String expectedState) {

    for (Throwable current = throwable;
            current != null;
            current = current.getCause()) {

        if (current instanceof java.sql.SQLException sql) {
            if (expectedState.equals(sql.getSQLState())) {
                return true;
            }

            for (java.sql.SQLException next =
                    sql.getNextException();
                    next != null;
                    next = next.getNextException()) {

                if (expectedState.equals(
                        next.getSQLState())) {
                    return true;
                }
            }
        }
    }

    return false;
}
```

### 21.1. Limitations of This Illustrative Helper

Some JDBC batches nest multiple linked `SQLException`s; a production classifier may need cycle protection while traversing both causes and `getNextException()`. Here we test straightforward single-statement cases.

### 21.2. `SQLSTATE` Codes Can Differ Across DB Vendors

| PostgreSQL SQLSTATE | Meaning |
| --- | --- |
| `23505` | unique violation |
| `23503` | foreign key violation |
| `23502` | NOT NULL violation |
| `23514` | CHECK violation |
| `22003` | numeric value out of range |
| `22008` | datetime field overflow |
| `22007` | invalid datetime format |

These codes apply to PostgreSQL. Other drivers or providers may wrap exceptions differently or return vendor-specific error codes.

### 21.3. Inspect Root Cause, Not Error Message Text

Raw SQL error messages vary by DB version and locale and can leak sensitive values. Prefer `SQLSTATE` or constraint names when classifying failures.

---

# Part V — Testing NULLs

## 22. What Does SQL `NULL` Mean?

SQL `NULL` represents **unknown / missing / not applicable**, distinct from zero or an empty string.

For example, `Invoice.paidAt == null` indicates the invoice is unpaid.

Values that must be distinguished:

| Value | Possible Meaning |
| --- | --- |
| `null` | No data recorded or not applicable |
| `""` | Zero-length string |
| `" "` | String containing spaces |
| `BigDecimal.ZERO` | True numeric zero |
| `LocalDate.of(1970,1,1)` | A real calendar date, not NULL |
| `Instant.EPOCH` | The timestamp `1970-01-01T00:00:00Z`, not missing |
| `false` | Boolean false, distinct from unknown |

Never substitute NULL with an arbitrary sentinel value unless explicitly defined by the domain.

---

## 23. SQL Three-Valued Logic

In SQL, comparisons against NULL normally evaluate to `UNKNOWN`, rather than standard two-valued Boolean `TRUE` or `FALSE`.

For example:

```sql
WHERE paid_at = NULL
```

does not match rows where `paid_at IS NULL`.

Correct form:

```sql
WHERE paid_at IS NULL
```

Corresponding JPQL:

```java
List<Invoice> unpaid = em.createQuery(
    """
    SELECT i
    FROM Invoice i
    WHERE i.paidAt IS NULL
    """,
    Invoice.class
)
.getResultList();
```

### 23.1. `= :value` With a Null Parameter Does Not Mean `IS NULL`

```java
query.setParameter("paidAt", null);
```

does not portably transform `i.paidAt = :paidAt` into `IS NULL`.

### 23.2. `IS NOT NULL`

```jpql
WHERE i.paidAt IS NOT NULL
```

matches invoices that have a payment timestamp.

### 23.3. `NOT (x = NULL)` Is Also Wrong

Because `x = NULL` yields `UNKNOWN`, negating `UNKNOWN` still yields `UNKNOWN`. Never write `<> NULL` or `NOT = NULL` instead of `IS NOT NULL`.

---

## 24. Testing Nullable Field Roundtrip

```java
@Test
void nullablePaidAtRemainsNullAfterCommit() {
    Long customerId = createCustomer("Null Customer");

    Long invoiceId = createInvoice(
        501L,
        "INV-" + UUID.randomUUID(),
        customerId,
        new BigDecimal("0.00"),
        LocalDate.of(2026, 10, 1),
        Instant.parse("2026-10-01T00:00:00Z")
    );

    Invoice saved = readFresh(
        em -> em.find(Invoice.class, invoiceId)
    );

    assertNull(saved.getPaidAt());
    assertNull(saved.getExternalRef());
}
```

### 24.1. Why Check After Commit?

The Java constructor may leave fields null by default. The test must prove the **database accepts NULL** and the provider reads it back cleanly.

### 24.2. Do Not Reuse an Old Entity Reference

After a transaction finishes, the `Invoice` from the old context is detached. Asserting `invoice.getPaidAt() == null` right after calling the constructor tests nothing about ORM mapping.

### 24.3. NULL Can Still Be Business-Invalid

`paidAt=null` is valid when `status=DRAFT`, yet invalid when `status=PAID`. To enforce cross-field invariants, combine domain validation with a DB `CHECK`:

```sql
CHECK (
    status <> 'PAID'
    OR paid_at IS NOT NULL
)
```

When adding such a constraint, migrate it and test both valid and invalid combinations.

---

## 25. Testing `IS NULL` Queries

```java
@Test
void queryIsNullFindsUnpaidInvoice() {
    Long customerId = createCustomer("Query Null");

    Long tenantId = 601L;
    String number = "INV-" + UUID.randomUUID();

    createInvoice(
        tenantId,
        number,
        customerId,
        new BigDecimal("42.00"),
        LocalDate.of(2026, 10, 5),
        Instant.parse("2026-10-05T00:00:00Z")
    );

    List<Invoice> results = readFresh(em ->
        em.createQuery(
            """
            SELECT i
            FROM Invoice i
            WHERE i.tenantId = :tenantId
              AND i.invoiceNumber = :number
              AND i.paidAt IS NULL
            """,
            Invoice.class
        )
        .setParameter("tenantId", tenantId)
        .setParameter("number", number)
        .getResultList()
    );

    assertEquals(1, results.size());
}
```

In production repositories, `tenantId` must come from an authenticated, verified context rather than trusting raw client input.

### 25.1. Test the Opposite `IS NOT NULL` Case

Create an invoice, call `issue()`/`markPaid(when)` in a new transaction, commit, and verify the `IS NOT NULL` query finds the paid invoice.

### 25.2. Returning Entities After EM Closes

`readFresh` returns a detached `List<Invoice>`. Loaded scalar fields remain readable, yet unloaded lazy associations like `getCustomer().getFullName()` must not be accessed after the EM closes; NULL tests should not depend on lazy loading outside a transaction.

---

## 26. `UNIQUE` and `NULL`: Database-Specific Semantics

In PostgreSQL, a standard unique index like:

```sql
CREATE UNIQUE INDEX uk_invoices_tenant_external_ref
    ON invoices(tenant_id, external_ref);
```

permits multiple rows with `external_ref IS NULL` (by default), even when `tenant_id` matches.

### 26.1. Two NULLs Are Not Treated as Duplicates by Default

```text
tenant_id | external_ref
----------+-------------
601       | NULL
601       | NULL
```

can both exist validly under a standard PostgreSQL unique index.

### 26.2. Non-Null Values Remain Unique

```text
tenant_id | external_ref
----------+-------------
601       | EXT-001
601       | EXT-001  <- rejected
```

### 26.3. PostgreSQL Supports `NULLS NOT DISTINCT`

In supporting PostgreSQL versions, a unique constraint or index can treat NULLs as non-distinct to enforce stricter uniqueness semantics.

Never assume Oracle, MySQL, SQL Server, and PostgreSQL handle nullable unique keys identically.

### 26.4. Test Both NULL and Non-NULL Cases

A thorough test confirms:

1. Two invoices in the same tenant with null `externalRef` → **allowed** under the current schema.
2. Two invoices in the same tenant with `externalRef = "EXT-001"` → **rejected**.
3. Two different tenants sharing a non-null `externalRef` → allowed when the unique scope includes tenant.

### 26.5. A Nullable Unique Column Can Reflect a Domain Mistake

If business rules expect uniqueness even for “absent” values, decide explicitly whether multiple NULLs are allowed. Do not wait until production to discover the DB interprets NULL differently from the application.

---

## 27. `NULL`, `COALESCE`, and Aggregates

Some queries use:

```jpql
SELECT COALESCE(i.externalRef, 'UNKNOWN')
FROM Invoice i
```

`COALESCE` substitutes NULL in the query result, **without modifying stored database values**.

### 27.1. Different `COUNT` Forms

SQL:

```sql
COUNT(*)
```

counts all matching rows.

```sql
COUNT(paid_at)
```

counts only rows where `paid_at` is non-NULL.

Test corresponding JPQL aggregate semantics whenever reports touch nullable columns.

### 27.2. `SUM` and `NULL`

`SUM` ignores NULL values inside non-empty sets, yet returns `NULL` when zero rows match depending on the function/semantics. Never assume every aggregate defaults to `BigDecimal.ZERO`.

### 27.3. Sorting NULLs

How NULLs sort in `ORDER BY` depends on the DB and sort direction; if an API mandates specific NULL placement, test the dialect or use explicit `NULLS FIRST`/`NULLS LAST` semantics.

---

# Part VI — Decimals and Precision/Scale

## 28. Why Avoid `double` for Money?

Java `double` uses binary floating-point. Many decimal fractions like `0.1` have no exact binary representation.

Broken for monetary domains:

```java
double amount = 0.1 + 0.2;
```

The sum can differ from literal `0.3` in binary floating-point.

Use:

```java
BigDecimal amount =
    new BigDecimal("0.30");
```

### 28.1. Never Use `new BigDecimal(0.1)`

```java
new BigDecimal(0.1)
```

converts the already imprecise `double` approximation into a decimal carrying unintended extra digits.

Prefer:

```java
new BigDecimal("0.1");
BigDecimal.valueOf(0.1);
```

`valueOf(double)` uses `Double.toString`, though receiving monetary inputs from requests as decimal strings or controlled DTO mappings without round-tripping through `double` is still safer.

---

## 29. What Are Precision and Scale?

For `NUMERIC(14,2)`:

- **Precision = 14**: up to 14 significant digits in the column type.
- **Scale = 2**: two digits after the decimal point in stored representation.
- Typical maximum integer digits: `14 - 2 = 12`.

Largest positive representable value at this scale:

```text
999999999999.99
```

A value such as:

```text
1000000000000.00
```

has 13 integer digits, exceeds the limit, and can be rejected by the DB.

### 29.1. Do Not Measure Precision With Arbitrary String Length

Negative signs, leading zeros, scientific notation, trailing zeros, and `BigDecimal` scale mean string length does not equal business precision/scale.

### 29.2. Inspecting `BigDecimal` Properties

```java
BigDecimal value = new BigDecimal("123.4500");

int precision = value.precision(); // 7
int scale = value.scale();         // 4
```

Numerically equal to `123.45`, yet this object's scale is `4`.

### 29.3. Differing Scales Can Still Be Numerically Equal

```java
new BigDecimal("1.0")
    .compareTo(new BigDecimal("1.00")) == 0
```

whereas:

```java
new BigDecimal("1.0")
    .equals(new BigDecimal("1.00"))
```

returns `false` because `BigDecimal.equals` compares scale too.

---

## 30. Testing `BigDecimal` Roundtrip Properly

```java
@Test
void decimalRoundtripPreservesCentValue() {
    Long customerId = createCustomer("Decimal Customer");

    BigDecimal expected =
        new BigDecimal("123456.78");

    Long invoiceId = createInvoice(
        701L,
        "INV-" + UUID.randomUUID(),
        customerId,
        expected,
        LocalDate.of(2026, 1, 15),
        Instant.parse("2026-01-15T00:00:00Z")
    );

    BigDecimal actual = readFresh(
        em -> em.find(Invoice.class, invoiceId)
                .getTotalAmount()
    );

    assertEquals(0, expected.compareTo(actual));
}
```

### 30.1. Why Use `compareTo`?

This test checks **numerical equality**. `BigDecimal.equals` can fail if the database or converter normalizes scale to `2` without changing the numeric value.

### 30.2. When Should You Assert Scale?

If the API/database contract specifically requires `scale == 2`, add:

```java
assertEquals(2, actual.scale());
```

Understand that this assertion depends on the **specific mapping, driver, and database**, rather than a universal guarantee that every JPA provider returns identical scale for all numeric columns.

### 30.3. Testing Zero

`0`, `0.0`, and `0.00` compare equal via `compareTo`, yet differ via `equals`. Decide whether your contract demands numeric equality or canonical representation.

---

## 31. Rounding Differs From Rejecting Invalid Scale

In PostgreSQL:

```sql
SELECT CAST(1.235 AS NUMERIC(14,2));
```

returns a value rounded to two decimal places.

If the application must **never silently round**, a DB numeric column alone is not enough.

### 31.1. Testing Intentional Rounding

A pricing engine might explicitly normalize:

```java
BigDecimal normalized =
    input.setScale(
        2,
        RoundingMode.HALF_UP
    );
```

Then test:

```java
assertEquals(
    new BigDecimal("1.24"),
    new BigDecimal("1.235")
        .setScale(2, RoundingMode.HALF_UP)
);
```

Select the rounding mode based on business rules, currency, tax law, and regulation. `HALF_UP` is only an example, not universal across all financial domains.

### 31.2. Testing Rejection of Any Rounding

```java
private static BigDecimal requireExactCents(
        BigDecimal input) {

    if (input == null) {
        throw new IllegalArgumentException(
            "Amount is required"
        );
    }

    return input.setScale(
        2,
        RoundingMode.UNNECESSARY
    );
}
```

Example:

```java
assertEquals(
    new BigDecimal("12.34"),
    requireExactCents(
        new BigDecimal("12.340")
    )
);
```

`"12.340"` has an extra trailing zero yet needs no rounding to become `12.34`.

```java
assertThrows(
    ArithmeticException.class,
    () -> requireExactCents(
        new BigDecimal("12.345")
    )
);
```

### 31.3. `@Digits` and `RoundingMode.UNNECESSARY` Check Different Things

`@Digits(integer=12,fraction=2)` checks digit counts under Bean Validation; an input like `12.340` has more than two fractional digits and may fail validation differently from checking **exact cent representability**.

If the domain accepts trailing zeros, `setScale(2, UNNECESSARY)` expresses that policy cleanly. If inputs with `scale > 2` must always be rejected, check explicitly per contract.

### 31.4. Do Not Write a DB Test Expecting `1.235` to Fail When the DB Rounds

A misaligned assertion leads readers to mistake DB behavior for a validation rule. Separate input validation, normalization, and DB storage roundtrip tests.

---

## 32. Testing Precision / Range Overflow

With `NUMERIC(14,2)`, an oversized value like:

```text
1000000000000.00
```

exceeds 12 integer digits.

To test the **database numeric limit**, run native SQL against a valid invoice so Bean Validation does not intercept earlier:

```java
RuntimeException error = assertThrows(
    RuntimeException.class,
    () -> tx(em -> {
        em.createNativeQuery(
            """
            UPDATE invoices
            SET total_amount =
                CAST('1000000000000.00' AS NUMERIC)
            WHERE id = ?
            """
        )
        .setParameter(1, invoiceId)
        .executeUpdate();

        return null;
    })
);

assertTrue(hasSqlState(error, "22003"));
```

This test is PostgreSQL-specific; ensure `invoiceId` is valid and committed beforehand.

### 32.1. Why Use `CAST` in the Example?

It clearly signals a database-processed numeric literal rather than concatenating user strings. Production code must always bind parameters.

### 32.2. Testing Positive and Negative Boundaries

Good tests verify:

- `0.00` is valid.
- `999999999999.99` is valid if permitted by the domain.
- Out-of-range values are rejected.
- Negative values are rejected by CHECK/domain validation.

### 32.3. Overflow Can Surface at Multiple Layers

Java `BigDecimal` supports huge precision; errors may appear only when the mapping, driver, or database converts into a fixed-width column. Passing values through a `double` DTO loses precision even earlier.

---

## 33. `BigDecimal` Arithmetic and `MathContext`

Not every decimal calculation produces a finite expansion at the desired scale.

Example:

```java
BigDecimal unit =
    new BigDecimal("10.00");

BigDecimal quantity =
    new BigDecimal("3");

BigDecimal total = unit.multiply(quantity);
```

This yields an exact decimal product.

However:

```java
BigDecimal ratio =
    BigDecimal.ONE.divide(
        new BigDecimal("3")
    );
```

throws `ArithmeticException` without an explicit rounding mode or `MathContext`, because `1/3` has a non-terminating decimal expansion.

### 33.1. Specify Rounding Explicitly

```java
BigDecimal ratio =
    BigDecimal.ONE.divide(
        new BigDecimal("3"),
        6,
        RoundingMode.HALF_EVEN
    );
```

Never rely on implicit database rounding as a substitute for explicit Java rounding policies without testing.

### 33.2. Currencies Have Different Decimal Scales

`NUMERIC(14,2)` fits many currencies, yet not all currencies, cryptoassets, FX rates, or quantities. Never hardcode two decimal places across every financial domain.

### 33.3. Test Calculations Before Storage

Separate:

1. Unit tests for `BigDecimal` arithmetic.
2. Normalization/validation tests.
3. DB storage/readback integration tests.
4. `SUM`/`AVG` reporting and type conversion tests.

---

## 34. `SUM`, `AVG`, and Return Types

JPQL aggregates:

```java
BigDecimal total = em.createQuery(
    """
    SELECT SUM(i.totalAmount)
    FROM Invoice i
    WHERE i.tenantId = :tenant
    """,
    BigDecimal.class
)
.setParameter("tenant", tenantId)
.getSingleResult();
```

On `BigDecimal` fields, aggregates preserve decimal numeric semantics, though tests should check:

- Zero matching rows → `SUM` can return `null`, not `0`.
- `AVG` rounding can differ from `SUM` behavior.
- Native SQL scalar return types can be `BigDecimal` or another mapped numeric type.
- Aggregate overflow limits depend on DB expression types.

### 34.1. Avoid `.doubleValue()` in Money Assertions

Converting `BigDecimal` to `double` in assertions can hide or introduce floating-point drift.

### 34.2. Test Aggregations With Independent Fixtures

For example, `10.10 + 20.20 = 30.30`; compare against `new BigDecimal("30.30")` using `compareTo`.

---

# Part VII — Time and Time Zones

## 35. Distinguishing Four `java.time` Types

| Java Type | Represents | Use Case |
| --- | --- | --- |
| `LocalDate` | Calendar date without timezone | Issue dates, birthdates, billing periods |
| `LocalTime` | Time of day without date/timezone | Local store opening hours |
| `LocalDateTime` | Date + time without offset/timezone | Local appointments paired with an explicit zone |
| `Instant` | Point on the UTC timeline | Event/audit `createdAt`, `paidAt` |
| `OffsetDateTime` | Date-time + UTC offset | Offset timestamps in APIs |
| `ZonedDateTime` | Date-time + `ZoneId` and rules | Local schedules subject to DST |

Each type carries distinct meaning. Being “convertible to a timestamp” does not make them interchangeable.

### 35.1. `LocalDate` Is Not an `Instant`

`2026-10-01` is a calendar date; it does not identify start or end instants on the UTC timeline without choosing a timezone.

### 35.2. `LocalDateTime` Contains No Timezone

```java
LocalDateTime.of(2026, 11, 1, 1, 30);
```

does not say where `01:30` occurs, nor which `01:30` (first or second) is meant on a DST fall-back overlap day.

### 35.3. `Instant` Represents an Unambiguous Point in Time

```java
Instant.parse("2026-11-01T06:30:00Z")
```

pinpoints an exact moment independent of the viewing machine's timezone.

---

## 36. Mapping SQL Types

In this lesson:

```java
@Column(name = "issue_date")
private LocalDate issueDate;
```

maps in PostgreSQL to:

```sql
issue_date DATE NOT NULL
```

And:

```java
@Column(name = "created_at")
private Instant createdAt;
```

maps to:

```sql
created_at TIMESTAMPTZ NOT NULL
```

### 36.1. `TIMESTAMP WITHOUT TIME ZONE` Differs From `TIMESTAMPTZ`

In PostgreSQL:

- `TIMESTAMP WITHOUT TIME ZONE`: stores local date/time fields without anchoring to an unambiguous instant.
- `TIMESTAMPTZ`: stores a point in time with timezone-aware conversion, normalized internally and formatted according to session timezone when displayed.

`TIMESTAMPTZ` **does not retain the original timezone name** such as `"America/New_York"`. If you only store `Instant` yet need the user's zone for local display, store/track `ZoneId` at the application/domain layer.

### 36.2. `OffsetDateTime` Does Not Always Round-Trip Its Original Offset

Both:

```text
2026-01-01T09:00:00+09:00
```

and:

```text
2026-01-01T00:00:00Z
```

represent the same instant. PostgreSQL `TIMESTAMPTZ` can return it in a different offset while representing the exact same instant.

Do not write assertions expecting the exact original offset string unless your schema explicitly contracts to store offsets.

### 36.3. Do Not Attach `@Temporal` to `java.time` Fields

`@Temporal` targets legacy `java.util.Date`/`Calendar` mappings in Jakarta Persistence, not standard `LocalDate`, `LocalDateTime`, or `Instant`.

---

## 37. Testing `LocalDate` Roundtrip

```java
@Test
void dateRoundtripPreservesCalendarDate() {
    Long customerId = createCustomer("Date Customer");

    LocalDate expected =
        LocalDate.of(2026, 2, 28);

    Long invoiceId = createInvoice(
        801L,
        "INV-" + UUID.randomUUID(),
        customerId,
        new BigDecimal("15.00"),
        expected,
        Instant.parse("2026-02-28T12:00:00Z")
    );

    LocalDate actual = readFresh(
        em -> em.find(Invoice.class, invoiceId)
                .getIssueDate()
    );

    assertEquals(expected, actual);
}
```

### 37.1. Testing Leap Days

Furthermore:

```java
LocalDate.of(2024, 2, 29);
```

is a valid date.

`LocalDate.of(2025, 2, 29)` throws Java `DateTimeException` before SQL runs, verifying Java input validation rather than a DB `DATE` constraint.

### 37.2. Never Convert `LocalDate` Through `Instant` Arbitrarily

If `issueDate` is strictly an invoice calendar date, converting it into midnight UTC as an `Instant` shifts it to the previous day for users in western time zones.

### 37.3. Date Boundaries Belong to the Domain Contract

Under whose timezone is the invoice date computed—system clock, merchant timezone, or user timezone? Tests must enforce that explicit policy instead of relying on the test runner's default JVM timezone.

---

## 38. Testing `Instant` Roundtrip With Appropriate Precision

Java `Instant` supports nanosecond precision. Many databases and JDBC mappings store timestamps at lower precision—PostgreSQL commonly uses microseconds.

Pick a test value with six fractional digits (microseconds):

```java
Instant expected =
    Instant.parse("2026-04-01T10:11:12.123456Z");
```

Integration test:

```java
@Test
void instantRoundtripPreservesMicrosecondValue() {
    Long customerId = createCustomer("Clock Customer");

    Instant expected =
        Instant.parse(
            "2026-04-01T10:11:12.123456Z"
        );

    Long invoiceId = createInvoice(
        901L,
        "INV-" + UUID.randomUUID(),
        customerId,
        new BigDecimal("25.00"),
        LocalDate.of(2026, 4, 1),
        expected
    );

    Instant actual = readFresh(
        em -> em.find(Invoice.class, invoiceId)
                .getCreatedAt()
    );

    assertEquals(expected, actual);
}
```

**This test depends on the configured PostgreSQL/provider/driver mapping**, not a blanket JPA guarantee that all databases retain microsecond precision. Adjust expectations if your mapping casts differently.

### 38.1. Testing Nanoseconds Beyond DB Precision

```java
Instant input =
    Instant.parse("2026-04-01T10:11:12.123456789Z");
```

Do not assume:

```java
assertEquals(input, loaded);
```

will pass on a database storing microseconds.

Define a clear contract:

- **Normalize** before writing (e.g., truncate to microseconds).
- **Round** per explicit policy.
- **Accept bounded precision tolerance** on readback.
- Or choose a storage representation capable of preserving full nanoseconds if required.

### 38.2. Truncation Is Not Rounding

```java
Instant normalized =
    input.truncatedTo(ChronoUnit.MICROS);
```

**truncates** sub-microsecond nanoseconds rather than rounding. The database or driver might apply rounding instead. Write tests matching your chosen policy rather than guessing.

### 38.3. Do Not Compare Formatted Strings to Assert Instants

Two timestamps formatted with different offsets or text can represent the same instant. Compare `Instant` objects or normalized epoch values.

---

## 39. Converting a Local Calendar Day Into an `Instant` Interval

Suppose a UI asks: “Find invoices created on `2026-11-01` in New York.”

Do not write:

```java
LocalDate day = LocalDate.of(2026, 11, 1);

Instant from =
    day.atStartOfDay(ZoneOffset.UTC)
       .toInstant();
```

when the business wants the **New York calendar day**, not UTC.

Correct version:

```java
LocalDate day =
    LocalDate.of(2026, 11, 1);

ZoneId zone =
    ZoneId.of("America/New_York");

Instant from =
    day.atStartOfDay(zone).toInstant();

Instant toExclusive =
    day.plusDays(1)
       .atStartOfDay(zone)
       .toInstant();
```

Then:

```java
List<Invoice> invoices = em.createQuery(
    """
    SELECT i
    FROM Invoice i
    WHERE i.tenantId = :tenant
      AND i.createdAt >= :fromTime
      AND i.createdAt < :toTime
    """,
    Invoice.class
)
.setParameter("tenant", tenantId)
.setParameter("fromTime", from)
.setParameter("toTime", toExclusive)
.getResultList();
```

### 39.1. Why Use `[from, to)`?

A half-open interval:

```text
from <= createdAt < to
```

eliminates guessing the “last instant of the day” across seconds, milliseconds, microseconds, or nanoseconds.

### 39.2. Do Not Mechanically Add 24 Hours

On DST transition days, midnight-to-midnight in a timezone spans **23 or 25 hours**, not always 24 hours.

Hence:

```java
day.plusDays(1).atStartOfDay(zone)
```

accurately captures the next local calendar day better than:

```java
from.plus(1, ChronoUnit.DAYS)
```

when targeting local calendar dates.

### 39.3. Testing Fall 2026 DST Transition

Under current timezone rules, New York ends Daylight Saving Time on `2026-11-01`. A test can assert that local day lasts 25 hours:

```java
LocalDate day =
    LocalDate.of(2026, 11, 1);

ZoneId ny =
    ZoneId.of("America/New_York");

Instant start =
    day.atStartOfDay(ny).toInstant();

Instant end =
    day.plusDays(1).atStartOfDay(ny)
       .toInstant();

assertEquals(
    Duration.ofHours(25),
    Duration.between(start, end)
);
```

This test relies on the JDK timezone database (tzdb) under active rules. For long-horizon schedules, account for future regulatory timezone updates.

---

## 40. DST Gaps and Overlaps

A local `LocalDateTime` can be:

- **Uniquely valid:** exactly one valid offset.
- **Nonexistent (gap):** clocks spring forward past an interval at DST start.
- **Ambiguous (overlap):** clocks fall back and repeat an hour at DST end.

New York 2026 examples:

```java
LocalDateTime gap =
    LocalDateTime.of(
        2026, 3, 8, 2, 30
    );
```

`02:30` falls inside the spring-forward gap.

Check:

```java
ZoneId zone =
    ZoneId.of("America/New_York");

List<ZoneOffset> offsets =
    zone.getRules().getValidOffsets(gap);

assertEquals(0, offsets.size());
```

An overlap hour:

```java
LocalDateTime overlap =
    LocalDateTime.of(
        2026, 11, 1, 1, 30
    );
```

```java
List<ZoneOffset> offsets =
    zone.getRules().getValidOffsets(overlap);

assertEquals(2, offsets.size());
```

### 40.1. Never Convert `LocalDateTime` to `Instant` Without an Explicit Policy

If an appointment is scheduled for `01:30` on an overlap day, decide whether to pick the earlier or later offset, or ask the user. An API's default resolver might pick one implicitly, yet business tests should never rely on silent defaults.

### 40.2. Store Timezone If Local Schedules Must Be Reconstructed

If you need to know the user booked an appointment in `America/New_York`, storing only `Instant` may fail to preserve original wall-clock intent if timezone rules change later. Store `ZoneId` plus local date/time when required by the domain.

### 40.3. Do Not Mistake DST Effects for ORM Bugs

If a read `LocalDateTime` shifts or repeats an hour, look at conversion policies, timezones, session/JVM configs, and DB column types before blaming Hibernate queries.

---

## 41. `OffsetDateTime` and How to Test It

Example:

```java
OffsetDateTime input =
    OffsetDateTime.parse(
        "2026-01-01T09:00:00+09:00"
    );

Instant expected =
    input.toInstant();
```

When stored in `TIMESTAMPTZ`, verify the **instant** on readback:

```java
assertEquals(
    expected,
    actualOffsetDateTime.toInstant()
);
```

Rather than always expecting:

```java
assertEquals(input, actualOffsetDateTime);
```

because the database or driver may normalize to a different offset.

### 41.1. An Offset Is Not a Timezone Region

`+09:00` is a fixed offset; it carries no historical or future DST rules like `Asia/Tokyo` or a DST-observing region.

### 41.2. JPA Providers/Versions Can Map `OffsetDateTime` Differently

Column type configuration, JDBC timezone settings, or provider extensions may be required. Run tests against the real stack and state clearly which components must be preserved.

---

## 42. Timezones of the JVM, JDBC Driver, and Database Session

A bug that surfaces only in production:

```text
Developer machine: UTC+07
CI container: UTC
Database session: UTC
Application server: America/New_York
```

Using `LocalDateTime` alongside a DB column carrying timezone conversions can shift timestamps across environments.

### 42.1. Never Mutate JVM Default Timezone in Parallel Tests

```java
TimeZone.setDefault(...)
```

alters global process state and corrupts concurrent tests running in the same JVM.

To test timezone matrices, prefer:

- Running test suites in separate JVM processes configured with distinct timezones.
- Passing explicit `ZoneId` values in conversion logic.
- Controlling database/session timezone configuration explicitly.
- Keeping test fixture data expressed as unambiguous instants.

### 42.2. Hibernate JDBC Timezone Configuration Is Provider-Specific

Some Hibernate setups configure:

```properties
hibernate.jdbc.time_zone=UTC
```

Exact effects depend on Hibernate version, JDBC types, and driver. Do not treat it as a universal silver bullet for all `java.time` mappings or part of standard Jakarta Persistence.

### 42.3. `TIMESTAMPTZ` and Session Display Timezone

PostgreSQL formats the same instant as different strings depending on the session timezone. Differing native SQL text formatting does not mean the persisted instant changed.

Compare using `Instant`/epoch values or normalized Java temporal types.

---

## 43. Testing Time Ranges and Boundary Values

Consider interval:

```text
[2026-06-01T00:00:00Z,
 2026-06-02T00:00:00Z)
```

Create fixtures:

1. An invoice one microsecond before `from`.
2. An invoice at exact `from`.
3. An invoice inside the interval.
4. An invoice at exact `toExclusive`.
5. An invoice after `toExclusive`.

Expectations:

- Exact `from` → included.
- Mid-interval → included.
- Exact `toExclusive` → excluded.
- Before `from` → excluded.
- After `toExclusive` → excluded.

### 43.1. Avoid `BETWEEN` When You Want a Half-Open Interval

JPQL `BETWEEN` is normally inclusive at both ends. For audit or event windows, `>= from` and `< to` prevent overlapping pagination or batch windows.

### 43.2. Bind Parameters With Proper Types

```java
.setParameter("fromTime", from)
.setParameter("toTime", toExclusive)
```

Ensure `Instant` parameters map cleanly through your provider and driver. Never concatenate ISO date strings into native SQL.

### 43.3. Check Precision at Boundaries

If the DB stores microseconds, an input ending in `...123456789` may round or truncate across the boundary edge. Normalize consistently prior to both writing and querying per contract.

---

## 44. Testing NULL Temporal Values

`paidAt` is nullable. Verify:

1. Newly created Invoice has `paidAt == null` after commit.
2. JPQL `IS NULL` finds it.
3. After `issue()` and `markPaid(Instant)`, committing and reading back shows `paidAt` non-null.
4. JPQL `IS NOT NULL` finds it.
5. Domain validation rejects `markPaid(null)`.
6. If a DB `CHECK` requires `PAID` status to have non-null `paid_at`, test that via native SQL.

### 44.1. `NULL` Does Not Equal `Instant.EPOCH`

Never store:

```java
Instant.EPOCH
```

as a stand-in for “unpaid” when the schema permits `NULL`. Epoch is a real timestamp that corrupts reports and range queries.

### 44.2. Optional Fields Linked to State Transitions

Paying an invoice may update both `paidAt` and `status` atomically within one transaction, guarded by domain and DB invariants. Assert persisted state after commit rather than merely calling setters in memory.

---

# Part VIII — Transactions, Spring, and State Verification

## 45. `flush()` Is Not `commit()`

Example:

```java
em.getTransaction().begin();

Invoice invoice = ...;
em.persist(invoice);
em.flush();

// Columns/constraints may be checked here.
// Yet the transaction has not committed.

em.getTransaction().rollback();
```

After rollback, the invoice row is not committed data.

### 45.1. Java Object State Is Not Automatically Undone

Even after DB rollback, the Java entity may still carry a generated ID or assigned field values.

Never use `invoice.getId() != null` after rollback as proof the row exists in the database.

### 45.2. Some Constraints Can Be Deferred

PostgreSQL supports `DEFERRABLE` constraints in specific cases. With a deferred constraint, `flush()` succeeds and failure surfaces only at `commit()`.

Wrap the entire transaction boundary in tests so deferred failures aren't missed.

---

## 46. Spring `@DataJpaTest` Normally Rolls Back on Completion

Example:

```java
@DataJpaTest
class InvoiceRepositoryTest {

    @Autowired
    TestEntityManager em;

    @Test
    void savesInvoice() {
        // Fixtures creating parent, invoice ...
        em.persistAndFlush(invoice);

        assertNotNull(invoice.getId());
    }
}
```

This test usefully checks ORM mapping inside one transaction, yet **does not prove data committed by default** because the test transaction rolls back afterward.

### 46.1. When Real Commits Are Required

One approach is disabling the outer test transaction for that test, executing and committing via a service or `TransactionTemplate`, and verifying in a fresh transaction/context.

Structural example:

```java
@Test
@Transactional(
    propagation = Propagation.NOT_SUPPORTED
)
void checksCommittedState() {
    Long id = transactionTemplate.execute(status -> {
        // create, persist and return ID
    });

    InvoiceDto actual =
        transactionTemplate.execute(status -> {
            // Load and map in another transaction
        });

    // Assert committed values.
}
```

This is a skeleton: `InvoiceDto` and `transactionTemplate` must be wired in the test project. Note that if `TransactionTemplate` uses `REQUIRED` propagation inside another active outer transaction, boundaries will not split as intended.

### 46.2. `saveAndFlush` Does Not Guarantee Commit

`saveAndFlush()` flushes pending changes without completing an outer transaction. Know which transaction your service/repository participates in.

### 46.3. Test DB Constraints Under the Real Runtime Stack

Spring may translate Hibernate constraint violations into `DataIntegrityViolationException`. A test expecting `jakarta.persistence.PersistenceException` in plain JPA will not necessarily see the same exception class through a Spring Data repository.

Classify appropriately by layer and cause chain.

---

## 47. One Concept, Two Assertion Levels

**Application level:**

```java
assertThrows(
    IllegalArgumentException.class,
    () -> requireExactCents(
        new BigDecimal("1.235")
    )
);
```

**Database level:**

```java
assertTrue(
    hasSqlState(
        databaseError,
        "23514"
    )
);
```

A pre-persistence validation error does not prove DB CHECK exists; likewise, a DB CHECK failure does not prove the API returns the expected field validation message.

### 47.1. Split Test Cases by Failure Source

To keep failures easy to diagnose, aim each test at a single contract:

- Bean Validation.
- DB constraint.
- Numeric normalization.
- Temporal mapping.
- Query boundary.
- Transaction rollback.

Avoid cramming everything into one long test that only checks a final row count.

### 47.2. Avoid Cross-Conflict Collisions in Fixtures

If a decimal-overflow test also reuses an existing invoice number, it may fail due to `UNIQUE` instead of numeric scale. Keep test fixtures isolated to the error source under test.

---

# Part IX — Common Misconceptions

## 48. “Having `@NotNull` Means the Database Definitely Has `NOT NULL`”

False. Bean Validation and JPA schema metadata do not verify production migrations. Test the DB directly with native SQL.

## 49. “`@Column(nullable=false)` Makes the Constructor Throw Immediately”

No. JPA annotations are metadata; immediate constructor or domain enforcement must be implemented explicitly in Java.

## 50. “`BigDecimal` Always Persists Every Digit Intact”

No. DB numeric columns have finite precision and scale; the provider/DB may round or overflow according to column rules.

## 51. “`NUMERIC(14,2)` Rejects Every Number With Three Decimal Places”

Not true on standard PostgreSQL: it can round. Test business scale rules and DB behavior separately.

## 52. “`BigDecimal.equals` Works for Every Monetary Assertion”

`BigDecimal.equals` depends on scale; `compareTo` checks numerical equality. Pick the assertion matching your contract.

## 53. “`new BigDecimal(0.1)` Is Always Decimal-Exact”

False. The `double` constructor captures binary floating-point approximation. Use `String` or `BigDecimal.valueOf` as appropriate.

## 54. “`NULL` and Empty String Are the Same”

Not by default. PostgreSQL distinguishes them; some DBs like Oracle treat empty strings specially relative to NULL. Test on the target DB.

## 55. “`WHERE x = NULL` Finds Null Rows”

False. Use `IS NULL`; binding null to `= :param` does not portably become `IS NULL`.

## 56. “`UNIQUE` Always Means At Most One `NULL`”

Not a portable rule. Default PostgreSQL unique indexes permit multiple NULLs; `NULLS NOT DISTINCT` is an opt-in option on supporting versions.

## 57. “A Valid FK Means Any User May Link Any Parent”

False. Foreign keys verify row existence, not tenant ownership or authorization.

## 58. “`@Enumerated(STRING)` Automatically Updates DB `CHECK` Constraints”

False. Migrations must keep enum constants and DB CHECK values synchronized.

## 59. “`LocalDate` and `Instant` Are Two Ways to Store the Same Thing”

False. `LocalDate` is a calendar date; `Instant` is a UTC timeline point.

## 60. “`TIMESTAMPTZ` Preserves the Zone Name”

No. PostgreSQL `TIMESTAMPTZ` does not store a `ZoneId` like `America/New_York`; persist timezone context explicitly when the domain needs it.

## 61. “`OffsetDateTime` Must Return the Exact Original Offset”

Not always; the DB may preserve the instant while returning a different offset.

## 62. “Every Calendar Day Is 24 Hours Long”

False in timezones with DST transitions. Compute start-of-day for the day and next day using the same `ZoneId`.

## 63. “`Instant` Always Keeps All Nanoseconds Across DB Roundtrip”

Not guaranteed on columns with lower precision. Test and normalize explicitly.

## 64. “Calling `TimeZone.setDefault` in Parallel Tests Is Harmless”

False. `TimeZone.setDefault()` mutates global JVM state and causes races across parallel tests.

## 65. “`persistAndFlush` Means the Test Committed”

False inside a Spring transactional test; flushing differs from committing.

## 66. “Asserting Any `RuntimeException` Proves the Right Constraint Fired”

No. Verify `SQLSTATE`/constraint name and post-rollback DB state.

---

# Part X — Exercises and Solutions

## 67. Practice Scenarios

### Exercise 1. Null Customer Name Rejected by Constructor

**Solution:** That exercises domain validation, not DB `NOT NULL`. Use native SQL in an integration test and assert PostgreSQL SQLSTATE `23502`.

### Exercise 2. Duplicate Invoice Number Within One Tenant

**Solution:** Composite DB `UNIQUE` must reject it; assert SQLSTATE `23505`/constraint name and verify strictly one committed row.

### Exercise 3. Same Invoice Number Across Two Tenants

**Solution:** Should be permitted when the unique key is `(tenant_id, invoice_number)`. Write a positive test to catch overly narrow unique indexes lacking `tenant_id`.

### Exercise 4. Invoice Referencing a Missing Customer

**Solution:** DB FK must reject it, typically PostgreSQL SQLSTATE `23503`. `getReference` may fail early in the provider; use native SQL update to isolate the DB constraint.

### Exercise 5. Negative Total Amount

**Solution:** Both Bean Validation/domain checks and DB `CHECK` should guard against it. A native SQL DB test yields PostgreSQL SQLSTATE `23514`.

### Exercise 6. Java Enum Adds `REFUNDED` While DB `CHECK` Is Unchanged

**Solution:** Migration mismatch. Test enum/constraint alignment and rolling-upgrade compatibility.

### Exercise 7. Empty String Under `NOT NULL`

**Solution:** `NOT NULL` does not forbid `""`; enforce `@NotBlank`, a domain rule, or a matching DB `CHECK`.

### Exercise 8. `WHERE paidAt = NULL`

**Solution:** Broken SQL NULL logic. Use `IS NULL`.

### Exercise 9. Query Parameter `:paidAt` Bound to Null

**Solution:** `i.paidAt = :paidAt` is not portable for matching NULL. Build an explicit `IS NULL` predicate per contract.

### Exercise 10. Nullable Unique External Reference

**Solution:** PostgreSQL defaults allow multiple NULLs while rejecting duplicate non-nulls within the same tenant. Test against your exact schema and DB version.

### Exercise 11. `COUNT(paid_at)` Is Less Than `COUNT(*)`

**Solution:** `COUNT(column)` skips NULLs; `COUNT(*)` counts all rows. JPA did not lose data.

### Exercise 12. `new BigDecimal("1.0").equals(new BigDecimal("1.00"))`

**Solution:** `false` because scales differ. `compareTo` returns `0`; choose the assertion matching your contract.

### Exercise 13. Input `1.235` Written to `NUMERIC(14,2)`

**Solution:** The DB may round it. If domain rules forbid rounding, reject beforehand with `RoundingMode.UNNECESSARY` or an equivalent check.

### Exercise 14. Input `12.340`

**Solution:** Normalizes losslessly to `12.34` via `setScale(2, UNNECESSARY)`; if raw input scale `> 2` is forbidden, define and test that rule explicitly.

### Exercise 15. Input `1000000000000.00`

**Solution:** Exceeds the 12 integer digits of `NUMERIC(14,2)`; PostgreSQL returns SQLSTATE `22003`.

### Exercise 16. Money Computed With `double`

**Solution:** Suffers binary floating-point error. Construct `BigDecimal` from decimal strings and test arithmetic plus DB roundtrips.

### Exercise 17. `BigDecimal` Division `1/3`

**Solution:** Specify scale, `MathContext`, and rounding policy; otherwise `ArithmeticException` occurs.

### Exercise 18. `SUM` Over Zero Rows

**Solution:** Returns `NULL` rather than zero. Test query and DTO handling per DB/JPA semantics.

### Exercise 19. `LocalDate.of(2025, 2, 29)`

**Solution:** Throws Java `DateTimeException` before reaching the DB. To test invalid DB `DATE` handling, use a SQL-level path and classify the error properly.

### Exercise 20. Issue Date Shifted by One Day at `UTC-8`

**Solution:** Likely converted `LocalDate` through midnight UTC `Instant`. Keep `DATE`/`LocalDate` for calendar dates and specify timezones explicitly where needed.

### Exercise 21. `Instant` With 9 Nanosecond Digits

**Solution:** PostgreSQL timestamps generally have microsecond precision; normalize and compare per contract instead of assuming full nanosecond roundtrip.

### Exercise 22. `OffsetDateTime` Read Back as `+00:00` Instead of `+09:00`

**Solution:** Still represents the same instant. Compare `.toInstant()`, and store offset/`ZoneId` separately if the domain requires preserving original offset.

### Exercise 23. New York on `2026-11-01`

**Solution:** That local day is 25 hours long due to DST fall-back. Use `day.atStartOfDay(zone)` and the next day rather than adding 24 hours.

### Exercise 24. `LocalDateTime` `02:30` During Spring-Forward

**Solution:** May not exist. Inspect valid offsets and define gap-handling policy.

### Exercise 25. `LocalDateTime` `01:30` During Fall-Back

**Solution:** Ambiguous with two valid offsets. Pick earlier/later offset per business policy or require user disambiguation.

### Exercise 26. `BETWEEN` Query Including Upper Endpoint

**Solution:** Use half-open `[from, to)` intervals (`>= :from` and `< :to`) to keep time windows non-overlapping.

### Exercise 27. `TimeZone.setDefault` in Parallel Tests

**Solution:** Mutates global state and causes test races. Use isolated JVM processes or explicit `ZoneId` parameters.

### Exercise 28. JPA Entity Looks Right Immediately After `flush`

**Solution:** Does not prove commit or durable DB state; read in a fresh EM after commit.

### Exercise 29. `@DataJpaTest` Passes While Production Commit Fails

**Solution:** Test method rolls back by default; test actual commit boundaries against migrated real DB schemas.

### Exercise 30. `assertThrows(RuntimeException.class)` on Duplicate Invoice

**Solution:** Insufficient. Check PostgreSQL SQLSTATE `23505` and committed row count to rule out false positives.

### Exercise 31. Valid FK Pointing Across Tenants

**Solution:** FK verifies existence only, not authorization. Add tenant-aware policies/constraints and test them.

### Exercise 32. Null DTO Amount Converted to `BigDecimal.ZERO`

**Solution:** Masks missing input. Keep missing/null distinct from explicit `0`, and test API mapping separately from JPA.

### Exercise 33. DB Session Timezone Differs From JVM

**Solution:** Test temporal mapping, SQL column type choices, and instant conversion—not just formatted timestamp strings.

### Exercise 34. `@Column(precision,scale)` in Java While Production Column Is `FLOAT`

**Solution:** Migration/schema drift causing precision loss. Verify column types and decimal roundtrips against real PostgreSQL.

### Exercise 35. Constraint Test Fails to Commit Fixtures First

**Solution:** Masked by L1 cache or outer transaction. Create and commit fixtures in an isolated transaction, run the error test, and verify in a fresh context.

---

## 68. Comprehensive Test Completion Checklist

### Constraints

1. Are DB `NOT NULL` constraints tested via a SQL path not intercepted by Java validation?
2. Is Bean Validation tested independently?
3. Are `UNIQUE` constraints tested both within the same tenant and across tenants?
4. Are foreign keys tested against genuinely nonexistent parent rows?
5. Are `CHECK` constraints tested for amount and status?
6. Are constraint names / `SQLSTATE` codes checked specifically?
7. Is rolled-back state verified from a fresh context?
8. Are real migrations executed instead of ORM auto-DDL?
9. Are constraints that may be deferred until commit tested across commit?
10. Are native SQL or bulk write paths tested if the system uses them?

### NULLs

11. Are `NULL`, empty string, whitespace, and zero clearly distinguished?
12. Is nullable field persistence roundtrip tested?
13. Are JPQL `IS NULL` and `IS NOT NULL` tested?
14. Are `COUNT(column)` vs. `COUNT(*)` semantics understood?
15. Are nullable unique semantics tested on the target DB?
16. Are arbitrary sentinel dates/numbers avoided in place of NULL?
17. Are cross-field invariants (e.g., `status` and `paidAt`) protected?

### Decimals

18. Is `BigDecimal` used instead of `double` for money?
19. Are decimals parsed cleanly without binary floating-point approximation?
20. Are precision and scale upper bounds tested?
21. Is rounding policy controlled explicitly?
22. Are both values needing rounding and values with only trailing zeros tested?
23. Are `@Digits` and DB `NUMERIC` semantics distinguished?
24. Is numeric roundtrip verified from a fresh context?
25. Do assertions use `compareTo` vs. `equals` according to contract?
26. Are arithmetic and aggregate return types tested?

### Temporal Types

27. Are `LocalDate`, `Instant`, `LocalDateTime`, and `OffsetDateTime` chosen accurately?
28. Are `DATE` roundtrips and leap days tested?
29. Is DB timestamp precision tested?
30. Are timezone and offset conversions tested appropriately?
31. Are DST gaps and overlaps tested if business logic uses DST timezones?
32. Are half-open ranges `[from, to)` used for time-window queries?
33. Are `from`/`to` boundary edge values tested?
34. Are ambient machine default timezones avoided?
35. Is `ZoneId` persisted if local wall-clock schedules must be reconstructed?
36. Are global `TimeZone` mutations avoided in parallel tests?

### Transactions and Environment

37. Are fixtures committed before verification starts?
38. Is readback performed via a fresh `EntityManager`?
39. Are EMs closed and failed transactions rolled back cleanly?
40. Are tests executed against a real JDBC driver and provider?
41. Are `flush()` and `commit()` distinguished clearly?
42. For Spring tests, is default outer transaction rollback accounted for?
43. Are provider-specific assertions separated from portable JPA contracts?
44. Are duplicate fixture collisions avoided to prevent false positives?
45. Do error logs capture enough context without exposing sensitive payloads?

---

## 69. Decision Flow When Writing an Integration Test

```text
               Start with an invariant
                          |
                          v
                 Which layer owns it?
                 /        |        \
                /         |         \
               v          v          v
         Domain/Bean   JPA type   Database
          Validation    Mapping   constraint
               |          |          |
               v          v          v
         Unit/validator Persist   Native SQL test
              test      & load    on real DB
               |          |          |
               +----------+----------+
                          |
                          v
              Cover full transaction phase
                 persist/flush/commit
                          |
                          v
                  Commit or rollback
                          |
                          v
              NEW EntityManager/connection
                          |
                          v
              Assert persisted values/rows
                          |
                          v
                Check edge boundaries:
                NULL, decimals, time
```

Every assertion must clarify **what it actually proves**. A Java constructor rejecting null proves a domain guard, not SQL `NOT NULL`. A Hibernate query returning a modified object in the same context does not prove commit. And a numeric value changing across a roundtrip may reflect **rounding policy** rather than an ORM defect.

---

## 70. Conclusion

Testing **constraints, NULLs, decimals, and temporal types** is essential to ensure the Java/JPA model and relational storage share the exact same meaning.

Key principles to remember:

1. **Bean Validation, domain validation, JPA metadata, and database constraints are distinct layers.** Test each layer separately.
2. **Test `UNIQUE` at its true scope**—such as `(tenant_id, invoice_number)`—and remember nullable uniqueness behaves differently across databases.
3. **`NOT NULL` does not forbid empty strings**; `IS NULL` is not `= NULL`.
4. **`FOREIGN KEY` validates row existence**, not tenant ownership or authorization.
5. **`CHECK` enforces invariants inside the database**, especially guarding against native SQL and external writers.
6. **`BigDecimal` is the right choice for exact decimals**, yet DB `NUMERIC(p,s)` has finite bounds and can round.
7. **Apply explicit rounding policies before writing**, rather than assuming the database rounds as desired.
8. **Compare `BigDecimal` with `compareTo` for numerical equality**; assert `equals`/`scale` only when exact representation is part of the contract.
9. **`LocalDate` is a calendar date, `Instant` is a point in time**, and `LocalDateTime` requires timezone context to become an instant.
10. **`TIMESTAMPTZ` does not preserve `ZoneId` names**; returned offsets may shift while still representing the exact same instant.
11. **Sub-microsecond nanoseconds are not preserved by every database**; define clear precision and normalization contracts.
12. **DST-aware local days can span 23 or 25 hours**; compute boundaries from start-of-day of the day and the following day.
13. **Use half-open `[from, to)` ranges for time queries** to avoid overlapping boundary rows.
14. **`flush` is not `commit`**; tests verifying durable state must commit and read back with a fresh `EntityManager`.
15. **Spring `@DataJpaTest` rolls back by default**; manage explicit transaction boundaries when verifying committed outcomes.
16. **Test against your target DB, schema, and provider**, rather than treating H2 or ORM-generated DDL as full proof for production.
17. **Never assert a bare `RuntimeException`**; inspect `SQLSTATE`/constraint names and post-rollback database state.
18. **Include positive, negative, boundary, and roundtrip cases** for every critical data type.

**Trustworthy data is not merely data that “saves without error”—it is data that continues to satisfy every invariant and retain exact meaning after passing through validation, JPA, JDBC, the database, commit, and an independent readback.**
