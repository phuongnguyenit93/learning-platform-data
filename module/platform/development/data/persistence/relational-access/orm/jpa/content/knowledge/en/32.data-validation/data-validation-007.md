# Distinguishing Pre-Write Uniqueness Checks from Actual UNIQUE Constraints in JPA

When building features such as account registration, product SKU creation, customer email capture, username storage, or order code generation, an application often needs to guarantee that **a value is not duplicated**. A natural first implementation is to query the database before writing:

```java
if (repository.existsByEmail(email)) {
    throw new DuplicateEmailException();
}

repository.save(new UserAccount(email));
```

This approach can provide early feedback if the email **already exists at query time**, but it **does not guarantee the email is still available when `INSERT` executes**. Two requests can simultaneously read "does not exist," then both attempt to create a row carrying that email.

The mechanism protecting the final invariant must live where all write transactions must be serialized/coordinated: **an actual `UNIQUE` constraint or unique index in the database**.

This lesson belongs to the **Data Validation** chapter of the **Data Persistence Relational Access ORM JPA** topic, focusing directly on **"Distinguishing pre-write uniqueness checks from actual UNIQUE constraints"**.

Contents covered:

- Why `existsBy...` or `SELECT COUNT(...)` cannot eliminate race conditions.
- How to design single-column or composite unique keys.
- The difference between JPA annotations and constraints actually deployed in the database.
- How to detect UNIQUE violations at `persist`, `flush`, or `commit`.
- How to translate database errors into business errors without masking other errors.
- How to test two transactions both passing a pre-check while only one transaction is allowed to write.
- Complex scenarios: string normalization, case sensitivity, `NULL`, tenant scope, soft delete, `@Version`, upsert, idempotency, and migration.

**Core principle:** *Pre-checks serve early feedback and user experience; an actual database `UNIQUE` constraint is what protects uniqueness under concurrent writes.*

---

## 1. Two Types of Checks Have Different Roles

A pre-check asks:

> "At the moment of this query, do I see a record carrying business key K?"

A database UNIQUE constraint enforces a requirement:

> "Do not allow an `INSERT` or `UPDATE` to produce a data state that violates the uniqueness of key K."

| Criterion | Pre-write check | Actual UNIQUE constraint |
| --- | --- | --- |
| Executed by | Application/service/repository | Database engine |
| Common mechanism | `existsBy...`, `COUNT`, `SELECT` | `UNIQUE`, unique index |
| Timing | Before write | When the database checks the write operation |
| Purpose | Early feedback, UX | Data invariant |
| Prevents two requests writing same value simultaneously | **Insufficient** | **Yes**, according to database semantics |
| Protects against native SQL / other apps | Only if those write paths also check | Yes, if all writers write to the constrained table |
| Adds an extra SELECT? | Usually yes | Not required |
| Subject to race between check and write? | Yes | Unique check point is coordinated by the DB |
| Error message | Easy to customize | Requires translating the SQL exception |
| Requires migration? | Not specifically for pre-check | **Yes**, to deploy the real constraint |

There is no contradiction if `existsByEmail(...)` returns `false` while the subsequent `INSERT` receives a unique violation: **they occur at two different times, and data can change in between**.

### 1.1. TOCTOU: check-then-act flaw

This scenario is commonly known as **time-of-check to time-of-use (TOCTOU)**:

```text
Transaction T1                        Transaction T2
--------------                        --------------
SELECT email K -> does not exist

                                      SELECT email K -> does not exist

INSERT email K
COMMIT succeeds

                                      INSERT email K
                                      |
                                      +-- With UNIQUE: rejected
                                      |
                                      +-- Without UNIQUE: duplicate may be written
```

A pre-check **does not reserve** value K, does not automatically lock a nonexistent key, and does not guarantee that the checking request will be the first request to write.

### 1.2. A transaction does not automatically turn SELECT into a reservation

Even when `SELECT` and `INSERT` are placed inside the same `@Transactional` method, two separate transactions can still both observe the state where no row exists before either writes.

A transaction guarantees atomicity according to database rules; it does not mean a read finding a nonexistent value will permanently lock that value across every database/isolation mode.

---

## 2. Defining the Unique Key from Business Requirements

Suppose a SaaS application has multiple organizations (tenants):

- One organization must not have two accounts with the same normalized email.
- Different organizations **are allowed** to have the same email.
- Input emails `Alice@Example.com` and `alice@example.com` are considered equivalent per product policy.
- When updating an account's email, this rule must still be enforced.

The business key to protect:

```text
(tenant_id, normalized_email)
```

Example:

| id | tenant_id | original email | normalized_email | Valid? |
| ---: | ---: | --- | --- | --- |
| 101 | 1 | Alice@Example.com | alice@example.com | Yes |
| 102 | 2 | alice@example.com | alice@example.com | Yes, different tenant |
| 103 | 1 | bob@example.com | bob@example.com | Yes |
| 104 | 1 | alice@example.com | alice@example.com | **No**, duplicates row 101 |

A global `UNIQUE(normalized_email)` is too strict because it blocks row 102. Two separate constraints `UNIQUE(tenant_id)` and `UNIQUE(normalized_email)` are even more wrong.

### 2.1. Questions to answer before writing annotations

1. Is uniqueness system-wide or per-tenant?
2. Is it case-sensitive or case-insensitive?
3. Do you use the user-entered value or a canonical key?
4. Is the field allowed to be `NULL`?
5. Does a soft-deleted record still occupy the name/email?
6. Can an account change its email?
7. Can restoring a soft-deleted account cause a conflict?
8. Are there multiple write paths from JPA, JDBC, batch, jobs, or another system?
9. Do retries of the same request need to be recognized via an idempotency key?
10. Is the invariant truly equality uniqueness, or something more complex such as overlapping time intervals?

**A unique constraint protects only the exact expression, column set, predicate, and comparison rules configured in the database.** Getting the rule wrong means broken business logic even when the database enforces the constraint perfectly.

---

## 3. JPA Entity with a Composite Unique Key

Example using Java 17+ and Jakarta Persistence.

