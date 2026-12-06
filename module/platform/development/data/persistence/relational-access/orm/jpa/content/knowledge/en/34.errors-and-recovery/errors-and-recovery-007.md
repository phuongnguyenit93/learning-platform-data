# Reading Root Causes from Providers and Drivers While Preserving JPA Boundaries

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Knowledge group:** Errors and Recovery

A JPA application may execute just a simple call:

~~~java
entityManager.persist(product);
~~~

yet when saving data, actual errors originate across multiple layers: **JPA**, the **JPA provider** (e.g., Hibernate), the **JDBC driver**, the **database**, or the **transaction manager**. What reaches the application service may merely be a **PersistenceException**, **RollbackException**, or a Spring-translated exception, while details such as a UNIQUE constraint name, **SQLState**, or vendor error code sit deeper inside the cause chain.

Suppose two requests simultaneously create a Product with SKU **KB-001**. The database has a UNIQUE constraint and rejects the second INSERT:

~~~sql
CONSTRAINT uk_products_sku UNIQUE (sku)
~~~

The application might observe an illustrative structure:

~~~text
Spring DataIntegrityViolationException          (if using Spring)
    └─ Hibernate ConstraintViolationException    (provider-specific)
          └─ PostgreSQL PSQLException             (JDBC driver)
                SQLState = 23505
                constraint = uk_products_sku
~~~

On another technology stack, the exception chain, wrapper order, and exposed details **may differ**. Never write business services assuming there will always be exactly three layers with those exact class names.

**The goal of this article** is to teach you how to:
1. Find **useful root causes** across the cause chain and JDBC exception chain;
2. Distinguish **standard JPA errors**, **provider errors**, **driver/database errors**, and validation errors;
3. Interpret **SQLState**, vendor error codes, and constraint names without mistaking them for portable JPA contracts;
4. Isolate low-level inspection **inside an infrastructure adapter**, keeping domain/application code free of direct dependencies on Hibernate or PostgreSQL;
5. Classify errors accurately to **roll back**, **avoid wrong retries**, handle concurrency, and return proper API responses;
6. Write integration tests verifying real behavior at flush/commit rather than guessing by exception names.

**Core principle:** *Inspect deeply to diagnose; return a stable classification at the application boundary.* You do not need to hide provider/driver details completely, nor should vendor specifics leak throughout business code.

## 1. The Big Picture from a Persist Call to an SQL Error

### 1.1. Execution Layers

~~~text
HTTP Controller / Message Consumer
            |
            v
Application Service
            |
            v
Repository / JPA EntityManager
            |
            v
Jakarta Persistence API
            |
            v
JPA Provider (Hibernate / EclipseLink / ...)
            |
            v
JDBC API + Database Driver
            |
            v
Database Engine
  (constraints, locks, transactions, SQL execution)
            |
            +-- Returns SQLState/vendor code/diagnostics
            |
            v
JDBC SQLException / driver-specific exception
            |
            v
Provider exception + cause chain
            |
            v
JPA PersistenceException / transaction rollback wrapper
            |
            v
Spring DataAccessException (if framework translation active)
            |
            v
Application error policy
            |
            v
API response / retry / monitoring
~~~

Some layers may be absent or ordered differently. Jakarta Persistence does not require Hibernate; Spring is not required in pure JPA apps; JDBC errors do not always occur because Bean Validation or JPA mapping can reject operations before SQL is sent.

### 1.2. What Does the Standard API Standardize?

**Jakarta Persistence** standardizes entity mappings, EntityManager, query APIs, and many JPA-level exceptions/semantics. Examples:
- **jakarta.persistence.PersistenceException**;
- **jakarta.persistence.EntityExistsException**;
- **jakarta.persistence.OptimisticLockException**;
- **jakarta.persistence.PessimisticLockException**;
- **jakarta.persistence.LockTimeoutException**;
- **jakarta.persistence.QueryTimeoutException**;
- **jakarta.persistence.TransactionRequiredException**;
- **jakarta.persistence.RollbackException**;
- **jakarta.persistence.NoResultException**;
- **jakarta.persistence.NonUniqueResultException**.

JPA **does not fully standardize**:
- Internal Hibernate/EclipseLink exception class names;
- SQLState and vendor error codes across all DBs;
- How providers translate `SQLException`;
- English wording inside exception messages;
- Constraint names attached to causes;
- A fixed chain of exception wrappers;
- Whether a database error surfaces specifically at the `persist` line or at `commit`.

Therefore, the JPA contract should remain the primary reference in JPA-facing code; deeper details serve **diagnostics and adapter-level classification**.

### 1.3. Concrete UNIQUE Scenario

Entity:

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(
    name = "products",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uk_products_sku",
            columnNames = {"sku"}
        )
    }
)
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 64)
    private String sku;

    @Column(nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    protected Product() {}

    public Product(String sku, BigDecimal price) {
        this.sku = sku;
        this.price = price;
    }
}
~~~

Illustrative PostgreSQL DDL:

~~~sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(64) NOT NULL,
    price NUMERIC(12, 2) NOT NULL,

    CONSTRAINT uk_products_sku UNIQUE (sku)
);
~~~

If the database already has SKU **KB-001** and a new transaction attempts to INSERT the same SKU:

~~~sql
INSERT INTO products(sku, price)
VALUES ('KB-001', 100000.00);
~~~

PostgreSQL normally reports **SQLState 23505** (unique violation). The JPA provider may convert the error into a provider-specific constraint exception, and JPA/framework/transaction manager may wrap or translate it further.

**Note:** `@UniqueConstraint` is only DDL metadata. This scenario requires the **actual schema** to contain the UNIQUE constraint, not just the Java entity declaration.

### 1.4. Do Not Start with "What Failed at the `em.persist` Line?"

Depending on the ID generation strategy, `em.persist` may trigger an early INSERT; under another strategy or batching, SQL may be deferred until **flush** or **commit**. Investigation must trace **when DML actually executes** and **the transaction boundary**, not just the Java line calling `persist`.

## 2. Three Questions When Reading an Exception

When receiving a `Throwable` from a JPA write operation, ask in order:

1. **How is the error classified at the JPA/framework level?** Is it an optimistic conflict, lock acquisition failure, transaction required, missing result, or persistence failure?
2. **What is the deeper technical cause?** Are there `SQLException`, SQLState, vendor code, constraint name, or connection/timeout/deadlock diagnostics?
3. **What should the application do?** Roll back? Ask the user to fix input? Report a resource conflict? Perform bounded retries in a new transaction? Alert operations?

Never jump straight from a raw SQL message to an HTTP status. For instance, within the same integrity error family:
- A UNIQUE violation caused by two requests creating the same SKU → usually fits a business conflict;
- A FOREIGN KEY violation caused by a bug writing a wrong Category ID → may be an internal bug;
- A NOT NULL violation caused by an unsynchronized migration between DTO/entity/schema → may need a deployment fix;
- A CHECK violation caused by a user submitting a negative price → usually a validation failure if input came from a client.

One **SQLState class** alone does not identify who is responsible.

### 2.1. Exceptions Are Data, Not User-Facing Prose

Never return directly:

~~~text
ERROR: duplicate key value violates unique constraint
"uk_products_sku"
Detail: Key (sku)=(KB-001) already exists.
~~~

because the message can expose sensitive data, internal table/column names, or vary by language/driver.

Instead, map to a stable response:

~~~json
{
  "code": "PRODUCT_SKU_ALREADY_EXISTS",
  "field": "sku",
  "message": "Product code is already in use."
}
~~~

Operational logs can record controlled **SQLState, vendorCode, constraintName, correlationId**, without necessarily logging every raw parameter.

### 2.2. Classification Differs from Hiding

Preserving JPA boundaries does not mean ignoring root causes. An infrastructure adapter can understand Hibernate and PostgreSQL to diagnose accurately. Yet the application service only needs to receive classified failures such as **DuplicateProductSku** or **RetryableTransactionFailure**, instead of importing **org.postgresql.util.PSQLException** directly.

## 3. Standard JPA Exceptions to Recognize First

The table below describes common meanings in JPA; exact wrapper types and timing may vary by provider or transaction manager.

| Standard JPA Exception | Typical scenario | Handling direction |
|---|---|---|
| `PersistenceException` | General persistence failure, may wrap deeper cause | Inspect cause, roll back appropriately |
| `EntityExistsException` | Entity with same identity exists or collision detected | Do not automatically assume a field UNIQUE violation |
| `OptimisticLockException` | Version/optimistic check no longer matches | Roll back, reload/resolve, do not retry stale snapshot |
| `PessimisticLockException` | Failed to acquire pessimistic lock, transaction-level failure | Roll back, consider retry |
| `LockTimeoutException` | Pessimistic lock acquisition failed where provider uses statement-level rollback | Check DB state, usually roll back unit of work |
| `QueryTimeoutException` | Query exceeded time limit, not necessarily due to row locks | Investigate timeout layers/SQL, roll back appropriately |
| `TransactionRequiredException` | Operation requiring transaction called without one | Fix transaction boundary |
| `RollbackException` | Commit failed or transaction rolled back, may wrap cause | Read cause chain; do not treat as a business category |
| `NoResultException` | `getSingleResult` found no match | Normally does not mark transaction rollback solely for this error |
| `NonUniqueResultException` | `getSingleResult` returned multiple matches | Inspect query/data contract; do not confuse with DB UNIQUE violation |

### 3.1. `OptimisticLockException` Is Not SQL UNIQUE

~~~java
@Version
private Long version;
~~~

When A holds `version=4` while B already committed `version=5`, A can hit **`OptimisticLockException`** at merge/flush/commit. This is a **stale version** problem, not a database UNIQUE constraint, even though an SQL UPDATE underneath returned affected row count = 0.

Never map it to duplicate Product SKU simply because wording mentions "constraint" in another context.

### 3.2. `LockTimeoutException` Differs from `PessimisticLockException`

Under JPA semantics, **`LockTimeoutException`** applies when the provider determines a lock acquisition failure forces only a **statement** rollback, whereas **`PessimisticLockException`** is a failure causing the transaction to roll back / become rollback-only.

However, **JPA exception categories do not guarantee every database keeps the transaction usable afterward**. PostgreSQL, for example, marks the transaction aborted after a statement error unless an appropriate savepoint/recovery mechanism is used. In ordinary services, rolling back the entire unit of work after a lock failure is safer than trying to keep writing.

### 3.3. `QueryTimeoutException` Does Not Always Indicate Locks

A slow SELECT due to sorting, I/O, networking, or lock waiting can trigger a timeout reported via the provider. The name `QueryTimeoutException` alone does not tell you where the bottleneck sits. You need metrics, SQLState/causes, DB wait diagnostics, and timeout settings.

### 3.4. `NoResultException` Should Not Go Through SQL Classifiers

~~~java
Product result = em.createQuery(
    "select p from Product p where p.sku = :sku",
    Product.class
)
.setParameter("sku", "MISSING")
.getSingleResult();
~~~

When no row matches, this is a **valid Query API outcome**, not a database connection failure. Handle it at the repository/query boundary using `Optional` or a domain missing-resource policy. Do not inspect SQLState on every `NoResultException` and log ERROR.

### 3.5. `RollbackException` Is Usually a Wrapper, Not the Root Cause

~~~java
tx.commit();
~~~

can throw **`RollbackException`** when commit fails; the inner cause could be a validation error, constraint error, optimistic conflict, or something else. Logging only:

~~~text
RollbackException: Error while committing the transaction
~~~

loses the details needed to fix the problem. **Traverse the cause chain safely**, while maintaining stable classifications at the application layer.

## 4. Timing of Occurrence: `persist`, `flush`, `commit`

### 4.1. Sequence to Understand

~~~text
em.persist(entity)
       |
       +-- Entity enters persistence context
       |   may INSERT early depending on ID strategy
       |
       v
em.flush()
       |
       +-- Dirty checking / SQL DML
       +-- Bean Validation callbacks if integrated
       +-- Database constraints/locks/concurrency
       |
       v
tx.commit()
       |
       +-- May flush remaining changes
       +-- Database commit / deferred checks
       +-- Transaction manager decides success
~~~

Never assert that `persist` always withholds SQL or always sends SQL; JPA providers, ID generation, and batching alter timing.

### 4.2. Explicit Flush Establishes an Early Observation Point

~~~java
@Transactional
public void createProduct(CreateProductRequest request) {
    Product product = new Product(
        request.sku(), request.price()
    );

    entityManager.persist(product);
    entityManager.flush();
}
~~~

Flushing can cause NOT NULL/UNIQUE/CHECK violations to surface inside the method rather than after the method body returns. Yet **flush is not commit**. Some failures appear only at commit or in the transaction manager; therefore **never report "reliably saved" solely because flush succeeded**.

### 4.3. Spring Proxy Commits After the Method Body

In a typical `@Transactional` flow:
1. Proxy starts transaction;
2. Calls service method body;
3. Method body returns;
4. Proxy flushes/commits;
5. If commit fails, the exception surfaces **outside any `try/catch` inside the method body**.

This causes patterns that wrap `repository.save` in `try/catch` for `SQLException`/`PersistenceException` to miss the final exception. Place translation at an **appropriate transaction boundary** or separate repository/persistence translation responsibilities from outer error handlers after understanding where wrappers originate.

### 4.4. Commit-Time Exceptions Are Not Independent New Incidents

If a Hibernate JDBC exception is wrapped in `RollbackException` at commit, **do not log it twice as two unrelated incidents**. Log by correlation ID and keep enough details to link the root cause.

## 5. Cause Chain: Finding Useful Signals Instead of Just `getMessage`

### 5.1. `Throwable.getCause()`

