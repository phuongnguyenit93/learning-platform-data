# Classifying Query, Mapping, Constraint, and Transaction Errors in JPA

In an application using **Jakarta Persistence (JPA)**, a simple operation like `repository.save(entity)` or `entityManager.createQuery(...)` can fail for many completely different reasons. The same symptom of "unable to save data" can stem from:

- **Queries**: JPQL written with wrong entity/field names, missing parameters, mismatched result type, no result, or query timeout.
- **Mapping**: wrong `@Id`, `mappedBy` pointing to the wrong property, entity not belonging to the persistence unit, column name differing from schema, unsuitable enum/converter.
- **Data constraints**: database rejecting `UNIQUE`, `NOT NULL`, `FOREIGN KEY`, `CHECK`, or Bean Validation rejecting input values.
- **Transactions and concurrency**: missing transaction, rollback-only transaction, optimistic version conflict, lock timeout, deadlock, serialization failure, or commit-time failure.
- **Infrastructure**: lost connection, unavailable database, wrong credentials, exhausted connection pool, unmigrated schema.

If you misclassify an error, your "recovery" approach can make the problem worse. Retrying a `UNIQUE` violation will not fix a duplicate key; catching and swallowing an error inside a rollback-only transaction can lead to `UnexpectedRollbackException`; and retrying an entire payment business flow without idempotency can produce duplicate side effects.

This article belongs to the **Data Persistence Relational Access ORM JPA** topic, chapter **Errors and Recovery**, with the direct topic **"Classifying Query, Mapping, Constraint, and Transaction Errors"**.

Learning objectives after this article:

1. Identify the layer where an error originates from symptoms and the exception chain.
2. Distinguish programming/schema errors from business data errors or transient failures.
3. Determine when to fix code/migrations, when to return an error to the client, when to roll back, and when retrying is possible.
4. Understand why exceptions can surface at `persist`, `flush`, query, or `commit`.
5. Correctly read JPA, Bean Validation, Hibernate, JDBC, and Spring exception groups.
6. Design logging, HTTP error mapping, transaction boundaries, and verifiable integration tests.

**Core principle:** *Read **the root cause and transaction boundary**, not just the outermost exception name. Never retry an error before verifying that it is truly transient and that the retry operation is safe.*

---

## 1. Map of Error-Originating Layers

A request may pass through:

```text
HTTP Controller / Message Consumer
             |
             v
Application Service
             |
             v
Spring Data Repository / EntityManager
             |
             v
JPA Provider (Hibernate, EclipseLink, ...)
             |
             v
JDBC Driver / Connection Pool
             |
             v
Database Engine
```

An exception can be **wrapped multiple times** as it propagates upward:

```text
Database SQLSTATE 23505
       |
       v
java.sql.SQLException
       |
       v
org.hibernate.exception.ConstraintViolationException
       |
       v
jakarta.persistence.PersistenceException
       |
       v
org.springframework.dao.DataIntegrityViolationException
       |
       v
HTTP exception handler
```

The chain above is only **one possibility**, not an immutable structure. With a different driver/provider, the wrappers and where the exception originates may differ.

### 1.1. Do Not Look Only at the Outermost Message

For example:

```text
TransactionSystemException: Could not commit JPA transaction
Caused by: RollbackException
Caused by: PersistenceException
Caused by: ConstraintViolationException
Caused by: SQLException: duplicate key
```

The outermost message says **commit failed**. The root cause is actually a **UNIQUE violation**. A system that classifies solely by `TransactionSystemException` will miss the business conflict.

Similarly, two different `PersistenceException` instances can require opposite actions:

- Invalid JPQL syntax → fix the code, do not retry.
- Temporary database connection loss → may retry a new transaction if the operation is idempotent and policy permits.

### 1.2. Do Not Equate "Exception Type" with "Handling Action"

An `SQLTransientException` or a class `40` error may be a transient signal; you still must verify **whether the transaction can be safely retried**. A `DataIntegrityViolationException`, on the other hand, could be `UNIQUE`, `FK`, or `CHECK` and require different business errors.

---

## 2. Overview Classification Matrix

| Error group | Examples | Typical timing | Retriable as-is | Primary handling direction |
| --- | --- | --- | --- | --- |
| Wrong JPQL entity/property name | `UnknownEntity`, `SemanticException` | Query creation/compilation, execution | **No** | Fix JPQL/mapping |
| Missing/wrong parameter | `IllegalArgumentException`, provider query exception | `setParameter`, execution | No | Fix binding and type |
| No single result | `NoResultException` | `getSingleResult()` | Not by default | Handle not-found contract |
| Multiple results | `NonUniqueResultException` | `getSingleResult()` | Not by default | Fix cardinality/query/invariant |
| Query timeout | `QueryTimeoutException` | Query execution | Conditional | Optimize query/bound retries |
| Wrong entity mapping | Mapping/bootstrap exception | EntityManagerFactory startup | No | Fix annotations/schema |
| Missing table/column | SQLSTATE `42P01`, `42703` (PostgreSQL) | SQL execution | Not until schema fixed | Migration/schema config |
| Bean Validation | `jakarta.validation.ConstraintViolationException` | Validation/persist/flush | No with old data | Fix input/domain state |
| UNIQUE violation | SQLSTATE `23505` (PostgreSQL) | INSERT/UPDATE/flush/commit | No with same key | Business conflict/409 |
| FK violation | SQLSTATE `23503` (PostgreSQL) | INSERT/DELETE/flush/commit | Not by default | Check reference/order |
| NOT NULL violation | SQLSTATE `23502` (PostgreSQL) | INSERT/UPDATE | No | Fix input/mapping |
| CHECK violation | SQLSTATE `23514` (PostgreSQL) | INSERT/UPDATE | No with old value | Fix business logic/validation |
| Optimistic lock conflict | `OptimisticLockException` | Flush/commit | **Conditional** | Rollback, reload, reconcile |
| Pessimistic lock failure | `PessimisticLockException` | Lock/query | Conditional | Rollback, bounded retry |
| Lock timeout | `LockTimeoutException` | Lock/query | Conditional | Policy-based retry, reduce contention |
| Deadlock/serialization | SQLSTATE `40P01`/`40001` (PostgreSQL) | DML/commit | Often conditional | Retry **entire new transaction** |
| Missing transaction | `TransactionRequiredException` | Flush/write/lock | No | Fix transaction boundary |
| Transaction rollback-only | `RollbackException`, `UnexpectedRollbackException` | Commit | No blind retry | Trace back to the first error |
| Connection loss | SQLSTATE class `08` | Query/commit | Very cautious | Health, idempotency, retry policy |

**The SQLSTATE codes in the table use PostgreSQL examples**, not error codes that apply identically to every database engine.

---

## 3. Running Example Model

The examples use Java 17+, `jakarta.persistence`, and Spring Data JPA/Spring Transaction where annotated accordingly.

### 3.1. Order Status

```java
package com.example.orders.domain;

public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    CANCELLED
}
```

### 3.2. Customer Entity

```java
package com.example.orders.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import jakarta.persistence.Version;

@Entity
@Table(
    name = "customers",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_customers_tenant_email",
        columnNames = {"tenant_id", "normalized_email"}
    )
)
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "normalized_email", nullable = false)
    private String normalizedEmail;

    @Column(nullable = false)
    private String displayName;

    @Version
    private Long version;

    protected Customer() {
    }

    public Customer(
            Long tenantId,
            String normalizedEmail,
            String displayName) {
        this.tenantId = tenantId;
        this.normalizedEmail = normalizedEmail;
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public String getNormalizedEmail() {
        return normalizedEmail;
    }
}
```

### 3.3. PurchaseOrder Entity

```java
package com.example.orders.domain;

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
import jakarta.persistence.Version;

@Entity
@Table(
    name = "purchase_orders",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_orders_tenant_code",
        columnNames = {"tenant_id", "order_code"}
    )
)
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "order_code", nullable = false)
    private String orderCode;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Version
    private Long version;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(
            Long tenantId,
            String orderCode,
            Customer customer) {
        this.tenantId = tenantId;
        this.orderCode = orderCode;
        this.customer = customer;
        this.status = OrderStatus.DRAFT;
    }

    public Long getId() {
        return id;
    }

    public String getOrderCode() {
        return orderCode;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public Long getVersion() {
        return version;
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only draft orders can be confirmed"
            );
        }
        status = OrderStatus.CONFIRMED;
    }
}
```