```java
package com.example.accounts.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import jakarta.persistence.Version;
import java.util.Locale;

@Entity
@Table(
    name = "user_accounts",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_accounts_tenant_email",
        columnNames = {"tenant_id", "normalized_email"}
    )
)
public class UserAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "email", nullable = false, length = 320)
    private String email;

    @Column(
        name = "normalized_email",
        nullable = false,
        length = 320
    )
    private String normalizedEmail;

    @Version
    private Long version;

    protected UserAccount() {
    }

    public UserAccount(Long tenantId, String email) {
        if (tenantId == null) {
            throw new IllegalArgumentException(
                "tenantId is required"
            );
        }
        this.tenantId = tenantId;
        changeEmail(email);
    }

    public void changeEmail(String nextEmail) {
        if (nextEmail == null || nextEmail.isBlank()) {
            throw new IllegalArgumentException(
                "Email is required"
            );
        }

        String cleaned = nextEmail.strip();

        this.email = cleaned;
        this.normalizedEmail =
            cleaned.toLowerCase(Locale.ROOT);
    }

    public Long getId() {
        return id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public String getEmail() {
        return email;
    }

    public String getNormalizedEmail() {
        return normalizedEmail;
    }

    public Long getVersion() {
        return version;
    }
}
```

Here:

- `@Table(uniqueConstraints=...)` describes a **two-column unique key**.
- `columnNames` uses **database column names**, not Java field names.
- `tenantId` is modeled as a scalar to keep the example concise; a real system might map it as a `@ManyToOne` association.
- `changeEmail()` updates the display email and the normalized key together.
- `@Version` supports optimistic locking on a single row, but **does not prevent two new rows from having the same email**.

### 3.1. Email normalization is a business decision

`strip().toLowerCase(Locale.ROOT)` in the example illustrates a simple case-insensitive rule, **not complete canonicalization for every email address on the Internet**. The local part, Unicode, IDN domains, and how each email provider handles addresses each have nuances.

Do not apply provider-specific rules (such as stripping dots in usernames) universally to all email addresses. The system must define a clear policy and apply it consistently across legacy data, pre-checks, INSERTs, and UPDATEs.

### 3.2. Avoid letting email and normalized key drift apart

If there is a public setter that modifies only `email` without updating `normalizedEmail`, the application might check a key different from the data visible to users.

Keeping email changes inside a domain method helps reduce drift. However, bulk/native SQL can still bypass this method; if there are multiple writers, consider a generated column or database-level functional index.

---

## 4. Actual UNIQUE Constraint in the Database

Illustrative PostgreSQL DDL:

```sql
CREATE TABLE user_accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email VARCHAR(320) NOT NULL,
    normalized_email VARCHAR(320) NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT uk_accounts_tenant_email
        UNIQUE (tenant_id, normalized_email)
);
```

UNIQUE protects even write paths that do not run through Java pre-checks:

```text
JPA EntityManager.persist()
Spring Data JpaRepository.save()
JDBC PreparedStatement
Native SQL
Batch job, ETL
Another application writing to the same table
```

The database must enforce the constraint when writers operate concurrently on that table. This is the most important point for **correctness across multiple instances and multiple write processes**.

### 4.1. An annotation does not mean the constraint exists

```java
@Column(unique = true)
private String username;
```

and:

```java
@Table(
    uniqueConstraints = @UniqueConstraint(
        columnNames = {"tenant_id", "normalized_email"}
    )
)
```

are **schema metadata**. In production with an existing database using Flyway/Liquibase/SQL migrations, changing annotations **does not automatically ensure the existing table is altered**.

If the constraint has not been deployed, the database can continue accepting duplicate rows even though the Java entity already has `@UniqueConstraint`.

### 4.2. Do not rely solely on ORM schema validation

Some provider validation modes check tables and columns, but do not necessarily verify every exact unique index, expression index, partial predicate, or collation required by business rules.

Use:

- Explicit migrations.
- Database metadata verification.
- Real duplicate INSERT tests.
- Tests for allowed cases, such as the same email across two tenants.

### 4.3. Meaningful constraint names help error handling

Examples:

```text
uk_accounts_tenant_email
uk_accounts_tenant_username
uk_products_tenant_sku
uk_orders_tenant_code
```

Stable names allow translating exceptions to business error codes without parsing free-form SQL exception strings.

---

## 5. Single-Column, Composite, and Primary Keys

### 5.1. Single-column unique

If username must be globally unique across the system:

```java
@Column(
    name = "username",
    nullable = false,
    unique = true
)
private String username;
```

The database needs a constraint/index representing:

```sql
UNIQUE (username)
```

### 5.2. Tenant-scoped composite unique

If SKU is only unique within a tenant:

```java
@Table(
    name = "products",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_products_tenant_sku",
        columnNames = {"tenant_id", "sku"}
    )
)
```

corresponds to:

```sql
UNIQUE (tenant_id, sku)
```

This is not equivalent to two separate unique constraints on each individual column.

### 5.3. Primary key does not replace business unique

`@Id` gives each row an independent identity:

```text
id=101, email=alice@example.com
id=102, email=alice@example.com
```

Two different IDs do not violate the primary key at all. Only a business unique constraint prevents duplicate emails if required.

### 5.4. Hibernate @NaturalId does not replace migration either

`@NaturalId` is a Hibernate extension describing natural identity and can assist with caching/querying by natural ID. It **does not prove by itself that the production database has the right UNIQUE constraint**. Migrations must still be deployed and verified.

---

## 6. Pre-Check with Spring Data JPA

Repository:

```java
package com.example.accounts.repository;

import com.example.accounts.domain.UserAccount;
import org.springframework.data.jpa.repository.JpaRepository;

public interface UserAccountRepository
        extends JpaRepository<UserAccount, Long> {

    boolean existsByTenantIdAndNormalizedEmail(
        Long tenantId,
        String normalizedEmail
    );
}
```

Service:

```java
package com.example.accounts.service;

import com.example.accounts.domain.UserAccount;
import com.example.accounts.repository.UserAccountRepository;
import java.util.Locale;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class RegisterAccountService {

    private final UserAccountRepository accounts;

    public RegisterAccountService(
            UserAccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional
    public Long register(Long tenantId, String email) {
        if (tenantId == null ||
                email == null ||
                email.isBlank()) {
            throw new IllegalArgumentException(
                "Tenant and email are required"
            );
        }

        String canonical =
            email.strip().toLowerCase(Locale.ROOT);

        if (accounts.existsByTenantIdAndNormalizedEmail(
                tenantId, canonical)) {
            throw new DuplicateEmailException();
        }

        UserAccount account =
            accounts.save(new UserAccount(tenantId, email));

        return account.getId();
    }
}
```

Application-defined domain exception:

```java
package com.example.accounts.service;

public class DuplicateEmailException
        extends RuntimeException {

    public DuplicateEmailException() {
        super("Email already exists in this tenant");
    }
}
```

**Pre-check provides early feedback only.** The database still needs `UNIQUE (tenant_id, normalized_email)`.

### 6.1. Why can a race still happen?

```text
Request A: exists(...) -> false
Request B: exists(...) -> false

Request A: save(...)
Request B: save(...)
```