A Java `Throwable` may hold a cause:

~~~java
Throwable cause = exception.getCause();
~~~

The cause reveals the lower-level exception that led to the current one, yet **there is no universal rule** that three `getCause()` calls always reach `SQLException` or a provider-specific exception.

Example:

~~~text
RollbackException
    |
    +-- PersistenceException
            |
            +-- org.hibernate.exception.ConstraintViolationException
                    |
                    +-- java.sql.SQLException
~~~

Another case might simply be:

~~~text
jakarta.persistence.OptimisticLockException
    |
    +-- provider-specific stale-state exception
~~~

**Absence of an `SQLException`** can still be a real persistence error: Bean Validation, mapping, transaction required, and optimistic lock failures need not involve a visible JDBC `SQLException` cause.

### 5.2. The Deepest Root Cause Is Not Always the Business-Deciding Layer

Suppose the deepest exception is:

~~~text
java.net.SocketException: Connection reset
~~~

while an intermediate wrapper is an `SQLException` with **SQLState class 08**. Both are useful; taking only the "deepest cause" can lose:
- SQLState on the intermediate `SQLException`;
- Constraint name inside the Hibernate exception;
- Transaction outcome on JPA `RollbackException`;
- Operation/repository name in an outer wrapper.

Hence collect **signals across multiple layers**, rather than returning only one terminal `Throwable`.

### 5.3. Do Not Hardcode Wrapper Depth

Wrong:

~~~java
SQLException sql =
    (SQLException) failure.getCause()
        .getCause().getCause();
~~~

This code can throw **`NullPointerException`** or **`ClassCastException`**, masking the real error and coupling to a provider version.

Better: traverse safely with a step limit and no fixed-layout assumptions.

### 5.4. Beyond Cause Lies `SQLException.nextException`

JDBC `SQLException` provides:

~~~java
SQLException next = sqlException.getNextException();
~~~

JDBC drivers can chain multiple `SQLException` instances via **`nextException`**, such as when batch statements fail. **`nextException` does not necessarily appear in the `Throwable.getCause()` chain.**

Thus writing only:

~~~java
while (cause.getCause() != null) {
    cause = cause.getCause();
}
~~~

can miss a crucial SQLState sitting inside JDBC **`nextException`**.

### 5.5. `BatchUpdateException`

In JDBC batching, you can encounter:

~~~java
java.sql.BatchUpdateException
~~~

carrying:
- Update counts for processed statements per JDBC behavior;
- Additional `SQLException` instances in the `nextException` chain;
- Vendor diagnostics for a specific statement.

**Do not infer** that all statements before the error committed. They may have run inside the transaction and will roll back afterward; examine auto-commit, driver, and DB behavior. When a batch fails, roll back the unit of work as appropriate before evaluating results.

### 5.6. Suppressed Exceptions

Java also has **`Throwable.getSuppressed()`**, often produced by `try-with-resources` cleanup. A suppressed exception helps reveal that closing/cleaning up a connection also failed; however, do not treat every suppressed exception as the primary cause of a DML error.

A diagnostics utility can inspect cause/next/suppressed within bounded guards, provided it:
- Never loops infinitely;
- Does not dump all raw messages to logs;
- Never lets untrusted exceptions produce unbounded lists;
- Preserves ordering/relationships among signals.

## 6. Portable Utility to Read SQLState and Vendor Codes

We can build a utility depending solely on **Java SE/JDBC**, importing neither Hibernate nor PostgreSQL. This is the first step in preserving clean boundaries: the generic scanner needs zero provider knowledge.

### 6.1. Diagnostic Result DTO

~~~java
package com.example.persistence.diagnostics;

public record SqlSignal(
    String sqlState,
    int vendorCode,
    String exceptionClass
) {}
~~~

`SqlSignal` intentionally omits **raw SQL**, **parameter values**, and **exception messages**. Those details can help in controlled debug environments, yet should not appear in default application APIs or telemetry.

### 6.2. Traversing Cause + JDBC nextException

~~~java
package com.example.persistence.diagnostics;

import java.sql.SQLException;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Set;

public final class SqlSignalScanner {

    private static final int MAX_VISITED = 64;

    private SqlSignalScanner() {}

    public static List<SqlSignal> scan(Throwable root) {
        if (root == null) {
            return List.of();
        }

        Deque<Throwable> pending = new ArrayDeque<>();
        Set<Throwable> seen = Collections.newSetFromMap(
            new IdentityHashMap<Throwable, Boolean>()
        );
        List<SqlSignal> signals = new ArrayList<>();

        pending.addLast(root);

        int visited = 0;
        while (!pending.isEmpty() && visited < MAX_VISITED) {
            Throwable current = pending.removeFirst();

            if (!seen.add(current)) {
                continue;
            }
            visited++;

            if (current instanceof SQLException sql) {
                signals.add(new SqlSignal(
                    sql.getSQLState(),
                    sql.getErrorCode(),
                    sql.getClass().getName()
                ));

                SQLException next = sql.getNextException();
                if (next != null) {
                    pending.addLast(next);
                }
            }

            Throwable cause = current.getCause();
            if (cause != null) {
                pending.addLast(cause);
            }
        }

        return List.copyOf(signals);
    }
}
~~~

Key design points:
- **`IdentityHashMap`-backed Set** distinguishes `Throwable` objects by identity, avoiding flawed `equals`/`hashCode` implementations;
- **`MAX_VISITED`** bounds traversal;
- **`SQLException.getNextException()`** is traversed explicitly;
- `cause` may be null;
- `sqlState` may be null, `vendorCode` may be 0;
- SQL messages are never turned into responses.

This utility **does not classify an error as retriable or a validation failure by itself**. It merely gathers JDBC signals for adapters and policy layers to consume.

### 6.3. If You Want to Traverse Suppressed Exceptions

You can add after processing `cause`:

~~~java
for (Throwable suppressed : current.getSuppressed()) {
    if (suppressed != null) {
        pending.addLast(suppressed);
    }
}
~~~

Keep traversal bounds, source ordering, and logging policies intact. Consider placing suppressed errors in a separate diagnostic channel rather than driving business decisions from them, since suppressed errors are usually secondary cleanup failures.

### 6.4. Do Not Blindly Pick "the First SQLState"

A chain can start with an outer `SQLException` carrying a null SQLState, while `nextException` carries the specific SQLState. Grabbing only the first element and concluding generic database error throws away the stronger signal.

Safe usage:
1. Collect all signals within bounds;
2. Prioritize meaningful SQLStates combined with other evidence;
3. Classify according to **the configured database dialect**;
4. Avoid inferring business intent from a bare error code without context.

### 6.5. Do Not Treat Class Names as Business Error Codes

~~~java
signal.exceptionClass()
~~~

is useful to identify the driver in diagnostics, yet business code should not compare strings against **`org.postgresql.util.PSQLException`** to decide "duplicate SKU." That couples the domain to one vendor and breaks under other exception translation paths.

## 7. SQLState, Vendor Error Code, and Constraint Name

### 7.1. `SQLException.getSQLState()`

JDBC provides:

~~~java
String state = sqlException.getSQLState();
~~~

SQLState is typically a **five-character** string per SQL/DBMS conventions, such as **23505** in PostgreSQL for unique violations. The first two characters generally denote the class:

~~~text
23xxx → integrity constraint violation
40xxx → transaction rollback-related conditions
08xxx → connection exception
~~~

However, **detailed interpretation of specific codes depends on the database**, and not every driver populates SQLState; it can be null.

### 7.2. `SQLException.getErrorCode()`

~~~java
int vendorCode = sqlException.getErrorCode();
~~~

Vendor codes come from the driver/database; a numeric code in SQL Server, MySQL, or Oracle does not mean the same thing in another database.

Never share one vendor-code lookup table across all DBMSs.

### 7.3. Constraint Name

A UNIQUE/CHECK/FK error sometimes carries a constraint name such as **`uk_products_sku`**. This is a strong signal for choosing a specific error code, since SQLState **23505** could be a duplicate SKU, duplicate email, duplicate external reference, or another constraint.

However, constraint names:
- Are not exposed by standard JDBC via one portable `SQLException` method;
- May sit inside a provider exception, vendor server-error object, or message text;
- May be null, renamed across migrations, or differ in casing;
- Require an allowlist/trusted mapping before influencing responses;
- Are not guaranteed to be exposed by every driver.

### 7.4. Common PostgreSQL Code Table

| SQLState | Common PostgreSQL meaning | Initial response to consider |
|---|---|---|
| 23505 | `unique_violation` | Identify which constraint, consider conflict |
| 23503 | `foreign_key_violation` | Check reference/operation and API contract |
| 23502 | `not_null_violation` | Check input, mapping, schema drift |
| 23514 | `check_violation` | Check DB business invariant |
| 40001 | `serialization_failure` | Roll back, retry new transaction if safe |
| 40P01 | `deadlock_detected` | Roll back, bounded retry if appropriate |
| 55P03 | `lock_not_available` | Lock contention/NOWAIT, check retry policy |
| 57014 | `query_canceled` | Timeout or cancellation, investigate source |
| 08006 | `connection_failure` | Connection/DB availability, do not equate with input error |

**These are PostgreSQL examples**, not a table of "standard JPA codes." They support diagnostics and policies for a specific dialect, rather than mechanically dictating HTTP statuses.

### 7.5. Other Vendor Code Examples

| Database | Example | Common meaning |
|---|---|---|
| MySQL | Error 1062 | Duplicate entry / unique constraint |
| SQL Server | Error 2627 or 2601 | Unique/duplicate key violation |
| Oracle | ORA-00001 (vendor code 1) | Unique constraint violated |
| PostgreSQL | SQLState 23505 | Unique violation |

Do not assume MySQL, SQL Server, or Oracle SQLStates use identical detailed codes to PostgreSQL. Check your actual driver/provider version and write dialect-specific integration tests.

### 7.6. SQLState Class 23 Alone Does Not Say Which Field Failed

If you receive:

~~~text
SQLState = 23505
~~~

you may suspect a unique constraint violation in PostgreSQL, yet to return **PRODUCT_SKU_ALREADY_EXISTS**, verify:
- The operation was creating/updating a Product;
- The constraint is **`uk_products_sku`** or equivalent reliable evidence;
- Database and schema match;
- Business mapping applies.

If the constraint cannot be distinguished, return a general error category and log diagnostics to add mapping later—**do not guess the `sku` field**.

### 7.7. Do Not Parse Localized Messages as a Primary Protocol

Wrong:

~~~java
if (error.getMessage().contains("duplicate key")) {
    return "PRODUCT_SKU_ALREADY_EXISTS";
}
~~~

Messages change across DBMS versions, locales, driver exception wrappers, provider translations, renamed constraints/columns, and batching.

Prefer **structured codes and constraint metadata** backed by tests. Message parsing can at most be a bounded, monitored fallback inside an adapter for a pinned vendor/version—never a core domain contract.

## 8. Provider-Specific Diagnostics: Read Hibernate Without Coupling the Domain

Hibernate is a popular JPA provider. On SQL errors, Hibernate defines dedicated exception classes such as:

~~~text
org.hibernate.JDBCException
org.hibernate.exception.ConstraintViolationException
org.hibernate.exception.LockAcquisitionException
org.hibernate.exception.JDBCConnectionException
org.hibernate.exception.SQLGrammarException
~~~

These help diagnostics, yet **they are not part of the Jakarta Persistence API**. Moving a codebase to EclipseLink or upgrading Hibernate may alter those classes, methods, or wrappers.

### 8.1. Hibernate `ConstraintViolationException` Differs from Bean Validation

There are **two classes with nearly identical names**:

~~~java
jakarta.validation.ConstraintViolationException
~~~

and:

~~~java
org.hibernate.exception.ConstraintViolationException
~~~

Comparison table:

| Exception | Layer | Error source |
|---|---|---|
| `jakarta.validation.ConstraintViolationException` | Jakarta Bean Validation | Object violates `@NotNull`, `@Size`, `@PositiveOrZero`... during validation |
| `org.hibernate.exception.ConstraintViolationException` | Hibernate ORM | JDBC/database integrity constraint violation, e.g., UNIQUE, FK, CHECK |
| `java.sql.SQLException` | JDBC driver/DB | SQLState, vendorCode, nextException |
| `org.springframework.dao.DataIntegrityViolationException` | Spring data access abstraction | Framework translation of integrity errors from underlying persistence |

Never import Hibernate ORM's `ConstraintViolationException` by mistake to handle an invalid `@Valid` DTO, nor expect a Jakarta Bean Validation exception to carry an `SQLException` cause.

### 8.2. Hibernate `JDBCException` Exposes JDBC Signals

In Hibernate versions providing the API, Hibernate **`JDBCException`** exposes:
- **`getSQLException()`**;
- **`getSQLState()`**;
- **`getErrorCode()`**;
- Possibly SQL statement details;
- Additional constraint metadata on certain subclasses.

Example code **intended solely for a Hibernate infrastructure adapter**:

~~~java
import org.hibernate.JDBCException;

public final class HibernateJdbcProbe {

    public static void inspect(JDBCException ex) {
        String sqlState = ex.getSQLState();
        int vendorCode = ex.getErrorCode();

        java.sql.SQLException jdbc = ex.getSQLException();

        // Send structured diagnostics to logs only.
        // Never send raw SQL/parameters to clients.
    }
}
~~~

When this class resides in an **`infrastructure-hibernate`** module, the core domain and application services remain unaware of Hibernate `JDBCException`.

### 8.3. Reading Constraint Names from Hibernate

A dedicated adapter can inspect:

~~~java
package com.example.infrastructure.hibernate;

import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Optional;
import java.util.Set;

