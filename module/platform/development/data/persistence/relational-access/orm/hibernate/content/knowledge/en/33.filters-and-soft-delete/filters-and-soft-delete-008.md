# Unique Constraints While Soft-Deleted Records Remain in the Table

## 1. The Problem: User Deleted, Yet Email Cannot Be Re-Registered

Suppose an accounts table has a `UNIQUE(email)` constraint:

~~~sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL,
    deleted_at TIMESTAMP NULL,
    CONSTRAINT uq_users_email UNIQUE (email)
);
~~~

A user registers `linh@example.com`:

| id | email | deleted_at |
|---:|---|---|
| 101 | linh@example.com | NULL |

The application performs a **soft delete** by recording a deletion timestamp instead of deleting the row:

~~~sql
UPDATE users
SET deleted_at = CURRENT_TIMESTAMP
WHERE id = 101;
~~~

Row 101 remains in the database:

| id | email | deleted_at |
|---:|---|---|
| 101 | linh@example.com | 2026-03-01 10:00:00 |

Later, the user registers a new account with the same email:

~~~sql
INSERT INTO users (id, email, deleted_at)
VALUES (202, 'linh@example.com', NULL);
~~~

This statement **still violates `UNIQUE(email)`**: the database constraint checks every row within the index's scope, regardless of whether normal Hibernate queries filter `deleted_at IS NULL`.

This is a conflict between two requirements:

- **Soft delete:** retain rows for auditing, restoration, or history.
- **Business uniqueness:** allow only one **active** record to use a given email, product SKU, slug, phone number, or identifier.

Many developers handle this by adding a query check:

~~~java
boolean exists = userRepository
    .existsByEmailAndDeletedAtIsNull(email);
~~~

This checks application logic, yet **does not fix the existing `UNIQUE` constraint in the database**, nor does it stop two concurrent requests from inserting duplicates.

This lesson belongs to the **Filters and Soft Delete** chapter of the *Data Persistence Relational Access ORM Hibernate* module. Its focus is not just how to write index SQL, but **defining "unique" accurately while soft-deleted records persist, configuring the database to enforce rules under concurrency, and integrating safely with Hibernate/JPA**.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Decide when a business key must stay permanently reserved and when reuse is allowed.
2. Explain why `UNIQUE(email)`, `UNIQUE(email, deleted)`, and `UNIQUE(email, deleted_at)` can behave unexpectedly.
3. Use **partial/filtered unique indexes** on databases that support them.
4. Use **generated columns or functional unique keys with NULL semantics** when a DB lacks the same partial-index syntax.
5. Design uniqueness scoped by `tenant_id` and active/deleted state.
6. Separate Hibernate `@SoftDelete`, `@SQLDelete`, and query filters from **database constraints**.
7. Handle race conditions across creation, soft deletion, restoration, and key renames.
8. Use migrations, integration tests, and error handling to guarantee constraint enforcement in production.

## 2. Step One: Decide the Key Reuse Policy

No single index fits every system. Before altering schemas, decide **whether soft-deleted rows still own their business key**.

### 2.1. Policy A — Never Allow Key Reuse

Examples:
- Issued license identifiers must never be reissued.
- Document or invoice numbers must be unique across all history.
- A username locked for security reasons cannot be re-registered.
- An idempotency key must remain reserved long enough.

In this case, `UNIQUE(business_key)` is the exact constraint desired. Soft deletion does not release the key. An INSERT reusing an old key being rejected is **correct business behavior**, not a Hibernate bug.

Clarify when old rows are reactivated, when new identifiers are generated, and whether a separate "reserved names" mechanism is required.

### 2.2. Policy B — Only One Active Row Owns the Key

Examples:
- A tenant has at most one active product slug.
- An email can be reused once the previous owner genuinely deletes their account.
- A coupon code has one active configuration while older history remains.

Rule:

> For each `(tenant_id, normalized_email)` pair, **at most one row has `deleted_at IS NULL`**. Multiple soft-deleted rows with the same email may coexist.

This is **conditional uniqueness**. Design a constraint/index evaluating only active rows.

### 2.3. Policy C — No Immediate Reuse; Cooling-Off Reservation Period

For example, deleted emails/slugs are held for 30 days to prevent account hijacking or protect stale links.

~~~text
active -----------------------> deleted / reserved
                                  |
                                  | Period expires + business rules met
                                  v
                              released
                                  |
                                  v
                           key can be reused
~~~

A unique index with a predicate like `WHERE deleted_at > now() - interval '30 days'` is normally **not a viable direct solution**: many DBs require index predicates to be immutable; furthermore, an index does not automatically update row membership as time passes if rows do not change.

Instead, use **materialized reservation state** (such as a `key_claims` table), a scheduler/workflow releasing keys transactionally, and a unique constraint over active claims. Timing, security, and retry rules must be explicitly defined.

### 2.4. Policy D — One Active Row Across Multiple Dimensions

Not every business key is global:

~~~text
Global:
  UNIQUE(email) among active users

Per tenant:
  UNIQUE(tenant_id, email) among active users

Per product group:
  UNIQUE(category_id, slug) among active products

Per owner:
  UNIQUE(user_id, role_id) among active memberships
~~~

Picking the wrong scope causes bugs:

- `UNIQUE(email)` blocks two tenants from using the same email even if business allows it.
- `UNIQUE(tenant_id, email)` lets multiple tenants share an email even if the identity provider requires global uniqueness.
- Filtering only deleted state while forgetting the tenant key can issue duplicate domain keys.

**The main examples below assume Policy B:** only active rows require uniqueness. This is an illustrative assumption; not every system should permit email reuse.

## 3. Running Data Model

Suppose a multi-tenant account management application:

~~~sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email VARCHAR(320) NOT NULL,
    normalized_email VARCHAR(320) NOT NULL,
    display_name VARCHAR(200) NOT NULL,
    deleted_at TIMESTAMP NULL,
    version BIGINT NOT NULL DEFAULT 0
);
~~~

Meaning:
- `id` is a stable, non-reused **surrogate key**.
- `tenant_id` defines the uniqueness domain.
- `normalized_email` is the normalized business key used for uniqueness.
- `email` is the display/input value, optionally preserving original case.
- `deleted_at IS NULL` means active.
- `deleted_at IS NOT NULL` means soft-deleted.
- `version` handles optimistic locking on entity-level updates.

Assumption:

~~~text
ACTIVE  <=> deleted_at IS NULL
DELETED <=> deleted_at IS NOT NULL
~~~

If a system uses `deleted BOOLEAN NOT NULL DEFAULT FALSE`, the matching predicate/index uses `deleted = false`. **Do not maintain both `deleted` and `deleted_at` simultaneously while ignoring state drift risks**; if both are mandatory, schema/services must keep them consistent.

### 3.1. Business Keys Must Be Normalized Intentionally

Two inputs:

~~~text
Linh@Example.com
linh@example.com
~~~

If business logic treats them as the same account yet the index is case-sensitive, two active users will exist.

Options:
- Store an application-normalized `normalized_email` column.
- Use an expression index on `lower(email)` in supporting DBs.
- Use an appropriate case-insensitive collation.
- Use a case-insensitive column type like `citext` in PostgreSQL if extensions are acceptable.

Decide explicitly on Unicode normalization, trimming, locale, email rules, whitespace, collation, and how normalized keys are updated. **Do not apply overly aggressive email rules** (like stripping dots for every provider) unless business rules specify it.

### 3.2. When the Key Can Be NULL

In many DBs, `UNIQUE` has special semantics for NULLs. If an active record's business key is nullable, a unique index on that key may permit multiple active rows with NULL.

If email is mandatory for active users, enforce it in the schema:

~~~sql
normalized_email VARCHAR(320) NOT NULL
~~~

If deleted rows must anonymize/clear the email, design a nullable key paired with matching active/non-active constraints or separate PII/snapshots. **NULL semantics are part of the constraint**, not a minor detail.

## 4. Four Approaches That Look Right But Often Fail

### 4.1. Mistake 1 — `UNIQUE(email)` When Reuse After Delete Is Wanted

~~~sql
ALTER TABLE users
ADD CONSTRAINT uq_users_tenant_email
UNIQUE (tenant_id, normalized_email);
~~~

This constraint checks **every row**.

| tenant_id | normalized_email | deleted_at | Result |
|---:|---|---|---|
| 7 | linh@example.com | 2026-03-01 | Old row still holds the key |
| 7 | linh@example.com | NULL | **Rejected** |
| 8 | linh@example.com | NULL | Allowed, different tenant |

If the policy is "keys may never be reused", this constraint is right. If uniqueness is active-only, it is too strict.

### 4.2. Mistake 2 — `UNIQUE(email, deleted BOOLEAN)`

~~~sql
CREATE UNIQUE INDEX ux_users_email_deleted
ON users(tenant_id, normalized_email, deleted);
~~~

With `deleted=false` for active rows, it prevents two active rows from sharing a key. However, it also **prevents two deleted rows from sharing a key** because both have `deleted=true`.

~~~text
Row 1: (tenant=7, email=a@x.com, deleted=false) -> OK
Row 2: (tenant=7, email=a@x.com, deleted=true)  -> OK
Row 3: (tenant=7, email=a@x.com, deleted=false) -> DUPLICATE
Row 4: (tenant=7, email=a@x.com, deleted=true)  -> DUPLICATE
~~~

Scenario:

1. User A registers `a@x.com`.
2. User A soft-deletes → `deleted=true`.
3. User B registers that email → `deleted=false`.
4. User B soft-deletes → must flip to `deleted=true`.
5. Step 4 **violates uniqueness** because deleted A already occupies that key.