Both passed the `if`. One writer is allowed to commit; the other writer must be rejected by the unique constraint or receive the corresponding outcome under transaction/database policy.

### 6.2. `save()` is not `commit()`

`save()` may simply make the entity managed or send SQL early depending on ID generation/provider. A UNIQUE violation can appear at `save`, `flush`, `saveAndFlush`, or during commit.

A `@Transactional` method can finish its entire body before the transaction interceptor begins committing. Therefore, **a `try/catch` only around `repository.save()` might miss an exception thrown at commit**.

### 6.3. A UI pre-check is not a reservation

An email-availability endpoint might return `available=true`, yet by the time the user submits the form, another request has already created that email.

The UI must be prepared to handle `409 Conflict` from the account-creation API even after previously receiving an available status.

---

## 7. Plain JPQL Pre-Check

Without Spring Data:

```java
private static boolean accountExists(
        EntityManager em,
        Long tenantId,
        String normalizedEmail) {

    Long count = em.createQuery(
        """
        SELECT COUNT(a)
        FROM UserAccount a
        WHERE a.tenantId = :tenant
          AND a.normalizedEmail = :email
        """,
        Long.class
    )
    .setParameter("tenant", tenantId)
    .setParameter("email", normalizedEmail)
    .getSingleResult();

    return count > 0L;
}
```

`COUNT` is easy to understand, though not the only optimal query shape. An `EXISTS`-style query or selecting a single row with an appropriate limit may be faster depending on the database and index. Measure actual execution plans/latency before standardizing a choice.

### 7.1. A transaction wrapping both check and write still races

```java
em.getTransaction().begin();

boolean exists = accountExists(
    em, tenantId, normalizedEmail
);

if (!exists) {
    em.persist(account);
}

em.getTransaction().commit();
```

Two transactions can still both observe `exists=false` at different moments before either writes.

### 7.2. SELECT FOR UPDATE on a nonexistent row

```sql
SELECT id
FROM user_accounts
WHERE tenant_id = 1
  AND normalized_email = 'alice@example.com'
FOR UPDATE;
```

When zero rows match, **you cannot assume a lock has reserved that email** across all databases/isolation modes.

Some engines have gap locks or predicate locks. Those are database-specific mechanisms and do not simply replace a UNIQUE constraint.

---

## 8. Two Transactions Passing the Pre-Check Together

Suppose the email does not exist yet:

```text
Time         Transaction T1                  Transaction T2
---------    --------------                  --------------
t1           BEGIN                           BEGIN

t2           SELECT COUNT(key) -> 0

t3                                           SELECT COUNT(key) -> 0

t4           INSERT key

t5           COMMIT

t6                                           INSERT key

t7                                           UNIQUE violation
                                             ROLLBACK

Final database state: one row with key
```

T1 and T2 both accurately read the state visible to them at SELECT time. **The bug is not that the two SELECTs were wrong; the bug occurs if the application trusts SELECT as sufficient protection for the final state.**

### 8.1. When T2 runs INSERT before T1 commits

T2 may wait on a unique-key lock or wait for T1 to finish:

```text
T1 INSERT K, uncommitted
T2 INSERT K -> may wait

T1 COMMIT   -> T2 gets unique violation
T1 ROLLBACK -> T2 may INSERT successfully
```

Exact behavior depends on database/isolation/driver. To test UNIQUE behavior with minimal flakiness, use the interleaving: **both run SELECT first, T1 commits, then T2 runs INSERT**.

### 8.2. Serializable isolation does not replace the unique guarantee

At higher isolation levels, some DBs may throw a serialization failure rather than the same unique-violation error on every schedule. If a test aims to verify a **specific constraint name/SQLSTATE**, specify the database and isolation level explicitly. If the goal is **no duplicates after concurrent transactions**, invariant assertions can account for allowed outcomes.

---

## 9. When Can a UNIQUE Violation Be Reported?

A transaction flow:

```text
BEGIN
   |
   v
Pre-check SELECT
   |
   v
EntityManager.persist(account)
   |
   v
SQL INSERT when provider chooses to execute
   |
   +-- UNIQUE OK -------> COMMIT
   |
   +-- UNIQUE violation -> exception -> ROLLBACK
```

With `GenerationType.IDENTITY`, the provider may INSERT early to obtain the generated ID. With other strategies, the error may surface at `flush()` or `commit()`.

### 9.1. Flush is not commit

```java
em.persist(account);
em.flush(); // INSERT may finish, yet transaction has not committed.
```

After a successful flush, the transaction can still roll back if subsequent business logic fails.

### 9.2. saveAndFlush only changes synchronization timing

```java
accounts.saveAndFlush(account);
```

This can surface UNIQUE errors earlier, but it **does not eliminate races and does not equal committed state**.

### 9.3. Deferrable unique constraints

Some DBs support unique constraints checked later, potentially at commit if configured as deferred. Not all unique indexes/DBs support this kind of deferral.

Exception handlers should cover the transaction boundary rather than relying solely on a single `flush` line.

---

## 10. Three Layers of Data Validation to Distinguish

| Layer | Tools | Purpose |
| --- | --- | --- |
| Bean Validation | `@NotBlank`, `@Email`, `@Size` | Format and value checks |
| Application pre-check | `existsBy...`, `COUNT` | Inspect pre-write state |
| Database integrity | `UNIQUE`, `NOT NULL`, `CHECK`, `FOREIGN KEY` | Real data invariants |

### 10.1. @Email does not check email uniqueness

```java
@NotBlank
@Email
private String email;
```

This performs syntax and blank validation per implementation, with no concurrency guarantee.

### 10.2. Custom @UniqueEmailValidator still has TOCTOU

If a custom Bean Validation `ConstraintValidator` calls a repository SELECT and returns true, two requests can still both pass the validator before writing.

Custom validation can serve UX; do not use it to replace database UNIQUE.

### 10.3. Two kinds of ConstraintViolationException

**Bean Validation:**

```java
jakarta.validation.ConstraintViolationException
```

**Hibernate ORM database constraint error:**

```java
org.hibernate.exception.ConstraintViolationException
```

They share the same simple class name but have completely different meanings. The second can represent UNIQUE, FK, CHECK, or NOT NULL, and does not automatically mean "duplicate email."

---

## 11. JDBC, JPA, and Spring Exception Layers

An error chain may look like:

```text
DB unique violation
        |
        v
JDBC SQLException
        |
        v
ORM/JPA exception
        |
        v
Spring DataAccessException / transaction wrapper
        |
        v
REST exception handler
```