public final class HibernateConstraintProbe {

    private HibernateConstraintProbe() {}

    public static Optional<String> findConstraintName(
            Throwable root) {

        Set<Throwable> visited =
            Collections.newSetFromMap(
                new IdentityHashMap<Throwable, Boolean>()
            );

        Throwable current = root;
        int steps = 0;

        while (current != null
                && steps++ < 64
                && visited.add(current)) {

            if (current instanceof
                    org.hibernate.exception.ConstraintViolationException ex) {
                return Optional.ofNullable(
                    ex.getConstraintName()
                );
            }

            current = current.getCause();
        }

        return Optional.empty();
    }
}
~~~

This function uses Hibernate-specific APIs. It can return **`Optional.empty()`** because constraint names are not always determined by the provider/driver. Never assume every Hibernate integrity exception carries a non-null constraint name.

For complex exception chains involving `nextException` or multiple branches, a production adapter may need traversal like `SqlSignalScanner`. The snippet above focuses on boundary separation, not guaranteeing coverage of every wrapper layout across all versions.

### 8.4. Do Not Use `EntityManager.unwrap` to Handle Every Error

JPA allows:

~~~java
Session session = em.unwrap(Session.class);
~~~

when using Hibernate's `Session` API. Yet `unwrap`:
- Enters a **provider-specific API**;
- Is not needed to walk `Throwable.getCause()`;
- Should not be invoked across every repository merely for diagnostics;
- Can break portability to other JPA providers.

Confine such usage to adapters when a Hibernate-specific capability is truly required.

### 8.5. `SQLGrammarException` Is Not Always "Invalid SQL Syntax"

Provider-specific **`SQLGrammarException`** can surface because a table/column is missing, schema/privileges are wrong, dialect differs, or SQL syntax fails on that DB. Do not translate the class name straight into "bad SQL syntax" for clients when the root cause is a missing table migration.

Inspect SQLState/vendor diagnostics alongside schema metadata and generated SQL.

### 8.6. Classify Using Standard APIs First

A classifier prioritizes JPA semantics:

~~~java
if (failure instanceof OptimisticLockException) {
    // Optimistic conflict.
}
~~~

and turns to Hibernate/`SQLException` only when finer detail is required. Still, if `OptimisticLockException` is wrapped inside `RollbackException`, walk the cause chain instead of checking `instanceof` solely on the outermost exception.

### 8.7. When Upgrading Hibernate Versions

An upgrade can alter:
- Exception conversion strategies;
- Exception unwrapping behavior;
- Provider-specific API names or packages;
- Presence/absence of constraint names;
- Batch exception layouts;
- Flush/commit timing.

Use integration tests to verify **public error categories**, not just unit tests mocking a Hibernate exception constructor.

## 9. Spring Data JPA: Exception Translation Adds Another Layer

In Spring Data JPA applications, the framework provides **persistence exception translation** converting low-level persistence errors into **`org.springframework.dao.DataAccessException`** and its subclasses.

### 9.1. Common Hierarchy Example

~~~text
DataAccessException
    |
    +-- DataIntegrityViolationException
    |      |
    |      +-- DuplicateKeyException (when recognized)
    |
    +-- OptimisticLockingFailureException
    |      |
    |      +-- ObjectOptimisticLockingFailureException
    |
    +-- PessimisticLockingFailureException
    |
    +-- CannotAcquireLockException
    |
    +-- QueryTimeoutException
    |
    +-- DataAccessResourceFailureException
~~~

This is an **illustration of Spring classification**, not a promise that every provider/driver mapping lands on the exact same subclass. Note that **`QueryTimeoutException`** shares a simple class name across Spring and JPA in different packages.

### 9.2. `@Repository` and the Translation Boundary

Spring can translate exceptions on beans managed as repositories depending on enablement and exception-translation post-processor/configuration.

~~~java
@Repository
public class JpaProductRepository {
    @PersistenceContext
    private EntityManager em;

    // ...
}
~~~

However, a transaction error surfacing when a `@Transactional` proxy **commits after the method body** can have a different wrapper/handling path than an exception thrown inside a repository method. Do not assume `@Repository` guarantees every exception everywhere becomes the exact same `DataAccessException`.

### 9.3. Spring `DataIntegrityViolationException`

~~~java
import org.springframework.dao.DataIntegrityViolationException;
~~~

It can cover:
- NOT NULL;
- CHECK;
- UNIQUE;
- FOREIGN KEY;
- Other framework-recognized integrity conditions.

Hence code like:

~~~java
catch (DataIntegrityViolationException ex) {
    throw new DuplicateSkuException();
}
~~~

is **overly broad** when the same operation can also violate CHECK, FK, or a different UNIQUE constraint. Returning `DuplicateSku` requires reliable mapping via constraint metadata and business context.

### 9.4. Spring `ObjectOptimisticLockingFailureException`

Spring commonly translates stale `@Version` failures into **`ObjectOptimisticLockingFailureException`**. At the application boundary, the key action is **optimistic conflict** handling (reload/resolve), never blindly retrying the detached snapshot.

Do not hunt backward for an SQLState to classify an optimistic failure when JPA/Spring already supplies clearer semantics.

### 9.5. Spring Persistence Exceptions Are Not Domain Exceptions

**`DataAccessException`** is a Spring abstraction, not a mandatory domain contract.

An application layer avoiding Spring coupling can receive its own stable exceptions:

~~~java
public class DuplicateProductSku
        extends RuntimeException {

    public DuplicateProductSku(Throwable cause) {
        super("PRODUCT_SKU_ALREADY_EXISTS", cause);
    }
}
~~~

Preserve **`cause`** for infrastructure logging/diagnostics, while API responses never serialize causes or stack traces.

### 9.6. Avoid Catching Every RuntimeException and "Translating" It into a DB Error

Wrong:

~~~java
try {
    repository.save(product);
} catch (RuntimeException ex) {
    throw new DatabaseUnavailableException(ex);
}
~~~

This maps programming bugs (`IllegalArgumentException`, `NullPointerException`) and domain validation errors into "database unavailable." Any translation must rely on validated exception semantics/signals and let everything else **propagate as an unexpected failure**.

## 10. Jakarta Bean Validation Is a Separate Branch of the Error Tree

### 10.1. `@NotNull` Before the DB

~~~java
@NotNull
@PositiveOrZero
private BigDecimal price;
~~~

When Bean Validation runs on a request DTO or during the JPA lifecycle, negative prices can be rejected **before any SQL INSERT/UPDATE reaches the database**.

In that case there may be no:
- `SQLException`;
- SQLState;
- Vendor error code;
- Database constraint name.

Do not build an `ErrorTranslator` requiring every failure to carry a JDBC signal; it must handle **non-SQL failures** cleanly.

### 10.2. Running `Validator.validate` Returns Violations

~~~java
Set<ConstraintViolation<Product>> violations =
    validator.validate(product);
~~~

Normal `validate` calls return a set of violations. The application may throw **`jakarta.validation.ConstraintViolationException`** if it treats violations as exceptions.

Never confuse Jakarta Bean Validation violation sets with Hibernate ORM SQL constraint diagnostics.

### 10.3. Java-Valid Data Can Still Violate DB Constraints

Two requests both pass `@NotBlank` on SKU, yet share the same SKU. They can:
1. Both validate cleanly;
2. Both check that the SKU does not exist;
3. Both attempt INSERT;
4. One commits;
5. The other is rejected by the UNIQUE constraint.

This is a **concurrency race** that application-level validation/prechecks cannot solve. SQL UNIQUE and transaction conflict handling remain essential.

### 10.4. Schema Drift Also Causes Integrity Errors

An entity with `@Column(nullable=false)` against an unmigrated DB schema can mismatch. Conversely, a new DB CHECK constraint paired with an older Java validator permitting old values will fail at SQL commit time.

Before mapping a DB CHECK violation to "invalid user input," confirm **whether Java and DB rules are synchronized**.

### 10.5. Handling Bean Validation Differs from Handling DB Errors

| Source | Primary signal | Usually appropriate policy |
|---|---|---|
| Request DTO `@Valid` | Structured field violations | 400/422 per contract |
| Domain method | Domain-specific exception | Contextual business error |
| JPA lifecycle Bean Validation | Jakarta `ConstraintViolationException` | Roll back and return validation error if input-controlled |
| DB NOT NULL/CHECK | SQLState + constraint metadata | Distinguish client input vs. bug/schema drift |
| DB UNIQUE | SQLState + constraint | Business conflict if matching business key |
| DB FK | SQLState + constraint | Missing reference/concurrency/bug depending on operation |

### 10.6. Do Not Log All Sensitive Field Values

Bean Validation violations can carry `invalidValue`, and SQL error details can contain key values. Emit sanitized field names/errors in responses and avoid logging raw passwords, tokens, account numbers, or personal data.

## 11. Designing Boundaries: Application Knows Error Categories, Adapter Knows Drivers

A Ports & Adapters-oriented design:

~~~text
              Domain / Application
                |
                | ProductRepository port
                v
         Persistence abstraction
                ^
                |
          Infrastructure adapter
          (JPA EntityManager)
                |
                +-- Jakarta Persistence exceptions
                +-- Hibernate diagnostics
                +-- JDBC SQLException
                +-- PostgreSQL SQLState/vendor diagnostics
                |
                v
           Failure translator
                |
                v
       Stable application failure categories
                |
                v
           API/error policy
~~~

Goal: **the domain imports neither Hibernate nor PostgreSQL**, while infrastructure retains deep technical inspection to produce meaningful error categories.

### 11.1. Define Stable Error Categories

Example:

~~~java
package com.example.application.errors;

public enum PersistenceProblem {
    DUPLICATE_PRODUCT_SKU,
    INTEGRITY_CONSTRAINT,
    OPTIMISTIC_CONFLICT,
    LOCK_CONTENTION,
    TRANSIENT_TRANSACTION,
    DATABASE_UNAVAILABLE,
    UNKNOWN_PERSISTENCE_FAILURE
}
~~~

These enum constants are an **application contract**, distinct from Jakarta Persistence exceptions and insulated from renames when changing Hibernate or drivers.

### 11.2. You Do Not Have to Expose SQLState on Application APIs

An error result:

~~~java
package com.example.application.errors;

public record ClassifiedPersistenceFailure(
    PersistenceProblem problem,
    String diagnosticId
) {}
~~~

lets the application decide handling based on **`problem`**, while `correlation`/`diagnosticId` links back to detailed logs.

If the application needs metadata to evaluate retries, add a stable **`retryCategory`**; never let services inspect `SQLState="40001"` directly and blindly retry a non-idempotent payment.

### 11.3. Wrap with Cause When Stack Traces Are Needed

~~~java
public final class DuplicateProductSkuException
        extends RuntimeException {

    public DuplicateProductSkuException(Throwable cause) {
        super("PRODUCT_SKU_ALREADY_EXISTS", cause);
    }
}
~~~

Keeping `cause` helps logging. Never auto-serialize **`Throwable`** into HTTP responses or message buses.

### 11.4. Translate Errors in One Controlled Place

Options include:
- A **JPA repository adapter** wrapping failures raised inside persistence calls;
- A **transaction boundary decorator** that also sees commit-time errors;
- An **outer exception handler** classifying and formatting API responses post-rollback;
- A layered combination with clear ownership: adapters collect diagnostics, outer boundaries choose responses.

Avoid building multiple independent translators in controllers, services, and repositories inspecting SQLState inconsistently and returning conflicting codes.

### 11.5. Commit Boundaries Make Transaction-Level Translation Essential

In Spring, when `@Transactional` wraps a service method, commit occurs in the proxy outside the method. A `try/catch` inside a repository adapter may miss commit-time exceptions.

Design options:
1. Use transaction orchestration ensuring failures are classified wherever they surface;
2. Leverage framework exception translation where appropriate;
3. Have an outer web/message boundary handle propagated failures post-transaction;
4. Provide diagnostic utilities capable of reading JPA/Spring/provider/`SQLException` cause chains without assuming a fixed wrapper layout.

### 11.6. "JPA Boundaries" Does Not Mean Giving Up Higher Abstractions

If the business action is "register a unique SKU," the service simply calls:

~~~java
productRepository.create(product);
~~~

The repository port can throw **`DuplicateProductSkuException`** on the corresponding constraint violation. Business code remains unaware of **SQLState 23505**, **`getConstraintName()`**, or **`SQLException.getNextException()`**.

When business rules distinguish "duplicate SKU" from "database connection lost," the adapter returns distinct stable classifications. Keeping boundaries means **verified semantic translation**, not blindly renaming exceptions.

## 12. Sample Infrastructure Classifier: PostgreSQL Illustration

This section combines the principles into an implementable example. The goal is **not** a universal translation library for every database, but illustrating how to turn **low-level signals** inside an adapter into **stable categories**.

### 12.1. Port for Reading Constraint Names

A small interface:

~~~java
package com.example.infrastructure.persistence;

import java.util.Optional;

public interface ConstraintNameProbe {
    Optional<String> find(Throwable failure);
}
~~~

A Hibernate implementation can delegate to **`HibernateConstraintProbe.findConstraintName(failure)`** from section 8, while other providers can supply their own implementations or return empty.

**This interface lives in persistence infrastructure**, not the business domain. The domain knows nothing about physical constraint names.

### 12.2. Traversing JPA Exception Types Across Wrappers

~~~java
package com.example.infrastructure.persistence;

import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

public final class CauseTypes {

    private CauseTypes() {}