Thus `UNIQUE(email, deleted)` does not properly express "at most one active row, unlimited historical deleted rows".

### 4.3. Mistake 3 — `UNIQUE(email, deleted_at TIMESTAMP NULL)`

~~~sql
CREATE UNIQUE INDEX ux_users_email_deleted_at
ON users(tenant_id, normalized_email, deleted_at);
~~~

If active rows use `deleted_at=NULL`, then in PostgreSQL/MySQL under **default NULL DISTINCT**, two tuples:

~~~text
(7, a@x.com, NULL)
(7, a@x.com, NULL)
~~~

can **coexist**. Default unique comparisons treat NULLs as unequal. That means the index can allow multiple active rows with duplicate keys.

PostgreSQL 15+ adds `NULLS NOT DISTINCT` to adjust how unique indexes treat NULLs, though you still must consider historical rows hitting identical deletion timestamps; a **partial unique index** expresses "unique only when active" far more cleanly.

### 4.4. Mistake 4 — Relying Only on `exists()` in the Service

~~~java
if (!repository.existsByTenantIdAndNormalizedEmailAndDeletedAtIsNull(
        tenantId, normalizedEmail)) {
    repository.save(newUser);
}
~~~

Two transactions can both observe "does not exist yet":

~~~text
Transaction T1                     Transaction T2
--------------                     --------------
SELECT exists active? -> false
                                   SELECT exists active? -> false
INSERT active user
                                   INSERT active user
COMMIT                             COMMIT
~~~

Without a proper DB unique constraint/index, **both can succeed**. Strict isolation levels sometimes abort one transaction, yet you must never rely solely on a precheck.

`exists` helps produce friendly error messages; **a database unique index is the final guarantee under concurrency**.

## 5. Standard Solution When Supported by the DB: Partial/Filtered Unique Index

The idea is uniqueness **solely over the set of active rows**:

~~~text
users table
  id  tenant email     deleted_at
  1   7      a@x.com   2026-01-01  ----\
  2   7      a@x.com   2026-02-01  -----+-- excluded from active unique index
  3   7      a@x.com   NULL        ----/
                           |
                           +------> active unique index contains (7, a@x.com)
~~~

Deleted rows may duplicate business keys; inserting another active row with the same key is rejected by the DB.

### 5.1. PostgreSQL Partial Unique Index

~~~sql
CREATE UNIQUE INDEX ux_users_active_tenant_email
ON users (tenant_id, normalized_email)
WHERE deleted_at IS NULL;
~~~

The index states: **only users with `deleted_at IS NULL` participate in `(tenant_id, normalized_email)` uniqueness**.

| tenant | normalized_email | deleted_at | Result |
|---:|---|---|---|
| 7 | a@x.com | NULL | First active allowed |
| 7 | a@x.com | NULL | Second active rejected |
| 7 | a@x.com | 2026-01-01 | Deleted allowed |
| 7 | a@x.com | 2026-02-01 | Second deleted allowed |
| 8 | a@x.com | NULL | Different tenant allowed |

When a row is soft-deleted via `UPDATE ... SET deleted_at = now()`, it drops out of the index predicate. A new active row with the same key can be INSERTed as transactions/locking permit.

### 5.2. PostgreSQL with a Boolean Column

If the schema uses:

~~~sql
deleted BOOLEAN NOT NULL DEFAULT FALSE
~~~

then:

~~~sql
CREATE UNIQUE INDEX ux_users_active_tenant_email
ON users (tenant_id, normalized_email)
WHERE deleted = false;
~~~

**Align the definition of active** across Hibernate soft-delete mappings/filters, repository queries, unique-index predicates, restore logic, and external SQL writers. If the ORM checks `deleted=false` while the index checks `deleted_at IS NULL`, mismatching the two columns opens integrity holes.

### 5.3. Case-Insensitive Uniqueness via Expression Index

PostgreSQL supports:

~~~sql
CREATE UNIQUE INDEX ux_users_active_tenant_email_ci
ON users (tenant_id, lower(email))
WHERE deleted_at IS NULL;
~~~

Two active rows in the same tenant with `Linh@Example.com` and `linh@example.com` conflict under DB `lower(email)`.

This can be replaced by a stored `normalized_email`. Decide on collation, Unicode normalization, trailing spaces, and email rules without carelessly collapsing valid distinct addresses.

### 5.4. SQLite Partial Unique Index

SQLite also supports:

~~~sql
CREATE UNIQUE INDEX ux_users_active_tenant_email
ON users (tenant_id, normalized_email)
WHERE deleted_at IS NULL;
~~~

However, data types, boolean representations, collations, and JDBC driver behaviors differ from production databases. SQLite in-memory tests do not prove SQL Server/PostgreSQL/MySQL behavior.

### 5.5. SQL Server Filtered Unique Index

SQL Server uses a **filtered unique index**:

~~~sql
CREATE UNIQUE INDEX UX_Users_ActiveTenantEmail
ON dbo.Users (tenant_id, normalized_email)
WHERE deleted_at IS NULL;
~~~

SQL Server has its own syntax, collations, and index-management rules. If using `is_deleted BIT NOT NULL`, tailor the predicate for your target database/version.

### 5.6. `@UniqueConstraint` Cannot Express a `WHERE` Predicate

JPA annotation:

~~~java
@Table(
    name = "users",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_users_tenant_email",
        columnNames = {"tenant_id", "normalized_email"}
    )
)
~~~

if used to generate a constraint, checks **deleted rows too**. Standard JPA `@UniqueConstraint` has no attribute for `WHERE deleted_at IS NULL`. Hibernate `@SoftDelete`, `@Filter`, and `@SQLRestriction` also **do not** automatically turn that annotation into a partial index.

Use Flyway/Liquibase or dialect-specific SQL migrations as the source of truth for conditional unique indexes.

### 5.7. PostgreSQL `ON CONFLICT` and Partial Indexes

PostgreSQL can infer a partial unique index when conflict target and predicate match:

~~~sql
INSERT INTO users (
    id, tenant_id, email, normalized_email,
    display_name, deleted_at, version
)
VALUES (
    :id, :tenant_id, :email, :normalized_email,
    :display_name, NULL, 0
)
ON CONFLICT (tenant_id, normalized_email)
    WHERE deleted_at IS NULL
DO NOTHING;
~~~

This is PostgreSQL-specific SQL, not portable JPQL. A partial unique index is not identical to a named `UNIQUE` constraint for arbitrary use with `ON CONFLICT ON CONSTRAINT`. When using `DO NOTHING`, verify whether the INSERT actually inserted a row instead of silently returning success.

## 6. MySQL/MariaDB: Leveraging NULL Semantics Intentionally

MySQL does not support PostgreSQL's `CREATE UNIQUE INDEX ... WHERE ...` partial unique index syntax. One strategy is **turning the key of deleted rows into NULL inside a generated expression/column** and creating a UNIQUE index over it.

### 6.1. Principle

~~~text
active row:  (tenant_id=7, active_email='a@x.com')
deleted row: (tenant_id=7, active_email=NULL)
~~~

In a MySQL UNIQUE index, multiple rows containing NULL in the unique key are permitted to coexist.

- Active rows with the same tenant/email have non-NULL `active_email`, so they conflict.
- Deleted rows have `active_email=NULL`, allowing duplicate business keys in `normalized_email`.
- Keys can be reused across multiple soft-delete lifecycles.

### 6.2. Generated Column Representing the Active Business Key

MySQL 8.x example:

~~~sql
ALTER TABLE users
  ADD COLUMN active_email VARCHAR(320)
    GENERATED ALWAYS AS (
      CASE
        WHEN deleted_at IS NULL THEN normalized_email
        ELSE NULL
      END
    ) STORED,
  ADD UNIQUE INDEX ux_users_active_tenant_email (
      tenant_id, active_email
  );
~~~

The `active_email` column is computed by the database from `deleted_at`/`normalized_email`. The application never sets it manually.

| tenant_id | normalized_email | deleted_at | active_email |
|---:|---|---|---|
| 7 | a@x.com | NULL | a@x.com |
| 7 | a@x.com | 2026-01-01 | NULL |
| 7 | a@x.com | 2026-02-01 | NULL |

Unique `(tenant_id, active_email)` blocks two active rows with the same tenant/key while allowing multiple deleted rows with NULL.

### 6.3. Generated Active Marker

A variant:

~~~sql
ALTER TABLE users
  ADD COLUMN active_marker TINYINT
    GENERATED ALWAYS AS (
      CASE WHEN deleted_at IS NULL THEN 1 ELSE NULL END
    ) STORED,
  ADD UNIQUE INDEX ux_users_active_tenant_email_marker (
      tenant_id, normalized_email, active_marker
  );
~~~

Active marker = 1; deleted marker = NULL. The composite unique key guarantees at most one active row per tenant/email.

Ensure `tenant_id` and `normalized_email` are `NOT NULL` per business rules. If another component is also NULL on active rows, null semantics can bypass the constraint.

### 6.4. Functional Indexes

Some MySQL versions support functional key parts, letting you create a unique index over `CASE WHEN deleted_at IS NULL THEN normalized_email ELSE NULL END` without declaring a visible column. Syntax, key length limits, generated-column restrictions, and compatibility vary across MySQL/MariaDB versions.

A generated column + UNIQUE is often easier to inspect in migrations/schemas, though storage cost, index maintenance, and ORM mapping of generated columns must be evaluated.

### 6.5. Cases to Check