Wrapper types depend on DB, JPA provider, when the exception occurred, Spring transaction manager, and exception translation.

### 11.1. PostgreSQL SQLSTATE 23505

PostgreSQL uses SQLSTATE `23505` for `unique_violation`.

```java
private static boolean isPostgresUniqueViolation(
        Throwable error) {

    for (Throwable current = error;
            current != null;
            current = current.getCause()) {

        if (current instanceof java.sql.SQLException sql
                && "23505".equals(sql.getSQLState())) {
            return true;
        }
    }

    return false;
}
```

This is a **PostgreSQL-specific** classifier. On other DBs, use the appropriate error code/SQLState rather than blindly copying `23505`.

### 11.2. SQLSTATE alone does not identify which unique key failed

If a table has:

```sql
UNIQUE (tenant_id, normalized_email);
UNIQUE (tenant_id, username);
```

both can report `23505`. To return the right error for email versus username, you need the constraint name or structured DB metadata.

### 11.3. Hibernate constraint name

Hibernate ORM provides:

```java
org.hibernate.exception.ConstraintViolationException
    .getConstraintName()
```

The provider may return `uk_accounts_tenant_email`, though sometimes the value is null or includes schema/quotes depending on dialect and driver.

### 11.4. Spring DataIntegrityViolationException

`org.springframework.dao.DataIntegrityViolationException` can wrap UNIQUE, FK, NOT NULL, CHECK, or other integrity failures.

**Never write `catch (DataIntegrityViolationException) { throw new DuplicateEmailException(); }` unconditionally.**

---

## 12. Translating Unique Violations Properly into Business Errors

Hibernate-specific classifier:

```java
package com.example.accounts.service;

public final class IntegrityClassifier {

    private static final String EMAIL_CONSTRAINT =
        "uk_accounts_tenant_email";

    private IntegrityClassifier() {
    }

    public static boolean isDuplicateTenantEmail(
            Throwable error) {

        for (Throwable current = error;
                current != null;
                current = current.getCause()) {

            if (current instanceof
                    org.hibernate.exception.ConstraintViolationException
                    hibernateError) {

                String constraint =
                    hibernateError.getConstraintName();

                if (constraint != null &&
                        EMAIL_CONSTRAINT.equalsIgnoreCase(
                            constraint
                        )) {
                    return true;
                }
            }
        }

        return false;
    }
}
```

This example should be **tested against the exact Hibernate/dialect/database stack**. If the DB/driver does not return the constraint name, the application needs a supplementary classification policy; do not fabricate "email already exists" when metadata is insufficient.

### 12.1. Do not parse arbitrary message text

Wrong:

```java
if (exception.getMessage().contains("Duplicate entry")) {
    // ...
}
```

Messages can change across drivers, versions, and locales, or contain sensitive data. Prefer structured metadata, SQLState, and known constraint names.

### 12.2. Unknown errors must keep their true classification

A dropped connection, syntax error, missing table, or FK violation is not a duplicate email. Infrastructure errors must be logged/classified separately; do not return misleading messages that cause users to keep changing emails while still failing to register.

---

## 13. REST API and HTTP 409 Conflict

An error response DTO:

```java
public record ApiError(
    String code,
    String message
) {
}
```

Example with Spring MVC:

```java
@RestControllerAdvice
public class AccountExceptionAdvice {

    @ExceptionHandler(DuplicateEmailException.class)
    public ResponseEntity<ApiError> duplicate(
            DuplicateEmailException ex) {

        return ResponseEntity
            .status(HttpStatus.CONFLICT)
            .body(new ApiError(
                "EMAIL_ALREADY_EXISTS",
                "Email is already used in this tenant"
            ));
    }

    @ExceptionHandler(DataIntegrityViolationException.class)
    public ResponseEntity<ApiError> integrity(
            DataIntegrityViolationException ex) {

        if (IntegrityClassifier.isDuplicateTenantEmail(ex)) {
            return ResponseEntity
                .status(HttpStatus.CONFLICT)
                .body(new ApiError(
                    "EMAIL_ALREADY_EXISTS",
                    "Email is already used in this tenant"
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

Spring MVC imports:

```java
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
```

This handler uses an illustrative fallback; a production system should have a dedicated error taxonomy for FK/CHECK/NOT NULL, validation failures, and unexpected errors.

### 13.1. Why 409?

`409 Conflict` fits many create/update APIs when a request conflicts with resource state. An API may choose another code per contract, such as `422`, as long as it is consistent.

Do not map **every** database integrity violation to 409.

### 13.2. Do not expose SQL to the client

Do not return raw exception messages, SQL text, constraint diagnostics containing data values, or stack traces. Log internally with a correlation ID and comply with data-protection policies.

### 13.3. `@Transactional` method body and commit boundary

The transaction interceptor may commit after the method body returns. If commit fails, the exception occurs **outside any internal try/catch around `save()`**.

Place error mapping at a boundary enclosing the completed transactional service call, or design dedicated tested translation.

---

## 14. Roll Back After a Unique Violation

An SQL error can mark the transaction rollback-only or leave the DB transaction aborted. In PostgreSQL, continuing to issue queries inside the same transaction after a constraint violation will fail.

Wrong:

```java
try {
    em.flush();
} catch (PersistenceException ex) {
    // Wrong to keep querying while the transaction is aborted.
    boolean exists = accountExists(em, tenantId, email);
}
```

A safe pattern is generally:

1. Catch the exception at the appropriate boundary.
2. Roll back the transaction if still active.
3. Do not reuse a failed persistence context as a healthy transaction.
4. Classify using metadata retained on the exception.
5. If re-reading the database is required, open a new transaction and context.

### 14.1. Resource-local example

```java
public Long register(
        EntityManagerFactory emf,
        Long tenantId,
        String email) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        UserAccount candidate =
            new UserAccount(tenantId, email);

        if (accountExists(
                em, tenantId,
                candidate.getNormalizedEmail())) {
            throw new DuplicateEmailException();
        }

        em.persist(candidate);
        em.flush();

        Long id = candidate.getId();

        em.getTransaction().commit();
        return id;

    } catch (RuntimeException ex) {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }

        if (IntegrityClassifier.isDuplicateTenantEmail(ex)) {
            throw new DuplicateEmailException();
        }

        throw ex;

    } finally {
        em.close();
    }
}
```

This applies to **RESOURCE_LOCAL**. With JTA or Spring-managed transactions, do not call `em.getTransaction()` to control container-managed transactions.

### 14.2. Do not swallow DataIntegrityViolationException in @Transactional

Wrong:

```java
@Transactional
public Long register(...) {
    try {
        accounts.saveAndFlush(account);
    } catch (DataIntegrityViolationException ex) {
        return -1L;
    }
}
```

The transaction may already be unable to commit, yet the method returns a fake "ID." Let the error propagate and roll back, then convert it to a domain/API error at the appropriate boundary.

---

## 15. Testing Real UNIQUE Constraints, Not Just Mocking Pre-Checks

A unit test can cover the branch:

```java
when(repository.existsByTenantIdAndNormalizedEmail(
    100L, "alice@example.com"
)).thenReturn(true);
```

This proves only that the service throws when the repository reports existence.

It **does not verify**:

- Whether UNIQUE exists in the DB.
- What SQLState the driver returns.
- Whether two transactions passing the pre-check get rejected at INSERT.
- Whether the transaction rolls back properly.
- Whether the constraint has the right columns, collation, and predicate.

You need a **JPA integration test** against a real database or production-equivalent environment.

### 15.1. Fixture helper

JUnit 5 and `EntityManagerFactory` RESOURCE_LOCAL example:

```java
private static Long insertCommitted(
        EntityManagerFactory emf,
        Long tenantId,
        String email) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        UserAccount account =
            new UserAccount(tenantId, email);

        em.persist(account);
        em.flush();

        Long id = account.getId();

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
    if (em != null &&
            em.isOpen() &&
            em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
}
```

Create fixture data in a separate transaction, commit, and close the EntityManager before running the measured test.

### 15.2. Testing duplicate INSERT even without pre-check

```java
@Test
void databaseRejectsDuplicateWithoutPrecheck() {
    Long tenantId = 100L;

    String email =
        "unique-" + UUID.randomUUID() + "@example.test";

    insertCommitted(emf, tenantId, email);

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        RuntimeException error = assertThrows(
            RuntimeException.class,
            () -> {
                em.persist(
                    new UserAccount(tenantId, email)
                );
                em.flush();
                em.getTransaction().commit();
            }
        );

        assertTrue(
            isPostgresUniqueViolation(error),
            "Expected PostgreSQL UNIQUE violation"
        );

    } finally {
        rollbackIfActive(em);
        em.close();
    }
}
```

This is a PostgreSQL-specific test when using the `isPostgresUniqueViolation` helper. For other DBs, substitute the corresponding classifier.

**Do not assert an arbitrary `RuntimeException`**: network errors or a missing table could still produce a false-green test.

---

## 16. Testing Two Transactions Both Passing the Pre-Check

To demonstrate TOCTOU and UNIQUE, use **two separate EntityManagers** and control the interleaving:

```text
T1 BEGIN                         T2 BEGIN