    public static boolean contains(
            Throwable root,
            Class<? extends Throwable> type) {

        Set<Throwable> seen = Collections.newSetFromMap(
            new IdentityHashMap<Throwable, Boolean>()
        );

        Throwable current = root;
        int steps = 0;

        while (current != null
                && steps++ < 64
                && seen.add(current)) {

            if (type.isInstance(current)) {
                return true;
            }

            current = current.getCause();
        }

        return false;
    }
}
~~~

This helper walks the **`getCause` chain**, omitting `SQLException.nextException` unlike `SqlSignalScanner`. For locating JPA exception types inside standard wrappers, that is usually sufficient; to cover complex graphs uniformly, use a bounded general graph traversal.

### 12.3. Sample PostgreSQL Error Classifier

~~~java
package com.example.infrastructure.persistence;

import com.example.application.errors.PersistenceProblem;
import com.example.persistence.diagnostics.SqlSignal;
import com.example.persistence.diagnostics.SqlSignalScanner;

import jakarta.persistence.LockTimeoutException;
import jakarta.persistence.OptimisticLockException;
import jakarta.persistence.PessimisticLockException;
import jakarta.persistence.QueryTimeoutException;

import java.util.List;
import java.util.Optional;

public final class PostgresPersistenceClassifier {

    private final ConstraintNameProbe constraintProbe;

    public PostgresPersistenceClassifier(
            ConstraintNameProbe constraintProbe) {
        this.constraintProbe = constraintProbe;
    }

    public PersistenceProblem classify(Throwable failure) {
        // JPA semantics take precedence over guessing from SQLState.
        if (CauseTypes.contains(
                failure, OptimisticLockException.class)) {
            return PersistenceProblem.OPTIMISTIC_CONFLICT;
        }

        if (CauseTypes.contains(
                failure, PessimisticLockException.class)
                || CauseTypes.contains(
                    failure, LockTimeoutException.class)) {
            return PersistenceProblem.LOCK_CONTENTION;
        }

        List<SqlSignal> signals =
            SqlSignalScanner.scan(failure);

        Optional<String> constraint =
            constraintProbe.find(failure);

        boolean uniqueViolation = hasSqlState(
            signals, "23505"
        );

        if (uniqueViolation
                && constraint
                    .filter("uk_products_sku"::equals)
                    .isPresent()) {
            return PersistenceProblem.DUPLICATE_PRODUCT_SKU;
        }

        if (hasSqlState(signals, "23503")
                || hasSqlState(signals, "23502")
                || hasSqlState(signals, "23514")
                || uniqueViolation) {
            return PersistenceProblem.INTEGRITY_CONSTRAINT;
        }

        if (hasSqlState(signals, "40001")
                || hasSqlState(signals, "40P01")) {
            return PersistenceProblem.TRANSIENT_TRANSACTION;
        }

        if (hasSqlState(signals, "55P03")) {
            return PersistenceProblem.LOCK_CONTENTION;
        }

        if (signals.stream().anyMatch(s ->
                s.sqlState() != null
                && s.sqlState().startsWith("08"))) {
            return PersistenceProblem.DATABASE_UNAVAILABLE;
        }

        // Query timeout may not surface as an SQL signal.
        if (CauseTypes.contains(
                failure, QueryTimeoutException.class)) {
            return PersistenceProblem.TRANSIENT_TRANSACTION;
        }

        return PersistenceProblem.UNKNOWN_PERSISTENCE_FAILURE;
    }

    private static boolean hasSqlState(
            List<SqlSignal> signals,
            String expected) {

        return signals.stream()
            .anyMatch(s ->
                expected.equals(s.sqlState()));
    }
}
~~~

This is a **sample PostgreSQL classifier**, not a complete automatic business classifier. Keep in mind:

- **`DUPLICATE_PRODUCT_SKU`** is chosen only when both SQLState `23505` and the trusted constraint name **`uk_products_sku`** are confirmed.
- Without the constraint name, the error falls back to **`INTEGRITY_CONSTRAINT`** rather than guessing SKU.
- **`TRANSIENT_TRANSACTION`** is only a **category eligible for retry evaluation**, not an unconditional command to auto-retry.
- Query timeout is grouped for policy evaluation; real systems may want a dedicated category if API contracts distinguish timeouts from serialization/deadlocks.
- Database connection errors do not guarantee the transaction did not commit.
- For MySQL, SQL Server, or Oracle, build a separate dialect adapter instead of reusing PostgreSQL codes blindly.
- **Spring-translated exceptions** lacking deeper JPA/`SQLException` causes may need direct checks in a Spring adapter.

### 12.4. SQLState Class 40 Does Not Make Every Operation Safe to Retry

A **`serialization_failure`** or **`deadlock_detected`** may require re-running the entire transaction. Yet if the transaction called an external payment API or sent an email before commit, re-running the whole operation can duplicate side effects.

Therefore classifiers/callers **must never** do:

~~~java
if (problem == TRANSIENT_TRANSACTION) {
    while (true) {
        service.executeAgain();
    }
}
~~~

Idempotency, retry budgets, backoff, and clear transaction boundaries are required.

### 12.5. Spring Adapters Can Incorporate Spring Semantics

In Spring Data JPA projects, before or after reading JPA/SQL signals, an adapter can recognize:

~~~java
org.springframework.orm.ObjectOptimisticLockingFailureException
~~~

or subclasses in the Spring DAO package depending on version. They assist classification when underlying causes are not preserved as expected.

Still, **never turn every `DataAccessException` into `DATABASE_UNAVAILABLE`**: unique constraint violations, optimistic conflicts, deadlocks, and pool starvation carry distinct policies.

### 12.6. Do Not Let a Classifier Replace the Transaction Manager

A classifier tells you **which group an error belongs to**. It does not:
- Roll back transactions;
- Mark transactions rollback-only;
- Clear/close EntityManagers;
- Reconcile external side effects;
- Guarantee idempotency;
- Determine whether commit succeeded after connection loss.

Those responsibilities belong to the transaction/application workflow. Never lump everything into one giant catch block and claim "recovery complete."

## 13. Transaction Recovery Matters More Than Exception Names

Even with accurate root-cause diagnosis, a system breaks if it recovers transactions improperly.

### 13.1. Should You Keep Using EntityManager After `PersistenceException`?

A persistence failure at flush/commit can cause:
- Transaction marked rollback-only;
- DB transaction in aborted state;
- Persistence context holding managed state out of sync with DB;
- Incomplete SQL batching state;
- Invalid JDBC connection.

Common safe practice: **roll back the failed unit of work**, then create a **new transaction** and fresh context for subsequent processing. Do not call `em.clear` to salvage a broken transaction when DB/session state is uncertain.