- NULL active key: unique index may not block duplicates → use `NOT NULL`/`CHECK` properly.
- Case-sensitive collation: `A@x.com` differs from `a@x.com` → standardize normalization/collation.
- Soft delete: `deleted_at` goes NULL → timestamp, active key becomes NULL and releases uniqueness.
- Restore: timestamp → NULL, active key reverts to email; can fail unique check if taken.
- Migration hits existing active duplicates: index creation fails.
- MySQL vs MariaDB DDL/online index support differs by version.

**Never confuse `UNIQUE(tenant_id, email, deleted_at)` with a generated active key.** In MySQL, multiple NULLs in `deleted_at` allow two active rows with duplicate keys to coexist; the generated key flips the logic so active rows hold a non-NULL value.

## 7. Oracle: Function-Based Unique Index

An Oracle approach indexes expressions that produce non-NULL values only on active rows:

~~~sql
CREATE UNIQUE INDEX ux_users_active_tenant_email
ON users (
    CASE WHEN deleted_at IS NULL THEN tenant_id END,
    CASE WHEN deleted_at IS NULL THEN normalized_email END
);
~~~

Active rows yield `(tenant_id, normalized_email)`. Deleted rows yield NULL for both expressions; under Oracle's B-tree/unique rules, this design allows multiple deleted rows with the same key while blocking active duplicates.

Notes:
- Both expressions must use the exact same active predicate.
- `tenant_id`/`normalized_email` on active rows should be `NOT NULL`.
- Oracle treats empty strings as NULL in many VARCHAR contexts.
- Verify optimizer behavior, collation, and index creation on your target version.
- Never copy PostgreSQL `WHERE deleted_at IS NULL` syntax to Oracle.
- Virtual columns + unique indexes can also be used per project conventions.

## 8. Strategy Summary by Database

| Database | Active-only uniqueness mechanism | Concept |
|---|---|---|
| PostgreSQL | Partial unique index | `UNIQUE (tenant_id, email) WHERE deleted_at IS NULL` |
| SQLite | Partial unique index | `WHERE deleted_at IS NULL` |
| SQL Server | Filtered unique index | `WHERE deleted_at IS NULL` |
| MySQL 8.x | Generated/functional key + UNIQUE with NULL | Active key = email when active, NULL when deleted |
| MariaDB | Generated column/compatible unique index by version | Active marker/key via conditional expression |
| Oracle | Function-based unique index/virtual column | `CASE WHEN deleted_at IS NULL THEN key END` |
| Other DBs | Check target DB DDL and NULL semantics | Consider a dedicated key-claim table |

No portable JPA annotation expresses all of these SQL constructs; database-specific schema migrations enforce the constraint.

### 8.1. Scope, Nullability, and Access Patterns

Whether using a partial index or conditional generated index:
- `tenant_id` must be part of the key if uniqueness is per tenant.
- `normalized_email` must be `NOT NULL` when active.
- Lookup queries should include the active predicate matching the index.
- Historical queries may need a separate index because active-only indexes intentionally omit deleted rows.
- Whether the optimizer picks the partial/functional index depends on query predicates, statistics, and DB implementation.

Lookup example:

~~~sql
SELECT id
FROM users
WHERE tenant_id = :tenant_id
  AND normalized_email = :email
  AND deleted_at IS NULL;
~~~

**Never treat passing tests on a different in-memory DB engine as proof that production partial unique indexes work.**

## 9. Hibernate `@SoftDelete` Does Not Automatically Alter Unique Constraints

Hibernate ORM 6.4+ provides `org.hibernate.annotations.SoftDelete` so the provider manages the soft-deletion indicator on supported mappings.

Example with a **boolean indicator**:

~~~java
package com.example.account;

import jakarta.persistence.*;
import org.hibernate.annotations.SoftDelete;
import org.hibernate.annotations.SoftDeleteType;

@Entity
@Table(name = "users")
@SoftDelete(
    strategy = SoftDeleteType.DELETED,
    columnName = "deleted"
)
public class UserAccount {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "normalized_email", nullable = false)
    private String normalizedEmail;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected UserAccount() {}

    // Constructor, getters, and business operations...
}
~~~

With `SoftDeleteType.DELETED`, the indicator marks **whether a row is deleted**. Hibernate can inject predicates excluding deleted rows from entity access paths and turn physical removal into an indicator update per mapping/provider contract.

If the database uses `deleted BOOLEAN NOT NULL` instead of `deleted_at`:

~~~sql
-- PostgreSQL
CREATE UNIQUE INDEX ux_users_active_tenant_email
ON users (tenant_id, normalized_email)
WHERE deleted = false;
~~~

**Two separate responsibilities:**

| Layer | Responsibility |
|---|---|
| Hibernate `@SoftDelete` | Controls entity soft deletion and how the ORM sees deleted rows |
| Database partial unique index | Forbids two active rows with same tenant/email, even under concurrency or external SQL |

Adding `@SoftDelete` **does not drop** an existing table-wide `UNIQUE(tenant_id, normalized_email)` and **does not generate** a portable partial unique index.

### 9.1. Do Not Arbitrarily Dual-Map the Indicator

When Hibernate manages the `deleted` column via `@SoftDelete`, avoid unconditionally adding another writable persistent field `deleted` mapped to the same column and mutating it directly; mappings can conflict or drift.

If the application needs a deletion timestamp, `deleted_at` can be updated via a separate service/trigger/audit mechanism. Yet when maintaining both columns:

~~~text
deleted=false  <=> deleted_at IS NULL
deleted=true   <=> deleted_at IS NOT NULL
~~~

ensure the two states never diverge. If the DB index keys off `deleted=false` while APIs display `deleted_at`, integrity and user-facing state can conflict.

### 9.2. Filters Do Not Replace Database Integrity

Hibernate `find` may not see a deleted row while raw SQL still reads it:

~~~sql
SELECT *
FROM users
WHERE id = 101;
~~~

Soft delete does not physically remove rows. A partial index is an independent DB-level mechanism enforced across Hibernate, JDBC, stored procedures, and admin SQL (within DB constraint scope).

### 9.3. Restoration Is a Separate Workflow

`@SoftDelete` is Hibernate-specific. **Never assume `persist`/`merge` on an old entity is the official restore path.** When restoration is needed, design an admin/service operation with authorization, active-key uniqueness checks, version strategy, stale context/cache handling, and auditing.

## 10. `@SQLDelete`, `@SQLRestriction`, `@Filter`, and Custom Soft Delete

### 10.1. Custom `@SQLDelete`

Illustrative example **for an entity without `@Version` in this mapping**:

~~~java
import org.hibernate.annotations.SQLDelete;
import org.hibernate.annotations.SQLRestriction;

@Entity
@Table(name = "users")
@SQLDelete(
    sql = "UPDATE users SET deleted_at = CURRENT_TIMESTAMP WHERE id = ?"
)
@SQLRestriction("deleted_at IS NULL")
public class LegacyUser {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "normalized_email", nullable = false)
    private String normalizedEmail;

    // ...
}
~~~

`@SQLDelete` swaps SQL DELETE in the entity removal path for a custom statement; `@SQLRestriction` adds a fixed predicate on Hibernate-supported read paths.

**Never copy this single-parameter SQL onto an entity with `@Version` or secondary tables assuming it works.** Custom `@SQLDelete` requires specific JDBC parameter counts/ordering (ID and potentially version) per mapping/provider. Mismatches break optimistic locking or throw JDBC errors. Check the exact Hibernate Javadoc/version.

### 10.2. `@Where` and `@SQLRestriction`

Older Hibernate apps may use:

~~~java
@Where(clause = "deleted = false")
~~~

Newer Hibernate releases deprecate `@Where` in favor of `@SQLRestriction`/`@SoftDelete`. Do not swap annotations by name alone; understand impacts on:
- Direct load by ID.
- Lazy collection fetching.
- Join/fetch queries.
- Native SQL.
- Bulk DML.
- Caching.
- Admin queries needing deleted rows.

### 10.3. `@Filter` Can Toggle On/Off, Yet Does Not Fix `UNIQUE`

`@FilterDef`/`@Filter` enable Session-scoped dynamic predicates. Still, behavior varies by query/access path and does not guard all direct ID loads or native SQL like a security policy.

Key point:

~~~text
Hibernate filter for active rows:
  SELECT ... WHERE deleted = false

Database unique constraint:
  UNIQUE(tenant_id, normalized_email)
~~~

Filters affect only applicable queries; **they do not shrink the rows checked by a full-column unique constraint**.

### 10.4. Application-Managed `deleted_at`

An easy-to-follow pattern supporting restoration uses domain methods:

~~~java
@Entity
@Table(name = "users")
public class UserAccount {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "normalized_email", nullable = false)
    private String normalizedEmail;

    @Column(name = "deleted_at")
    private Instant deletedAt;

    @Version
    private long version;

    protected UserAccount() {}

    public void delete(Instant now) {
        if (deletedAt == null) {
            deletedAt = now;
        }
    }

    public boolean isDeleted() {
        return deletedAt != null;
    }

    public void restore() {
        deletedAt = null;
    }
}
~~~

This approach **does not automatically filter** Hibernate queries: repositories must explicitly apply predicates or mapping restrictions. `EntityManager.remove(entity)` still physically deletes unless a soft-delete mapping is added. Its advantage is simplicity and standard entity-level optimistic locking; its downside is risking forgotten filters or native-writer bypasses.

**Whether using `@SoftDelete`, `@SQLDelete`, or application-managed timestamps, the unique index must still be defined in the database matching the active predicate.**

## 11. Creating Users Safely Under Concurrency