T1 SELECT COUNT(K) -> 0          T2 SELECT COUNT(K) -> 0

T1 INSERT K
T1 COMMIT

                                 T2 INSERT K
                                 UNIQUE violation
                                 ROLLBACK

VERIFY in a fresh EM:
  COUNT(K) = 1
```

### 16.1. Illustrative JUnit 5 code

```java
@Test
void twoPrechecksPassButOnlyOneInsertCanCommit() {
    Long tenantId = 100L;

    String email =
        "race-" + UUID.randomUUID() + "@example.test";

    String canonical =
        email.toLowerCase(Locale.ROOT);

    EntityManager em1 = emf.createEntityManager();
    EntityManager em2 = emf.createEntityManager();

    try {
        em1.getTransaction().begin();
        em2.getTransaction().begin();

        // Both SELECT before either writes.
        assertFalse(
            accountExists(em1, tenantId, canonical)
        );

        assertFalse(
            accountExists(em2, tenantId, canonical)
        );

        em1.persist(
            new UserAccount(tenantId, email)
        );
        em1.getTransaction().commit();

        RuntimeException conflict = assertThrows(
            RuntimeException.class,
            () -> {
                em2.persist(
                    new UserAccount(tenantId, email)
                );
                em2.flush();
                em2.getTransaction().commit();
            }
        );

        assertTrue(
            isPostgresUniqueViolation(conflict)
        );

    } finally {
        rollbackIfActive(em2);
        rollbackIfActive(em1);
        em2.close();
        em1.close();
    }

    // Use a fresh context to read committed state.
    EntityManager verify = emf.createEntityManager();

    try {
        Long count = verify.createQuery(
            """
            SELECT COUNT(a)
            FROM UserAccount a
            WHERE a.tenantId = :tenant
              AND a.normalizedEmail = :email
            """,
            Long.class
        )
        .setParameter("tenant", tenantId)
        .setParameter("email", canonical)
        .getSingleResult();

        assertEquals(1L, count);

    } finally {
        verify.close();
    }
}
```

### 16.2. Conditions for running the test

- Real JPA provider and PostgreSQL test DB with an actual `UNIQUE (tenant_id, normalized_email)`.
- Appropriate isolation level, such as READ COMMITTED.
- Two independent transactions, not wrapped inside a single outer `@Transactional` test.
- Fixture data with unique emails, typically using UUIDs.
- A classifier reading the right SQLSTATE from the exception chain.
- No other test sharing the same unique key.

### 16.3. Why aren't two Java threads strictly required?

Two transactions can be interleaved **on a single test thread** and still prove the check-then-act race: both run SELECT first, the first transaction commits, and the second writes based on stale knowledge.

Separate multi-threaded tests are useful when verifying connection pools, row locking, HTTP retries, and scheduling. Do not use `Thread.sleep()` to guess commit timing.

### 16.4. Why verify with a new EntityManager?

Objects inside `em2` may still hold uncommitted Java state after rollback. Only a fresh context provides clear evidence that the database ends up with one row rather than two.

---

## 17. Control Tests: Right-Scoped Uniqueness

### 17.1. Duplicate email across two tenants must be allowed

```java
@Test
void sameEmailCanExistInDifferentTenants() {
    String email =
        "shared-" + UUID.randomUUID() + "@example.test";

    Long id1 = insertCommitted(emf, 100L, email);
    Long id2 = insertCommitted(emf, 200L, email);

    assertNotEquals(id1, id2);
}
```

If this test fails, you may have created an overly broad global UNIQUE constraint on `normalized_email`.

### 17.2. Case-insensitive policy must be tested

```text
Tenant 100:
  INSERT Alice@Example.com
  INSERT alice@example.com

If policy is case-insensitive:
  the second write must be rejected by UNIQUE.
```

Do not just assert `String.equalsIgnoreCase` in Java; verify that the canonical value and database index operate under the same policy.

### 17.3. UPDATE must also be constrained

```text
Account A: alice@example.com
Account B: bob@example.com