### 13.2. Jakarta Persistence `EntityTransaction` Pattern

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Product p = new Product(
        "KB-001",
        new BigDecimal("100000.00")
    );

    em.persist(p);
    em.flush();

    tx.commit();
} catch (RuntimeException failure) {
    if (tx.isActive()) {
        try {
            tx.rollback();
        } catch (RuntimeException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
    }

    // Log per policy or rethrow here
    // so an outer boundary can classify the cause.
    throw failure;
} finally {
    em.close();
}
~~~

This snippet is for **resource-local transactions**. Under JTA/Spring transaction management, never mix `em.getTransaction()` with container/framework-managed transactions; let the respective transaction manager handle rollback/cleanup.

### 13.3. Why `addSuppressed` When Rollback Also Fails?

If an INSERT triggers an integrity violation and subsequent rollback fails because the connection died, throwing only `rollbackFailure` hides the primary error.

~~~java
failure.addSuppressed(rollbackFailure);
~~~

preserves the primary exception while retaining the secondary rollback failure. Diagnostic tools can inspect suppressed exceptions as needed.

### 13.4. Spring `@Transactional` and Propagation

~~~java
@Transactional
public void createProduct(CreateProductRequest input) {
    // JPA writes ...
}
~~~

In Spring, runtime exceptions crossing the transactional boundary trigger rollback under default rules. If code **catches and swallows the exception**:

~~~java
@Transactional
public void createProduct(CreateProductRequest input) {
    try {
        repository.save(...);
    } catch (DataIntegrityViolationException ex) {
        log.warn("Duplicate?", ex);
        // No rethrow, keep processing?
    }
}
~~~

the transaction may already be rollback-only or the DB connection unusable while the method tries to return normally. Never do that. To return a controlled error, throw an appropriate domain/application exception or mark rollback-only per transaction policy.

### 13.5. `LockTimeoutException` and Rollback Scope

JPA defines statement-level semantics for `LockTimeoutException`, yet a DB may abort the transaction after a statement error. Translating the exception type does not alter DB state. For reliable services, normally roll back the entire business transaction when failing to acquire a lock and decide whether to retry in a **new transaction**.

### 13.6. Optimistic Conflicts Are Not Places to "Keep Flushing"

If A holds Product `version=4` and B committed `version=5`, A's flush throws `OptimisticLockException`. Do not do:

~~~java
catch (OptimisticLockException ex) {
    em.refresh(staleProduct);
    em.flush(); // Keep trying in a broken transaction.
}
~~~

Roll back, read current state in a new transaction, verify intent and resolvability, and only then retry. Some conflicting edits cannot be auto-merged and require user resolution.

### 13.7. Commit Failure Due to Connection Loss: Outcome May Be Unknown

A particularly dangerous scenario:
1. Application sends COMMIT;
2. Database commits successfully;
3. Connection drops before the client receives acknowledgment;
4. JPA/driver throws a connection/transaction exception.

The caller must never assume "an exception occurred, so the DB definitely did not commit." **The commit outcome can be indeterminate at the caller.**

For critical operations:
- Use an **idempotency key/request ID**;
- Back the request ID with a UNIQUE constraint;
- Support **reconciliation** of state by ID;
- Never resend payments/transfers without checking;
- Consider transactional outboxes for side effects.

### 13.8. Rollback Failing Is Not Proof That Commit Failed

During connection loss at commit time, calling rollback can fail too because the connection is gone. The application needs a **reconciliation protocol** rather than assuming a failed rollback call means the DB rolled back.

### 13.9. Retries Must Sit Outside the Failed Transaction

~~~text
Attempt #1
  open tx A
  execute business command
  → serialization failure
  rollback tx A

Backoff, retry budget
  |
  v
Attempt #2
  open NEW tx B
  reload current state
  reapply idempotent intent
  commit / rollback
~~~

**Never retry on the same stale EntityManager/transaction** by calling `repository.save` again inside a catch block.

## 14. Retry Classification by Failure Type

### 14.1. Not All Errors Are Retriable

| Error type | Auto-retry? | Why |
|---|---|---|
| Duplicate Product SKU | Usually no, if client sends same SKU | Persistent data/business conflict |
| NOT NULL/CHECK invalid input | No | Input/rule must be fixed |
| FOREIGN KEY missing reference | Not by default | May be bad request or race; needs inspection |
| `OptimisticLockException` | Do not retry same stale snapshot | Needs reload/resolve |
| Deadlock victim | Possible, bounded | Transaction aborted due to contention |
| Serialization failure | Possible, bounded | Must re-run entire transaction |
| Lock wait timeout | Possible, bounded | Row locked; avoid retry storms |
| Query timeout from expensive query | Not by default | Retrying can worsen load |
| Connection failure before starting transaction | Possible depending on availability | Must distinguish from unknown commit outcome |
| Connection failure during commit | No blind retry | DB may have committed |
| Mapping/schema mismatch | No | Fix deployment/migration |
| Authorization/domain violation | No | Not a transient DB failure |

### 14.2. Retry Count and Backoff

A practical policy might include:
- Maximum 2–3 attempts for a small idempotent operation;
- Backoff with jitter;
- Never hold transactions open while sleeping for backoff;
- Reload current data inside the fresh attempt;
- Stop when the request/transaction deadline lacks budget;
- Emit metrics on retry counts and causes;
- Never retry permanent integrity/validation errors.

Numbers are design examples, not Jakarta Persistence rules.

### 14.3. Deadlocks Differ from Lock Timeouts

Deadlock:

~~~text
Tx A holds Row#1, waits for Row#2
Tx B holds Row#2, waits for Row#1
           → wait-for cycle
~~~

The database can proactively pick a victim. Lock timeout merely indicates a lock was not granted within the wait limit; both can produce retriable transaction failures, yet root causes and tuning differ. Consistent lock ordering and shorter transactions help reduce deadlocks.

### 14.4. Serialization Failures Require Re-Running the Entire Decision

If a transaction:
1. Reads stock;
2. Checks stock sufficiency;
3. Writes a reservation;
4. Decrements stock;

after a serialization failure, do not re-run just the final UPDATE. **Reload current data and re-evaluate business rules** inside a fresh transaction.

### 14.5. Idempotency for Requests with Side Effects

If a caller submits an order request twice due to response timeout, the service contract must recognize the duplicate request. A UNIQUE `request_id` or matching business key lets you return the existing outcome instead of creating duplicate transactions.

**Reading SQLState accurately alone does not guarantee exactly-once behavior.**

## 15. Real-World Error Scenarios and Tracing Root Causes

### 15.1. Duplicate SKU from UNIQUE

**Context:** Client creates a Product with `sku="KB-001"`, which already exists in the DB.

~~~sql
INSERT INTO products (sku, price)
VALUES ('KB-001', 100000.00);
~~~

PostgreSQL normally reports **23505**. The adapter confirms **`uk_products_sku`**, then translates to **`DUPLICATE_PRODUCT_SKU`**. Do not retry the same data as a transient error.

Checks:
- Does the UNIQUE constraint actually exist in the schema?
- Is uniqueness scoped by tenant, case folding/collation, or normalization?
- Did concurrent transactions invalidate a pre-check?
- Did the client pass an idempotency key?
- Is the constraint name still accurate after migrations?

### 15.2. FOREIGN KEY Violated When Deleting Parent

**Context:** A Customer still has PurchaseOrders; the service tries to DELETE the customer. DB FK with `ON DELETE RESTRICT`/`NO ACTION` rejects it.

PostgreSQL typically yields SQLState **23503**, yet the policy is not "customer not found":
- Parent exists;
- Child references block deletion;
- Business rules forbid deleting customers with orders;
- Or soft-delete/archival is required.

The adapter should inspect the FK constraint name; the application can return a conflict per business rules. Never retry infinitely.

### 15.3. `CHECK(price >= 0)` Violated

**Context:** ETL or faulty code writes `price=-100`.

~~~sql
UPDATE products
SET price = -100
WHERE id = 42;
~~~

PostgreSQL can return **23514**. Distinguish:
- Invalid user input;
- Bypassed domain validation;
- Mismatched mapping/DDL rules;
- Faulty external data import;
- Updated rule where older Java code still emits old values.

If sourced from a user, return a suitable validation error; if from an internal ETL, quarantine/repair the data instead of blaming the client.

### 15.4. NOT NULL from Schema Drift

**Context:** DB adds `NOT NULL` to `order_status`; older application code still sends NULL.

PostgreSQL can return **23502**. This may be a schema/app rollout mismatch rather than client-fixable validation. Check:
- Were migrations applied?
- Does the DTO enforce the field?
- Does `@Column(nullable)` match the schema?
- Default/`insertable` behavior;
- Are older app versions still running?

Do not map every `23502` to HTTP 400 when the root cause is an application mapping mismatch.

### 15.5. `OptimisticLockException` When Updating from an Old Form

A loads Product `version=8`; B commits `version=9`; A saves its `version=8` copy.

You may see **`OptimisticLockException`** or Spring's translation, sometimes wrapped at commit. The response should inform the client their edit is stale, preserve their draft, and offer a reload/diff/resolve flow. **Never auto-retry the detached `version=8` snapshot**, as that can overwrite B's changes.

### 15.6. Pessimistic Lock Timeout

A holds `PESSIMISTIC_WRITE` on `Product#42`; B requests the lock with a short timeout and fails. You may hit **`LockTimeoutException`**, **`PessimisticLockException`**, or a DB/vendor-specific cause.

Measurements to check:
- Did B actually wait on a row lock or on the connection pool?
- Was the timeout a lock, query, or transaction timeout?
- What SQLState does the DB/vendor exception carry?
- Must transaction B roll back?
- Do retry budget and business SLA allow retrying?

### 15.7. Serialization Failure

A database running strict isolation can abort a transaction due to serializability conflicts. PostgreSQL uses SQLState **40001**. The service must roll back and, when appropriate, **re-run the entire transaction** in a fresh unit of work.

Never re-run just the final SQL UPDATE in the same transaction. Recompute business decisions from fresh state.

### 15.8. Deadlock Victim

Two transactions lock two rows in opposite orders:

~~~text
Tx A: lock Account#1 → wait for Account#2
Tx B: lock Account#2 → wait for Account#1
~~~

PostgreSQL typically returns **40P01** for `deadlock_detected`. Fixes go beyond retrying:
- Lock rows in a deterministic order;
- Shorten transactions;
- Shrink lock scope;
- Monitor deadlock rates;
- Use short retries with jitter and idempotency.

### 15.9. SQL Grammar or Schema Mismatch

Provider throws `SQLGrammarException`; underlying DB says `relation "sales.purchase_orders" does not exist`.

Possible causes:
- Wrong `@Table(schema/name)`;
- Migration failed to create the table;
- Wrong default schema/`search_path`;
- Role lacks permissions;
- Quoted identifier case mismatch;
- Wrong dialect or invalid native SQL syntax.

Do not retry like a transient lock conflict. Fix mapping, DDL, privileges, or deployment.

### 15.10. Query Canceled

PostgreSQL SQLState **57014** usually relates to **`query_canceled`**, which can come from statement timeouts, admin cancellation, or request cancellation. Inspect DB diagnostics, query timeout settings, and cancellation flows rather than simply returning "database unavailable."

If queries time out repeatedly due to missing indexes, automatic retries only increase load.

### 15.11. JDBC Connection Failure

`SQLException` with SQLState class **08** or vendor network errors; the JDBC pool/DB connection broke.

Determine when the failure happened:
- Before starting the transaction;
- Mid-query;
- During flush;
- During commit.

Specifically, **connection lost around commit** can leave commit state unknown to the caller; use idempotency/reconciliation rather than assuming rollback or safe retry.

### 15.12. Connection Pool Errors Have No SQLState

HikariCP or another pool fails to lease a connection within the deadline. Not every pool error wraps an `SQLException` with a useful SQLState; the request may never have sent SQL at all.

Metrics to inspect:
- Pool active/idle/pending connections;
- Connection acquisition times;
- Transactions holding connections too long;
- Connection leaks;
- DB `max_connections`;
- Pool timeout vs. query/lock timeouts.

Do not tweak `@QueryHint lock.timeout` to fix a connection acquisition wait error.

### 15.13. JDBC Batch INSERT Failure

A batch of 100 Products has 1 duplicate SKU:
- Provider may throw `BatchUpdateException`;
- Exact SQLState may sit in `nextException`;
- Some statements may report update counts;
- The transaction may roll back completely or follow another configuration.

**Never report "99 products saved successfully" if the transaction rolled back** simply because batch update counts showed other statements executed prior to rollback.

### 15.14. Bean Validation Fails Before SQL

A Product with `price=-1` and `@PositiveOrZero` fails validation:
- Jakarta `ConstraintViolationException` may be thrown;
- No `SQLException` exists;
- `SqlSignalScanner` returns an empty list;
- The application should return field-level validation errors.

Never log "unknown JDBC error" merely because SQLState is absent.

### 15.15. Errors When Closing Resources

`try-with-resources` is handling a primary `SQLException`, while `connection.close()` also fails and appears in **suppressed exceptions**. Preserve the primary cause and inspect suppressed exceptions in diagnostics. Never overwrite the original incident with a cleanup error or let logging drop the primary exception.

## 16. Mapping Errors to APIs and Message Consumers

### 16.1. Error Categories Do Not Directly Equal HTTP Statuses

A category like **`INTEGRITY_CONSTRAINT`** requires **business context** before choosing a response.

| Category/context | Possibly suitable response | Notes |
|---|---|---|
| Invalid DTO field | 400 or 422 | Per API contract |
| Confirmed duplicate Product SKU | 409 | Business key conflict |
| Optimistic version conflict | 409 | Requires resolve/reload |
| `If-Match` precondition unsatisfied | 412 | HTTP precondition semantics |
| Foreign key blocks deletion | 409 | If it is a clear business conflict |
| Resource does not exist | 404 | Do not infer from a generic FK violation |
| Temporary lock contention | 409/423/503 per contract | No mandatory JPA→HTTP mapping |
| DB unavailable | 503 in some designs | `Retry-After` only when grounded |
| Unexpected schema/mapping failure | 500 | Server defect; log diagnostics |
| Authorization failure | 403/404 per security policy | Never infer from SQL errors |
| Unknown commit outcome | Response may require status lookup | Never claim request definitely failed |

These are **API design choices**, not Jakarta Persistence mandates. Returning `423 Locked` follows HTTP semantics and explicit contracts, not an automatic rule for every `LockTimeoutException`.

### 16.2. Message Consumers: Retry, DLQ, Quarantine

A queue consumer ingesting data hits a CHECK constraint:
- If the payload is permanently invalid, infinite retries clog the queue;
- If schema deployment is out of sync, pausing the pipeline and alerting may be needed;
- If a deadlock occurred, retrying the message in a fresh transaction may succeed;
- If the commit outcome is unknown, idempotency/reconciliation is needed before resending.

Classifiers should distinguish **permanent / transient / unknown outcome**, while message-processing policies drive ack/nack/dead-letter decisions.

### 16.3. Return Stable Error Codes

An API response:

~~~json
{
  "code": "PRODUCT_SKU_ALREADY_EXISTS",
  "message": "Product code is already in use.",
  "requestId": "req-7f4c"
}
~~~

You can include field paths on validation errors when appropriate. Omit **`sqlState`**, **`vendorCode`**, **`rawSql`**, and **`stackTrace`** from public responses.

### 16.4. Sensitive Data Inside Unique Constraints

A unique constraint on email, phone number, or account number can embed the raw value in DB error details. Never log `exception.toString()` directly without safeguards, because drivers may embed key values in messages.

Even constraint names can reveal schema details. Keep them inside internal structured logs with proper access control; send **approved error codes** to clients.

### 16.5. Avoid Leaking Resource Existence

When a user lacks permission on a Product, never disclose "this SKU already exists in another tenant" just because a DB UNIQUE error happened. Security policy may demand a generic response or pre-authorization checks before revealing business existence.

### 16.6. Never Swallow Exceptions to Return Success

Wrong:

~~~java
try {
    productRepository.create(product);
} catch (RuntimeException ex) {
    log.warn("Save failed: {}", ex.toString());
}
return success();
~~~

If persistence fails, the transaction can roll back while the API reports success. Propagate/translate per contract and confirm results only after the transaction truly commits.

## 17. Structured Logging, Tracing, and Observability

### 17.1. Log a Useful Event Instead of Full SQL Payloads

An internal log might record:

~~~text
event=persistence_write_failure
operation=product.create
category=INTEGRITY_CONSTRAINT
sql_state=23505
vendor_code=0
constraint=uk_products_sku
provider=Hibernate
database=PostgreSQL
request_id=req-7f4c
transaction_outcome=rolled_back
~~~

Log only verified fields. The event above is **an example**, not an assertion that `vendorCode=0` holds for every PostgreSQL driver.

### 17.2. Log Verifiable Facts

- Operation name;
- Stable error category;
- Correlation/request ID;
- Non-sensitive persistence unit/datasource identifier;
- Provider/driver/DB versions where appropriate;
- SQLState/vendorCode;
- Constraint name if trusted/available;
- Retry attempt;
- Transaction outcome (`COMMITTED`, `ROLLED_BACK`, `UNKNOWN` when known);
- Latency and timeout budget;
- Span trace ID.

Never log **`transaction_outcome=rolled_back`** if the rollback call failed or connection loss left the outcome unknown.

### 17.3. Log Once at the Owning Boundary

If repository logs ERROR, service logs ERROR, and controller advice logs ERROR, one request triggers three alerts. Typically:
- Infrastructure gathers diagnostics;
- The outer owning boundary logs the incident with correlation;
- Internal helpers log only at debug if needed or stay silent.

Having a single owning logger reduces duplicate alerts while preserving exception causes.

### 17.4. Categorize Metrics

| Metric | Meaning |
|---|---|
| `persistence_error_total{category}` | Classified failure rate |
| `sql_state_total{state_class}` | SQLState error classes, avoiding label explosion |
| `optimistic_conflict_total` | Stale write frequency |
| `constraint_violation_total{constraint_code}` | Allowlisted constraint groups |
| `transaction_retry_total` | Retry executions |
| `transaction_rollback_total` | Business/DB errors requiring rollback |
| `connection_acquisition_timeout_total` | Pool starvation |
| `query_timeout_total` | Slow/canceled queries |
| `deadlock_total` | DB lock scheduling conflicts |
| `commit_outcome_unknown_total` | Cases needing reconciliation |

Bound label **cardinality**: never put raw SQL, `productId`, emails, or exception messages into metric labels.

### 17.5. Correlation from HTTP to DB

Trace a Product creation:
1. HTTP request carries `requestId`;
2. Service span records operation `product.create`;
3. Repository/JPA span;
4. Database statement/span;
5. Failure classification event;
6. Transaction rollback/commit outcome;
7. API response code.

When using OpenTelemetry, avoid putting sensitive statement parameters in attributes. Tracing must comply with your system's privacy/security policies.

### 17.6. Enable SQL Logs Selectively

Hibernate has SQL loggers and JDBC proxy/driver diagnostics whose logger names may change across versions. In tests, enable them to inspect generated SQL; in production control:
- Log level;
- Sampling;
- Parameter redaction;
- Retention/access;
- Logging overhead;
- Error messages containing values.

### 17.7. Rare Errors Need Enough Context to Reproduce

For intermittent deadlocks or unique races, logging only `"PersistenceException"` is insufficient. Capture:
- Operation type;
- Transaction attempt;
- Constraint category;
- Lock ordering or contention metrics if available;
- SQLState/vendor code;
- Correlation ID;
- Code release / database migration version.

Still, **do not dump full Java entities or raw requests** if they hold sensitive data.

## 18. Unit Testing the Root-Cause Inspection Utility

Unit tests for exception-reading utilities can run **without a database**. They verify cause/`nextException` traversal does not depend on a fixed wrapper depth.

### 18.1. Test `SQLException` Under Multiple Wrappers

~~~java
import jakarta.persistence.PersistenceException;
import org.junit.jupiter.api.Test;

import java.sql.SQLException;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class SqlSignalScannerTest {

    @Test
    void findsSQLExceptionThroughCauseChain() {
        SQLException sql = new SQLException(
            "duplicate",
            "23505",
            0
        );

        RuntimeException provider =
            new RuntimeException("provider", sql);

        PersistenceException jpa =
            new PersistenceException("JPA failure", provider);

        List<SqlSignal> signals =
            SqlSignalScanner.scan(jpa);

        assertTrue(signals.stream().anyMatch(s ->
            "23505".equals(s.sqlState())
        ));
    }
}
~~~

This test does not mandate exactly three layers; even if wrapper depth changes, the utility still locates the SQLState.

### 18.2. Test `SQLException.nextException`

~~~java
@Test
void findsSqlStateInNextException() {
    SQLException outer = new SQLException(
        "batch failed",
        null,
        0
    );

    SQLException unique = new SQLException(
        "unique violation",
        "23505",
        0
    );

    outer.setNextException(unique);

    PersistenceException wrapped =
        new PersistenceException(
            "JPA batch failure", outer
        );

    List<SqlSignal> signals =
        SqlSignalScanner.scan(wrapped);

    assertTrue(signals.stream().anyMatch(s ->
        "23505".equals(s.sqlState())
    ));
}
~~~

A utility relying solely on `getCause` would miss **23505** here.

### 18.3. Test Without Any `SQLException`

~~~java
@Test
void nonSqlFailureReturnsEmptySignals() {
    IllegalArgumentException validationFailure =
        new IllegalArgumentException("invalid input");

    assertTrue(
        SqlSignalScanner.scan(validationFailure).isEmpty()
    );
}
~~~

**Empty signals do not mean no error occurred**—only that no `SQLException` appeared in the scanned links.

### 18.4. Test Cyclic Chains

Custom exceptions or misconfigured wrappers can introduce cycles (such as a cyclic `nextException` chain). The utility uses an identity-based visited set and a limit of 64 to prevent hanging.

You can link `SQLException` A and B with `A.next=B` and `B.next=A` to verify termination:

~~~java
@Test
void doesNotLoopOnNextExceptionCycle() {
    SQLException a = new SQLException("a", "23505");
    SQLException b = new SQLException("b", "23503");

    a.setNextException(b);
    b.setNextException(a);

    List<SqlSignal> signals =
        SqlSignalScanner.scan(a);

    assertEquals(2, signals.size());
}
~~~

In production you would never intentionally build error cycles; this test verifies defensive traversal.

### 18.5. Test Null SQLState and VendorCode

~~~java
@Test
void preservesNullSqlStateWithoutCrashing() {
    SQLException sql = new SQLException(
        "unknown vendor failure",
        null,
        1062
    );

    List<SqlSignal> signals =
        SqlSignalScanner.scan(sql);

    assertEquals(1, signals.size());
    assertNull(signals.get(0).sqlState());
    assertEquals(1062, signals.get(0).vendorCode());
}
~~~

Key takeaway: **a null SQLState** is missing diagnostic data, never a reason for the utility to throw `NullPointerException`.

### 18.6. Test That Classifier Does Not Guess Duplicate SKU

Given SQLState `23505` yet `constraintProbe` returns **`Optional.empty()`**:

~~~text
Expected:
INTEGRITY_CONSTRAINT
Do not guess:
DUPLICATE_PRODUCT_SKU
~~~

With the same SQLState and `constraintName=uk_products_sku`:

~~~text
Expected:
DUPLICATE_PRODUCT_SKU
~~~

This tests the **business-context classifier**, not just the JDBC scanner.

### 18.7. Test JPA Semantics Taking Precedence Over SQL Codes

If an `OptimisticLockException` wraps a generic `SQLException` cause, the classifier should prioritize **`OPTIMISTIC_CONFLICT`** rather than falling back to UNKNOWN or `DATABASE_UNAVAILABLE` due to a missing/ambiguous SQLState.

This demonstrates **deep inspection without breaking JPA boundaries**: provider/driver metadata supplements rather than arbitrarily overriding JPA exception contracts.

## 19. Integration Tests on Real PostgreSQL and JPA Provider

The unit tests in section 18 do not prove Hibernate + PostgreSQL actually emit the expected SQLState/constraint names. To verify application error policies, write **database integration tests**.

### 19.1. Test Environment Setup

- Real PostgreSQL or Testcontainers matching production version closely;
- Explicit JPA provider/driver versions;
- Real schema migrations (not merely Hibernate auto-created DDL);
- `products` table enforcing **`uk_products_sku`**;
- Transaction manager/context matching production in key respects;
- Pool sized for multiple connections when testing concurrency;
- Isolated fixtures and cleanup/rollback per test;
- Never log credentials or raw sensitive parameters.

### 19.2. Resource-Local Transaction Helper to Create a Product

Using the `Product` entity from section 1 and an initialized `EntityManagerFactory` **`emf`**:

~~~java
private void insertAndCommit(
        EntityManagerFactory emf,
        String sku) {

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        em.persist(new Product(
            sku,
            new BigDecimal("100000.00")
        ));

        em.flush();
        tx.commit();
    } catch (RuntimeException failure) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw failure;
    } finally {
        em.close();
    }
}
~~~