In multi-tenant production systems, `tenantId` must be controlled via the security context, and associations may need to enforce same-tenant consistency. This example focuses on exception classification and **does not replace a complete authorization/tenant-isolation system**.

### 3.4. Illustrative Database Schema

PostgreSQL:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    normalized_email VARCHAR(255) NOT NULL,
    display_name VARCHAR(255) NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT uk_customers_tenant_email
        UNIQUE (tenant_id, normalized_email)
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    order_code VARCHAR(255) NOT NULL,
    customer_id BIGINT NOT NULL,
    status VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT uk_orders_tenant_code
        UNIQUE (tenant_id, order_code),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(id),
    CONSTRAINT ck_orders_status
        CHECK (status IN ('DRAFT', 'CONFIRMED', 'CANCELLED'))
);
```

Actual schemas should be managed via migrations and match the mapping/provider/dialect. Adding an annotation to a Java class does not by itself prove the constraint exists in the running database.

---

# Part I — Query Errors

## 4. JPQL Syntax and Semantic Errors

JPQL uses **entity names and Java mapped attributes**, not SQL table/column names by default.

Suppose the entity is `PurchaseOrder`:

**Wrong:**

```java
em.createQuery(
    """
    SELECT o
    FROM purchase_orders o
    WHERE o.order_code = :code
    """,
    PurchaseOrder.class
);
```

These are SQL table/column names, not JPQL entity/property names.

**Right:**

```java
em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.orderCode = :code
    """,
    PurchaseOrder.class
)
.setParameter("code", "PO-100")
.getResultList();
```

### 4.1. Common JPQL Errors

| Error | Example | Cause |
| --- | --- | --- |
| Wrong entity name | `FROM purchase_orders` | JPQL looks up the entity name |
| Wrong property | `o.order_code` | Mapped attribute is `orderCode` |
| Wrong path | `o.customer_email` | Needs navigation through the relationship |
| Wrong alias | `WHERE x.id=...` when only alias `o` exists | Alias does not exist |
| Unsupported function/expression | SQL dialect function used directly without support | JPQL is not identical to native SQL |
| Wrong constructor expression | DTO lacks matching constructor | Invalid projection mapping |
| Wrong aggregate result | Returns `Long` but declared as `Integer` | Type mismatch |

A query may be parsed immediately when `createQuery` is called, or fail only at execution time depending on the provider and query type.

### 4.2. A Syntactically Valid JPQL Query Can Still Fail Schema Checks at Runtime

JPQL:

```java
SELECT o FROM PurchaseOrder o
```

may parse successfully, yet when the SQL is sent to the database, the error could be:

```text
relation "purchase_orders" does not exist
column "customer_id" does not exist
permission denied for table ...
```

That is a **schema/configuration/permission error**, not a JPQL syntax error.

### 4.3. Choosing JPQL vs. Native SQL for the Right Purpose

JPQL:

```java
em.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.orderCode = :code",
    PurchaseOrder.class
);
```

Native SQL:

```java
em.createNativeQuery(
    "SELECT * FROM purchase_orders WHERE order_code = :code",
    PurchaseOrder.class
);
```

You must distinguish mapping/result types and parameter conventions; SQL table/column names are not JPQL entity attribute names.

---

## 5. Wrong Parameter Name, Type, and Binding

Example JPQL with named parameter `:code`:

```java
TypedQuery<PurchaseOrder> query = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.orderCode = :code
    """,
    PurchaseOrder.class
);
```

**Wrong name:**

```java
query.setParameter("orderCode", "PO-100");
```

The parameter is declared as `code`, not `orderCode`. JPA/the provider may throw `IllegalArgumentException` during binding.

**Right:**

```java
query.setParameter("code", "PO-100");
```

### 5.1. Missing Parameters May Fail at Execution

```java
query.getResultList(); // :code not bound yet.
```

The provider may report an unbound named parameter. Do not catch this and treat it as "data not found" by default.

### 5.2. Type Mismatch

If the entity has `OrderStatus status`:

```java
SELECT o FROM PurchaseOrder o WHERE o.status = :status
```

then bind the enum:

```java
query.setParameter("status", OrderStatus.CONFIRMED);
```

Do not manually convert the enum to a string as if targeting an SQL column in JPQL when the provider expects the Java enum type.

### 5.3. Do Not Concatenate User Input into JPQL

Wrong:

```java
String jpql =
    "SELECT o FROM PurchaseOrder o WHERE o.orderCode = '"
    + input + "'";