B.changeEmail("alice@example.com")
flush/commit -> UNIQUE violation
```

If you test only the create endpoint and forget update, another write path can violate the invariant.

---

## 18. @Version Does Not Replace UNIQUE

`@Version` detects **stale writes on the same entity row**:

```text
T1 reads UserAccount#101 version=3
T2 reads UserAccount#101 version=3
T1 updates/commits -> version=4
T2 updates old version=3 -> optimistic conflict
```

UNIQUE addresses a different case:

```text
T1 INSERT UserAccount#201 with email=alice
T2 INSERT UserAccount#202 with email=alice
```

Two different IDs mean `@Version` has no idea that two rows violate the same business key.

| Problem | Suitable mechanism |
| --- | --- |
| Two transactions modify the same row | `@Version` or another concurrency strategy |
| Two INSERTs on different rows with same email | UNIQUE |
| Two UPDATEs on different rows with same new SKU | UNIQUE |
| Retrying the same request | Idempotency key |
| Preventing overlapping booking ranges | Requires another exclusion/locking strategy per DB |
| Non-negative inventory under contention | Atomic SQL/version/locking and appropriate invariant |

---

## 19. NULL and UNIQUE: Not Always Intuitive

In many DBs, UNIQUE allows multiple rows containing `NULL` in a unique column (for example PostgreSQL by default). Some engines have different rules.

```sql
CREATE TABLE contacts (
    id BIGINT PRIMARY KEY,
    phone VARCHAR(40) UNIQUE
);
```

Do not assume this table forbids two rows with `phone=NULL`.

### 19.1. Required fields need NOT NULL

```sql
normalized_email VARCHAR(320) NOT NULL
```

together with:

```sql
UNIQUE (tenant_id, normalized_email)
```

And in JPA:

```java
@Column(nullable = false)
private String normalizedEmail;
```

Java metadata does not replace an actual NOT NULL constraint deployed in the DB.

### 19.2. Composite unique and NULL

If one component of a composite key is nullable, rows containing NULL in that part may be treated as non-conflicting depending on DB semantics.

### 19.3. If NULLs should also count as "duplicates"

You must use a DB-specific feature or change the data model. PostgreSQL offers `NULLS NOT DISTINCT` in supported versions; do not assume every DB shares the same syntax.

### 19.4. Empty string differs from NULL

`""` is typically an actual string value, distinct from NULL. Bean Validation and domain validation must define empty-string handling explicitly rather than leaving it to UNIQUE.

---

## 20. Case, Collation, and Canonicalization

A unique constraint on raw email does not specify whether:

```text
Alice@Example.com
alice@example.com
```

are treated as one value or two. Behavior depends on database collation/column type.

### 20.1. Approach 1: normalized column

```text
email            = Alice@Example.com
normalized_email = alice@example.com
```

Place UNIQUE on the normalized value or a composite key containing it.

### 20.2. Approach 2: functional unique index

PostgreSQL example:

```sql
CREATE UNIQUE INDEX ux_accounts_tenant_lower_email
ON user_accounts (tenant_id, lower(email));
```

This is a **database-specific expression index**, not portably representable via `@UniqueConstraint(columnNames=...)` across every JPA provider.

### 20.3. Approach 3: case-insensitive type/collation

Some DBs support case-insensitive types or collations, such as PostgreSQL `citext`. Verify Unicode/case-folding, migrations, and queries share the same semantics.

### 20.4. Pre-check must match the unique rule

If the pre-check lowercases while the DB unique constraint sits on raw email with a case-sensitive collation, write paths bypassing the normalized field can create business duplicates.

Define a clear **equivalence relation** and apply it across all writers.

---

## 21. Soft Delete and Partial UNIQUE

Suppose an account has:

```java
private Instant deletedAt;
```

and business rules allow reusing an email after an account is soft-deleted.

A global UNIQUE constraint:

```sql
UNIQUE (tenant_id, normalized_email)
```

still lets the deleted row occupy the email.

In PostgreSQL you can use:

```sql
CREATE UNIQUE INDEX ux_accounts_active_email
ON user_accounts (tenant_id, normalized_email)
WHERE deleted_at IS NULL;
```

This is a **partial unique index**, not portable `@Table(uniqueConstraints=...)`.

### 21.1. Do not keep the old global UNIQUE if reuse is desired

If the old constraint remains, an active partial index will not enable email reuse. Migrations must update or remove the old constraint according to policy.

### 21.2. Restore can also conflict

```sql
UPDATE user_accounts
SET deleted_at = NULL
WHERE id = ?;
```

If the email is already used by another active user, restore must be rejected by the partial UNIQUE index.

### 21.3. Pre-check needs the same predicate

```jpql
WHERE a.tenantId = :tenant
  AND a.normalizedEmail = :email
  AND a.deletedAt IS NULL
```

Even with the exact predicate, the pre-check still has a race; the database partial index protects the final invariant.

---

## 22. Upsert and Idempotency Are Not the Same as Pre-Check

PostgreSQL has atomic conflict handling:

```sql
INSERT INTO user_accounts (
    tenant_id, email, normalized_email, version
)
VALUES (?, ?, ?, 0)
ON CONFLICT (tenant_id, normalized_email)
DO NOTHING;
```

This is conflict handling at the database level, not SELECT followed by INSERT.

### 22.1. DO NOTHING is not always right for a create-only API

A create endpoint usually needs to return "already exists" rather than silently doing nothing. Check affected-row count or `RETURNING` output appropriately to distinguish created from conflicted.

### 22.2. DO UPDATE can overwrite an existing account

Use `ON CONFLICT ... DO UPDATE` only when the business operation is genuinely an upsert. Do not use an upsert statement to mask a duplicate business key when the contract only permits creating a new record.

### 22.3. Native upsert has a different lifecycle than managed entity update

Native/bulk SQL can bypass JPA callbacks and dirty checking, leaving an open persistence context holding stale state. Test cache, version, and transaction behavior separately.

### 22.4. An idempotency key is a different invariant

```sql
UNIQUE (tenant_id, idempotency_key)
```

can be used to recognize retries of the same request. Unique email represents a business key. Two requests with the same email are **not necessarily** retries of the same intent.

---

## 23. Migration: Adding UNIQUE to Existing Data

A running database may already contain duplicates. Before adding a constraint:

```sql
SELECT
    tenant_id,
    normalized_email,
    COUNT(*) AS occurrences