This snippet is for **resource-local JPA**, not for direct use inside a JTA/Spring-managed transaction. Imports include `EntityManager`/`EntityTransaction`/`EntityManagerFactory`, `BigDecimal`, and JUnit.

### 19.3. Testing Duplicate SKU and SQLState 23505

~~~java
@Test
void duplicateSkuHasPostgresUniqueSignal() {
    String sku = "KB-" + UUID.randomUUID();

    insertAndCommit(emf, sku);

    RuntimeException failure = assertThrows(
        RuntimeException.class,
        () -> insertAndCommit(emf, sku)
    );

    List<SqlSignal> signals =
        SqlSignalScanner.scan(failure);

    assertTrue(signals.stream().anyMatch(s ->
        "23505".equals(s.sqlState())
    ));
}
~~~

This test is **specific to PostgreSQL and the tested stack**. On MySQL, SQL Server, or Oracle, adjust expected signals. If SQLState is absent because a provider masked a layer or a driver broke the chain, the test exposes that limitation so you adapt the classifier—**never fix it by parsing raw message text**.

### 19.4. Testing Constraint Name When Supported by Hibernate

~~~java
Optional<String> constraintName =
    HibernateConstraintProbe.findConstraintName(failure);

assertEquals(
    Optional.of("uk_products_sku"),
    constraintName
);
~~~

This test applies only when **Hibernate + PostgreSQL dialect/driver** actually exposes the constraint name. If unavailable, design the classifier's generic fallback category rather than forcing `DUPLICATE_PRODUCT_SKU`.

### 19.5. Checking DB Rows After Rollback

After the duplicate INSERT is rejected:
1. Open a fresh EntityManager C;
2. Query count by SKU;
3. Assert count equals 1;
4. Never use the failed transaction's EntityManager to inspect the DB.

~~~java
EntityManager check = emf.createEntityManager();

try {
    Long count = check.createQuery(
        """
        select count(p)
        from Product p
        where p.sku = :sku
        """,
        Long.class
    )
    .setParameter("sku", sku)
    .getSingleResult();

    assertEquals(1L, count);
} finally {
    check.close();
}
~~~

This verifies the failed transaction did not commit a second row.

### 19.6. Testing CHECK via an Independent JDBC Writer

Create a schema with:

~~~sql
CONSTRAINT ck_products_price_nonnegative
    CHECK (price >= 0)
~~~

Use raw JDBC:

~~~java
try (Connection c = dataSource.getConnection()) {
    c.setAutoCommit(false);

    try (PreparedStatement ps = c.prepareStatement(
            """
            INSERT INTO products(sku, price)
            VALUES (?, ?)
            """
    )) {
        ps.setString(1, "BAD-" + UUID.randomUUID());
        ps.setBigDecimal(2, new BigDecimal("-10"));

        SQLException error = assertThrows(
            SQLException.class,
            ps::executeUpdate
        );

        assertEquals("23514", error.getSQLState());
    } finally {
        c.rollback();
    }
}
~~~

This test proves the DB CHECK enforces invariants **without** Jakarta Bean Validation or JPA. The exact constraint name depends on migrations; test its diagnostic mapping separately if required by the application contract.

### 19.7. Testing NOT NULL and FOREIGN KEY Separately

Using JDBC:
- INSERT `price=NULL` to trigger NOT NULL (PostgreSQL typically `23502`);
- INSERT an order with a non-existent `customer_id` to trigger FK (typically `23503`).

Each test needs appropriate schema/fixtures. Never infer from SQLState `23503` alone that "the user entered bad data," as FK errors can also result from races between checks and deletions.

### 19.8. Testing Optimistic Conflict with Two EntityManagers

For an entity with:

~~~java
@Version
private Long version;
~~~

build the scenario:

~~~text
1. A begins + finds Document#42 version V.
2. B begins + finds Document#42 version V.
3. B updates a field and commits → DB version V+1.
4. A updates a field based on V.
5. A flushes/commits → optimistic conflict.
6. Roll back A.
7. Fresh context C reads DB → B's state remains intact.
~~~

The test must use **two independent EntityManagers/transactions**, never the same persistence context. The exception can surface at flush or commit, so wrap the assertion around the transaction boundary and use **`CauseTypes`** or matching framework translation.

### 19.9. Testing Deadlocks and Serialization Without Blind Sleeps

To trigger a controlled deadlock, use two physical connections/transactions and a **`CountDownLatch`/Barrier** ensuring A and B acquire their first locks before requesting the second. Add timeout guards and cleanup so CI never hangs.

Never use **`Thread.sleep(1000)`** expecting consistent deadlocks; OS schedulers, DB speed, and pool timings vary.

### 19.10. Testing Commit-Time Errors at the Outer Boundary

With Spring `@Transactional`, you can use **`TransactionTemplate`** to ensure the test observes commit:

~~~java
RuntimeException failure = assertThrows(
    RuntimeException.class,
    () -> transactionTemplate.executeWithoutResult(
        status -> {
            Product product = new Product(
                duplicateSku,
                new BigDecimal("100000.00")
            );

            entityManager.persist(product);
            // No forced flush here;
            // error may surface when the template commits.
        }
    )
);
~~~

This snippet assumes a Spring environment with **`transactionTemplate`**, **`entityManager`**, and **`duplicateSku`** fixtures. The exact exception class may be a Spring `DataAccessException` or JPA wrapper. Assert the **right classified category**, rather than hardcoding a fixed message or wrapper.

### 19.11. Testing Portability via Shared Application Categories

When supporting both PostgreSQL and MySQL:
- PostgreSQL adapter inspects SQLState `23505`;
- MySQL adapter inspects vendorCode `1062` and matching constraint evidence;
- Both return **`DUPLICATE_PRODUCT_SKU`** when the matching business key is confirmed;
- The application service stays unchanged.

Tests should assert the **stable application outcome** and dialect-specific diagnostic logs, rather than expecting the same SQLState across two different DBMSs.

### 19.12. Testing Unknown Commit Outcomes Is Hard to Simulate

Dropping connections right at COMMIT is a distributed fault difficult to reproduce deterministically. Use network fault injection/proxies in staging/chaos tests to verify idempotency/reconciliation; never mock an exception in a unit test and pretend it proves the database rolled back.

Application contracts must allow verification by request ID when outcomes are uncertain.

## 20. Debugging Techniques During an Incident

A practical sequence:

### 20.1. Step 1 — Capture the Top-Level Exception

Record:
- Package/class of the outermost exception;
- Operation running;
- Transaction boundary;
- Trace/request ID;
- Error timing: persist/flush/commit;
- Whether Spring transaction translation ran.

Do not capture only the bottom line of the stack trace.

### 20.2. Step 2 — Walk Causes and the JDBC Chain

Use `SqlSignalScanner` or equivalent diagnostics to inspect:
- SQLState;
- Vendor code;
- Driver exception class;
- `SQLException.nextException` chain.

Also check for:
- JPA `OptimisticLockException`;
- Hibernate `constraintName`;
- Jakarta Bean Validation violations;
- Suppressed rollback/cleanup errors.

### 20.3. Step 3 — Verify Schema and SQL

For integrity errors:
- Does the constraint actually exist in schema/migrations?
- What is the constraint name?
- Which field/column is responsible?
- Is the DB pointing to the right schema/tenant?
- Does native SQL use accurate physical names?

For connection/query timeouts:
- DB logs and wait events;
- Pool metrics;
- Timeout configurations;
- Query plans;
- Network health.

### 20.4. Step 4 — Determine Transaction Outcome

Mandatory questions:
- Did the transaction commit?
- Did it roll back?
- Was it marked rollback-only?
- Did connection loss occur at commit leaving the outcome unknown?
- Did external side effects run before commit?

Never record **`COMMITTED`** simply because the service method body returned, or **`ROLLED_BACK`** simply because execution entered `catch`.

### 20.5. Step 5 — Apply Error Policy, Then Fix Long-Term Root Causes

Once facts are clear:
- Invalid client data → validation response;
- Duplicate business key → conflict;
- Deadlock → short retry policy and review lock ordering;
- Schema drift → migration fix;
- Connection failures → infrastructure alert/reconciliation;
- Repeated query timeouts → index/query/DB capacity analysis.

Do not stop at exception mapping; the root cause may require a design change.

## 21. Anti-Patterns When Reading JPA Errors