### 11.1. `exists()` Helps UX, Yet Never Replaces DB Constraints

~~~java
boolean taken =
    userRepository.existsByTenantIdAndNormalizedEmailAndDeletedAtIsNull(
        tenantId, normalizedEmail
    );

if (taken) {
    throw new DuplicateEmailException(normalizedEmail);
}
~~~

This is only a **point-in-time check**. Right after the SELECT, another transaction can INSERT the same key before this transaction does.

Hence the database must carry an active-only unique index, e.g., on PostgreSQL:

~~~sql
CREATE UNIQUE INDEX ux_users_active_tenant_email
ON users (tenant_id, normalized_email)
WHERE deleted_at IS NULL;
~~~

### 11.2. Spring User Creation Service

Assuming the entity provides constructors/factories and the repository is properly configured:

~~~java
@Service
public class RegistrationService {

    private final UserRepository repository;

    public RegistrationService(UserRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public Long register(Long tenantId, String email) {
        String normalized = EmailNormalizer.normalize(email);

        if (repository
                .existsByTenantIdAndNormalizedEmailAndDeletedAtIsNull(
                    tenantId, normalized)) {
            throw new DuplicateEmailException(normalized);
        }

        UserAccount user =
            UserAccount.create(tenantId, email, normalized);

        repository.saveAndFlush(user);
        return user.getId();
    }
}
~~~

`EmailNormalizer`, `DuplicateEmailException`, and `UserAccount.create` are application-defined components. `saveAndFlush` pushes SQL out early, yet does not turn the precheck into an atomic lock or equal a commit. With deferred constraints, errors can still surface at commit time.

### 11.3. Catch Unique Violations at the Appropriate Boundary

In Spring, database integrity failures can be translated into `DataIntegrityViolationException`. However, this exception **is not solely duplicate email**: `CHECK`, `NOT NULL`, and `FK` failures also throw the same exception type.

Proper handling:
- Give constraints/indexes clear names: `ux_users_active_tenant_email`.
- Inspect SQLState/vendor error codes/constraint metadata to identify the exact violation.
- Map only **this use case's constraint** to HTTP `409 Conflict` or `DuplicateEmail`.
- Let other constraint errors surface properly rather than masking schema bugs.
- Never leak raw SQL, email/PII, or internal constraint details in public APIs.
- If the error surfaces at transaction commit after method return, catch it outside the transaction proxy boundary.

**Never catch an integrity exception inside a rollback-only transaction and continue issuing repository writes as if the transaction were clean.** Retries must open a fresh transaction.

### 11.4. Two Transactions Running Concurrently

~~~text
T1: SELECT active email? -> not found
T2: SELECT active email? -> not found

T1: INSERT active (tenant=7, email=x)
T2: INSERT active (tenant=7, email=x)

DB unique index:
  at most one active row with the key can commit.
  the other transaction blocks or fails depending on DB/isolation.
~~~

Even with `exists` checks in both threads, the DB constraint is what guarantees no two valid active rows share the key. Applications must treat unique conflicts as normal business outcomes.

### 11.5. Security and Responses on Duplicate Email

You may return `201 Created` on creation, `409 Conflict` when a key is taken, and `400 Bad Request` on invalid input. However, in public identity/registration flows, telling unauthenticated callers "this email already exists" can enable account enumeration.

**Uniqueness strategy** and **error disclosure policy** are separate decisions; never leak an email owner's existence simply because the DB threw a duplicate-key error.

## 12. Soft-Deleting and Recreating the Same Key in One Transaction

### 12.1. Hibernate `ActionQueue` Can Reorder SQL

Suppose User#101 is active with `x@example.com`. A use case needs to:
1. Soft-delete User#101.
2. Create User#202 with the same email.
3. Commit both steps atomically.

Initial code:

~~~java
@Transactional
public void replaceUser(Long oldId, UserAccount replacement) {
    UserAccount old = em.find(UserAccount.class, oldId);

    old.delete(Instant.now());
    em.persist(replacement);
}
~~~

Hibernate **does not guarantee SQL executes in Java statement order**, due to action queues, identifier generation, and flush ordering. If the replacement INSERT executes while the old row is still active in the database, the unique index rejects it.

### 12.2. Explicit Flush Before the New INSERT

~~~java
@Transactional
public void replaceUser(Long oldId, UserAccount replacement) {
    UserAccount old = em.find(UserAccount.class, oldId);

    if (old == null || old.isDeleted()) {
        throw new IllegalStateException("Old user is not active");
    }

    old.delete(Instant.now());

    // Soft-delete UPDATE must reach DB before INSERT.
    em.flush();

    em.persist(replacement);
    em.flush();
}
~~~

This enforces a clear sequence:
1. UPDATE old row to deleted.
2. Partial/filtered index stops counting the old row as active within this transaction.
3. INSERT active replacement.
4. Transaction manager commits or rolls back both atomically.

Notes:
- `flush()` **does not commit** and also flushes any other pending changes in the context.
- If using Hibernate `@SoftDelete` + `em.remove(old)` instead of `old.delete(...)`, mapping/lifecycle differs; check generated SQL on your version.
- If another concurrent transaction is creating the same key, the index can still conflict.
- Never drop optimistic version checks or arbitrarily clear managed graphs.
- If the old row must keep history, never issue a physical DELETE instead of soft delete.

### 12.3. Native SQL Can Release the Key Directly

~~~java
@Transactional
public void replaceUsingSql(Long oldId) {
    int deleted = em.createNativeQuery(
        """
        UPDATE users
           SET deleted_at = CURRENT_TIMESTAMP,
               version = version + 1
         WHERE id = :oldId
           AND deleted_at IS NULL
        """
    )
    .setParameter("oldId", oldId)
    .executeUpdate();

    if (deleted != 1) {
        throw new IllegalStateException(
            "Old user missing or already deleted"
        );
    }

    // INSERT replacement inside the same transaction.
    // Native DML does not automatically refresh a managed old user.
}
~~~

A direct native UPDATE removes the old row from the partial index, yet any previously loaded managed object goes stale. Handle `refresh`/`clear`/new context if continuing to use it.

### 12.4. Concurrency of Delete + Create

~~~text
T1: soft-deletes User#101, not yet committed
T2: INSERTs User#202 with same email

T2 may wait for T1, or hit a unique/serialization
conflict depending on DB and isolation level.
~~~

Do not infer that T1 calling `flush()` immediately lets T2 see the key released: T1 has not committed yet, so transaction visibility and locks remain active.

### 12.5. Transferring an Email Is Not Just SQL

If "replacing a user" transfers email ownership, evaluate access rights, identity verification, external ID links, tokens/sessions, auditing, and privacy rules. The unique index only enforces **key data invariants**, not whether the new registrant is authorized to take over the old key.

## 13. Restoring Soft-Deleted Records: Harder Than Registration

### 13.1. Restore Conflict After Key Reuse

Suppose:

| id | normalized_email | deleted_at |
|---:|---|---|
| 101 | x@example.com | 2026-01-01 |
| 202 | x@example.com | NULL |

User#101 wants to restore:

~~~sql
UPDATE users
SET deleted_at = NULL
WHERE id = 101;
~~~

The partial unique index rejects this because User#202 is active with the same key. This is **correct behavior** when the rule allows only one active user.

The application needs a **restore conflict policy**; no `em.refresh()` call resolves this constraint.

### 13.2. Four Approaches to Handling Restores

1. **Reject restore:** require the account owner to pick a new email/slug.
2. **Restore with a new business key:** verify ownership and change the old row's email/slug in the same transaction.
3. **Restore to pending/review state:** not yet active, so it does not claim active-key uniqueness; recheck upon activation.
4. **Merge data into the current active account:** only with verified identity workflows, authorization, auditing, and clear data policies.

Especially for emails/usernames, automatic restore/merge risks account takeover or leaking a previous owner's history.

### 13.3. Conditional UPDATE and Version on Restore

~~~sql
UPDATE users
   SET deleted_at = NULL,
       version = version + 1
 WHERE id = :id
   AND deleted_at IS NOT NULL
   AND version = :expected_version;
~~~

Outcomes:
- Affected rows = 0: missing row, already active, or version mismatch.
- Unique violation: another active row already holds the key.
- Success: the database accepted the UPDATE within the transaction; not yet committed.

When changing the email in the same operation:

~~~sql
UPDATE users
   SET normalized_email = :new_normalized_email,
       email = :new_email,
       deleted_at = NULL,
       version = version + 1
 WHERE id = :id
   AND deleted_at IS NOT NULL
   AND version = :expected_version;
~~~

The unique index checks active state and key **after** the update. Two concurrent restore/register requests using the new email can still race; handle database conflicts properly.

### 13.4. Hibernate `@SoftDelete` and Visibility of Deleted Rows

With `@SoftDelete` or static `@SQLRestriction`, ordinary `em.find(UserAccount.class, deletedId)` may not return deleted rows. Admin restores therefore need:
- A dedicated query with explicit permissions, typically native SQL or a controlled admin mapping/path.
- A `WHERE deleted...` predicate to avoid restoring active rows mistakenly.
- Version/ownership checks.
- Stale persistence context and cache handling.
- Tests confirming deleted rows never leak into public APIs.

Never "disable filters system-wide" just to restore one row if doing so exposes other deleted records.

## 14. Foreign Keys, History, and Stable Identities

### 14.1. Never Use Email/Slug as a Foreign Key to Active Users

Example:

~~~text
User#101: email=x@example.com, deleted
User#202: email=x@example.com, active

Order#9001 was placed by User#101.
~~~

If orders store only `user_email=x@example.com` and join to active users, they can **accidentally resolve to User#202**—a data integrity and security bug.

Use surrogate IDs:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    CONSTRAINT fk_orders_user
        FOREIGN KEY (user_id) REFERENCES users(id)
);
~~~