FROM user_accounts
GROUP BY tenant_id, normalized_email
HAVING COUNT(*) > 1;
```

If duplicates exist, creating UNIQUE can fail.

### 23.1. Migration workflow

1. Lock down canonicalization and uniqueness scope.
2. Backfill the normalized field in a controlled manner.
3. Count and classify existing duplicates.
4. Resolve duplicates according to business ownership; do not blindly delete linked data.
5. Review foreign keys, audit logs, and history.
6. Control concurrent writes during the transition window.
7. Deploy appropriate UNIQUE and NOT NULL constraints.
8. Verify metadata and run real duplicate tests.
9. Monitor violation rates after rollout.

### 23.2. Indexes on large tables

PostgreSQL supports:

```sql
CREATE UNIQUE INDEX CONCURRENTLY
    ux_accounts_tenant_email
ON user_accounts (tenant_id, normalized_email);
```

`CREATE INDEX CONCURRENTLY` does not run inside a normal transaction block. Migration tools may need non-transactional configuration for this step.

This is an example of an online approach, **not a command to run blindly in production without planning**.

### 23.3. Race window during migration

If writers keep writing freely during backfill/index creation, new duplicates can appear. Pre-checks are insufficient to protect the transition window; you need a rollout/write coordination strategy.

---

## 24. Verifying Constraints/Indexes in PostgreSQL

Unique constraints:

```sql
SELECT
    conname,
    pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = 'user_accounts'::regclass
  AND contype = 'u';
```

Indexes, including partial/expression indexes:

```sql
SELECT
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname = current_schema()
  AND tablename = 'user_accounts';