| Anti-pattern | Why it is wrong | Better alternative |
|---|---|---|
| Log only `exception.getMessage()` | Loses SQLState/constraint/cause | Structured diagnostics + correlation |
| Call `getCause().getCause().getCause()` | Coupled to wrapper count, NPE-prone | Safe bounded chain traversal |
| Inspect only the deepest `Throwable` | May skip an intermediate `SQLException` | Collect multi-layer signals |
| Ignore `SQLException.nextException` | Misses detailed JDBC batch errors | Traverse `nextException` |
| Retry every `PersistenceException` | Permanent constraints never heal on retry | Classifier + retry policy |
| Treat every `DataIntegrityViolationException` as duplicate SKU | Covers FK/CHECK/NOT NULL too | Map by constraint/business context |
| Return HTTP 400 for every SQLState class 23 | May be a bug/schema drift/race | Inspect context and ownership |
| Assume PostgreSQL SQLState 23505 everywhere | Specific codes are dialect-dependent | Dialect-specific adapters |
| Match raw English text `"duplicate key"` | Changes by locale/version | Structured SQLState/vendor/constraint |
| Domain imports `PSQLException` | Couples business logic to PostgreSQL driver | Infrastructure adapter |
| Domain imports Hibernate `ConstraintViolationException` | Couples core to provider | Translate to stable app errors |
| Confuse Jakarta Validation with Hibernate ORM exception | Two layers with different handling | Qualified names / adapters |
| Unwrap Hibernate `Session` in every service | Provider coupling without need | Standard JPA APIs by default |
| Catch every `RuntimeException` as DB unavailable | Masks code bugs/validation | Narrow classification / propagate |
| Catch exception inside `@Transactional` and return success | Transaction may roll back | Propagate / mark rollback appropriately |
| Catch only around `repository.save` | Errors can surface at commit | Catch/translate at transaction boundary |
| Report committed because `flush` succeeded | Flush is not commit | Confirm after commit |
| Retry on same `EntityManager` after flush failure | Context/transaction may be invalid | Roll back, fresh context |
| Retry stale optimistic snapshot as-is | Can overwrite newer edits | Reload/resolve intent |
| Retry payment after connection loss at commit | Commit outcome may be unknown | Idempotency + reconciliation |
| Log exceptions with sensitive key values | Leaks PII/credentials | Redaction, structured tags |
| Put raw SQL into metric labels | High cardinality / secret leaks | Bounded categories |
| Log ERROR at every layer for one error | Duplicate alerts | Single owning boundary |
| Assume `SQLGrammarException` is always syntax | Can be missing table/permissions | Inspect DB SQLState/metadata |
| Treat `NoResultException` as DB outage | Valid query outcome | Optional/missing-resource policy |
| Treat `BatchUpdateException` update counts as committed rows | Transaction may roll back | Verify commit outcome |
| Test on H2 and assume PostgreSQL SQLStates | Drivers/dialects differ | Target-DB integration tests |
| Mock Hibernate wrapper and call it an integration test | Doesn't prove real DB codes | Real DB/driver tests |
| Skip testing rollback after constraint failure | Can leave broken tx/connections | Verify clean tx / new context |
| Always expose `constraintName` in API responses | Leaks schema/internal fields | Stable public error codes |
| Map FK violations to 404 by default | Ambiguous parent/child context | Use domain context |
| Retry query timeouts as "transient" blindly | Increases load and loops | Query diagnostics/limits |
| Ignore `08`-class connection errors | Loses availability/outcome signals | Classifier + idempotency |
| Hardcode constraint names across services | Hard to migrate/swap providers | Centralized adapter registry |

### 21.1. Why Should Some Errors Never Be "Handled Away" Immediately?

An SQL error from a missing table migration cannot be "fixed" by catching it and returning an empty list:

~~~java
try {
    return repository.findAll();
} catch (PersistenceException ex) {
    return List.of();
}
~~~

Clients will think "no products exist" while the system is broken. Separate **empty business results** from **infrastructure failures**, keeping alerts/logs active so operators see the failure.

### 21.2. Complete Logs Do Not Mean Raw Data Dumps

Useful logs contain:
- Category, SQLState, constraint code;
- Operation, transaction attempt, request ID;
- Provider/driver version;
- Sanitized stack trace in secured channels.

You do not need raw SQL bind parameters or entire entity payloads. In particular, UNIQUE constraint error messages can embed exact emails, account numbers, or tokens if logged raw.

### 21.3. Direct `Throwable` Inspection Creates Coupling

Keeping root exception causes for technical tracing is good. Letting controllers or service branches check:

~~~java
if (cause instanceof
        org.hibernate.exception.ConstraintViolationException) {
    // Business workflow A
}
~~~

forces every feature to understand the provider. Centralize provider knowledge inside the persistence adapter/translator and expose **business-stable contracts**.

## 22. Practice Exercises

Exercises encourage answering in three parts: **observed signals**, **error classification**, and **recovery/response**—rather than naming only one exception.

### Exercise 1. Reading a Four-Layer Chain

Given:

~~~text
RollbackException
  → PersistenceException
  → Hibernate ConstraintViolationException
  → PostgreSQL SQLException SQLState=23505
~~~

Identify which layers are JPA, provider, and JDBC. If `constraint=uk_products_sku`, which application category can be returned? Why shouldn't the domain import the Hibernate exception?

### Exercise 2. No `SQLException`

A Product is rejected by Bean Validation `@NotNull` before INSERT. `SqlSignalScanner.scan` returns an empty list. Does that prove "no error occurred"? Classify it.

### Exercise 3. Root Cause Is Not SQLState

A `RollbackException` wraps an `SQLException` with SQLState `08006`, which in turn wraps `SocketException`. If you inspect only the deepest cause, what information might you miss?

### Exercise 4. `SQLException.nextException`

A `BatchUpdateException` has null SQLState, while `nextException` has `23505`. Write code or use `SqlSignalScanner` to capture all signals. Why is a `while(getCause)` loop insufficient?

### Exercise 5. Avoiding NPE and Loops

Write a traversal bounded to 64 nodes with an identity-based visited set, handling null causes and `nextException` cycles. Explain why hardcoding three `getCause()` calls fails.

### Exercise 6. Null SQLState

A MySQL driver throws `SQLException` with null SQLState and `vendorCode=1062`. Should a PostgreSQL classifier immediately conclude duplicate SKU? Which dialect and constraint evidence must be verified?

### Exercise 7. SQLState Class 23

A PostgreSQL error has `SQLState=23503`. What type is it? Why must you not return "SKU already exists" by default?

### Exercise 8. Missing Constraint Name

`SQLState=23505`, yet the provider returns no constraint name. Design the fallback category and public response so it never falsely blames a field.

### Exercise 9. Multiple UNIQUE Constraints

`products` has `uk_products_sku` and `uk_products_external_ref`. Both produce `23505`. Design an adapter mapping returning two distinct business categories when constraint names exist, and `INTEGRITY_CONSTRAINT` when unidentified.

### Exercise 10. `SQLException` Vendor Codes

Compare duplicate keys:
- PostgreSQL `23505`;
- MySQL error `1062`;
- SQL Server `2627`/`2601`;
- Oracle `ORA-00001`.

Why is a shared classifier checking `vendorCode==1062` across all DBs broken?

### Exercise 11. Hibernate vs. Jakarta `ConstraintViolationException`

Choose the right namespace for:
- Entity `@PositiveOrZero` fails during validation;
- DB UNIQUE constraint fails through Hibernate ORM.

Why can two exceptions with the same simple name never be handled identically?

### Exercise 12. Spring `DataIntegrityViolationException`

Code catches `DataIntegrityViolationException` and always returns `PRODUCT_SKU_ALREADY_EXISTS`. Analyze the FK, NOT NULL, and CHECK cases where this fails.

### Exercise 13. `NoResultException`

`getSingleResult` finds no row. Is it "database unavailable"? Under JPA, does `NoResultException` force marking rollback? Propose a repository method returning an appropriate `Optional`.

### Exercise 14. Optimistic Conflict

A edits Product `version=8`, B commits `version=9` first. A's flush throws `OptimisticLockException`. Should SQLState `23505` be used to classify it? How should A's draft be handled?

### Exercise 15. Pessimistic Lock

A holds a lock on `Product#42`; B times out. Distinguish `LockTimeoutException` from `PessimisticLockException` by JPA rollback scope. With PostgreSQL's aborted transaction state, what should the service do?

### Exercise 16. Query Timeout vs. Lock Timeout

A query is slow due to a full table scan with zero row-lock contention, throwing `QueryTimeoutException`. Why won't increasing `jakarta.persistence.lock.timeout` help? List metrics/plans to inspect.

### Exercise 17. Late-Surfacing Errors

A `@Transactional` service calls `repository.save` and returns. Commit inside the Spring proxy throws a constraint failure. Why does a `try/catch` solely around `save` miss it? Propose the proper error boundary location.

### Exercise 18. Flush Is Not Commit

A service calls `em.flush` successfully, sends a "saved" email, and then commit fails. Propose an outbox/after-commit policy to prevent false side effects.

### Exercise 19. Swallowing Exceptions

A service catches `PersistenceException`, logs a warning, and returns success. The transaction is actually rollback-only. Describe the resulting false response and how to fix it.

### Exercise 20. Rollback Failure

INSERT hits a UNIQUE violation; rollback also fails because the connection broke. How do you preserve the primary exception while recording `rollbackFailure` for diagnostics?

### Exercise 21. PostgreSQL `40001`

Two concurrent transactions trigger a serialization failure. Design full-transaction retries, fresh contexts, backoff, and tests that re-read business state.

### Exercise 22. PostgreSQL `40P01`

A locks `Account#1` then `#2`, B locks `#2` then `#1`. Draw the wait-for graph and outline how to reduce deadlocks beyond retrying.

### Exercise 23. PostgreSQL `55P03`

An operation requests `NOWAIT` and receives `lock_not_available`. Should it be treated as "database unavailable"? How should lock contention be classified?

### Exercise 24. Unknown Commit Outcome

The app sends COMMIT; the DB commits, yet the connection resets before acknowledgment. The caller gets an exception and resends a money transfer request. Design the idempotency key, UNIQUE `request_id`, and reconciliation.

### Exercise 25. Connection Pool Exhausted

B waits for a JDBC connection and times out before SQL executes. Can the SQLState scanner find a lock-contention SQLState? Which metrics must be checked?

### Exercise 26. Batch of 100 Rows

A batch INSERT of 100 Products hits a duplicate SKU on statement 72. The driver throws `BatchUpdateException` with update counts. Can you report 71 Products committed? Why is the transaction boundary decisive?

### Exercise 27. Schema Drift

Error class is Hibernate `SQLGrammarException`; cause is table `"sales.purchase_orders"` does not exist. List causes beyond syntax: schema, migrations, permissions, quoted identifiers, wrong database.

### Exercise 28. CHECK Failure from ETL

An ETL writes price `-10`; DB CHECK returns PostgreSQL `23514`. Should you retry the message infinitely or quarantine/repair? Distinguish from a transient deadlock.

### Exercise 29. UNIQUE Race

Two concurrent requests both pass `existsBySku("KB-001")` and then INSERT. Why do application pre-checks fail to replace DB UNIQUE? Where should the error category be determined?

### Exercise 30. Spring Exception Translation

An app receives `ObjectOptimisticLockingFailureException`, while code only checks `jakarta.persistence.OptimisticLockException` on the top-level `Throwable`. What can be missed? Propose an adapter supporting both Spring semantics and cause chains.

### Exercise 31. Logging and Privacy

A PostgreSQL unique error detail contains an email address. Design safe log fields and a public response that hides the email and raw SQL.

### Exercise 32. SQLState in Metrics

A team puts SQL messages, `productId`, email, and full SQL into metric labels. Why does this create cardinality/privacy issues? Replace them with error categories, SQLState classes, and allowlisted constraint codes.

### Exercise 33. Translating Errors by Business Operation

The same SQLState `23503` appears when:
1. Creating an Order with a non-existent `customer_id`;
2. Deleting a Customer that still has Orders.

Should both return "Customer does not exist"? Explain the business context and constraint metadata to inspect.

### Exercise 34. Unit Testing the Scanner

Construct an `SQLException` with null SQLState having `nextException` with SQLState `23505`. Assert the scanner finds `23505`. Construct a cause cycle or `nextException` cycle and assert termination within bounds.

### Exercise 35. Unit Testing the Classifier

Use a fake `ConstraintNameProbe` returning:
- `uk_products_sku`;
- `uk_products_external_ref`;
- `Optional.empty()`.

With the same SQLState `23505`, verify matching categories and confirm no false guess occurs when the name is absent.

### Exercise 36. Integration Testing on a Real Database

Using PostgreSQL Testcontainers/migrations:
- Insert a Product with a unique SKU;
- Insert a duplicate SKU;
- Catch the propagated exception across persist/flush/commit;
- Detect `SQLException` `23505`;
- Verify the constraint name where supported by the provider;
- Verify only one row remains using a fresh EntityManager.

### Exercise 37. Validation vs. SQL Exception

Create a Product with `price=-1`:
- Case A: Jakarta Bean Validation rejects before SQL;
- Case B: Bypass Java validation via JDBC and let DB CHECK reject.

Compare exception types, SQLState availability, and API error formatting.

### Exercise 38. Retry Policy Matrix

Given:
- `23505` duplicate;
- `23514` CHECK;
- `40001` serialization;
- `40P01` deadlock;
- `OptimisticLockException`;
- `08006` at query start;
- Connection loss right at commit.

Recommend **retry / do not retry / reconcile** and justify idempotency requirements.

### Exercise 39. Multiple Providers

A project prepares to switch from Hibernate to EclipseLink. Which files are allowed to import Hibernate-specific APIs? How do unit and integration tests verify application error categories remain unchanged?

### Exercise 40. Designing a Complete Error System

Design the architecture:
1. Domain `Product` and `ProductRepository` port;
2. JPA infrastructure adapter;
3. `SqlSignalScanner` reading causes + `SQLException.nextException`;
4. Provider-specific constraint probe;
5. Dialect-specific classifier;
6. Stable application exceptions/categories;
7. Transaction rollback strategy;
8. HTTP/controller error handler;
9. Structured logs/traces with `requestId`;
10. JUnit unit tests + PostgreSQL integration tests;
11. Retry/idempotency policy when transactions fail.

The objective is **swapping DB/providers without changing domain services**, while keeping enough technical fidelity to debug root causes.

## 23. Quick Reference Table: Error Layers and Sources of Truth