Order#9001 continues referencing User#101 accurately even if the email is later reused by User#202.

### 14.2. A Partial Unique Index Is Not a Normal FK Target

In PostgreSQL, referenced columns of a foreign key must be backed by a primary key, unique constraint, or qualifying **non-partial** unique index. An active-only partial index is not a valid FK target for a table containing multiple historical rows with the same email.

Therefore:
- FKs reference `users.id` (PK).
- `normalized_email` is a lookup/business key, not an identity key.
- If historical versioning is needed, store stable row IDs or version-specific IDs.

### 14.3. User-Role Relations Also Need State-Scoped Uniqueness

Suppose each user can hold at most one active membership per role:

~~~sql
CREATE TABLE user_roles (
    id BIGINT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    role_id BIGINT NOT NULL,
    deleted_at TIMESTAMP NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
~~~

In PostgreSQL:

~~~sql
CREATE UNIQUE INDEX ux_user_roles_active_pair
ON user_roles (user_id, role_id)
WHERE deleted_at IS NULL;
~~~

This preserves multiple historical deleted memberships while allowing only one active `(user_id, role_id)` membership.

When plain `@ManyToMany` join tables make per-membership soft delete/auditing awkward, consider an explicit **association entity** `UserRoleMembership` with its own ID and state.

### 14.4. Active-Only One-to-One Uniqueness

An active-row one-to-one relationship may need:
- An FK to the target ID.
- A partial unique index on the FK in the soft-deletable table.
- Restoration rules when an older row and newer row reference the same target.

`@OneToOne`/`@JoinColumn(unique = true)` may emit a full-column `UNIQUE` constraint unaware of "active only"; use proper schema migrations.

### 14.5. Is Mangling a Deleted Row's Email a Good Workaround?

One workaround rewrites:

~~~text
deleted user email = "x@example.com#deleted#101"
~~~

This frees up a table-wide `UNIQUE(email)`, yet **mutates historical data** and carries risks:
- Audit/legal/privacy requirements.
- Unintentional references keyed by email instead of ID.
- Loss of clean restoration.
- Max length, collation, and uniqueness of the tombstone string.
- Never accidentally sending emails to the mangled address.
- Issues when history is used for reconciliation.

If the explicit goal is anonymizing/scrubbing PII after deletion per policy, treat that as its own workflow rather than a default workaround for conditional uniqueness.

## 15. Adding an Active-Only Unique Index to a Table with Existing Data

In production systems, creating the index is a **data and constraint migration**, not just a few lines of SQL.

### 15.1. Check Active Duplicates Before Migrating

On PostgreSQL or compatible SQL:

~~~sql
SELECT tenant_id, normalized_email, COUNT(*) AS active_count
FROM users
WHERE deleted_at IS NULL
GROUP BY tenant_id, normalized_email
HAVING COUNT(*) > 1;
~~~

If any rows return, unique index creation will fail. Before cleaning data:
- Determine which row is the legitimate owner.
- Inspect linked data, sessions, orders, and tokens.
- Check whether normalized emails were computed inconsistently.
- Plan merging, renaming, soft-deleting, or manual remediation.
- Obtain proper auditing, reconciliation, and approvals.

Never automatically run "keep lowest ID, delete the rest" on live user data without a clear business policy.

### 15.2. When a Table-Wide `UNIQUE` Already Exists

Suppose the table currently has `UNIQUE(tenant_id, normalized_email)`, so deleted rows hold onto keys.

To switch to active-only uniqueness:
1. Find the exact name of the existing constraint/index.
2. Verify no active duplicates exist (usually none if the old constraint was enforced).
3. Create the new index with the active-only predicate.
4. Confirm index build succeeds and verify SQL/write behavior.
5. Drop the old full-table constraint in a controlled migration.
6. Verify no second full-column unique index still blocks reuse.
7. Deploy matching application paths and test registration/deletion/restoration.

Temporarily having both indexes active makes constraints **stricter than needed** during migration; that is usually a safe trade-off to avoid any window completely lacking uniqueness enforcement.

### 15.3. PostgreSQL `CREATE INDEX CONCURRENTLY`

For large tables, PostgreSQL offers:

~~~sql
CREATE UNIQUE INDEX CONCURRENTLY ux_users_active_tenant_email
ON users (tenant_id, normalized_email)
WHERE deleted_at IS NULL;
~~~

`CONCURRENTLY` reduces write blocking during index builds, yet:
- Cannot run inside an ordinary transaction block.
- Can take considerable time and interact with concurrent transactions.
- Fails if an active duplicate is inserted mid-build or already exists.
- Invalid/incomplete indexes require cleanup/retry per PostgreSQL docs.
- Migration tools (Flyway/Liquibase) must be configured for non-transactional execution via their supported flags.

Do not drop `CONCURRENTLY` into a migration runner that wraps every file in a transaction expecting it to work.

### 15.4. Dropping an Old Constraint Differs from Dropping an Index

If declared as a constraint:

~~~sql
ALTER TABLE users
ADD CONSTRAINT uq_users_tenant_email
UNIQUE (tenant_id, normalized_email);
~~~

then on PostgreSQL drop it via:

~~~sql
ALTER TABLE users
DROP CONSTRAINT uq_users_tenant_email;
~~~

If the old uniqueness was a standalone index, run `DROP INDEX` instead of `DROP CONSTRAINT`. Never guess object types from names, and never drop PK/FK dependencies outside an approved migration plan.

### 15.5. MySQL Generated Unique Migration

When using a generated active key:
1. Check MySQL/MariaDB version, DDL support, and table size.
2. Add the generated column with the exact active-status expression.
3. Check for duplicates when adding `UNIQUE`.
4. Verify the generated value flips properly between active and deleted.
5. Only afterward drop any old table-wide unique constraint.
6. Monitor locks, replication lag, and online DDL behavior.

`ALTER TABLE` adding a generated column and index can rebuild the table or consume heavy resources depending on engine/version; benchmark in staging and plan maintenance/online DDL carefully.

### 15.6. Migrating in Multi-Service Shared-Write Systems

During cutover:
- An older service may still enforce full `UNIQUE(email)` logic in prechecks.
- A newer service may allow reuse before the DB drops the old constraint.
- An ETL job may write duplicate active values during the transition window.
- Read replicas/schema versions may lag behind.
- Nodes may have differing Hibernate schema validation/DDL modes.

Use a versioned rollout plan:
1. Standardize input normalization/validators across all writers.
2. Deploy the new DB guardrail.
3. Enable active-only reuse behavior in APIs.
4. Remove the old guardrail once obsolete.
5. Monitor unique violation rates and data anomalies.

In production, never rely on `hibernate.hbm2ddl.auto=update` to create/drop partial indexes; keep migrations as the source of truth. `ddl-auto=validate` also does not replace checking partial-index definitions/semantics via DB catalogs and tests.

## 16. SQL for Deleted Data and Historical Queries

### 16.1. Active Queries Must Match the Index

~~~sql
SELECT id, tenant_id, email
FROM users
WHERE tenant_id = :tenant_id
  AND normalized_email = :normalized_email
  AND deleted_at IS NULL;
~~~

Use the **exact same business key normalization** and active predicate as the unique index. If the app searches by `lower(email)` while a `normalized_email` index is maintained inconsistently, query results can diverge from DB enforcement.

### 16.2. Historical Queries Cannot Rely Only on Default Entity Filters

To inspect all historical user records with a given email:

~~~sql
SELECT id, email, deleted_at, version
FROM users
WHERE tenant_id = :tenant_id
  AND normalized_email = :normalized_email
ORDER BY deleted_at DESC NULLS FIRST, id;
~~~

`NULLS FIRST` above fits PostgreSQL; other databases have different syntax/ordering. This query intentionally **omits `deleted_at IS NULL`** and therefore requires strict authorization/auditing restricting who can view PII/historical identities.

When a Hibernate `@SoftDelete` entity mapping always filters deleted rows, an admin report may need dedicated native SQL/read models rather than dropping default filters in public request paths.

### 16.3. Active Unique Indexes Often Do Not Help Historical Reports

An active partial index contains no deleted rows. If admin reports frequently look up historical records by tenant/email, consider a separate index:

~~~sql
CREATE INDEX ix_users_tenant_email_history
ON users (tenant_id, normalized_email, deleted_at);
~~~

This index is **non-UNIQUE** and covers historical rows. Measure query plans and write overhead before creating it; every extra index adds INSERT/UPDATE and storage cost.

### 16.4. Soft-Deleted Rows Keep Their Primary Key and Audit Identity

If `id=101` is soft-deleted and a new user `id=202` registers with the same email, they are **two distinct historical entities**. Never merge identities or repoint old foreign keys to user 202 just because the email matches.

Releasing an active unique key does not mean primary keys or historical links are reused.

## 17. Concurrency Beyond Simple Uniqueness

### 17.1. Two Concurrent Registrations

The unique index guarantees at most one active row per key once writes settle. It does not choose which request "wins" in business terms. APIs must handle unique violations and return safe responses.

For idempotent registration, design explicit idempotency keys/request ownership; never treat `ON CONFLICT DO NOTHING` as a license to return another user's row.

### 17.2. Concurrent Delete and Restore

Suppose User#101 is deleted and transaction T1 prepares to restore. Meanwhile, T2 registers User#202 with the same email and commits. When T1 sets `deleted_at=NULL`, the unique index rejects it or raises a serialization conflict depending on the DB.

**Never run an `exists()` check before restoring and skip the DB unique guard.**

### 17.3. Concurrent Email Changes Across Two Transactions

T1 updates User A to `new@example.com`, while T2 updates User B to the same email. Both can initially see the key free. The unique index arbitrates.

`@Version` prevents **two requests from concurrently modifying the same row**. Active-only unique indexes prevent **two distinct rows from claiming the same business key**. Both protect against different race conditions and work together when needed.

### 17.4. Native/Secondary Writers

An ETL or admin SQL script can set `deleted_at=NULL` bypassing authorization workflows. The unique index still blocks duplicate active keys, yet the DB cannot verify who is allowed to restore old rows. Enforce DB privileges, audit trails, and clear policies.

### 17.5. Precheck + Constraint + Retry

A typical clean workflow:

~~~text
Validate & normalize
          |
          v
Optional exists() check -> Early friendly error
          |
          v
INSERT / restore / rename inside transaction
          |
          v
Database active-key unique index
       /         \
  success       conflict
     |             |
   commit        rollback
     |             |
  response      409 / policy handling
~~~

Never infinitely retry a deterministic duplicate when the key belongs to another owner. Deadlocks/serialization failures may be transient and retried in a **new transaction** with bounded backoff, rechecking business preconditions each attempt.

### 17.6. Multi-Node and Sharding

Two app nodes may cache `existsBy...`, yet caches never turn prechecks into distributed locks. The primary database unique constraint remains authoritative.

If data is sharded, a unique index only enforces uniqueness **within a shard**. Global uniqueness requires consistently routing by business key to a shard or using a key registry/claim service backed by consensus/transactions.

## 18. Alternative Strategy: Business Key Ownership Table

If policies involve reservation windows, revocations, ownership transfers, or multiple states, a partial index may be insufficient. In that case, separate **current key ownership** from historical rows.

### 18.1. Claims Table

~~~sql
CREATE TABLE user_email_claims (
    tenant_id BIGINT NOT NULL,
    normalized_email VARCHAR(320) NOT NULL,
    owner_user_id BIGINT NOT NULL,
    CONSTRAINT pk_user_email_claims
        PRIMARY KEY (tenant_id, normalized_email),
    CONSTRAINT fk_email_claim_owner
        FOREIGN KEY (owner_user_id) REFERENCES users(id)
);
~~~

This table holds currently **claimed/reserved** keys. The `users` table still holds multiple historical rows sharing an email.

~~~text
users:
  User#101  email=x@x.com  deleted
  User#202  email=x@x.com  active

user_email_claims:
  tenant=7, email=x@x.com, owner_user_id=202
~~~

When allocating a key, insert the claim and create/activate the user in one transaction. On soft delete, business rules decide whether to delete the claim immediately or retain it for 30 days.

### 18.2. Pros and Cons

Pros:
- Claims PK uniqueness expresses a clear single owner or reservation.
- Can add `reserved_until`, reason, transfer status.
- Historical rows stay decoupled from current key ownership.

Cons:
- Both tables must be updated **atomically**.
- Must handle stale/orphan claims and reconciliation.
- Ownership transfers require locking/versioning strategies.
- Cached claims can go stale; DB PK stays the final guardrail.
- More complex than a partial index for simple rules.

**If you only need "one active row per tenant/email", a partial/filtered index is usually easier to build and operate than a claims table.**

## 19. Batch Writes, Bulk DML, and Caches After Soft Delete

### 19.1. Bulk Soft Delete

This example targets a mapping with `deletedAt` and `lastSeenAt` fields, not a Hibernate `@SoftDelete` boolean:

~~~java
@Transactional
public int deleteInactive(Instant cutoff) {
    return em.createQuery(
        """
        update UserAccount u
           set u.deletedAt = :now
         where u.deletedAt is null
           and u.lastSeenAt < :cutoff
        """
    )
    .setParameter("now", Instant.now())
    .setParameter("cutoff", cutoff)
    .executeUpdate();
}
~~~

Bulk UPDATEs can release many active keys in the partial index, yet:
- Do not sync already-loaded managed user instances in L1.
- Do not invoke per-user lifecycle callbacks.
- Do not increment `@Version` automatically like entity dirty checking.
- Can leave L2/query caches inconsistent when data changes outside managed ORM paths.
- Can hold locks longer and incur heavy index maintenance.

If business logic needs versions, audits, timestamps, or events, handle them explicitly in DML/DB/workflows. Do not expect soft-delete filters to supply those side effects.

### 19.2. JDBC Batching Still Honors Unique Constraints

If a JDBC driver submits 1,000 active user INSERTs via `PreparedStatement.addBatch()/executeBatch()`, the DB still enforces the unique index. Batching **does not bypass constraints**.

On duplicates:
- `BatchUpdateException` may be thrown.
- Returned update counts may report `SUCCESS_NO_INFO` or partial-failure semantics.
- Transactions usually need a full chunk rollback.
- Never assume rows preceding the error committed.
- Use idempotency keys and retry in a fresh transaction where appropriate.

### 19.3. L1/L2/Query Caches When Direct SQL Updates `deleted_at`

A native/JDBC UPDATE can leave a managed `UserAccount` in an EntityManager with `deletedAt=null` even after the DB recorded a timestamp. Use `refresh`/`clear` or a fresh context when re-reading state.

`clear()` only detaches L1; it does not evict L2/query/application caches. Hibernate native query synchronization can assist cache/query-space coordination per version/API, yet **does not refresh individual entities automatically**. JDBC from another process never notifies Hibernate's SessionFactory to invalidate caches.

When using outbox/CDC to observe soft-delete/restore events, refresh:
- Entity cache by ID.
- Query cache of active users.
- Collection caches for tenants/groups.
- Related API/Redis caches.
- Search indexes or materialized read models.

### 19.4. Retention/Purge Is a Separate Business Process

A system may keep deleted rows for 90 days before physical purging. Purging impacts storage, FK/history references, privacy retention, and cascades. Once a partial index excludes deleted rows, purging **is not needed to free active business keys**. Never use physical purging as a substitute for restoration/reuse policies without auditing considerations.

## 20. Verification on the Target Database

### 20.1. Why Are Mock Repositories Not Enough?

Mocking `existsBy...` never proves the database blocks two concurrent INSERTs. In-memory H2/SQLite can also differ from production on:
- Partial/filtered unique index support.
- Generated/functional columns.
- NULL unique semantics.
- Collation/case-folding.
- Transactional DDL and online/concurrent index builds.
- Locking, isolation, and constraint timing.
- JDBC exception translation.

Run integration tests against the real DB engine/version or a high-fidelity match, such as Testcontainers with PostgreSQL/MySQL.

### 20.2. Test Matrix

| Test | Input/operation | Expected outcome |
|---|---|---|
| First active | No active key exists | Insert succeeds |
| Duplicate active | Two active rows with same tenant/email | Second row fails unique check |
| Cross-tenant | Same email, different tenant | Succeeds under per-tenant policy |
| Multiple tombstones | Two deleted rows with same key | Succeeds |
| Delete then recreate | Soft-delete A, create B with same key | Succeeds when SQL/tx ordered properly |
| Delete second generation | Soft-delete B while A is already deleted | Succeeds |
| Restore without conflict | Old deleted, key unused | Succeeds |
| Restore with conflict | Old deleted, new active holds key | Unique violation |
| Rename to taken | Two active users change to same email | One conflicts |
| Two concurrent registrations | Two transactions create same active key | At most one commits |
| Case variants | `A@x.com` and `a@x.com` | Matches normalization policy |
| NULL active email | Active key missing | Blocked by `NOT NULL`/`CHECK` if required |
| JDBC restore duplicate | SQL bypassing Hibernate | Database still rejects |
| FK to historical row | Order linked to User#101 when key reused | Still points to User#101 |
| SoftDelete mapping | ORM updates indicator properly | Index predicate matches state |
| Bulk soft delete | Many users marked deleted | Active keys freed; cache policy aligned |

### 20.3. PostgreSQL Verification Data

Example inserting three rows with the same key in one tenant, two deleted and one active:

~~~sql
INSERT INTO users (
    id, tenant_id, email, normalized_email,
    display_name, deleted_at, version
)
VALUES
 (101, 7, 'x@example.com', 'x@example.com', 'Old',
  '2026-01-01', 0),
 (102, 7, 'x@example.com', 'x@example.com', 'Older',
  '2026-02-01', 0),
 (103, 7, 'x@example.com', 'x@example.com', 'Current',
  NULL, 0);
~~~

With a proper partial index, all three rows succeed. Try inserting a second active row:

~~~sql
INSERT INTO users (
    id, tenant_id, email, normalized_email,
    display_name, deleted_at, version
)
VALUES (
    104, 7, 'x@example.com', 'x@example.com',
    'Duplicate', NULL, 0
);
~~~

this INSERT must be rejected. Never let an intentional failure abort the entire test transaction and keep asserting inside the failed transaction; separate transactions/test cases or use proper savepoint/rollback strategies.

### 20.4. Multi-Generation Soft-Delete Test

1. Create active User A.
2. Soft-delete A.
3. Create active User B with the same email.
4. Soft-delete B.
5. Create active User C with the same email.
6. Verify A and B remain deleted and C is the sole active user.

This test directly catches the `UNIQUE(email, deleted BOOLEAN)` trap: flawed designs typically fail when soft-deleting B in step 4.

### 20.5. Concurrency Test with Two Real Transactions

An integration test can use:
- Two separate threads, each with its own EntityManager/transaction.
- A barrier so both finish prechecking before INSERTing.
- Commit/rollback with timeouts.
- A fresh transaction reading the DB to assert at most one active key exists.
- Capturing failures at `flush` **or commit**, depending on provider.

Never share one EntityManager/Session across two threads. Never rely on `@Transactional` on the test method if that forces both operations onto one shared transaction.

### 20.6. Testing Migrations and Generated Columns

- Verify migrations created the exact partial predicate/functional expression in the DB catalog.
- Creating active duplicates must be rejected.
- Creating multiple historical deleted rows must succeed.
- Restore collisions must be blocked.
- MySQL generated active field has a value when active and NULL when deleted.
- SQL Server filtered index has the same effective predicate as Hibernate's boolean/timestamp mapping.
- Inspect query plans on representative datasets when the index also serves large lookups.

## 21. Common Pitfalls

| Symptom | Common cause | Resolution |
|---|---|---|
| Re-registering email after delete fails duplicate check | `UNIQUE(email)` still includes deleted rows | Pick policy; active-only index if reuse allowed |
| Soft-deleting second user B with same email fails | `UNIQUE(email, deleted)` permits only one deleted row | Partial/conditional unique index |
| Two active users with same email succeed | `UNIQUE(email, deleted_at)` + `NULL DISTINCT` | Partial/filtered or generated active key |
| `@SoftDelete` works yet INSERT fails | ORM filter does not alter DB `UNIQUE` | Migrate index with proper predicate |
| `@Where`/`@Filter` hides row yet DB rejects duplicate | `SELECT` filter differs from uniqueness domain | Move rule into DB |
| Duplicate still slips past `exists` check | Concurrent requests race | DB unique constraint + exception handling |
| Restoring old user fails | Key now belongs to new active user | Restore conflict policy |
| Getter shows stale value after restore | Stale persistence context/cache | Refresh/clear/invalidate |
| Delete then create in same transaction fails | SQL INSERT ran before soft-delete UPDATE | Explicit flush; check SQL order |
| T1 flushed yet T2 still blocked from inserting | Locks/isolation; T1 uncommitted | Clarify transaction visibility |
| MySQL generated unique allows active duplicates | Generated key or key component is NULL | `NOT NULL`/constraints/expression |
| MySQL migration unique fails | Existing duplicates, DDL/version limits | Remediation and migration plan |
| PostgreSQL concurrent index fails | Transaction block/active duplicates | Non-transactional build and cleanup |
| JPA schema update skips partial index | Annotation cannot express predicate | Flyway/Liquibase |
| Mixed-case emails still collide or duplicate | Inconsistent normalization/collation | Align DB index semantics and normalization |
| Query planner ignores index | Predicate/expression mismatch | `EXPLAIN`, statistics |
| Order points to wrong new user | Referenced email instead of surrogate ID | Stable PK/FK |
| Admin cannot see deleted user | Hibernate filter/`SQLRestriction` | Authorized admin query |
| Bulk soft delete fails to bump version | Bypasses entity-level `@Version` | Explicit version strategy |
| SQL outside Hibernate hits duplicate | DB constraint working properly | Fix input/workflow |
| API returns 500 instead of 409 | Missing constraint-aware error mapping | Inspect SQLState/index name |
| Transaction marked rollback-only after catch | Integrity violation inside transaction | Roll back and retry in fresh transaction |
| Historical reports run slow | Active-only index omits deleted rows | History index if workload warrants |
| Old unique index still lingers | Full-table constraint never dropped | Check DB catalog/migrations |
| Two tenants block each other's email | Key missing `tenant_id` | Define business scope |
| Account takeover after reuse | Identity ownership unverified | Authorization/verification/auditing |

## 22. Practice Exercises

### Exercise 1 — Why Does `UNIQUE(email)` Fail?

The `users` table has `UNIQUE(email)` and `deleted_at`. User#101 with `a@example.com` was soft-deleted.

**Question:** Why does inserting User#202 with the same email still fail?

**Answer:** Row 101 stays in the table and still participates in the full-column unique constraint. Hibernate filters hiding rows do not remove rows from the database unique index.

### Exercise 2 — When Is `UNIQUE(email)` Actually Right?

A system issues document numbers that must never be reused even after records are archived.

**Question:** Should it be replaced with an active-only index?

**Answer:** No. If domain rules forbid reusing historical keys, a table-wide `UNIQUE(document_number)` is the right protection. Always decide business policy first.

### Exercise 3 — The `deleted BOOLEAN` Trap

~~~sql
CREATE UNIQUE INDEX uq_bad
ON users(normalized_email, deleted);
~~~

**Question:** User A is soft-deleted; User B reuses the email and is also soft-deleted. What happens?

**Answer:** Soft-deleting B can violate `UNIQUE` because both A and B now have `deleted=true` with the same key.

### Exercise 4 — The `deleted_at NULL` Trap

~~~sql
CREATE UNIQUE INDEX uq_bad2
ON users(normalized_email, deleted_at);
~~~

**Question:** Under default PostgreSQL/MySQL `NULL DISTINCT`, can two active rows coexist with `deleted_at=NULL`?

**Answer:** Yes. Composite keys containing NULL do not count as duplicates under default unique semantics; the index fails to protect active uniqueness.

### Exercise 5 — PostgreSQL Partial Index

Write an index forbidding two active users with the same email in one tenant while allowing multiple deleted rows.

**Answer:**

~~~sql
CREATE UNIQUE INDEX ux_users_active_tenant_email
ON users (tenant_id, normalized_email)
WHERE deleted_at IS NULL;
~~~

### Exercise 6 — MySQL Generated Active Key

**Question:** Since MySQL lacks PostgreSQL's partial-index syntax, how do you permit many deleted rows with the same email while enforcing one active row?

**Answer:** Add a generated column returning the normalized email when `deleted_at IS NULL` and `NULL` when deleted, then create a `UNIQUE (tenant_id, active_email)` index.

### Exercise 7 — Why Must the Active Key Be `NOT NULL`?

**Question:** If `normalized_email=NULL` even on an active row, what goes wrong?

**Answer:** Under many DBs' unique semantics, multiple NULLs bypass duplicate checks. Use `NOT NULL` or `CHECK`/conditional validation so active rows always carry a valid key.

### Exercise 8 — Hibernate `@SoftDelete`

An entity has `@SoftDelete` and Hibernate `find` hides deleted rows, yet inserting an old email still fails `UNIQUE`.

**Question:** Why?

**Answer:** `@SoftDelete` alters ORM entity filtering/deletion behavior; it does not modify a table-wide unique constraint already created in the database.

### Exercise 9 — `@UniqueConstraint`

~~~java
@Table(uniqueConstraints = @UniqueConstraint(
    columnNames = {"tenant_id", "normalized_email"}
))
~~~

**Question:** Does this annotation generate `WHERE deleted_at IS NULL`?

**Answer:** Not in standard JPA. It declares column-level uniqueness without partial-index predicates. Use dialect-specific migrations.

### Exercise 10 — `existsByEmailAndDeletedAtIsNull`

Two threads both call `exists` and get `false`, then both INSERT.

**Question:** Does the precheck guarantee uniqueness?

**Answer:** No. Only a DB unique index / proper transaction concurrency control guarantees at most one active row per key.

### Exercise 11 — SQL Order on Delete-Then-Create

One transaction sets `deleted_at` on User#101 and persists User#202 with the same key, yet flush runs INSERT before UPDATE.

**Question:** How do you fix it?

**Answer:** Ensure the soft-delete UPDATE reaches the DB before the INSERT, e.g., via an explicit `entityManager.flush()` after updating the old row; still handle conflicts from other concurrent transactions.

### Exercise 12 — Does Flush Free the Key for Another Transaction?

T1 soft-deletes and calls `flush()` without committing yet; T2 tries to insert an active row with the same email.

**Question:** Is T2 guaranteed to succeed immediately?

**Answer:** No. DB isolation and unique locks may force T2 to wait or fail until T1 commits or rolls back.

### Exercise 13 — Restore Conflict

User A is deleted; User B is active with the same email.

**Question:** What happens when restoring A with `deleted_at=NULL`?

**Answer:** The unique index rejects it. You need a restore conflict policy: assign a new key, deny restore, use a pending state, or merge via a verified workflow.

### Exercise 14 — Versioning and Key Uniqueness

Two requests concurrently edit **two different users** to email `x@example.com`.

**Question:** Is `@Version` on each user enough?

**Answer:** No. `@Version` protects concurrent updates to the same row; a unique index is needed to prevent two different rows from claiming the same active key.

### Exercise 15 — Case-Insensitive Email

**Question:** If business logic treats `User@Example.com` and `user@example.com` as identical, is a case-sensitive email index sufficient?

**Answer:** No. Use a normalized key or expression/collation index matching the semantics. Verify Unicode/locale handling and consistency between application and DB.

### Exercise 16 — Multi-Tenant

An email is allowed once per tenant.

**Question:** Which key should be indexed?

**Answer:** `(tenant_id, normalized_email)` with the active predicate. Omitting `tenant_id` imposes unintended global uniqueness.

### Exercise 17 — Historical FKs

User A is deleted; User B is active with the same email. A legacy Order of A stored `user_email` instead of `user_id`.

**Question:** What is the risk?

**Answer:** The Order may accidentally join to B. Always reference stable surrogate primary keys, e.g., `orders.user_id → users.id`.

### Exercise 18 — Soft-Deleting Join Tables

Table `user_roles` has `user_id`, `role_id`, and `deleted_at`.

**Question:** Which constraint guarantees at most one active membership per user/role?

**Answer (PostgreSQL):**

~~~sql
CREATE UNIQUE INDEX ux_user_roles_active_pair
ON user_roles(user_id, role_id)
WHERE deleted_at IS NULL;
~~~

### Exercise 19 — Migrating Legacy Data

A system contains multiple active rows with the same normalized email. A developer runs `CREATE UNIQUE INDEX`.

**Question:** What must happen first?

**Answer:** Query to locate duplicates, reconcile owners, and resolve active conflicts with proper approval and a migration plan. Never blindly delete or merge sensitive user data.

### Exercise 20 — Concurrent Index Build

A PostgreSQL migration contains `CREATE UNIQUE INDEX CONCURRENTLY`, yet the migration runner wraps the entire file in a transaction.

**Question:** Will it run normally?

**Answer:** No. PostgreSQL forbids `CREATE INDEX CONCURRENTLY` inside a transaction block; configure the migration to run non-transactionally with cleanup/retry handling if the build fails.

### Exercise 21 — MySQL Collation

MySQL's generated `active_email` uses a case-sensitive collation, while the service normalizes inconsistently.

**Question:** Does active-only uniqueness accurately reflect business policy?

**Answer:** No. Index key values/collation must match how the application defines "same email".

### Exercise 22 — Migrations and JPA Schema Validation

Hibernate `ddl-auto=validate` starts up cleanly.

**Question:** Does that guarantee the partial unique index with the right predicate was created?

**Answer:** No. Schema validation does not replace verifying migrations and catalog index definitions/behavior on the real DB.

### Exercise 23 — Admin Restore via Native SQL

An entity has `@SoftDelete`; an admin runs a native UPDATE returning a deleted row to active.

**Question:** What two things must be ensured?

**Answer:** The DB unique index checks active-key conflicts; the service must authorize the restore and handle stale persistence contexts/caches, along with version/audit tracking.

### Exercise 24 — Claims Table

Business rules hold deleted emails for 30 days before allowing reuse.

**Question:** Is a partial index `WHERE deleted_at IS NULL` sufficient?

**Answer:** No. It frees the key immediately upon soft delete. You need reserved/claim state, transaction-controlled release, or an explicit equivalent mechanism.

### Exercise 25 — Cache Impact

An ETL uses JDBC to soft-delete a row, and a fresh Hibernate Session still returns the active record from L2/query cache.

**Question:** Does a unique index fix this stale cache data?

**Answer:** No. Unique indexes protect write integrity; caches need separate invalidation/refresh policies. External JDBC does not notify ORM caches.

### Exercise 26 — Soft Delete via Bulk HQL

A bulk HQL UPDATE sets `deletedAt=now` on 10,000 users.

**Question:** Do `@PreUpdate`, `@Version`, and L1 behave automatically like entity-by-entity updates?

**Answer:** No. Bulk DML bypasses per-entity callbacks/dirty checking and does not update managed objects automatically; handle SQL/version/audit/cache strategy explicitly.

### Exercise 27 — Error Mapping

Spring throws `DataIntegrityViolationException` on INSERT.

**Question:** Should it always be translated into "Email already exists"?

**Answer:** No. It could be `NOT NULL`/`FK`/`CHECK`. Identify the exact constraint name/error code before mapping to duplicate email/409.

### Exercise 28 — Most Important Test

**Question:** Which test easily catches a flawed `UNIQUE(email, deleted BOOLEAN)` even when "delete then recreate" passes?

**Answer:** Testing **second-generation** soft delete: A deleted, B active with the same key, then B also deleted. The flawed constraint blocks B from transitioning to deleted.

## 23. Strategy Selection Checklist

When a Hibernate project wants to allow reusing business keys after soft delete, verify:

1. Is the business rule **no-reuse**, **active-only**, or **time-bounded reservation**?
2. Is key scope global, per-tenant, or per-parent/group?
3. Which normalization rules apply to the key, and are they enforced in the app or DB?
4. Is active state `deleted=false` or `deleted_at IS NULL`?
5. Does the nullability of every unique key component match business policy?
6. Does the production database support partial/filtered unique indexes or require generated/functional expressions?
7. Does an old full-table `UNIQUE` constraint/index still block reuse?
8. Does the migration handle existing duplicates and target DDL/version constraints?
9. Do Hibernate `@SoftDelete`/`@SQLDelete`/`@Filter` use the same active predicate as the DB?
10. Do creation, restoration, and rename all catch unique violations at the right transaction boundary?
11. Does delete-then-create within one transaction handle flush ordering properly?
12. Are restore conflict handling and ownership verification defined?
13. Do FKs reference surrogate IDs rather than reusable emails/slugs?
14. Do bulk/native/JDBC writers follow the same versioning, normalization, and state rules?
15. Do L1/L2/query/application caches invalidate when direct SQL updates state?
16. Do admin/history queries have separate authorization and indexes if needed?
17. Do tests run against a database engine/version matching production?
18. Do security, PII, and retention policies permit reusing keys?

## 24. Summary

### 24.1. Configurations to Distinguish

| Configuration | One active key | Multiple deleted rows with same key | Notes |
|---|---|---|---|
| `UNIQUE(tenant_id, email)` | Yes | **No** | Reserves key across history; right for no-reuse |
| `UNIQUE(tenant_id, email, deleted BOOLEAN)` | Yes | **No** | Blocks multiple tombstones sharing key |
| `UNIQUE(tenant_id, email, deleted_at NULL)` | **Not guaranteed** under `NULL DISTINCT` | Often possible | Wrong for active-only on default PostgreSQL/MySQL |
| Partial unique `WHERE deleted_at IS NULL` | Yes | Yes | Fits PostgreSQL/SQLite/SQL Server filtered indexes |
| MySQL generated active key + `UNIQUE` | Yes | Yes | Uses NULL for deleted, non-NULL for active |
| Oracle function-based unique with active `CASE` | Yes | Yes | Follows Oracle B-tree/NULL semantics |
| Active/reserved claims table with key PK | Yes | Yes in `users` history | Useful for reservation periods or transfer workflows |

**Outcomes assume active-row tenant/key nullability is valid and deleted state is represented consistently.**

### 24.2. Quick Mental Model

~~~text
Soft-delete filter:
  determines which entities/rows the application reads.

Conditional unique index:
  determines which active rows may coexist.

Transaction + flush ordering:
  determines when the database sees the key released.

Restore policy:
  determines how to handle a key already claimed by a new owner.

Stable primary key + FK:
  preserves historical identity when keys are reused.
~~~

### 24.3. Three Core Principles

**One:** Hiding a record from Hibernate queries **does not release unique keys** in the database. `@SoftDelete`/`@Filter` live at the ORM read/write layer and never replace DDL constraints.

**Two:** For "one active, many deleted", use DB-appropriate conditional uniqueness: partial/filtered unique indexes or generated/functional active keys—never simply append a `deleted` column to `UNIQUE`.

**Three:** Database uniqueness is the **final integrity guardrail**, yet never replaces transaction design, optimistic locking, account ownership checks, restore policies, stable FKs, auditing, and cache invalidation.

### 24.4. Official References

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — `@Table`, `@UniqueConstraint`, entity lifecycle, and transactions.
- [Hibernate ORM Documentation](https://docs.hibernate.org/orm/) — User Guide and Javadocs for your exact version.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html) — soft delete, filters, mappings, flush/transactions.
- [Hibernate ORM 6.6 @SoftDelete Javadoc](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/SoftDelete.html) — indicator strategies and scope.
- [Hibernate ORM 6.6 @SQLDelete Javadoc](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/SQLDelete.html) — custom SQL for entity deletes.
- [PostgreSQL — Partial Indexes](https://www.postgresql.org/docs/current/indexes-partial.html) — partial unique indexes and predicate matching.
- [PostgreSQL — Unique Indexes](https://www.postgresql.org/docs/current/indexes-unique.html) — unique constraints and NULL semantics.
- [PostgreSQL — CREATE INDEX](https://www.postgresql.org/docs/current/sql-createindex.html) — `CONCURRENTLY`, predicates, and index options.
- [MySQL Reference Manual — CREATE TABLE Generated Columns](https://dev.mysql.com/doc/refman/8.4/en/create-table-generated-columns.html) — generated-column definitions.
- [MySQL Reference Manual — Multiple-Column Indexes](https://dev.mysql.com/doc/refman/8.4/en/multiple-column-indexes.html) — index design; compare with `UNIQUE` and NULL docs for the same version.
- [Microsoft Learn — Create Filtered Indexes](https://learn.microsoft.com/en-us/sql/relational-databases/indexes/create-filtered-indexes) — SQL Server filtered indexes.
- [SQLite — Partial Indexes](https://www.sqlite.org/partialindex.html) — partial unique indexes.
- [Oracle Database — Function-Based Indexes](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/CREATE-INDEX.html) — function-based unique indexes and expression constraints.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/) — repository transactions, modifying queries, exception handling.
- [Flyway Documentation](https://documentation.red-gate.com/fd) / [Liquibase Documentation](https://docs.liquibase.com/) — managing database-conditional migrations.

> The SQL and annotations in this lesson are illustrative patterns, not a portable migration for every DBMS. Before deploying to production, verify DB engine/version, Hibernate version, active-state mappings, collations, nullable columns, concurrency/transaction behavior, existing constraints, and authorization policies. **A syntactically valid partial index with the wrong scope or normalization can still enforce the wrong business rule.**