```

A partial unique index may not appear as a table-level `UNIQUE` entry in `pg_constraint`, so inspect the right metadata views.

### 24.1. Metadata alone does not prove the business rule

A unique index might exist yet cover the wrong columns, wrong case policy, wrong soft-delete predicate, or wrong NULL semantics. Therefore test:

- Duplicate keys are rejected.
- Valid keys in different tenants are allowed.
- Duplicate-causing UPDATE/restore operations are rejected.
- Case/canonicalization variants are handled consistently.
- Two competing transactions do not leave a duplicate behind.

---

## 25. When Are Pre-Checks Beneficial and When Can They Be Skipped?

A pre-check is useful when you need to:

- Show availability to the user before form submission.
- Provide user-friendly feedback when a duplicate already exists.
- Validate multiple business conditions prior to writing.
- Reduce common constraint errors on the happy path.

Server-side pre-checks may be omitted on some create paths when:

- Duplicates are rare.
- An extra SELECT round trip noticeably increases latency.
- Constraints/indexes are properly deployed.
- Error classification and API contracts are well defined.
- Clients handle `409 Conflict` properly.

**With or without a pre-check, database UNIQUE must still exist.**

### 25.1. Batch import and SELECT overhead

With 10,000 accounts, "SELECT then INSERT per account" can trigger tens of thousands of round trips. Consider staging tables, chunking, batch inserts, or atomic database conflict handling.

However, when a batch encounters a duplicate, define clearly whether to roll back the entire batch, skip the item, report per-row errors, or retry per policy. Never drop UNIQUE just to gain throughput.

---

## 26. Monitoring and Security

Metrics you can track:

```text
account_create_attempts_total
account_create_success_total
account_create_precheck_conflict_total
account_create_unique_violation_total
account_create_other_failure_total
```

These are illustrative metric names, not built-in JPA metrics.

Some unique violations are normal business conflicts. If the rate spikes sharply, investigate causes such as:

- Non-idempotent client retries.
- Canonicalization bugs.
- Order code generation bugs.
- Duplicate batch imports.
- Traffic shifts.
- Cross-tenant data mixing.

### 26.1. Scope SQL logs appropriately

Hibernate 6 in dev/test:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Bind logs can contain emails, IDs, and personal data. Do not enable TRACE across production without appropriate redaction, access control, and retention policies.

### 26.2. Never expose raw SQL exceptions in API responses

Responses should contain only controlled business error codes/messages. Log internally with constraint name, correlation ID, and necessary context while minimizing direct logging of sensitive values.

---

## 27. Common Misconceptions

**"Once `existsBy...` is called, duplicates are impossible."** False: TOCTOU race.

**"Adding `@Column(unique=true)` is enough."** False if the constraint has not been deployed in the real database.

**"Putting SELECT and INSERT in the same `@Transactional` is enough."** Insufficient across many isolation modes.

**"`@Version` blocks two duplicate email INSERTs."** No: the two entity rows have different IDs.

**"`save` returning an ID means it committed."** No: IDs can be generated before commit.

**"`saveAndFlush` means committed."** No: a flush can still roll back.

**"`ConstraintViolationException` is always Bean Validation."** No: distinguish the package.

**"`DataIntegrityViolationException` is always duplicate email."** No: it can be FK/CHECK/NOT NULL.

**"`UNIQUE(email)` is always case-insensitive."** No: depends on DB collation/type.

**"`UNIQUE` always forbids multiple NULLs."** No: NULL semantics vary across engines.

**"Soft delete automatically frees the unique key."** No if the constraint still covers deleted rows.

**"`SELECT FOR UPDATE` guarantees locking a nonexistent key."** Not portable.

**"Upsert always replaces a create-only API."** No: DO NOTHING and DO UPDATE have distinct semantics.

**"Mocking the repository proves DB UNIQUE."** No: integration tests against a real DB are required.

---

## 28. Troubleshooting Matrix

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Duplicate email despite pre-check | Race between SELECT and INSERT | Real UNIQUE constraint |
| Annotation present, DB allows duplicates | Missing migration | Verify physical schema |
| Two tenants cannot share an email | Global unique too strict | Composite unique |
| Case variants are not blocked | Canonical/DB collation mismatch | Unify equality policy |
| UNIQUE migration fails | Existing duplicate rows | Planned data cleanup |
| Error happens at commit instead of save | Delayed flush/check | Handle at tx boundary |
| Duplicate returns 500 | Missing error translation | Map to 409 / domain conflict |
| FK failure reported as duplicate email | Overly broad catch on integrity exception | Classify by constraint |
| Further query fails after SQL error | Transaction aborted | Roll back first |
| saveAndFlush succeeds then rolls back | Flush is not commit | Wait for tx outcome |
| Duplicates despite `@Version` | Two rows with different identities | UNIQUE |
| Soft-delete prevents email reuse | Global constraint | Partial unique / migration |
| Restore causes conflict | Active account already owns key | Validate restore |
| H2 passes, PostgreSQL behaves differently | SQLSTATE/NULL/isolation differences | Test on target DB |
| UI shows available then API returns 409 | Normal TOCTOU race | Handle 409 on submit |
| Upsert overwrites another account | DO UPDATE mismatch with contract | Adjust DML/contract |
| SQL/email leaked in response | Printing raw exception | Redact / error DTO |

---

## 29. Scenario Exercises and Solutions

### Exercise 1. Two transactions both see "does not exist"

T1 and T2 both get `exists=false`, then both create the same email.

**Answer:** Pre-check does not protect the window after SELECT; database UNIQUE must reject one transaction.

### Exercise 2. Entity has @UniqueConstraint yet production still allows duplicates

**Answer:** The constraint may not have been deployed by migrations. Verify DDL and test a real duplicate INSERT.

### Exercise 3. Per-tenant email uniqueness

**Answer:** Use `UNIQUE(tenant_id, normalized_email)`.

### Exercise 4. Does @Version replace UNIQUE?

**Answer:** No. `@Version` protects against stale updates on the same row; UNIQUE protects a business key across multiple rows.

### Exercise 5. Violation at persist

**Answer:** IDENTITY can trigger an early INSERT. Tests and handlers should cover persist/flush/commit.

### Exercise 6. Violation at commit

**Answer:** May result from delayed flush or deferred constraints. Handle at the transaction boundary.

### Exercise 7. SQLSTATE 23505

**Answer:** PostgreSQL unique violation; requires constraint name if the table has multiple UNIQUE keys.

### Exercise 8. DataIntegrityViolationException from foreign key

**Answer:** Must not return "duplicate email"; use a distinct error taxonomy.

### Exercise 9. Case differences

**Answer:** Define canonicalization or a case-insensitive index/collation and test on the real DB.

### Exercise 10. Two NULLs in a unique column

**Answer:** Many DBs allow multiple NULLs; use NOT NULL or DB-specific semantics if business rules require otherwise.

### Exercise 11. Soft-delete and reuse

**Answer:** Use a partial unique index on active records if supported by the DB; drop the old global unique constraint when switching policy.

### Exercise 12. Restoring an account

**Answer:** Restore is an UPDATE that can violate active uniqueness.

### Exercise 13. SELECT FOR UPDATE returns zero rows

**Answer:** Cannot assume locking of a nonexistent row; UNIQUE enforces the invariant.

### Exercise 14. Querying again inside a failed PostgreSQL transaction

**Answer:** Roll back first; open a new context/transaction.

### Exercise 15. Mocking existsBy=true

**Answer:** Tests only the service branch, does not prove the database constraint.

### Exercise 16. H2 passes, production DB fails

**Answer:** Also test with the target database/driver/isolation level.

### Exercise 17. DO NOTHING in a create-only API

**Answer:** Can hide duplicates; inspect affected rows and response contract.

### Exercise 18. Request retry

**Answer:** If idempotency is required, use a separate idempotency key rather than assuming every duplicate email is the same request.

### Exercise 19. UNIQUE test checking only annotations

**Answer:** Insufficient: need DDL verification, duplicate-write tests, and allowed cases.

### Exercise 20. UPDATing account B to account A's email

**Answer:** UNIQUE also blocks duplicate UPDATEs. The failed transaction must roll back and return an appropriate conflict.

### Exercise 21. Batch creation of 10,000 users

**Answer:** Pre-check SELECTs may be reduced if DB constraints and batch failure policies are clearly designed; never remove UNIQUE.

### Exercise 22. UI says available=true then submit gets 409

**Answer:** This is a normal race condition; the UI should update its state and prompt choosing another key.

---

## 30. Uniqueness Implementation Checklist

1. Is the business key clearly defined?
2. Is uniqueness global or per-tenant?
3. Single-column or composite key?
4. Are canonicalization and case policies clear?
5. What are the semantics for `NULL` and empty strings?
6. How do soft delete and restore affect uniqueness?
7. Are both INSERT and UPDATE constrained?
8. Do annotations match DB column names?
9. Do migrations create the real constraints/indexes?
10. Does legacy data contain duplicates needing cleanup?
11. Is there a race window during rollout?
12. Does the pre-check share the same predicate/canonical key as the DB?
13. Is the pre-check treated purely as advisory/UX?
14. Are races after the pre-check handled?
15. Are exceptions caught across persist/flush/commit boundaries?
16. Do failed transactions roll back and clean up?
17. Are Bean Validation errors distinguished from SQL constraint errors?
18. Are UNIQUE/FK/CHECK/NOT NULL errors distinguished from each other?
19. Is the constraint name / SQLSTATE classifier tested?
20. Is raw message-text parsing avoided?
21. Does the API return the right error code/status?
22. Are raw SQL and personal data kept out of API responses?
23. Is there a duplicate test bypassing pre-checks?
24. Is there a test where two transactions pass pre-checks together?
25. Is same email / different tenants tested?
26. Is case normalization tested?
27. Are UPDATE/soft-delete/restore tested?
28. Is the final row count verified from a fresh context?
29. Are tests run on production-equivalent DB/isolation?
30. Do bulk/native writers follow the canonical policy?
31. Is a separate idempotency key needed for retries?
32. Are query cost and violation metrics observed?

---

## 31. Summary

Pre-checks and actual UNIQUE constraints operate at two distinct boundaries:

```text
                 HTTP request
                      |
                      v
                Validate input
                      |
                      v
         Optional application pre-check
             /                \
           found             not found
             |                  |
             v                  v
       Early conflict       INSERT / UPDATE
                                |
                                v
                        Database UNIQUE check
                                |
                        +-------+-------+
                        |               |
                        v               v
                     Success        Violation
                        |               |
                        v               v
                     COMMIT          ROLLBACK
                        |               |
                        v               v
                  Created / OK     Business conflict
                                   (e.g., HTTP 409)
```

Key takeaways:

- **`existsBy...` reflects state only at read time**; it does not reserve a business key.
- **Database UNIQUE is the final safeguard** across all writers touching the same data.
- **JPA annotations are metadata**; they do not replace database migrations or physical schema verification.
- **Key scope, canonicalization, collation, NULL, and soft delete** determine what counts as a duplicate.
- **`flush` is not `commit`**; UNIQUE errors can surface at `persist`, `flush`, or `commit`.
- **Roll back before continuing** after a constraint violation and never reuse a failed context as a valid transaction.
- **Do not treat every DataIntegrityViolationException as a duplicate email**; classify the exact constraint.
- **`@Version` does not replace UNIQUE** when two different entity rows collide on a business key.
- **Integration tests with two independent transactions** must prove that two pre-checks can pass yet the database still allows only one row to commit.
- **Upsert and idempotency** serve distinct purposes and do not automatically match create-only operations.

**A pre-write uniqueness check is a signal for user experience; an actual UNIQUE constraint in the database is what guarantees data uniqueness when multiple transactions compete.**