| What you need to know | Where to read | Notes |
|---|---|---|
| Is it a JPA error? | `jakarta.persistence.PersistenceException` and subclasses | May be wrapped |
| Optimistic conflict? | `OptimisticLockException` or Spring translation | Never auto-retry stale snapshots |
| Pessimistic lock failure? | `LockTimeoutException`/`PessimisticLockException` | Check rollback scope and DB state |
| Query returned no rows? | `NoResultException` | Not a JDBC failure |
| Commit failed? | `RollbackException`/transaction manager error | Inspect causes; outcome may be unknown |
| Object violated Bean Validation? | `jakarta.validation.ConstraintViolationException` | May have no SQL |
| Hibernate reports SQL integrity? | `org.hibernate.exception.ConstraintViolationException` | Provider-specific |
| Hibernate wraps `SQLException`? | `org.hibernate.JDBCException.getSQLException()` | Only in Hibernate adapters |
| SQLState? | `SQLException.getSQLState()` | May be null; dialect-specific details |
| Vendor error code? | `SQLException.getErrorCode()` | Not portable across DBs |
| Subsequent JDBC batch error? | `SQLException.getNextException()` | Separate from `Throwable.getCause` |
| Root cause chain? | `Throwable.getCause()` | Never hardcode depth |
| Cleanup/rollback also failed? | `Throwable.getSuppressed()` | Never mask primary exception |
| Constraint name? | Provider/driver-specific metadata | May be null, use allowlists |
| Spring integrity abstraction? | `DataIntegrityViolationException` | Covers UNIQUE, FK, CHECK, NOT NULL |
| Spring optimistic abstraction? | `OptimisticLockingFailureException` | May have subclasses |
| PostgreSQL duplicate? | SQLState `23505` | Check specific constraint |
| PostgreSQL FK? | SQLState `23503` | Needs business operation context |
| PostgreSQL NOT NULL? | SQLState `23502` | Could be input or schema drift |
| PostgreSQL CHECK? | SQLState `23514` | Check DB rule and input source |
| PostgreSQL serialization? | SQLState `40001` | Retry full transaction if safe |
| PostgreSQL deadlock? | SQLState `40P01` | Roll back, lock order, bounded retry |
| PostgreSQL lock unavailable? | SQLState `55P03` | NOWAIT/lock contention |
| PostgreSQL query canceled? | SQLState `57014` | Do not assume row lock by default |
| Connection failure class? | SQLState prefix `08`, DB/driver logs | Commit outcome may be unknown |
| MySQL duplicate? | Vendor code `1062` commonly | Check dialect/constraint |
| SQL Server duplicate? | Vendor codes `2601`/`2627` commonly | Check driver/error mapping |
| Oracle duplicate? | `ORA-00001` commonly | Check driver/vendor code |
| Retriable? | Transaction context + classifier + idempotency policy | Do not auto-infer from every SQLState |
| Did the DB commit? | Transaction outcome/reconciliation | Exceptions do not always prove uncommitted |
| Public API error? | Application error mapping | Never return raw SQL/stack traces |
| Incident investigation? | Structured logs + trace/request ID + DB diagnostics | Control sensitive data |

### 23.1. Code Placement Matrix

| Type of logic | Domain | Application service | Persistence adapter | Web/message boundary |
|---|---:|---:|---:|---:|
| Business invariant | Yes | Yes for orchestration | Not primary policy | No |
| Calls Repository port | Not required | Yes | Implementation | No |
| Knows Jakarta Persistence API | Avoid in clean architecture | Optional, prefer avoiding | Yes | Avoid |
| Knows Hibernate exception classes | No | No | **Yes, if using Hibernate** | No |
| Knows PostgreSQL SQLState | No | No | **Yes, in dialect adapter** | No |
| Traverses `SQLException.nextException` | No | No | **Yes** | No |
| Chooses transaction retry | No | **Yes** | Supplies signal | May orchestrate |
| Decides 409/412/503 | No | Can provide category | No | **Yes** |
| Logs SQL diagnostics | No | Unnecessary | Collects | Logs safely |
| Ensures idempotency | Domain/invariant | **Yes** | DB UNIQUE support | Request ID |
| Reconciles unknown commit | Business rules | **Yes** | Reads authoritative state | Returns pending/status |

This table illustrates one common organization rather than mandating hexagonal architecture for every project. The invariant goal is **keeping provider/driver knowledge inside a clearly owned layer**.

## 24. Checklist for Reading Root Causes and Recovering Safely

### 24.1. Identifying the Error

1. **Which package does the outermost exception belong to?** Jakarta Persistence, Spring DAO, Hibernate, JDBC, or validation?
2. **Is there a `RollbackException` wrapper at commit?**
3. **Is `OptimisticLockException` or its equivalent deep in the cause chain?**
4. **Is there a `LockTimeoutException`/`PessimisticLockException`?**
5. **Is there a `QueryTimeoutException` and at which layer did the timeout occur?**
6. **Is there a `NoResultException`/`NonUniqueResultException` from a query contract?**
7. **Is there a Jakarta Bean Validation violation before SQL runs?**
8. **Is there a Hibernate ORM JDBC/`ConstraintViolationException`?**
9. **Does the `Throwable` cause chain need traversal?**
10. **Is there an `SQLException.nextException` or `BatchUpdateException`?**
11. **Are there suppressed rollback/cleanup failures to capture?**
12. **Are traversal depth bounds and cycle detection in place?**
13. **Did you avoid hardcoding `getCause().getCause()`?**

### 24.2. SQL/Provider Diagnostics

14. **Was an `SQLException` found?** If not, it may be a JPA/validation error.
15. **Is SQLState null?**
16. **Are SQLState prefixes/classes interpreted per database?**
17. **Are vendor error codes read per the active driver?**
18. **Are database product/version/dialect verified?**
19. **Does the provider/driver expose the constraint name?**
20. **Does the constraint name come from trusted metadata?**
21. **If constraint name is missing, is there a safe fallback category?**
22. **Are there multiple SQL signals where one is more specific?**
23. **Are FK, CHECK, NOT NULL, and UNIQUE distinguished?**
24. **Are generated SQL, native SQL, and DDL migrations checked?**
25. **Are schema, catalog, and tenant verified?**
26. **Are connection pool failures distinguished from SQL lock waits?**
27. **Are DB wait events inspected on deadlocks/query timeouts?**

### 24.3. Architectural Boundaries

28. **Does the domain avoid importing Hibernate or PostgreSQL exceptions?**
29. **Does the repository adapter own reading provider-specific metadata?**
30. **Is there a provider-agnostic generic `SQLException` scanner?**
31. **Is dialect-specific classification isolated where needed?**
32. **Are application error categories stable?**
33. **Are technical diagnostics separated from business responses?**
34. **Are causes preserved in internal exceptions for debugging?**
35. **Is `Throwable` serialization prevented in HTTP responses?**
36. **Did you avoid mapping one error inconsistently in multiple places?**
37. **Are Spring `DataAccessException` types handled when using Spring?**
38. **Is the commit boundary covered rather than only `repository.save`?**

### 24.4. Transactions and Recovery

39. **Did the error occur at persist, flush, or commit?**
40. **Has the transaction rolled back or become rollback-only?**
41. **Is the EntityManager still usable, or must it be closed/recreated?**
42. **Did you prevent continuing SQL on an aborted DB transaction?**
43. **If rollback also failed, is the primary failure preserved?**
44. **Are SQL transient errors distinguished from permanent ones?**
45. **Are invalid-input UNIQUE/CHECK/NOT NULL retries blocked?**
46. **For optimistic conflicts, do you reload/resolve instead of retrying stale snapshots?**
47. **For deadlocks/serialization failures, do you retry the entire fresh transaction?**
48. **Are retry budgets and backoff/jitter configured?**
49. **Is the operation idempotent or tracked by request ID?**
50. **Did connection loss happen at commit time?**
51. **If commit outcome is unknown, is there a reconciliation protocol?**
52. **Are side effects withheld before commit or handled via an outbox?**

### 24.5. API, Security, and Observability

53. **Are public error codes stable and documented?**
54. **Do HTTP statuses reflect business context rather than raw SQLState?**
55. **Are constraint/table/column internals hidden from clients?**
56. **Are raw SQL bind values and PII stripped from logs/metrics?**
57. **Are correlation/trace IDs propagated across API, service, and DB?**
58. **Are SQLState/vendorCode/constraintName logged internally where appropriate?**
59. **Are duplicate ERROR logs avoided across layers?**
60. **Are metrics emitted for locks/optimistic conflicts/deadlocks/retries/unknown outcomes?**
61. **Do metric labels have bounded cardinality?**
62. **Do responses respect authorization and tenant isolation?**

### 24.6. Testing and Operations

63. **Are there unit tests for cause traversal with varying wrapper depths?**
64. **Are there dedicated tests for `SQLException.nextException`?**
65. **Are null SQLState and vendor codes tested?**
66. **Are cause/next cycles and traversal limits tested?**
67. **Are there unit tests for the classifier with present and absent `constraintName`?**
68. **Are optimistic vs. integrity classifications tested?**
69. **Are integration tests run against the production database/provider/driver?**
70. **Do real migrations create UNIQUE/FK/CHECK/NOT NULL constraints?**
71. **Are flush-time and commit-boundary errors tested?**
72. **Is DB state verified after rollback using a fresh EntityManager?**
73. **Is an external JDBC writer bypassing Bean Validation tested?**
74. **Are concurrency deadlock/optimistic conflicts tested where needed?**
75. **Are DB connection losses or fault injections tested where feasible?**
76. **Do tests prove swapping providers/dialects preserves public application categories?**
77. **Are error behaviors re-verified after driver/Hibernate/Spring upgrades?**
78. **Are incident runbooks and database-outage escalation paths documented?**

### 24.7. Decision Tree on Receiving a Persistence Failure

~~~text
       A JPA operation failed
                 |
                 v
         Which layer owns the exception?
                 |
         +-------+--------+
         |                |
     Validation        JPA/Spring persistence
         |                |
         v                v
   Field violations    OptimisticLockException?
         |               /             \
   Input/domain rule   Yes              No
         |              |                |
   Return safe error   Roll back         v
                       Reload/resolve   Lock/Query timeout?
                                          /       \
                                        Yes       No
                                        |           |
                                  DB wait/timeout   v
                                  tx rollback?  Walk cause chain
                                        |           |
                                        |           v
                                        |     SQLException?
                                        |      /       \
                                        |    Yes       No
                                        |     |          |
                                        | SQLState/     JPA wrapper/
                                        | vendor/       mapping/transaction/
                                        | constraint    unknown failure
                                        |     |          |
                                        +-----+----------+
                                              |
                                              v
                                 Infrastructure classifier
                                              |
                              +---------------+---------------+
                              |               |               |
                           Permanent       Transient        Unknown/
                           integrity       transaction      unknown outcome
                              |               |               |
                           No retry       Roll back +      Reconcile/
                           same input     bounded retry    investigate
                              |               |               |
                              +---------------+---------------+
                                              |
                                              v
                                  Application error category
                                              |
                                              v
                           HTTP/message policy + structured logs
~~~

## 25. Summary

An error originating in JPA can pass through multiple layers: from the **database**, through the **JDBC driver**, **JPA provider**, **Jakarta Persistence API**, and into **Spring exception translation** or an application transaction manager. Reading the root cause lets you choose properly between fixing input, handling conflicts, retrying, or alerting infrastructure—yet doing so directly inside domain services couples your code to vendors.

Three most important principles:

1. **Read exceptions as a chain of signals, not a single message.** Traverse `Throwable.getCause` safely, inspect `SQLException.getNextException`, and extract SQLState, vendor codes, and constraint names when available. The deepest root cause alone does not always carry enough information.
2. **Classify at the proper boundary.** Use JPA exceptions for standard semantics like optimistic conflicts; keep Hibernate/Spring/JDBC/DB diagnostics inside infrastructure adapters. Translate into stable application categories rather than having domain code compare SQLStates or import `PSQLException`.
3. **Recover based on transaction state and business intent.** Failures can appear at persist, flush, or commit. Roll back properly without retrying on broken transactions/contexts; retry only transient cases in fresh transactions with limits and idempotency. When connection drops right at commit, the outcome may be unknown and requires reconciliation.

Brief example:

~~~java
try {
    entityManager.persist(product);
    entityManager.flush();
} catch (RuntimeException failure) {
    // Infrastructure: collect structured signals.
    List<SqlSignal> jdbcSignals =
        SqlSignalScanner.scan(failure);

    // Translate at the proper boundary,
    // never writing SQLState-dependent business logic
    // inside the Product domain.
    throw failure;
}
~~~

**Note:** This illustrates reading diagnostics, not complete rollback handling. In practice the transaction manager/outer boundary must own rollback and response conversion; if commit fails after the method body returns, an inner catch may not intercept it.

Reference diagram:

~~~text
JPA/Spring exception
       |
       +-- Semantic JPA type? → optimistic/lock/transaction
       |
       +-- Provider detail?   → constraintName/SQL conversion
       |
       +-- JDBC SQLException? → SQLState/vendorCode/nextException
       |
       +-- Database metadata? → UNIQUE/FK/CHECK/locks/connection
       |
       v
Infrastructure classification
       |
       v
Stable application error
       |
       +-- Permanent input/business conflict
       +-- Retryable transaction failure
       +-- Infrastructure availability failure
       +-- Unknown commit outcome / reconciliation
       |
       v
Rollback/retry/HTTP/logging policy
~~~

**Final practical takeaway:** *Inspect deeply to learn the cause, yet return an error contract owned by the application.* Separating provider/driver diagnostics from the domain keeps real JDBC/DBMS problems debuggable while preserving portability, data safety, and resilience across your JPA application.