```

This creates injection risk, escaping bugs, and query-plan fragmentation. Use parameter binding to separate input from query structure.

### 5.4. Query Parameter Errors Generally Should Not Be Retried

A wrong parameter name or type is an **application bug**. Retrying the same request with the same code/input will usually repeat the error. Fix the query/binding and add tests.

---

## 6. NoResultException and NonUniqueResultException

With JPA `getSingleResult()`:

```java
PurchaseOrder order = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.orderCode = :code
    """,
    PurchaseOrder.class
)
.setParameter("code", "UNKNOWN")
.getSingleResult();
```

If there is no row, the API may throw:

```java
jakarta.persistence.NoResultException
```

If more than one result is returned when `getSingleResult()` requires uniqueness, the API may throw:

```java
jakarta.persistence.NonUniqueResultException
```

These are **cardinality errors against the query contract**, not necessarily infrastructure errors.

### 6.1. No Result Is Not Always a 500

For GET `/orders/{id}`, a missing entity usually maps to HTTP `404 Not Found`. For a statistical lookup, zero rows might translate to `Optional.empty()` or an empty list.

### 6.2. `getResultList()` Is Often Simpler When Zero Rows Are Acceptable

```java
List<PurchaseOrder> rows = em.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.orderCode = :code",
    PurchaseOrder.class
)
.setParameter("code", code)
.setMaxResults(2)
.getResultList();

if (rows.isEmpty()) {
    // Not found.
}

if (rows.size() > 1) {
    // Violated expected uniqueness.
}
```

If `orderCode` is only unique **within a tenant**, the query must include `tenantId`. Omitting the tenant predicate can cause `NonUniqueResultException`, or worse, return data from the wrong tenant.

### 6.3. `getSingleResultOrNull()` Has Version Dependencies

Some Jakarta Persistence versions provide `getSingleResultOrNull()` to represent "no result" without throwing `NoResultException`. Do not assume this API exists on every version in use.

### 6.4. Transaction Impact

Under JPA semantics, `NoResultException` and `NonUniqueResultException` normally **do not cause the active transaction to be marked rollback-only solely due to the exception itself**. However, Spring `@Transactional` may mark rollback if an unchecked exception escapes a transactional method under default rollback rules.

These are two different layers of rules: **JPA exception contract** and **Spring transaction interceptor policy**.

---

## 7. QueryTimeoutException and Slow Query Errors

A query can fail due to timeout:

```java
jakarta.persistence.QueryTimeoutException
```

You can configure a hint depending on the Jakarta Persistence version/provider, for example:

```java
query.setHint("jakarta.persistence.query.timeout", 2_000);
```

The illustrative value is commonly interpreted in milliseconds where supported by the provider; check your actual version and support.

### 7.1. Find the Root Cause Before Retrying

- Missing index or poor query plan.
- Query scanning too large a table.
- Lock contention or overloaded database.
- Overly wide fetch graph / N+1 queries.
- Timeout configured too low relative to SLA.
- Connection pool or network delay.

### 7.2. QueryTimeoutException Differs from Transaction-Level Failures

In JPA, `QueryTimeoutException` is used when **only the statement is rolled back**, not the entire transaction; if the timeout forces the entire transaction to roll back, the provider may use `PersistenceException` per the corresponding contract.

Do not assume the transaction is definitely healthy solely from the exception name in every stack. After a timeout, check transaction rollback-only/DB state and framework policy before continuing.

### 7.3. Retrying Does Not Replace Query Optimization

If a 30-second query always times out at 2 seconds due to a missing index, retrying 5 times only adds more load. Optimize SQL, indexes, pagination, fetch plan, and result limits.

---

# Part II — Mapping Errors

## 8. Mapping Errors Often Surface Immediately at Startup

Mapping errors can prevent the JPA provider from **creating the EntityManagerFactory**. For example:

- Missing `@Id` or invalid identifier metadata.
- `mappedBy` pointing to a non-existent property.
- Two attributes mapped to the same column in a disallowed way.
- `@OneToMany`, `@ManyToOne`, `@OneToOne` relationships missing required metadata.
- Invalid `@EmbeddedId`, `@MapsId`, or composite key.
- Inconsistent inheritance/collection mapping.
- Entity class not scanned/registered in the persistence unit.
- Invalid `AttributeConverter` or enum mapping.

### 8.1. Example of Wrong `mappedBy`

```java
@Entity
public class Customer {

    @OneToMany(mappedBy = "customerWrong")
    private List<PurchaseOrder> orders;
}
```

In `PurchaseOrder`, the actual property is:

```java
@ManyToOne
private Customer customer;
```

`mappedBy = "customerWrong"` does not point to a valid property. Fix it to:

```java
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders;
```

This is a **mapping bug**, not a duplicate data error or a retriable transaction error.

### 8.2. Unmanaged Entity

For example:

```java
em.persist(new SomeUnmappedClass());
```

If the class is not a managed entity, the provider may throw `IllegalArgumentException` or a provider-specific exception.

Do not confuse "the table exists in the DB" with "the class is mapped as an entity in the persistence unit."

### 8.3. Bootstrap Mapping Errors Differ from Runtime DB Errors

If EntityManagerFactory initialization fails due to `mappedBy`, fix the Java metadata. If bootstrap succeeds but SQL reports a missing column, check the schema/migration/datasource.

Both errors might be logged under the keyword "mapping," but their recovery paths are different.

---

## 9. Schema Mismatch: Valid Java Mapping, Wrong Database State

Suppose the entity maps:

```java
@Column(name = "order_code", nullable = false)
private String orderCode;
```

but the old DB still has a column named `code`.

When querying, SQL may be rejected because `order_code` does not exist.

Common causes:

- Migration has not been executed yet.
- Running against the wrong schema/database.
- Datasource pointing to the wrong environment.
- Entity naming strategy differing across environments.
- Quoted identifiers making names case-sensitive.
- Wrong DB schema/`search_path`.
- Insufficient DB permissions.
- Migrations and application versions deployed out of sync.

### 9.1. PostgreSQL SQLSTATE Examples

| SQLSTATE | Meaning | Investigation direction |
| --- | --- | --- |
| `42P01` | undefined_table | Migration, schema/`search_path`, table name |
| `42703` | undefined_column | Column mapping and migration |
| `42601` | syntax_error | Native SQL, dialect, generated SQL |
| `42501` | insufficient_privilege | DB role/GRANT, not migration by default |
| `42804` | datatype_mismatch | Column type, expression/cast |
| `22P02` | invalid_text_representation | DB input conversion/enum/type |

These are PostgreSQL examples. Other databases may have different SQLSTATEs or vendor error codes.

### 9.2. `ddl-auto=update` Does Not Replace Production Migrations

A production system should use a controlled migrations workflow. Running an ORM mechanism that auto-modifies the schema in every environment can cause divergence, alter constraints unexpectedly, or mask rollout errors.

**A new mapping does not guarantee the live schema is new.**

### 9.3. Do Not Fix Schema Errors by Retrying Requests

If a table does not exist yet, the same query will continue failing until the migration/schema is fixed. Retrying multiple times does not help and can increase load.

### 9.4. Incorrect EntityGraph / Fetch Mapping

A query may reference an invalid attribute path in an entity graph:

```java
em.createEntityGraph(PurchaseOrder.class)
    .addAttributeNodes("customerName");
```

If `customerName` is not a mapped attribute of `PurchaseOrder`, the provider may fail when creating or using the graph. This is a mapping/query-configuration bug, not a record data error.

---

## 10. Enum, Converter, and Serialization Errors

Mapping an enum with:

```java
@Enumerated(EnumType.STRING)
private OrderStatus status;
```

requires the DB to hold values matching the enum names. If a row contains `"PAID"` while the Java enum only has `DRAFT`, `CONFIRMED`, `CANCELLED`, the provider may fail during materialization.

### 10.1. EnumType.ORDINAL Carries Different Risks

If `EnumType.ORDINAL` is used, reordering enum constants can silently turn old data into the wrong status without throwing an exception.

Thus, not every mapping error throws a clear exception; some are silent **data correctness bugs**.

### 10.2. AttributeConverter Can Throw Errors on Read/Write

```java
@Converter(autoApply = false)
public class MoneyCodeConverter
        implements AttributeConverter<MoneyCode, String> {
    // ...
}
```

If the converter cannot handle a legacy DB value, JPA may wrap the error under `PersistenceException` or a provider exception.

You need:

- Data range validation.
- Schema migration/backfill.
- Version compatibility.
- Logging the root cause/relevant field without exposing sensitive data.

### 10.3. Do Not Retry Converter Bugs

With the same corrupted row, re-running the query will usually throw the same error. This is a data/mapping error that needs fixing, not a transient DB failure.

---

# Part III — Data Constraint Errors

## 11. UNIQUE, FK, NOT NULL, and CHECK Are Different

A table may contain:

```sql
CONSTRAINT uk_orders_tenant_code
    UNIQUE (tenant_id, order_code),

CONSTRAINT fk_orders_customer
    FOREIGN KEY (customer_id)
    REFERENCES customers(id),

CONSTRAINT ck_orders_status
    CHECK (status IN ('DRAFT','CONFIRMED','CANCELLED'))
```

If the application catches every `DataIntegrityViolationException` and returns `"ORDER_CODE_ALREADY_EXISTS"`, it will report the wrong error when `customer_id` does not exist or `status` is invalid.

### 11.1. PostgreSQL SQLSTATE Class 23

| SQLSTATE | Error type | Example |
| --- | --- | --- |
| `23505` | unique_violation | Duplicate `(tenant_id, order_code)` |
| `23503` | foreign_key_violation | `customer_id` does not exist |
| `23502` | not_null_violation | Required field left unassigned |
| `23514` | check_violation | Status not in the allowed set |

These codes are for PostgreSQL. To identify **which constraint** was violated, read the constraint metadata/name when provided by the driver/provider.

### 11.2. UNIQUE Violation

```sql
INSERT INTO purchase_orders (
    tenant_id, order_code, customer_id, status, version
)
VALUES (1, 'PO-100', 10, 'DRAFT', 0);
```

If `(1, 'PO-100')` already exists, the DB must protect the unique key.

A `SELECT EXISTS` before INSERT does not eliminate the race between two transactions. Do not retry the same value infinitely; return a business conflict or generate a new key if business policy allows.

### 11.3. Foreign Key Violation

If `customer_id = 9999` does not exist, the database rejects the INSERT. Investigate:

- Is the ID from the client valid and belonging to the tenant?
- Has the parent entity been persisted yet?
- Is cascade configured properly?
- Was flush ordering affected by bulk/native writes?
- Is another transaction deleting the parent?
- Is a migration missing a relationship?

Do not turn an FK error into "duplicate order code."

### 11.4. NOT NULL Violation

If `order_code` is null when the DB column is `NOT NULL`, the cause could be a DTO mapping missing a value, insufficient domain validation, or a native SQL path bypassing Java checks.

Fix the input/mapping and protect with an actual DB constraint.

### 11.5. CHECK Violation

For example, the DB only allows `status` within a set of three states, yet native SQL writes `"UNKNOWN"`. Check business rules, schema `CHECK`, enum mapping, and non-JPA writers.

A `CHECK` violation should not be retried with the same invalid value.

---

## 12. Bean Validation Differs from Database Constraint Exceptions

Bean Validation has:

```java
jakarta.validation.ConstraintViolationException
```

Typically associated with:

```java
@NotNull
@NotBlank
@Size(max = 100)
@Email
```

A database/ORM constraint error can be:

```java
org.hibernate.exception.ConstraintViolationException
```

Same short name `ConstraintViolationException`, but **different package and different meaning**.

### 12.1. Example Bean Validation Error

```java
@NotBlank
@Column(name = "order_code", nullable = false)
private String orderCode;
```

If Bean Validation is integrated and detects a blank value, it can throw before the SQL INSERT.

However, `@NotBlank` does not replace `NOT NULL`, `UNIQUE`, or `CHECK` constraints enforced in the database.

### 12.2. Custom Uniqueness Validators Still Have Race Conditions

A validator calling a repository to check existence is only a **pre-check**; it does not guarantee uniqueness when multiple transactions INSERT concurrently. An actual database constraint must still exist.

### 12.3. Bean Validation Is Usually Handled as Invalid Input

Input errors can map to HTTP 400/422 depending on the API contract, with safe field errors. However, a validation failure while flushing an entity built from internal data can also be a **service bug**. Do not assume every validation error comes from the client.

---

## 13. Exception Wrapping and Constraint Name Classification

A PostgreSQL/Hibernate case might produce the chain:

```text
DataIntegrityViolationException
  -> ConstraintViolationException (Hibernate ORM)
      -> PSQLException (SQLSTATE=23505)
```

In Hibernate:

```java
org.hibernate.exception.ConstraintViolationException
    .getConstraintName()
```

may return `uk_orders_tenant_code`.

Illustrative classifier:

```java
public final class DbIntegrityClassifier {

    private static final String ORDER_CODE_UNIQUE =
        "uk_orders_tenant_code";

    private DbIntegrityClassifier() {
    }

    public static boolean isDuplicateOrderCode(
            Throwable error) {

        for (Throwable current = error;
                current != null;
                current = current.getCause()) {

            if (current instanceof
                    org.hibernate.exception.ConstraintViolationException
                    hibernateEx) {

                String name = hibernateEx.getConstraintName();

                if (name != null &&
                        ORDER_CODE_UNIQUE.equalsIgnoreCase(name)) {
                    return true;
                }
            }
        }

        return false;
    }
}
```

**Limitations:** the constraint name can be null, have a schema prefix, or differ in quoting depending on the driver/dialect. Integration tests against the target DB are required. SQLSTATE `23505` only indicates *a unique violation type*, not whether it was email, order code, or username.

### 13.1. Do Not Parse Raw Message Text

Avoid:

```java
if (ex.getMessage().contains("duplicate key")) {
    // ...
}
```

Messages can change by version, locale, and DB, and may contain sensitive data. Prefer structured SQLSTATE/vendor codes/constraint names.

### 13.2. If Unclassified, Do Not Guess

An unknown integrity error should not be turned into `"ORDER_CODE_ALREADY_EXISTS"`. Use a safe fallback and log metadata for investigation.

---

# Part IV — Transaction and Concurrency Errors

## 14. TransactionRequiredException: Missing Appropriate Transaction

Some JPA operations require an active transaction/joined context:

```java
jakarta.persistence.TransactionRequiredException
```

Example with an application-managed resource-local EntityManager:

```java
EntityManager em = emf.createEntityManager();

try {
    PurchaseOrder order =
        em.find(PurchaseOrder.class, id);

    order.confirm();

    em.flush(); // May throw TransactionRequiredException.
} finally {
    em.close();
}
```

If `em.getTransaction().begin()` has not been called, flushing a change that requires a transaction is invalid.

### 14.1. Proper Fix

```java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    PurchaseOrder order =
        em.find(PurchaseOrder.class, id);

    order.confirm();

    em.getTransaction().commit();

} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

This is a `RESOURCE_LOCAL` example. In Jakarta EE JTA/Spring, use the container/framework transaction manager and do not call `em.getTransaction()` on a container-managed EM.

### 14.2. Spring @Transactional Is Not Magic

If a `@Transactional` method is called via self-invocation:

```java
this.confirm(id);
```

inside a Spring bean using proxy-based AOP, transaction advice may not run as expected. Calls must go through the proxy or use `TransactionTemplate`.

Do not "solve" `TransactionRequiredException` by catching and ignoring `flush`.

---

## 15. OptimisticLockException: Concurrent Data Modification

An entity has:

```java
@Version
private Long version;
```

Scenario:

```text
T1 read Order#101 version=4
T2 read Order#101 version=4

T1 confirm -> UPDATE ... WHERE id=101 AND version=4
T1 COMMIT -> version=5

T2 confirm -> UPDATE ... WHERE id=101 AND version=4
             affected rows=0
             OptimisticLockException
             ROLLBACK
```

JPA:

```java
jakarta.persistence.OptimisticLockException
```

can appear at `flush()` or `commit()`, not necessarily on the `order.confirm()` line.

### 15.1. Classification: Conflict, Not a Syntax Bug

This error usually means the entity state the operation relied on is stale. Handling depends on business rules:

- Display a conflict and ask the user to review the new state.
- Reload the entity in a new transaction and re-apply the **business intent**.
- Bounded automatic retry if the operation can be safely executed on the new state.
- If the new state makes the operation invalid, return a business conflict.

### 15.2. Do Not Retry on the Same Failed EntityManager

After an optimistic conflict, the transaction is usually rollback-only. Do not do:

```java
catch (OptimisticLockException ex) {
    em.refresh(order);
    em.flush(); // Wrong direction if the transaction already failed.
}
```

Right direction: roll back, discard the failed persistence context, open a new transaction/context, reload, and decide again.

### 15.3. Do Not Manually Increment Version

`@Version` is managed by the provider. Do not manually modify the version field to force an update to win; that defeats concurrent change detection.

---

## 16. PessimisticLockException and LockTimeoutException

JPA supports pessimistic locking:

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);
```

Two key exceptions:

```java
jakarta.persistence.PessimisticLockException
jakarta.persistence.LockTimeoutException
```

### 16.1. Meaning in the JPA Contract

- `PessimisticLockException` is typically used when a lock failure causes the transaction to roll back under JPA semantics.
- `LockTimeoutException` is used for a **statement-level rollback** where the entire transaction is not marked for rollback solely due to that lock attempt.

However, drivers/databases/frameworks may wrap exceptions differently, and Spring may apply its own rollback rules. **Do not blindly continue a transaction after any DB lock error.**

### 16.2. Lock Timeout Differs from Query Timeout

| Error | Signal | Investigate |
| --- | --- | --- |
| Lock timeout | Failed to acquire lock within limit | Lock-holding transactions, lock order |
| Query timeout | Query execution exceeded deadline | Query plan, indexes, load, locking |
| Deadlock | DB detected lock wait cycle | Lock ordering, transaction size |
| Optimistic conflict | Version no longer matches | Concurrent updates, retry logic |

### 16.3. Reducing Lock Contention

- Keep transactions short.
- Lock resources in a consistent order.
- Have indexes for update predicates.
- Avoid slow network calls inside DB transactions.
- Reduce the number of locked rows.
- Use business-meaningful lock timeouts and bounded retries where appropriate.

---

## 17. Deadlock and Serialization Failure

In PostgreSQL:

```text
SQLSTATE 40P01 = deadlock_detected
SQLSTATE 40001 = serialization_failure
```

A database may proactively abort a transaction to resolve a deadlock or preserve isolation.

### 17.1. Retrying Is Possible, but Must Retry **the Entire Transaction**

Wrong:

```text
BEGIN
  SELECT inventory
  UPDATE first row
  UPDATE second row -> deadlock
  catch exception
  retry only second UPDATE in same transaction
```

The transaction may already be aborted; retrying a single statement in a failed transaction is wrong.

Right direction:

```text
Attempt 1:
  BEGIN -> read -> business decision -> write -> deadlock
  ROLLBACK + close context

Bounded backoff

Attempt 2:
  NEW BEGIN -> read fresh state -> new business decision -> write
  COMMIT
```

### 17.2. Retrying Must Rely on Operation Idempotency

If the transaction also calls an email/payment gateway in the middle, retrying the whole operation can execute the side effect twice.

Move external side effects outside the transaction per policy, or use a **transactional outbox**, idempotency keys, and consumer deduplication.

### 17.3. Conditional, Not Infinite Retry

A policy may limit:

- Maximum number of attempts.
- Total elapsed time within the request deadline.
- Exponential backoff and jitter.
- Permitted SQLSTATEs/classes for retry.
- Stopping retries when a conflict becomes a business rejection rather than transient.
- Logging correlation ID and attempt count.

Do not apply the same retry policy to query typos, missing columns, UNIQUE violations, or invalid input.

---

## 18. RollbackException and Rollback-Only Transactions

JPA has:

```java
jakarta.persistence.RollbackException
```

Spring may report:

```java
org.springframework.transaction.UnexpectedRollbackException
org.springframework.transaction.TransactionSystemException
```

A common scenario:

```text
Outer @Transactional service begins
       |
       v
Inner operation fails
       |
       v
Transaction marked rollback-only
       |
       v
Outer code catches exception and continues
       |
       v
Outer method returns normally
       |
       v
Transaction interceptor tries commit
       |
       v
UnexpectedRollbackException
```

### 18.1. The Final Exception Name Can Mask the First Error

When seeing `UnexpectedRollbackException`, locate the **first point** where the transaction was marked rollback-only. It might be:

- A caught repository SQL exception.
- A runtime exception from an inner `@Transactional` method.
- A validation failure.
- A locking/optimistic conflict.
- A component calling `setRollbackOnly`.
- A transaction timeout.

### 18.2. Do Not "Fix" by Catching and Returning Success

If an inner operation already marked the transaction rollback-only, outer code cannot turn that transaction into a successful commit by swallowing the exception.

If an independent sub-branch is allowed to fail without rolling back the outer transaction, design propagation and transaction boundaries **upfront**—for example, an independent child transaction with appropriate semantics. `REQUIRES_NEW` has overhead and does not automatically fit every business case.

### 18.3. Distinguish Escaping Exceptions from JPA Rules

`NoResultException` normally does not mark a transaction for rollback under the JPA contract, whereas an unchecked exception escaping a Spring `@Transactional` method typically causes Spring to mark rollback under default rollback rules.

Always examine both exception semantics **and** framework transaction policy.

---

## 19. Unknown Commit Outcome: Danger When Connection Drops

Suppose the application sends `COMMIT`, and the connection drops before the client receives a response.

```text
Application ---- COMMIT ----> Database
Application <--- connection lost --X

Database may have:
  - committed,
  - not committed,
  - or outcome is unknown to the application.
```

You cannot always infer "no response received means DB rolled back."

### 19.1. Do Not Blindly Retry Order Creation

If the create command already committed without the client knowing, retrying the whole operation can create a second order.

You need:

- A business idempotency key or stable request ID.
- A corresponding UNIQUE key.
- Outcome lookup/reconciliation when needed.
- No duplicate external side effects outside the DB.
- Distinguishing transient read failures from **ambiguous commit outcomes**.

### 19.2. Waiting Before Retrying Does Not Guarantee Safety

Backoff can reduce contention, but **does not resolve commit ambiguity**. You must have idempotency identification data to know whether a request has already been applied.

---

# Part V — Recovery by Error Group

## 20. Standard Error-Handling Flow by Transaction Scope

A decision diagram:

```text
JPA operation failed
       |
       v
Is there a joined transaction?
       |
       v
Identify exception chain + SQLSTATE + constraint name
       |
       +-- JPQL/mapping/schema bug
       |      -> fail fast, fix code/migration
       |
       +-- invalid input / business unique
       |      -> rollback if needed, return validation/conflict
       |
       +-- optimistic conflict
       |      -> rollback, reload/reconcile,
       |         bounded retry if safe
       |
       +-- deadlock/serialization
       |      -> rollback, new transaction,
       |         bounded retry if idempotent
       |
       +-- timeout/connection failure
       |      -> check scope/commit outcome,
       |         investigate infrastructure, controlled retry
       |
       +-- unknown
              -> rollback, do not swallow,
                 log safely and report error appropriately
```

### 20.1. Prioritize Answering These Questions

1. Are the query and mapping valid?
2. Was SQL sent to the DB yet?
3. Did the exception originate from the driver/database?
4. Is the transaction still active or rollback-only?
5. Will the error repeat with the same input?
6. If retried, could it create side effects or duplicate data?
7. Is the client allowed to see error details?
8. Did the data ultimately commit or not?

### 20.2. New Transaction, New Persistence Context

After an SQL/optimistic locking/rollback error, safe handling usually means rolling back the current transaction and creating a **new unit of work**. Do not assume a failed EntityManager remains ready for subsequent business logic.

---

## 21. Resource-Local JPA: Roll Back and Close EntityManager

Example:

```java
public void confirmOrder(
        EntityManagerFactory emf,
        Long orderId) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        PurchaseOrder order =
            em.find(PurchaseOrder.class, orderId);

        if (order == null) {
            throw new OrderNotFoundException(orderId);
        }

        order.confirm();

        // May throw DB/optimistic lock error at flush.
        em.flush();

        // May also fail at commit.
        em.getTransaction().commit();

    } catch (RuntimeException ex) {
        if (em.getTransaction().isActive()) {
            try {
                em.getTransaction().rollback();
            } catch (RuntimeException rollbackFailure) {
                ex.addSuppressed(rollbackFailure);
            }
        }

        throw ex;

    } finally {
        em.close();
    }
}
```

`OrderNotFoundException` is an illustrative domain exception:

```java
public class OrderNotFoundException
        extends RuntimeException {

    public OrderNotFoundException(Long id) {
        super("Order not found: " + id);
    }
}
```

### 21.1. Do Not Let a Rollback Exception Mask the Original Cause

Inside `catch`, rollback itself can fail when the connection is broken. Attach the rollback failure as a suppressed exception or log it in a controlled manner while preserving the primary failure for investigation.

### 21.2. Do Not Use `em` After Closing

Closing the EntityManager in `finally` ends the context. For retries, open another EntityManager; objects from the old context are no longer reliable managed state for the new transaction.

### 21.3. Transaction Status May Already Be Inactive

After a commit/rollback failure, `isActive()` may return false; check before rolling back. Do not assume the transaction is still active when every exception occurs.

---

## 22. Spring @Transactional and Exception Translation

Spring adds meaningful exception groups:

| Spring exception | Commonly related to | Notes |
| --- | --- | --- |
| `DataIntegrityViolationException` | UNIQUE/FK/NOT NULL/CHECK | Needs constraint classification |
| `InvalidDataAccessResourceUsageException` | Invalid SQL/schema/query resource | Could be mapping/native SQL |
| `InvalidDataAccessApiUsageException` | Incorrect API usage/query binding | Programming bug, usually not retried |
| `OptimisticLockingFailureException` | Optimistic concurrency | Rollback, reload/reconcile |
| `PessimisticLockingFailureException` | Pessimistic lock failure | Check rollback semantics |
| `CannotAcquireLockException` | Failed to acquire lock | Conditional retry |
| `QueryTimeoutException` (Spring DAO) | Query timeout | Not identical to JPA class |
| `JpaSystemException` | Uncategorized JPA error | Inspect cause chain |
| `TransactionSystemException` | Transaction completion/system | Check root cause/commit boundary |
| `UnexpectedRollbackException` | Transaction rollback-only | Find the earlier error that marked it |

Actual class names and categorization depend on Spring and provider versions. Do not treat this table as a guarantee that every Hibernate exception maps cleanly to a specific Spring subclass.

### 22.1. Two QueryTimeoutException Classes in Different Packages

JPA:

```java
jakarta.persistence.QueryTimeoutException
```

Spring DAO:

```java
org.springframework.dao.QueryTimeoutException
```

Do not import the wrong one when writing `@ExceptionHandler` or retry classification.

### 22.2. Repository Exception Translation Does Not Cover All Commit Errors Identically

`@Repository` exception translation typically handles exceptions during repository invocations. Errors at service transaction commit may be wrapped by the transaction manager and need handling at an outer boundary. Test actual behavior on your real stack.

### 22.3. Spring Method Propagation Affects Rollback

A `@Transactional(propagation = REQUIRED)` method normally joins an existing transaction. If the inner method marks rollback-only, the outer method cannot commit by catching the exception and continuing.

`REQUIRES_NEW` creates an independent transaction, not a default recovery trick. Calling `this.innerMethod()` in proxy-based Spring can bypass transaction advice.

---

## 23. HTTP/API Error Mapping by Error Nature

Do not send stack traces or raw SQL exceptions to clients. You can standardize the response:

```java
public record ApiError(
    String code,
    String message
) {
}
```

Suggested matrix:

| Category | Possibly appropriate HTTP | Business code |
| --- | --- | --- |
| Invalid input validation | 400 or 422 | `INVALID_INPUT` |
| Entity does not exist | 404 | `ORDER_NOT_FOUND` |
| Duplicate UNIQUE business key | 409 | `ORDER_CODE_CONFLICT` |
| Optimistic concurrency conflict | 409 | `ORDER_CHANGED_CONCURRENTLY` |
| Query syntax/mapping bug | 500 | `INTERNAL_ERROR` |
| Temporary DB infrastructure unavailability | 503 or 500 per contract | `DEPENDENCY_UNAVAILABLE` |
| Deadlock/serialization retry budget exhausted | 503/409 per semantics | `RETRYABLE_OPERATION_FAILED` |
| Unauthorized backend database access | 500, no details leaked | `INTERNAL_ERROR` |

These are **API design suggestions**, not JPA specifications. Separate 4xx request/business state errors from 5xx system errors.

### 23.1. Spring Exception Handler Example

```java
@RestControllerAdvice
public class OrderErrorAdvice {

    @ExceptionHandler(OrderNotFoundException.class)
    public ResponseEntity<ApiError> notFound(
            OrderNotFoundException ex) {

        return ResponseEntity
            .status(HttpStatus.NOT_FOUND)
            .body(new ApiError(
                "ORDER_NOT_FOUND",
                "Order does not exist"
            ));
    }

    @ExceptionHandler(OptimisticLockingFailureException.class)
    public ResponseEntity<ApiError> conflict(
            OptimisticLockingFailureException ex) {

        return ResponseEntity
            .status(HttpStatus.CONFLICT)
            .body(new ApiError(
                "ORDER_CHANGED_CONCURRENTLY",
                "Order was modified by another request"
            ));
    }

    @ExceptionHandler(DataIntegrityViolationException.class)
    public ResponseEntity<ApiError> integrity(
            DataIntegrityViolationException ex) {

        if (DbIntegrityClassifier.isDuplicateOrderCode(ex)) {
            return ResponseEntity
                .status(HttpStatus.CONFLICT)
                .body(new ApiError(
                    "ORDER_CODE_CONFLICT",
                    "Order code is already used"
                ));
        }

        return ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(new ApiError(
                "DATA_INTEGRITY_ERROR",
                "Request could not be completed"
            ));
    }
}
```

Imports:

```java
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
```

This handler illustrates a subset of cases. Other exception wrappers at commit time may require classification at the service/API layer after the transaction finishes.

### 23.2. Do Not Return SQL Diagnostics in HTTP Responses

DB names, SQL text, constraint error details, and bind values can contain sensitive data. Clients only need controlled codes/messages; diagnostic details belong in logs/telemetry with appropriate access controls.

---

## 24. Retry Policy: Selective and Bounded

There is no single retry policy for every `PersistenceException`.

| Error | Retry same input? | Why |
| --- | --- | --- |
| Wrong JPQL property | No | Code bug |
| Wrong entity mapping | No | Bootstrap/configuration |
| Missing table/column | No | Migration/schema mismatch |
| Bean Validation | No | Invalid input/state |
| UNIQUE duplicate | No, if same key | Persistent business conflict |
| Invalid FK | Not by default | Reference missing; fix data |
| Optimistic lock conflict | Conditional | Needs reload/reconcile |
| Deadlock | Often conditional | DB aborted one attempt |
| Serialization failure | Often conditional | Retry new transaction |
| Query timeout | Conditional | May be load or plan |
| Connection failure before query | Conditional | Health + idempotency |
| Connection lost around COMMIT | Very cautious | Outcome may be unknown |

### 24.1. Conceptual Retry Pattern

```text
for attempt = 1..maxAttempts:
    create NEW transaction / EntityManager
    try:
        read current state
        apply business intent
        flush and commit
        return success
    catch allowedTransientError:
        rollback and close resources
        if attempts exhausted: propagate
        bounded backoff + jitter
```

This is a **conceptual algorithm**, not a ready-to-run Java synchronization snippet.

### 24.2. Avoid Retrying Inside a Failed Transaction

A DB exception can render the transaction unusable. Every new attempt must use a **new transaction/context** and reload data from the DB.

### 24.3. Avoid Duplicate External Effects

Do not send emails, charge payments, or publish non-idempotent events between attempts and then retry the whole flow. Consider:

- Idempotency keys.
- Durable request status.
- Transactional outbox.
- Event IDs and consumer deduplication.
- Reconciliation mechanisms when commit outcome is unknown.

### 24.4. Do Not Retry Based on an Overly Broad Exception Class

`DataAccessException` and `PersistenceException` encompass both permanent bugs and transient errors. Retrying on the superclass hides root causes and increases load.

---

# Part VI — Observability, Testing, and Investigation

## 25. Logging Enough to Classify Errors

Useful information:

- Operation name (`createOrder`, `confirmOrder`, `findByCode`).
- Correlation/request ID.
- Transaction attempt number.
- Outermost exception type and root cause.
- SQLSTATE/vendor code when available.
- Constraint name when available.
- Entity type/operation (not necessarily raw field values).
- Phase: bootstrap, query binding, flush, commit, rollback.
- Database/provider versions and migration revision.
- Lock timeout/deadlock details if allowed in logs.
- Whether retry occurred and why retries stopped.

### 25.1. Do Not Log All Sensitive Data

SQL bind logs can contain emails, tokens, IDs, and customer data. Enable TRACE only in controlled environments; production requires redaction, access control, and retention policies.

Hibernate 6 dev/test:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

This configuration is Hibernate-specific. Do not expose raw SQL logs as part of a public HTTP response.

### 25.2. Exception Timing Is Very Valuable

| Milestone | Common errors |
| --- | --- |
| Creating `EntityManagerFactory` | Metadata/mapping/persistence-unit config |
| `createQuery()` | JPQL syntax/semantics/result declaration |
| `setParameter()` | Parameter name/type |
| `getResultList()`/`getSingleResult()` | Runtime SQL, timeout, result cardinality |
| `persist()` | Entity state, generated-ID INSERT, mapping |
| `flush()` | SQL DML, constraints, locking |
| `commit()` | Deferred flush, DB constraints, rollback-only, network ambiguity |

There is no guarantee a given error type appears on only one line; these are checkpoints for investigation.

---

## 26. Safely Traversing the Cause Chain

A helper can traverse `Throwable.getCause()`:

```java
public final class ExceptionCauses {

    private ExceptionCauses() {
    }

    public static <T extends Throwable> T findCause(
            Throwable error,
            Class<T> type) {

        for (Throwable current = error;
                current != null;
                current = current.getCause()) {

            if (type.isInstance(current)) {
                return type.cast(current);
            }
        }

        return null;
    }
}
```

Example:

```java
SQLException sql = ExceptionCauses.findCause(
    exception, SQLException.class
);

if (sql != null) {
    String state = sql.getSQLState();
    int vendorCode = sql.getErrorCode();
}
```

### 26.1. SQLException Also Has `getNextException()`

JDBC batch operations can chain additional SQL exceptions via `SQLException.getNextException()`, not just `getCause()`. When analyzing complex batch exceptions, a production classifier may need to traverse the next-exception chain with cycle protection.

### 26.2. Do Not Turn Classifiers into Overly Broad `instanceof` Trees

For `DataIntegrityViolationException`, you need SQLSTATE/constraint name or suitable domain metadata. For unknown errors, return a generic error and log safely rather than guessing "the customer entered invalid data."

### 26.3. Long Cause Chains Are Not Absolute Proof

A provider/driver may omit structured metadata. Conclusions should rely on actual exceptions from the target stack and integration tests.

---

## 27. Integration Testing UNIQUE Errors

Assume the database has the constraint `uk_orders_tenant_code` or simply uses `Customer` unique per tenant/email.

### 27.1. RESOURCE_LOCAL Fixture

```java
private static Long insertCustomer(
        EntityManagerFactory emf,
        Long tenantId,
        String email) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Customer customer = new Customer(
            tenantId, email, "Test Customer"
        );

        em.persist(customer);
        em.flush();

        Long id = customer.getId();
        em.getTransaction().commit();
        return id;

    } catch (RuntimeException ex) {
        rollbackIfActive(em);
        throw ex;

    } finally {
        em.close();
    }
}

private static void rollbackIfActive(EntityManager em) {
    if (em.isOpen() && em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
}
```

### 27.2. Creating a Duplicate for DB Rejection

```java
@Test
void uniqueConstraintIsEnforcedByDatabase() {
    Long tenantId = 11L;
    String email =
        "duplicate-" + UUID.randomUUID() + "@example.test";

    insertCustomer(emf, tenantId, email);

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        RuntimeException error = assertThrows(
            RuntimeException.class,
            () -> {
                em.persist(new Customer(
                    tenantId, email, "Duplicate"
                ));
                em.flush();
                em.getTransaction().commit();
            }
        );

        SQLException sql = ExceptionCauses.findCause(
            error, SQLException.class
        );

        assertNotNull(sql);
        assertEquals("23505", sql.getSQLState());

    } finally {
        rollbackIfActive(em);
        em.close();
    }
}
```

This test example is **PostgreSQL-specific** due to SQLSTATE `23505`. Other DBs require matching assertions.

The test wraps `persist`, `flush`, and `commit` together because IDENTITY may send INSERT right inside `persist`, whereas deferred DB constraints may fail only at commit.

### 27.3. Tests Must Verify Final State

After rollback, use a fresh EntityManager to verify there is only **one** customer with `(tenantId, normalizedEmail)`, rather than relying on the failed Java object.

### 27.4. Do Not Mock the DB When Verifying Real Constraints

A mocked repository throwing a synthetic exception only tests Java-layer exception mapping; it does not prove the schema constraint exists.

---

## 28. Integration Testing Optimistic Locking

Two-context scenario:

```text
Fixture: Order#101 version=1

EM A load Order#101
EM B load Order#101

EM A confirm + commit -> version=2
EM B confirm + flush/commit -> optimistic conflict
EM B rollback
```

Skeleton:

```java
@Test
void detectsConcurrentUpdateUsingVersion() {
    Long orderId = createDraftOrderFixture();

    EntityManager emA = emf.createEntityManager();
    EntityManager emB = emf.createEntityManager();

    try {
        emA.getTransaction().begin();
        emB.getTransaction().begin();

        PurchaseOrder a =
            emA.find(PurchaseOrder.class, orderId);

        PurchaseOrder b =
            emB.find(PurchaseOrder.class, orderId);

        a.confirm();
        emA.getTransaction().commit();

        b.confirm();

        RuntimeException conflict = assertThrows(
            RuntimeException.class,
            () -> {
                emB.flush();
                emB.getTransaction().commit();
            }
        );

        // Inspect cause/exception classification
        // corresponding to the active provider.
        assertTrue(isOptimisticConflict(conflict));

    } finally {
        rollbackIfActive(emB);
        rollbackIfActive(emA);
        emB.close();
        emA.close();
    }

    // Use a new EntityManager to read persisted status/version.
}
```

Where:

- `createDraftOrderFixture()` is a helper that creates a valid customer/order and **commits before the test**.
- `isOptimisticConflict()` is a helper implemented via cause inspection for `jakarta.persistence.OptimisticLockException` and provider-specific wrappers.
- Verify the actual exception class on your target stack; `RollbackException` may wrap the optimistic conflict.
- If database locking/isolation causes blocking rather than an optimistic conflict under the intended schedule, adjust the transaction schedule and test environment.

### 28.1. Checking Final State

A good test verifies that transaction A committed, transaction B rolled back, and the database version/status reflects the winning transaction's state.

### 28.2. Retries Must Switch Contexts

A separate retry test must create a **new EntityManager/transaction**, reload the version, and apply the intent. Do not reuse the detached/failed state `b` to blindly overwrite.

---

## 29. Integration Testing Query Result Cardinality

```java
@Test
void getSingleResultFailsWhenNoRow() {
    EntityManager em = emf.createEntityManager();

    try {
        assertThrows(
            NoResultException.class,
            () -> em.createQuery(
                """
                SELECT o FROM PurchaseOrder o
                WHERE o.orderCode = :code
                """,
                PurchaseOrder.class
            )
            .setParameter("code", "NON-EXISTENT")
            .getSingleResult()
        );

    } finally {
        em.close();
    }
}
```

This example tests `NoResultException` at the JPA API level, not a database unique violation.

To test `NonUniqueResultException` in a controlled way, use a query that **legitimately matches multiple orders**, such as `WHERE o.status = :status`, seeded from two valid fixtures. Do not try to create duplicate unique keys solely to test cardinality.

### 29.1. Testing Query Typos

A JPQL property typo like `o.order_code` should fail in the provider. Because error timing varies, the test can wrap both query creation and execution.

### 29.2. Testing Result Type Mismatches

For example, a projection constructor lacking a matching constructor can fail at compile/execution time. Tests should assert a root cause related to the query projection, not just an arbitrary `RuntimeException`.

---

## 30. Testing Migration/Schema Errors

To catch schema mismatches:

- Run migrations on a clean test database.
- Create EntityManagerFactory with the target configuration.
- Execute minimal read/write/query operations.
- Verify unique/FK/CHECK constraints with test data.
- If using PostgreSQL partial/expression indexes, verify metadata and behavior.
- Do not rely solely on H2 to validate PostgreSQL-specific semantics.
- Separate migration tests from auto-generated test schemas; if the ORM creates the schema automatically, it can inadvertently mask a missing migration.

### 30.1. Startup Errors Must Fail Fast

If mappings are invalid or migrations are missing at startup, the service should report readiness failure or fail deployment per policy. Do not let initial live requests hit missing-table/column errors and blindly retry.

### 30.2. Do Not Fix Schema Issues with Query Retries

`relation does not exist` or `column does not exist` is a configuration/deployment issue requiring schema remediation or an application version rollback.

---

## 31. Spring Test and Default Transaction Rollback

In Spring integration tests, `@Transactional` on a test method creates an outer transaction that rolls back when the test completes. This can trick the test into thinking `commit()` happened inside the service when the service actually joined the test transaction.

If you want to verify a unique violation **at commit time**, use explicit boundaries:

- Do not place an outer `@Transactional` on that test method.
- Use `TransactionTemplate` to control commit/rollback.
- Or use `TestTransaction` properly where supported.
- Use a fresh context to verify committed state.

Do not just call `repository.save()` and assert final DB state when the real transaction has not completed yet.

---

## 32. Monitoring: Measure Error Types Instead of a Single Total Counter

Metrics can be categorized by group:

```text
jpa_query_invalid_total
jpa_query_timeout_total
jpa_mapping_bootstrap_failure_total
db_unique_violation_total
db_foreign_key_violation_total
db_check_violation_total
jpa_optimistic_conflict_total
db_deadlock_total
db_serialization_failure_total
transaction_rollback_total
transaction_commit_unknown_total
```

These metric names are illustrative, not built-in JPA counters.

### 32.1. Error Ratios Help Pinpoint Causes

- Spike in UNIQUE violations → duplicate-key retries, bots, code-generation bugs, races.
- Increase in FK errors → creating child before parent, wrong parent deletion, invalid reference data.
- Mapping/bootstrap failures → deployment/schema mismatch.
- Increasing query timeouts → degraded query plan or DB load.
- Increasing deadlocks → lock ordering / transaction length.
- Increasing optimistic conflicts → business contention, coarse aggregates, or retry policy.

### 32.2. Logs Should Capture Correlation, Not Sensitive Data

For SQL errors, prefer SQLSTATE, constraint name, entity type, operation, and request ID. Do not log raw emails, payment data, or bind values on every exception by default.

### 32.3. Distinguish Operational Alerts from Business Conflicts

A small volume of HTTP 409 responses from unique business keys can be normal. Connection drops or widespread migration errors are far more severe and require operational alerts.

---

# Part VII — Practice Exercises

## 33. Scenarios and Solutions

### Exercise 1. JPQL Using SQL Table Name

```java
SELECT o FROM purchase_orders o
```

**Answer:** JPQL uses the entity name `PurchaseOrder`. Fix the query; do not retry.

### Exercise 2. Parameter Name Mismatch

The query declares `:code` but the code binds `"orderCode"`.

**Answer:** Fix the parameter name. This is a programming bug.

### Exercise 3. getSingleResult Finds No Row

**Answer:** Handle `NoResultException` according to the not-found/optional contract; do not treat it as a 500 infrastructure error by default.

### Exercise 4. getSingleResult Returns Multiple Rows

**Answer:** Inspect query filters/cardinality/tenant scope and the UNIQUE invariant if required by business rules. Do not catch and pick a random row.

### Exercise 5. QueryTimeoutException

**Answer:** Inspect query plan/indexes, DB load, and statement/transaction semantics. Retry only when there is a transient reason and it is safe.

### Exercise 6. Wrong `mappedBy` Property

**Answer:** Mapping bug in Java metadata. Fix the annotation and add an integration bootstrap test.

### Exercise 7. Undefined Column in PostgreSQL

**Answer:** Check migrations, datasource, schema, and naming strategy. SQLSTATE `42703` is not a user input error.

### Exercise 8. New Enum Value Unknown to Older Code

**Answer:** Version compatibility / data migration / converter mapping. Retrying the query will not fix it.

### Exercise 9. Two Requests Creating the Same Order Code Concurrently

**Answer:** Pre-checks are insufficient; DB UNIQUE protects integrity. Return an appropriate conflict and do not retry the same key infinitely.

### Exercise 10. Non-Existent Foreign Key

**Answer:** Classify as FK violation; check reference/tenant/flush ordering. Do not return "duplicate order code."

### Exercise 11. @NotBlank Rejects Order Code

**Answer:** Bean Validation. Distinguish `jakarta.validation.ConstraintViolationException` from Hibernate ORM DB exceptions.

### Exercise 12. PostgreSQL SQLSTATE 23505

**Answer:** UNIQUE violation. You need the constraint name to distinguish email from order code.

### Exercise 13. DataIntegrityViolationException Without Constraint Name

**Answer:** Do not guess the business error. Use additional metadata or a safe fallback.

### Exercise 14. flush Without a Transaction

**Answer:** May throw `TransactionRequiredException`. Fix the transaction boundary rather than catching and ignoring it.

### Exercise 15. @Version Conflict After Two Updates

**Answer:** Roll back, open a new context, load fresh state, and reconcile/conditionally retry.

### Exercise 16. LockTimeoutException

**Answer:** Distinguish statement-level vs. transaction-level rollback and check Spring rules/DB state. Reduce contention and only do bounded retries when safe.

### Exercise 17. Deadlock SQLSTATE 40P01

**Answer:** Roll back the entire attempt, create a new transaction/context, and perform bounded, idempotent retries.

### Exercise 18. Serialization Failure 40001

**Answer:** Retry the entire transaction from the read step, not just the failed UPDATE.

### Exercise 19. UnexpectedRollbackException in Outer Service

**Answer:** Locate the initial error that marked rollback-only; do not swallow the exception and expect a commit.

### Exercise 20. Connection Lost While Sending COMMIT

**Answer:** The outcome may be unknown. Use an idempotency key and reconciliation before retrying.

### Exercise 21. Spring @Transactional Self-Invocation

**Answer:** Proxy-based advice may not trigger; adjust bean boundaries or use `TransactionTemplate`.

### Exercise 22. A Test Mocks Repository to Throw UNIQUE

**Answer:** This only tests Java error mapping. It does not prove the real DB has a unique constraint.

### Exercise 23. H2 Test Passes but PostgreSQL Fails

**Answer:** Test against the target DB/schema/driver/isolation because SQLSTATE, NULLs, locking, and collations may differ.

### Exercise 24. Batch Insert Reports Only BatchUpdateException

**Answer:** Inspect `SQLException.getNextException()` and the cause chain for SQLState/constraint details; roll back and check the transaction outcome.

### Exercise 25. Email Gateway Sent Inside Transaction Followed by Deadlock

**Answer:** Retrying the transaction can send the email twice. Use an outbox / idempotent message flow.

### Exercise 26. Missing Table Appears Only in Production

**Answer:** Check deployment/migrations/schema/datasource. Do not treat it as a transient query failure and retry endlessly.

### Exercise 27. Query Typo Treated as 404

**Answer:** Wrong: 404 represents missing data. Invalid JPQL is an implementation/configuration error, not an absent record.

### Exercise 28. CHECK Constraint Violation from Native UPDATE

**Answer:** Verify business rules and DB CHECK constraints. Native SQL can bypass Java domain validators.

### Exercise 29. Commit Succeeds but After-Commit Email Fails

**Answer:** You cannot roll back an already committed DB transaction. Use an outbox/retry and classify notification failures separately.

### Exercise 30. Optimistic Conflict Retried Without Reloading

**Answer:** Wrong: the old version and business state remain stale. Each attempt needs a fresh context and re-evaluation.

---

## 34. Checklist for Investigating a JPA Exception

Before drawing conclusions, check:

1. Did the error occur at bootstrap, query creation, query execution, flush, or commit?
2. Are the entity and persistence unit scanned/registered properly?
3. Does JPQL use entity names and mapped attributes?
4. Are parameters bound with matching names and types?
5. Does the query result allow zero or multiple rows?
6. Are relationship mappings and `mappedBy` accurate?
7. Are `@Id`, `@Version`, `@Converter`, and enum mappings correct?
8. Have database migrations run in the right environment?
9. Do table/column/schema/`search_path` names match?
10. Are DB permissions and credentials appropriate?
11. Is there a Bean Validation failure?
12. Is there a DB constraint violation?
13. Is it UNIQUE, FK, NOT NULL, or CHECK?
14. Is a constraint/index name provided?
15. Is there an SQLSTATE or vendor error code?
16. Which DB engine does that SQLSTATE belong to?
17. Is there `SQLException.getNextException()` on batch operations?
18. Is the transaction active/joined?
19. Is the transaction already rollback-only/aborted?
20. Did the error occur at commit after the method body returned?
21. Is there an optimistic version conflict?
22. Is there a lock timeout/deadlock/serialization failure?
23. If connection dropped at commit, is the outcome unknown?
24. Are there external side effects making retries non-idempotent?
25. Can you roll back and open a fresh context?
26. Is there enough transaction budget/deadline for retries?
27. Do HTTP status/error codes separate business failures from system failures?
28. Are correlation IDs logged without leaking sensitive data?
29. Do integration tests run against the target database?
30. Do tests verify data correctness after rollback/commit?
31. Is error classification caught too broadly?
32. Is monitoring broken down by error type rather than a single generic counter?

---

## 35. Quick Classification Diagram

```text
                   JPA operation failed
                            |
                            v
                   What is the root cause?
                            |
         +------------------+-------------------+
         |                  |                   |
         v                  v                   v
   Query/Mapping      DB Constraint       Transaction/Lock
         |                  |                   |
         v                  v                   v
  JPQL/parameter?      SQLSTATE 23?       Version conflict?
  Metadata/schema?     Constraint name?   Deadlock/timeout?
         |                  |                   |
         v                  v                   v
  Fix code/migrate    4xx/business or     Rollback and decide
  Test boot/query     integrity error     whether retry is safe
         |                  |                   |
         +------------------+-------------------+
                            |
                            v
                  Verify transaction outcome
                            |
                            v
             Never reuse failed persistence context
                    without valid recovery
```

This diagram provides orientation; connection errors and ambiguous commits require a dedicated analysis branch to avoid duplicate-creating retries.

---

## 36. Conclusion

An exception from JPA is not simply a "database error." It generally belongs to one of four main groups:

1. **Query errors**: JPQL/parameters/cardinality/timeout. Fix the code or handle absent data per contract; do not retry syntax bugs.
2. **Mapping errors**: entity metadata, relationships, converters, or schema mismatches. Fix mappings/migrations and fail fast at startup.
3. **Constraint errors**: Bean Validation or database UNIQUE/FK/NOT NULL/CHECK. Classify the specific constraint, roll back, and return the appropriate business error.
4. **Transaction errors**: transaction boundaries, optimistic/pessimistic locks, deadlocks, serialization failures, rollback-only state, or unknown commit outcomes. Inspect transaction status, create a new unit of work, and retry **only when safe**.

Key takeaways:

- **Do not read only the outermost exception class**; inspect the cause chain, SQLSTATE/vendor code, and constraint name.
- **`persist()` does not guarantee a write**, **`flush()` is not commit**, and errors can surface at **`commit()`**.
- **Do not treat `NoResultException` as a query syntax error**, nor treat every `DataIntegrityViolationException` as a duplicate.
- **Mapping/schema bugs generally cannot be fixed by retrying**, whereas some deadlock/serialization failures can be retried in a fresh transaction.
- **After a failed transaction, roll back and discard the failed persistence context** before continuing.
- **Do not retry an entire transaction with external side effects without idempotency/outbox**, especially when the commit outcome is unknown.
- **Test against a real database/provider** to verify SQLSTATEs, constraint names, rollbacks, optimistic locks, and transaction propagation.
- **Return clear error codes and log sufficient metadata without exposing sensitive SQL/bind values**.

**Accurate error classification is the prerequisite for proper recovery: programming bugs must be fixed, data errors must be explained, concurrency errors must be reconciled, and infrastructure errors should only be retried when transaction outcomes and idempotency allow.**
