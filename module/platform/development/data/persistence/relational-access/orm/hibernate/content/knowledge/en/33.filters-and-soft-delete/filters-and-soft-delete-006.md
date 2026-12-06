# Distinguishing Soft Delete from Custom Delete SQL with `@SQLDelete` in Hibernate

## 1. The Problem: "Delete" Does Not Always Mean Removing the Row from the Database

In an e-commerce system, a user clicks **Delete Account**, yet the operations team still needs the data to resolve in-flight transactions, investigate incidents, or recover from mistakes. A document management application may require documents to vanish from default screens without being physically erased. Both requirements commonly lead to a **soft delete** model.

However, Hibernate has an annotation named `@SQLDelete`. Because its name contains "Delete", many assume adding `@SQLDelete` automatically gives the application complete soft-delete functionality, including hiding records, restoration, filtering relationships, authorization, and handling bulk deletes.

**These are two different concepts:**

- **Soft delete** is a **data/business policy**: do not physically remove records; instead mark them inactive, define which records are visible, whether they can be restored, and how related data is handled.
- **`@SQLDelete`** is a **Hibernate SQL customization mechanism**: it replaces the SQL statement emitted by Hibernate when deleting an entity/collection row through the ORM lifecycle with developer-supplied SQL. That SQL *can* be `UPDATE deleted = true`, or it can be a different statement or stored procedure. By itself, this annotation does not create a complete soft-delete policy.

Conceptual illustration:

```text
User clicks "Delete"

              |
              v
      EntityManager.remove()
              |
              +---- Without customization
              |       DELETE FROM accounts WHERE id = ?
              |       -> row disappears physically
              |
              +---- With @SQLDelete custom SQL
                      UPDATE accounts SET deleted = true WHERE id = ?
                      -> row stays in DB
                      -> yet do queries hide it automatically? NOT NECESSARILY
```

In Hibernate 6.4 and above, `@SoftDelete` was added to provide direct soft-delete support and should usually be preferred for common use cases. This lesson focuses on **distinguishing the meaning, scope, and limitations** of these approaches, especially when combined with filters.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences among **physical delete**, **soft delete**, **`@SQLDelete`**, and **`@SoftDelete`**.
2. Describe accurately what SQL `EntityManager.remove()`/`Session.remove()` emits depending on the mapping.
3. Combine `@SQLDelete` with `@SQLRestriction` (or an appropriate filter) to implement legacy-style soft delete.
4. Understand why **`@SQLDelete` alone is not enough to hide rows** from queries.
5. Know the limits of legacy `@Where`, static `@SQLRestriction`, dynamic `@Filter`, and native SQL.
6. Use `@SoftDelete` in Hibernate 6.4+ when appropriate, understanding the `DELETED` and `ACTIVE` strategies.
7. Handle `@Version`, affected row count verification, transactions, restoration, and permanent purge.
8. Spot pitfalls with Spring Data JPA bulk deletes, cascades, associations, unique indexes, caching, and auditing.
9. Build integration tests observing SQL and read/delete/restore behavior.

## 2. Core Vocabulary: Physical Delete, Soft Delete, Tombstone, Custom SQL

### 2.1. Physical Delete

```sql
DELETE FROM customer_accounts WHERE id = 101;
```

The record is gone from `customer_accounts` after commit. Foreign keys, `ON DELETE` rules, triggers, and transaction constraints determine side effects.

In JPA, the standard operation:

```java
CustomerAccount account = em.find(CustomerAccount.class, 101L);
em.remove(account);
```

without a soft-delete mapping or custom SQL override, normally emits a physical DELETE.

### 2.2. Soft Delete

```sql
UPDATE customer_accounts
SET deleted = true
WHERE id = 101;
```

The record remains in the database in an inactive state. The application must decide:

- Do default queries exclude `deleted = true`?
- Can admins or audit viewers inspect deleted records?
- What happens when a user wants to restore?
- How do unique constraints handle deleted records?
- Do FK/collection relations hide children and parents appropriately?
- How long after deletion does permanent purge run?
- Are `deleted_at` and `deleted_by` needed?

No single annotation replaces that entire business policy.

### 2.3. Tombstone

A **tombstone** is a marker indicating a record has been logically deleted, such as `deleted = true` or `deleted_at IS NOT NULL`. It can be used to synchronize external systems, retain audit traceability, and keep records out of default read models.

A tombstone is only a representation. It does not inherently solve deletion timestamps, deletion reasons, authorization, or storage retention.

### 2.4. Custom Delete SQL

`@SQLDelete` lets you swap the DELETE statement prepared by Hibernate for custom SQL:

```java
@SQLDelete(
    sql = "UPDATE customer_accounts SET deleted = true WHERE id = ?"
)
```

This is a **SQL mechanism**, not a declaration of business semantics. If the SQL is:

```sql
DELETE FROM customer_accounts WHERE id = ?;
```

then it is still a physical delete even though declared via `@SQLDelete`.

## 3. Quick Comparison: Goals and Mechanisms

| Criterion | Default physical delete | Self-managed soft delete | `@SQLDelete` | Hibernate `@SoftDelete` |
|---|---|---|---|---|
| Nature | Physical removal behavior | Data/business policy | Customize SQL on ORM removal | Built-in soft-delete mapping |
| Typical DB statement | `DELETE` | `UPDATE` flag or timestamp | Handwritten by developer | Generated by Hibernate from mapping indicator |
| Row stays in main table | No | Yes | Depends on declared SQL | Yes |
| Auto-hidden in queries | N/A | Must design separately | **No** | Built-in ORM support |
| Supports `EntityManager.remove` | Yes | Depends on implementation | Yes, via custom statement | Yes, via soft-delete semantics |
| Restoration | No row left to restore | Must be designed | Must be designed | Not a built-in full restore API by default |
| Handwritten SQL | No | Possibly | **Yes** | Usually unnecessary |
| Hibernate dependency | JPA portable | Depends on design | Yes | Yes, Hibernate 6.4+ |
| Custom delete timestamp/actor tracking | Separate mechanism needed | Flexible | Can use custom SQL, though bind params are limited | Extra design needed |
| Bulk HQL/native SQL | Separate path from per-entity remove | Depends on write path | Never assume custom SQL callback applies | Check version/semantics for bulk ops |

**Preliminary conclusion:** for straightforward soft delete on Hibernate 6.4+, consider `@SoftDelete`. If you must customize the delete statement in a legacy mapping or database-specific setup, `@SQLDelete` helps, but must be paired with read filtering and other rules.

## 4. Example Model: Customer Accounts

Suppose we have the table:

```sql
CREATE TABLE customer_accounts (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    display_name VARCHAR(160) NOT NULL,
    deleted BOOLEAN NOT NULL DEFAULT FALSE
);
```

Two states:

| ID | email | display_name | deleted |
|---:|---|---|---|
| 101 | an@example.test | Nguyễn An | false |
| 102 | binh@example.test | Trần Bình | false |
| 103 | cu@example.test | Lê Cũ | true |

By default, the application displays only 101 and 102. Admins may need to view 103. Another service may permanently purge records past retention. All operate on the same database, yet **do not share the same query path**.

### 4.1. Basic Entity Before Soft Delete

```java
package com.example.account;

import jakarta.persistence.*;

@Entity
@Table(name = "customer_accounts")
public class CustomerAccount {

    @Id
    private Long id;

    @Column(nullable = false, length = 255)
    private String email;

    @Column(name = "display_name", nullable = false, length = 160)
    private String displayName;

    protected CustomerAccount() {}

    public Long getId() { return id; }
    public String getEmail() { return email; }
    public String getDisplayName() { return displayName; }
}
```

Calling `em.remove(account)` with this mapping causes Hibernate to normally emit:

```sql
DELETE FROM customer_accounts WHERE id = ?;
```

Now we will swap the delete SQL behavior and see which parts of a soft-delete policy remain unhandled.

## 5. Legacy Approach: `@SQLDelete` Only Replaces the SQL on Entity Removal

### 5.1. Custom Delete Mapping

```java
import jakarta.persistence.*;
import org.hibernate.annotations.SQLDelete;

@Entity
@Table(name = "customer_accounts")
@SQLDelete(
    sql = "UPDATE customer_accounts SET deleted = true WHERE id = ?"
)
public class CustomerAccount {

    @Id
    private Long id;

    @Column(nullable = false)
    private String email;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Column(nullable = false)
    private boolean deleted = false;

    protected CustomerAccount() {}

    // getters and domain operations...
}
```

When an entity is managed by Hibernate and removed through the ORM lifecycle:

```java
CustomerAccount account = em.find(CustomerAccount.class, 101L);
em.remove(account);
```

Hibernate uses the custom SQL statement:

```sql
UPDATE customer_accounts SET deleted = true WHERE id = ?;
```

Instead of physical DELETE, row 101 stays in the table with `deleted = true`.

### 5.2. `@SQLDelete` Applies to DELETE Events, Not Arbitrary UPDATEs

This annotation does not alter normal INSERT or UPDATE logic:

```java
account.changeDisplayName("New Name");
```

remains a dirty-checked entity change for which Hibernate emits a standard UPDATE per the mapping. `@SQLDelete` only specifies a custom statement **in place of the delete statement** on operations Hibernate resolves through that mechanism.

Also do not confuse it with:

- `@SQLInsert`: overrides the SQL INSERT generated by Hibernate.
- `@SQLUpdate`: overrides the SQL UPDATE generated by Hibernate.
- `@SQLSelect`: customizes select-by-id where supported by the mapping.
- `@SQLRestriction`: adds a static predicate to SQL SELECT/association loads.
- `@SoftDelete`: built-in soft-delete indicator mapping in Hibernate 6.4+.

### 5.3. Most Obvious Limitation: Queries Can Still See Deleted Records

With `@SQLDelete` alone:

```java
List<CustomerAccount> accounts = em.createQuery(
        "select a from CustomerAccount a",
        CustomerAccount.class
    )
    .getResultList();
```

this HQL **does not automatically know** that `deleted = true` should be hidden. Results can include 103 as well as 101 after soft deletion.

`@SQLDelete` is not a query filter. This is the single most important distinction in this lesson.

### 5.4. Hibernate Still Treats the Entity as "Removed"

After `em.remove(account)`, the entity undergoes the **removed** lifecycle even though the custom SQL actually runs an UPDATE. After flush/commit, the application should not continue using that same object as an ordinary managed entity or expect the `deleted` field on the Java object to update automatically just because custom SQL updated the database.

If you need to return a response confirming deletion status, construct a DTO from the known identity/business outcome. Never rely on `account.isDeleted()` on the just-removed instance to verify the DB flag flipped.

### 5.5. Need Valid Defaults on INSERT

Once `deleted BOOLEAN NOT NULL` is added, new rows must receive a valid default value. You can declare:

```java
@Column(name = "deleted", nullable = false)
private boolean deleted = false;
```

and/or a schema default:

```sql
deleted BOOLEAN NOT NULL DEFAULT FALSE
```

Ensure the column exists and historical data is backfilled before new code references it. If the database contains NULLs, a predicate `deleted = false` will **not** return NULL rows under SQL three-valued logic.

## 6. Completing the Legacy Approach with `@SQLRestriction`

In Hibernate 6.3+, `@SQLRestriction` applies a **static** SQL clause automatically appended to SQL Hibernate generates when loading entities or collections within that mapping scope.

Example:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.SQLDelete;
import org.hibernate.annotations.SQLRestriction;

@Entity
@Table(name = "customer_accounts")
@SQLDelete(
    sql = "UPDATE customer_accounts SET deleted = true WHERE id = ?"
)
@SQLRestriction("deleted = false")
public class CustomerAccount {

    @Id
    private Long id;

    private String email;

    @Column(name = "display_name")
    private String displayName;

    @Column(name = "deleted", nullable = false)
    private boolean deleted = false;

    protected CustomerAccount() {}

    // getters...
}
```

Now Hibernate has two separate instructions:

1. `@SQLDelete`: when performing entity removal, run `UPDATE deleted = true ...`.
2. `@SQLRestriction`: when loading the entity via Hibernate-generated SQL in that mapping scope, append `deleted = false`.

### 6.1. Illustrative SQL

```java
CustomerAccount a = em.find(CustomerAccount.class, 101L);
```

Hibernate can generate equivalent SQL:

```sql
SELECT a.id, a.email, a.display_name, a.deleted
FROM customer_accounts a
WHERE a.id = ?
  AND a.deleted = false;
```

For HQL:

```hql
select a
from CustomerAccount a
order by a.id
```

Hibernate can likewise apply the restriction to the SQL:

```sql
SELECT a.id, a.email, a.display_name, a.deleted
FROM customer_accounts a
WHERE a.deleted = false
ORDER BY a.id;
```

**Note:** Exact SQL, alias injection, and predicate placement depend on query, mapping, and dialect. `@SQLRestriction` accepts **a SQL fragment using column names**, not an HQL property expression. With joined tables, verify the fragment applies to the intended table.

### 6.2. Why Is This Still Not a Complete Solution?

The `@SQLDelete + @SQLRestriction` pair solves **several** common requirements:

- JPA remove -> updates deletion flag.
- ORM queries loading `CustomerAccount` hide deleted rows by default.

However, it does not automatically solve:

- Viewing deleted records in an admin screen.
- Restoring the flag from true back to false.
- Permanent purging after retention expires.
- Related records, cascades, and FKs pointing to deleted rows.
- Unique constraints when recreating an email.
- Bulk HQL/SQL mutations.
- Deletion actor/timestamp/reason metadata.
- Read paths outside Hibernate.
- Authorization, caching, and audit history.

This is why we separate **SQL-replacement techniques** from a **system-wide soft-delete policy**.

### 6.3. Static Restrictions Cannot Be Disabled Within a Session

`@SQLRestriction("deleted = false")` is a mapping-level restriction. It takes **no** parameters and **cannot be dynamically disabled** per request. That can be an advantage for normal read paths, yet is a clear limitation when admins need "include deleted".

If both default active-only and admin include-deleted views are required, design a separate read path. Never assume `session.disableFilter(...)` can turn off `@SQLRestriction`, as they are two distinct mechanisms.

## 7. Legacy `@Where` and Its Replacement in Newer Hibernate

Many online tutorials use:

```java
@Entity
@SQLDelete(sql = "UPDATE customer_accounts SET deleted = true WHERE id = ?")
@Where(clause = "deleted = false")
public class CustomerAccount {
    // ...
}
```

This was widespread in older Hibernate applications. However:

- `org.hibernate.annotations.Where` **was deprecated in Hibernate 6.3**.
- In Hibernate 6.3/6.6, the recommended replacement is `@SQLRestriction`.
- Both `@Where` and `@SQLRestriction` are static SQL predicates, lacking dynamic parameters and runtime disabling.
- `@Where` should not be the default choice in new Hibernate code when better-supported solutions exist.

For projects running Hibernate 5.x/6.2, follow the API actually available in that version. Never copy `@SQLRestriction` into an unsupported version.

### 7.1. Do Not Treat `@Where` in Hibernate 6.6 Examples as a New API

Older setups may still run with `@Where`, yet its lifecycle and limitations remain unchanged: the annotation only handles **read restrictions** and does not convert delete SQL into UPDATEs. Legacy soft delete still needs custom delete SQL or write-side service logic.

### 7.2. No Predicate Replaces Access Control

`@SQLRestriction("deleted = false")` only hides tombstones; it does not prove the user is authorized to view all active rows. Tenant/ownership/permission conditions must be enforced by the security architecture. Never use it in place of row-level authorization.

## 8. Hibernate 6.4+: `@SoftDelete` Is the Official Soft-Delete Feature

Hibernate ORM 6.4 added `@SoftDelete`, supporting soft-delete indicators for entities and certain collection-table mappings. Unlike `@SQLDelete`, this annotation expresses **soft-delete semantics directly** so Hibernate coordinates both SQL mutations and ORM restrictions.

Simple example:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.SoftDelete;
import org.hibernate.annotations.SoftDeleteType;

@Entity
@Table(name = "customer_accounts")
@SoftDelete(
    columnName = "deleted",
    strategy = SoftDeleteType.DELETED
)
public class CustomerAccount {

    @Id
    private Long id;

    @Column(nullable = false)
    private String email;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected CustomerAccount() {}
}
```

Hibernate understands that a row is "deleted" by flipping the indicator state, and load/query mappings must treat deleted rows as inactive.

**Do not declare `@SQLDelete` and `@SQLRestriction` concurrently just to achieve basic soft delete when already using `@SoftDelete`.** Let the official soft-delete mapping coordinate behavior instead of stacking competing mechanisms on the same entity.

### 8.1. `SoftDeleteType.DELETED`

Indicator meaning:

| DB value | Semantics |
|---|---|
| `deleted = false` | Row logically exists |
| `deleted = true` | Row is soft-deleted |

The default column name for this strategy is `deleted` when `columnName` is not overridden.

### 8.2. `SoftDeleteType.ACTIVE`

Some schemas have an `active` column instead of `deleted`:

```java
@Entity
@SoftDelete(
    strategy = SoftDeleteType.ACTIVE,
    columnName = "active"
)
public class CustomerAccount {
    @Id
    private Long id;
    // ...
}
```

Under the ACTIVE strategy:

| DB value | Semantics |
|---|---|
| `active = true` | Row is active |
| `active = false` | Row is hidden/soft-deleted |

The two strategies assign **opposite meanings** to the same Boolean value. Never switch from DELETED to ACTIVE without migrating data.

### 8.3. Converters for Non-BOOLEAN Representations

A database may store `'Y'/'N'` or `0/1`. `@SoftDelete` can use an `AttributeConverter` to map between the boolean indicator and the DB storage type.

Example:

```java
import org.hibernate.type.YesNoConverter;

@Entity
@SoftDelete(
    strategy = SoftDeleteType.DELETED,
    columnName = "removed",
    converter = YesNoConverter.class
)
public class CustomerAccount {
    @Id
    private Long id;
}
```

With `YesNoConverter`: boolean `true` and `false` convert to `'Y'` and `'N'`; the `DELETED` strategy determines which boolean means deleted. Do not write a converter that inverts twice, because Hibernate already applies `SoftDeleteType` semantics.

Converters must not return null for the indicator. Align the converter, column type, constraints, and existing data.

### 8.4. The Indicator Can Be Managed Internally by Hibernate

When using `@SoftDelete` at the entity level, you do not need to declare a Java field:

```java
@Column(name = "deleted")
private boolean deleted;
```

Mapping a duplicate writable column alongside the internal soft-delete indicator can trigger conflicts or confusing semantics. When deletion status must be shown to admins, pick an appropriate query/read model instead of arbitrarily adding a mutable duplicate mapping without verifying provider support.

### 8.5. Limitations of `@SoftDelete`

`@SoftDelete` handles mutation/filtering for common soft-delete mappings, yet **is not a complete business workflow on its own**:

- Does not provide an authorized business "restore"/"undelete" API.
- Does not decide when to physically purge.
- Does not record who deleted, why, or retention policies unless designed separately.
- Does not replace indexes/unique constraints.
- Does not guarantee SQL outside Hibernate obeys the policy.
- Does not solve every association cascade/archival rule in the domain.
- Does not provide point-in-time history like Envers.

On Hibernate 6.4+, it is usually the preferred option for **straightforward Boolean-indicator soft deletion**.

## 9. So When Is `@SQLDelete` Still Needed?

`@SQLDelete` is useful when:

1. The project runs a Hibernate version that does not yet support `@SoftDelete`.
2. Deletion needs custom SQL with extra predicates, stored procedures, or legacy database structures.
3. SQL requirements fall outside simple indicator soft deletion that the built-in annotation cannot express directly.
4. Keeping a legacy mapping stable while migrating to a newer Hibernate version.

Example with a conditional SQL guard:

```java
@SQLDelete(
    sql = """
          UPDATE customer_accounts
          SET deleted = true
          WHERE id = ? AND deleted = false
          """
)
```

Or custom SQL physical deletion per database configuration:

```java
@SQLDelete(
    sql = "DELETE FROM customer_accounts WHERE id = ?"
)
```

The second example proves that **`@SQLDelete` carries no mandatory soft-delete semantics**.

### 9.1. Customization Still Has Constraints

`@SQLDelete` **does not** accept arbitrary named parameters like an HQL query. The SQL must contain the exact number of JDBC `?` positional placeholders Hibernate expects for the delete mapping, in Hibernate's expected order.

Do not write:

```java
@SQLDelete(
    sql = "UPDATE customer_accounts SET deleted_by = :currentUser WHERE id = :id"
)
```

assuming Hibernate binds `:currentUser` like HQL. Recording `deleted_by` from a security principal requires separate design: service-level updates, controlled session-scoped DB variables, audit listeners, triggers, custom event integration, or other fitting mechanisms.

### 9.2. SQL Can Use Database Expressions

You may want to store deletion timestamps:

```java
@SQLDelete(
    sql = """
          UPDATE customer_accounts
          SET deleted = true,
              deleted_at = CURRENT_TIMESTAMP
          WHERE id = ?
          """
)
```

In SQL terms, this works if the column exists and the dialect supports the syntax. However, a `deletedAt` field on the just-removed Java object **does not automatically sync** with the timestamp written by the DB. Define auditing and admin query goals separately.

### 9.3. Do Not Overlook Other Side Effects of Custom SQL

Custom SQL can break optimistic locking or produce unexpected affected row counts without proper WHERE clauses; it can conflict with triggers, multi-tenancy, partition keys, or secondary tables. Every `@SQLDelete` needs integration tests against the actual database/dialect.

## 10. `@SQLDelete` with `@Version` and Optimistic Locking

This is an easy technical pitfall.

Suppose an entity has:

```java
@Entity
@Table(name = "documents")
@SQLDelete(
    sql = """
          UPDATE documents
          SET deleted = true,
              version = version + 1
          WHERE id = ? AND version = ?
          """
)
@SQLRestriction("deleted = false")
public class Document {

    @Id
    private Long id;

    @Version
    private long version;

    @Column(nullable = false)
    private boolean deleted = false;

    private String title;
}
```

When an entity has `@Version`, Hibernate normally expects custom delete JDBC placeholders in this order:

1. Primary key column(s).
2. Version column.

Here: `id = ?` then `version = ?`. With composite IDs, you must know the exact identifier column ordering per the mapping. **Never guess placeholder counts or positions** on entities with partition keys, secondary tables, or specialized mappings.

### 10.1. Why Does `WHERE version` Matter?

If transactions A and B both read Document#101 at version 4, and A updates it to version 5, B must not "soft-delete" based on stale version 4 without detecting the conflict.

Guarded SQL:

```sql
UPDATE documents
SET deleted = true, version = version + 1
WHERE id = ? AND version = ?;
```

affects 0 rows when the version no longer matches. However, Hibernate only detects this conflict if **update result verification** is configured appropriately and the dialect/driver reports affected row counts reliably.

### 10.2. Verifying Affected Row Counts

In Hibernate 6.5/6.6, `@SQLDelete` provides the `verify` attribute with `Expectation.RowCount`:

```java
import org.hibernate.jdbc.Expectation;

@Entity
@Table(name = "documents")
@SQLDelete(
    sql = """
          UPDATE documents
          SET deleted = true,
              version = version + 1
          WHERE id = ? AND version = ? AND deleted = false
          """,
    verify = Expectation.RowCount.class
)
@SQLRestriction("deleted = false")
public class Document {
    @Id
    private Long id;
    @Version
    private long version;
    private boolean deleted;
}
```

`Expectation.RowCount` requires the expected number of affected rows. When SQL affects 0 rows because the version was stale or the row was already deleted, the application gets a failure/stale-state exception rather than falsely assuming success.

**Version note:** `verify` is a Hibernate-specific API; `check`/`ResultCheckStyle` seen in older examples was deprecated in Hibernate 6.5. Pick the API matching your running version.

### 10.3. Should Custom UPDATE Increment Version Manually?

Writing `version = version + 1` illustrates maintaining a monotonic version on the actual row, but must be verified against the version type and mapping mechanism. Never write arithmetic addition for version types that do not support it. Timestamp or custom version strategies require different SQL/handling.

### 10.4. `@Version` Does Not Replace Uniqueness or Authorization

Optimistic locking only coordinates concurrent updates on a single row. It does not check permissions to delete a document or prevent two active rows from sharing an email. Those require business validation and separate DB constraints.

## 11. Alternative Path: Soft Delete via Service Instead of `@SQLDelete`

Not every system wants `em.remove(entity)` to mean UPDATE.

A clear way to model the business rule explicitly:

```java
@Entity
@Table(name = "customer_accounts")
public class CustomerAccount {
    @Id
    private Long id;

    @Version
    private long version;

    @Column(nullable = false)
    private boolean deleted = false;

    private Instant deletedAt;

    public void softDelete(Instant now) {
        if (deleted) {
            return;
        }
        deleted = true;
        deletedAt = now;
    }

    public void restore() {
        if (!deleted) {
            return;
        }
        deleted = false;
        deletedAt = null;
    }
}
```

Service:

```java
@Transactional
public void deactivate(Long id, Instant now) {
    CustomerAccount account = em.find(CustomerAccount.class, id);
    if (account == null) {
        throw new EntityNotFoundException();
    }

    checkPermissionToDelete(account);
    account.softDelete(now);
}
```

This is a **standard dirty-checked entity UPDATE**, not `remove`, and requires no `@SQLDelete`. If default queries should exclude deleted rows, add appropriate WHERE clauses, filters, or repository policies explicitly.

### 11.1. Pros

- Can cleanly model `deletedAt`, `deletedBy`, `reason`, and status transitions.
- Easy to define `restore()` as a valid transition.
- `@Version` works like any managed entity update.
- The entity stays managed after `softDelete()` within the transaction.
- Envers (if enabled) records this as an entity `MOD` rather than a `REMOVE` event.

### 11.2. Cons

- Callers could still invoke `repository.delete(...)`/`em.remove(...)` and cause physical deletion unless guarded by mapping or policy.
- Every read path must filter the status properly.
- Requires consistency across repository APIs, security, and write paths.
- If a static `@SQLRestriction` hides deleted records, loading a deleted record through the same entity mapping to restore it becomes difficult.

Thus service-level soft delete fits when the domain treats **deletion state as an explicit business workflow**, provided accidental physical deletes are prevented.

### 11.3. Do Not Mix `remove` and `softDelete` Carelessly

Never call both:

```java
account.softDelete(Instant.now());
em.remove(account);
```

without deliberately defining whether Hibernate should run a dirty-checked UPDATE or custom `@SQLDelete`. State transitions and SQL can overlap; audit history also becomes confusing. Pick one clear write strategy per use case.

## 12. Static `@SQLRestriction` vs Dynamic `@Filter`

If the read-model goal is "show only active by default, yet admins can view deleted", static restrictions have limits.

### 12.1. `@SQLRestriction` Always Applies

```java
@SQLRestriction("deleted = false")
```

Advantage: safe for use cases that must never expose deleted rows through that entity mapping.

Limitation: cannot be enabled/disabled or parameterized per request.

### 12.2. `@Filter` Is a Dynamic Hibernate Filter

Example with Hibernate `@FilterDef` and `@Filter`:

```java
import org.hibernate.annotations.Filter;
import org.hibernate.annotations.FilterDef;

@Entity
@Table(name = "customer_accounts")
@FilterDef(name = "notDeletedOnly")
@Filter(
    name = "notDeletedOnly",
    condition = "deleted = false"
)
public class CustomerAccount {
    @Id
    private Long id;
    private boolean deleted;
}
```

In a service:

```java
Session session = em.unwrap(Session.class);

session.enableFilter("notDeletedOnly");
try {
    List<CustomerAccount> visible = session.createQuery(
            "from CustomerAccount",
            CustomerAccount.class
        )
        .getResultList();
} finally {
    session.disableFilter("notDeletedOnly");
}
```

Filters are **Session-scoped**. When disabled, queries can include deleted rows. Therefore, if the system requires hiding deleted records by default, relying solely on manually enabling `@Filter` in a few services risks leaking data.

### 12.3. Watch Out for `findById` and Direct Loads

Do not assume every runtime filter automatically applies to all load-by-key and association paths across all Hibernate versions. Write explicit integration tests for:

- `EntityManager.find`/`Session.get`.
- HQL/Criteria list queries.
- Lazy to-one associations.
- To-many collections.
- L2-cache hits or entities already managed in L1.
- Enabling a filter after an entity was already loaded.

Enabling a filter late does not evict already-managed objects. If security/tenant isolation depends on filters, build stronger enforcement rather than merely hoping Session filters are always turned on properly.

### 12.4. Do Not Combine Static Restriction with Filter Expecting "Admin Sees Deleted"

If an entity already carries `@SQLRestriction("deleted = false")`, enabling or disabling `@Filter` does not remove the static restriction. Admins will still struggle to load deleted rows through that same entity mapping.

Include-deleted options must be designed explicitly: an authorized admin/native read query, a separate entity mapping, or a status-based service model able to query all states.

### 12.5. When to Choose Which?

| Requirement | Recommendation |
|---|---|
| All ORM loads must hide deleted rows | Newer `@SoftDelete` or fitting static restriction |
| Legacy ORM version; want legacy soft delete | `@SQLDelete` + tested restriction/filter |
| Admin needs both active and deleted | Dedicated read model, authorized API/SQL; or dynamic filter defaulting safely |
| Filter varies by request/tenant | `@Filter` is a technical tool, but control scope and load paths strictly |
| System tracks explicit states and restores | Service-managed status + repository policies |
| Database-level guarantee across all clients | DB security/views/triggers/constraints as needed, not just Hibernate annotations |

## 13. Relation to `@SQLJoinTableRestriction` and Collections

An entity can be hidden properly in root queries yet still pose issues across associations.

Example:

```java
@Entity
public class Project {
    @Id
    private Long id;

    @OneToMany(mappedBy = "project")
    private List<Task> tasks;
}
```

`Task` has a `deleted` column. The Project screen should only display non-deleted tasks.

### 13.1. Predicate on the Target Entity

With `Task` mapped with `@SQLRestriction("deleted = false")`, Hibernate can add the restriction to SQL loading Task/associations within supported scopes. Verify generated SQL when loading the collection, especially with specialized mappings and caching.

### 13.2. Predicate on the Collection

A restriction placed on the collection role:

```java
@OneToMany(mappedBy = "project")
@SQLRestriction("deleted = false")
private List<Task> tasks;
```

can be used when limiting the association solely on that collection. The annotation accepts a **SQL fragment**, so column names must match the target table SQL generated by Hibernate.

**Do not confuse:** placing a restriction on a collection does not turn child deletions into UPDATEs. Task needs its own write policy.

### 13.3. ManyToMany Join Tables Also Carry Status

If a join table has an `active` column indicating revoked links, `@SQLJoinTableRestriction` can target **the join table itself**, separate from target entity restrictions.

Conceptual example:

```java
@ManyToMany
@JoinTable(name = "team_memberships")
@SQLJoinTableRestriction("active = true")
private Set<User> members;
```

Generated SQL depends on mapping, dialect, and naming strategy. If the join table lacks an `active` column, this annotation will not conjure it into existence.

### 13.4. Soft-Deleting an Association Does Not Mean Soft-Deleting the Entity

When removing a membership in a join table, business rules may want to mark the link inactive while keeping both User and Team. That is soft deletion of the **association row**, not the User entity.

With richer metadata such as join time, role, `deletedAt`, and `deletedBy`, it is usually better to model the join table as a **dedicated entity** (`Membership`) instead of a plain `@ManyToMany`. That makes lifecycles, unique indexes, auditing, and restoration far clearer.

## 14. Cascade REMOVE and `orphanRemoval`: Major Pitfalls

A parent with children:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

If the parent is soft-deleted, the question arises: are children logically deleted as well? You cannot answer that simply by reading `@SQLDelete` on the parent.

### 14.1. `CascadeType.REMOVE`

Upon `em.remove(parent)`, Hibernate may cascade `REMOVE` to child entities depending on mapping. If the child lacks a soft-delete mechanism, children can be physically DELETED even though the parent was only soft-deleted.

If the business requires retaining all child records, verify cascade rules and soft-delete mappings on children. Never enable `CascadeType.REMOVE` across every relation assuming "cascading will only flip the deleted flag".

### 14.2. `orphanRemoval`

`orphanRemoval = true` causes Hibernate to remove a child entity when removed from the collection. If the child has a custom `@SQLDelete`, the entity delete path may invoke custom SQL; still, inspect actual SQL, join-table actions, and collection semantics.

The operation:

```java
order.getLines().remove(line);
```

differs in domain meaning from "soft-delete the whole Order". You might want an orphaned child physically deleted, or preserved for audit. Define the rule explicitly rather than expecting one annotation to handle everything.

### 14.3. DB `ON DELETE CASCADE` Does Not Run on Flag UPDATEs

`ON DELETE CASCADE` triggers only when a parent row is **physically DELETED**. Soft-deleting via:

```sql
UPDATE orders SET deleted = true WHERE id = ?;
```

does not trigger `ON DELETE CASCADE` because **no physical DELETE occurred**.

If business logic demands "soft-deleting the parent hides children too", enforce it via application policy, child flags, query filters on parent status, or dedicated DB triggers—never rely on database cascade DELETE.

### 14.4. To-One References to Hidden Rows

Suppose OrderLine holds an FK to Product#101 and Product#101 is deleted. If Product has a hiding restriction, loading `line.getProduct()` can encounter a missing target per the mapping.

Depending on Hibernate version, mapping, and fetch style, this can surface as null, an uninitializable proxy, or an exception. For mandatory relations, this is a domain design problem: historical order lines still need the sold product's name even after the catalog item is hidden.

The standard solution is storing a snapshot (SKU, name, price at order time) in OrderLine or using a dedicated historical read model rather than relying on loading soft-deleted Products.

## 15. Does Bulk HQL/JPQL DELETE Necessarily Go Through `@SQLDelete`?

No. This is a very common trap.

### 15.1. Entity Remove vs Bulk Delete

Entity lifecycle path:

```java
CustomerAccount account = em.find(CustomerAccount.class, id);
em.remove(account);
```

Hibernate holds the entity instance and handles removal via the persistence context. `@SQLDelete` is designed for this path.

Bulk HQL mutation:

```java
int count = em.createQuery(
        "delete from CustomerAccount a where a.id in :ids"
    )
    .setParameter("ids", ids)
    .executeUpdate();
```

is a **direct bulk mutation** at the database. It does not load each CustomerAccount and call `em.remove`. Therefore, **never assume custom `@SQLDelete` runs per row**. The SQL can be a physical DELETE or be translated by other mapping mechanisms depending on version. You must verify generated SQL and bulk delete semantics in your actual stack.

### 15.2. Spring Data JPA Batch Delete Variants

Similarly named methods:

```java
repository.delete(entity);
repository.deleteById(id);
repository.deleteAllInBatch();
repository.deleteAllByIdInBatch(ids);
```

do not necessarily follow the same execution path:

- Delete methods invoking `EntityManager.remove` on managed entities go through the entity lifecycle described above.
- Spring Data JPA batch/bulk delete methods can generate bulk JPQL DML, bypassing per-entity lifecycles and cascades.
- `@Modifying @Query("delete from ...")` is explicitly a bulk delete.
- Delete semantics can vary across Spring Data versions and custom repository overrides.

In systems that must uphold soft-delete policy, **ban or audit unintentional bulk delete paths** instead of trusting method names containing `delete`.

### 15.3. Hibernate `@SoftDelete` and HQL Mutations

Hibernate 6.4+ integrates soft-delete semantics more deeply than legacy mappings, yet exact behavior across different bulk HQL mutation forms must still be verified on your specific version; never treat one `delete from Entity` example as proof every ORM/native write path is safe.

An integration test must assert:

1. Whether the row remains in the main table.
2. Whether the deleted flag flipped properly.
3. Whether L2/query caches stay consistent.
4. Whether child records and FKs were unexpectedly affected.
5. Whether audit/history recorded the business event properly.

### 15.4. Manual HQL Flag UPDATEs Also Require Caution

A bulk HQL UPDATE:

```hql
update CustomerAccount a
set a.deleted = true
where a.id in :ids
```

can behave differently from `remove` depending on mapping, and bypasses dirty checking and per-entity callbacks. If the entity uses `@SQLRestriction` or internal `@SoftDelete`, update restrictions or indicator mappings may behave unexpectedly.

Never write bulk queries from generic examples without verifying SQL and cache semantics; in particular, never update an internal `@SoftDelete` indicator via HQL when the Java field is not mapped as a property.

## 16. Native SQL, JDBC, and External Writers

`@SQLDelete` is a Hibernate annotation. Operations like:

```java
jdbcTemplate.update(
    "delete from customer_accounts where id = ?",
    accountId
);
```

or:

```sql
DELETE FROM customer_accounts WHERE id = 101;
```

executed by DBAs, ETLs, stored procedures, or other apps **do not pass through `@SQLDelete`**.

Likewise, Hibernate native SQL:

```java
em.createNativeQuery(
        "DELETE FROM customer_accounts WHERE id = :id"
    )
    .setParameter("id", id)
    .executeUpdate();
```

executes the SQL you wrote; it is not rewritten into the entity's custom `@SQLDelete`.

### 16.1. System-Wide Soft-Delete Policies Require Unified Write Paths

When multiple services write to the same table, consider:

- Database privileges: withhold `DELETE` from application users not authorized to hard-delete.
- Allow writes only through authorized APIs/services.
- Database triggers or stored procedures if preserving tombstones must be enforced.
- Dedicated privileged retention/purge jobs.
- Monitoring to detect unexpected physical deletes.
- CDC/replication when downstream systems need deletion state.

Annotations in one microservice cannot compel other applications to comply.

### 16.2. Native SELECTs Also Bypass Read Restrictions

```java
em.createNativeQuery(
    "select id, email, deleted from customer_accounts"
);
```

does not automatically gain `WHERE deleted = false` just because the entity carries `@SQLRestriction`, especially when results are not routed through entity query generation. Add explicit conditions or use dedicated DB views/policies.

For reporting/ETL SQL, explicitly document "active-only" vs "include deleted" in the query contract.

## 17. Restoring Soft-Deleted Records

The ability to **undelete/restore** is often a distinct business requirement alongside soft delete. Restoration preconditions may include:

- Admin permission.
- Record has not passed the purge window.
- No other active row occupies the unique email/SKU.
- Owner/tenant still exists.
- Child records remain in valid states.
- No business workflow violations.

### 17.1. Why Can You Not Simply Call `em.find` and Set False Under a Restriction?

With:

```java
@SQLRestriction("deleted = false")
```

deleted records are excluded from normal ORM loads. `em.find(CustomerAccount.class, id)` can return null even though the row exists in the DB. Thus:

```java
CustomerAccount a = em.find(CustomerAccount.class, id);
a.setDeleted(false);
```

is not a reliable restore path on mappings that hide tombstones.

### 17.2. Restoring in a Dedicated Admin Service

You can run native SQL inside a transaction:

```java
@Transactional
public boolean restore(Long id) {
    int affected = em.createNativeQuery(
            """
            UPDATE customer_accounts
            SET deleted = false
            WHERE id = :id AND deleted = true
            """
        )
        .setParameter("id", id)
        .executeUpdate();

    em.clear(); // Drop stale managed state in current context.
    return affected == 1;
}
```

This only shows the **SQL mechanism**, without authorization, constraints, or full cache consistency. When using JDBC or native SQL, address Hibernate L2/query cache synchronization/eviction and transaction timing; `em.clear()` **only clears L1**, leaving L2 stale if enabled.

### 17.3. Restoring Versioned Entities

If the row has a `version`, restoration needs a race guard and may increment version:

```sql
UPDATE customer_accounts
SET deleted = false, version = version + 1
WHERE id = :id
  AND deleted = true
  AND version = :expected_version;
```

`:expected_version` must come from an authenticated admin workflow source; never trust a client claiming restore rights just by guessing a version. Check affected row counts and surface conflicts properly.

### 17.4. `@SoftDelete` Does Not Automatically Provide a Restore API

`@SoftDelete` mappings instruct Hibernate to hide deleted entities; therefore restoration may need a read/write path separate from the normal entity mapping. In domains with frequent restores, **business status managed via entity UPDATEs** is sometimes easier to control than a hidden soft-delete mapping.

### 17.5. Restoring Children/Parents Is Not Simply Flipping One Flag

If an Order was soft-deleted and its OrderLines were marked deleted too, should restoring the Order restore every line? If a line was deleted independently before the parent was deleted, restoring it accidentally would be wrong.

Distinguish between:

- Lines deleted via parent cascade soft delete.
- Lines deleted earlier by a user.
- Lines already permanently purged.
- Referenced data that disappeared.
- Business status changes occurring after deletion.

A schema with only `deleted BOOLEAN` lacks enough context to decide automatically. You may need a deletion group ID, snapshots, or events to restore accurately.

## 18. Hard Delete/Purge After Retention

Soft delete is often temporary or for mid-term retention; the database still retains rows and indexes. Once retention allows, permanent purging may be required.

### 18.1. Purging Differs from `remove` on a Soft-Deleted Entity

If the Hibernate mapping has `@SQLDelete`, calling:

```java
em.remove(account);
```

will not physically delete it, because the ORM runs the custom UPDATE instead of DELETE. And with `@SQLRestriction`, deleted rows cannot even be loaded via normal entity loads to invoke remove a second time.

Purging should be a **separate authorized service/job** using explicit SQL/DB APIs aware of foreign keys, retention rules, and legal holds.

### 18.2. Guarded Purge SQL Example

```sql
DELETE FROM customer_accounts
WHERE deleted = true
  AND deleted_at < :cutoff
  AND legal_hold = false;
```

This is illustrative SQL; the schema must actually have `deleted_at` and `legal_hold`. On large tables, purge in batches/partitions with monitoring to avoid massive DELETEs holding locks and spiking WAL/redo.

### 18.3. Do Not Use Soft Delete as a Default Compliance Solution

Sensitive data deleted "in the UI" still sits in the DB, backups, audit tables, and replicas. Address retention, right-to-erasure, anonymization, and access controls under applicable regulations. `@SQLDelete` does not erase PII from your systems.

## 19. Unique Constraints: Soft-Deleted, Yet Email Cannot Be Recreated?

Suppose the schema has:

```sql
ALTER TABLE customer_accounts
ADD CONSTRAINT uq_customer_email UNIQUE (email);
```

Account `an@example.test` is soft-deleted; the row stays in the table, preventing anyone from registering a new account with the same email.

### 19.1. Redefine Business Uniqueness

There are two distinct policies:

1. **Email permanently unique**, including deleted accounts. Keeping `UNIQUE(email)` may be intentional.
2. **Email unique only among active accounts**. Requires an index/constraint scoped strictly to active rows.

Choose based on business policy rather than changing constraints automatically just because soft delete is used.

### 19.2. Partial Unique Index on PostgreSQL

If uniqueness applies only to active rows:

```sql
CREATE UNIQUE INDEX uq_customer_email_active
ON customer_accounts (lower(email))
WHERE deleted = false;
```

This is **PostgreSQL-specific**. Align email normalization (lowercasing, trimming, collation) with business rules and queries. On other databases, use supported filtered indexes, generated columns, or equivalent constructs.

Never assume `UNIQUE(email, deleted)` is a drop-in replacement: it permits at most **one** deleted row per email, whereas history may accumulate multiple deleted accounts.

### 19.3. Restoration Can Violate the Unique Index

When account A is deleted, a new account B is created with the same email, and an admin restores A: setting `deleted = false` on A violates the active-only unique index.

Restoration needs a conflict-resolution workflow—changing email, merging accounts, or rejecting the restore. This is a business requirement, not a Hibernate bug.

### 19.4. Foreign Keys Still See Soft-Deleted Rows

Database FKs remain valid because rows are not DELETED. That preserves order history, yet creates a mismatch between **physical existence** and **ORM loadability** when restrictions hide targets. Design historical read models accordingly.

## 20. L1, L2, and Query Caches Under Soft Delete

### 20.1. L1 Cache

Once an entity is loaded in an `EntityManager`, the persistence context holds the managed instance. After another Session soft-deletes and commits, the entity in the old L1 **does not automatically disappear** just because the database flag changed or L2 was invalidated.

`em.clear()`/`em.refresh()`/opening a new context have different semantics. `refresh` may fail or misbehave if the entity was soft-deleted and excluded by restrictions.

### 20.2. L2 Cache and Query Cache

A Hibernate-managed JPA `remove` normally triggers cache eviction/updates matching the entity lifecycle. When custom `@SQLDelete` executes an UPDATE underneath, ensure the cache provider stops serving the entity as active.

On manual write paths:

```java
jdbcTemplate.update(
    "UPDATE customer_accounts SET deleted = true WHERE id = ?",
    id
);
```

Hibernate does not know about the mutation. L2 entity regions or query result caches can go stale. Implement transaction-aware invalidation and test with a fresh Session.

### 20.3. Hibernate Query Cache Is Not a Business Search Index

A cached query result for "active accounts" needs invalidation when a row flips from active to deleted. However, Elasticsearch, Redis app caches, CDNs, API response caches, and external read models **are not updated automatically by Hibernate**.

If soft deletion must remove an account from search within seconds, build dedicated event/CDC/invalidation integration and define freshness SLAs.

### 20.4. Never Use Caching to Mask Missing Restrictions

If an active-only query only seemed to omit deleted rows because of L2 cache state, a cache miss later will expose deleted rows. Filtering must be explicitly modeled rather than relying on lucky cache state.

## 21. Auditing and `@SQLDelete`: Soft Delete Is Not History

If you must know **who deleted, when, and why**, `deleted = true` alone is not enough. You can add:

```sql
deleted_at TIMESTAMP NULL,
deleted_by VARCHAR(100) NULL,
delete_reason VARCHAR(500) NULL
```

Yet capturing and writing that metadata must be designed explicitly.

### 21.1. Does Envers See an Entity Remove or a Managed Update?

Hibernate Envers (`@Audited`) listens to entity events. If you call `em.remove(entity)` and `@SQLDelete` turns the SQL into an UPDATE, Envers can treat the operation as an **entity removal** under the event lifecycle rather than a business `MOD` flipping a flag from false to true.

If you use a service-managed flag update on a managed entity, Envers normally records an entity modification. Thus history representation can differ even when the final DB row looks identical.

**Never infer REVTYPE/SQL behavior by guessing**; write integration tests on your actual mapping and version.

### 21.2. Bulk/Native SQL Bypasses Per-Entity Auditing

Bulk HQL `DELETE FROM Entity` or raw SQL UPDATEs do not automatically emit full Envers audit revisions like updating individual managed entities. If auditing is mandatory, design every write path accordingly.

### 21.3. `@PreRemove` Does Not Automatically Populate Extra Columns

You might attempt:

```java
@PreRemove
void markDeleted() {
    deletedAt = Instant.now();
}
```

However, `PRE_REMOVE` fires during the removal lifecycle; if custom SQL only says `SET deleted = true`, Hibernate **does not automatically append** `deleted_at` to that SQL. Mutating a Java field in the callback does not guarantee it persists as expected.

To populate `deleted_at` accurately, use explicit SQL, DB functions, or a domain service UPDATE as designed. Verify DB values after commit rather than just asserting the Java object.

## 22. Multi-Tenancy, Access Control, and Custom SQL Correctness

If the table includes a tenant ID:

```sql
CREATE TABLE customer_accounts (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    email VARCHAR(255) NOT NULL,
    deleted BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (tenant_id, id)
);
```

every query and mutation must respect tenant isolation.

### 22.1. Custom SQL Must Match the Identifier Mapping

If the PK is composite `(tenant_id, id)`, custom `@SQLDelete` usually needs placeholders for all identifier columns in the exact order Hibernate expects. Never blindly write:

```java
@SQLDelete(
    sql = "UPDATE customer_accounts SET deleted = true WHERE id = ?"
)
```

when the entity ID includes `tenant_id` or partition keys. Doing so can update the wrong rows or mismatch expected affected counts.

### 22.2. Security Is Not Just a Predicate in `@SQLRestriction`

`@SQLRestriction("deleted = false")` does not stop tenant A from viewing tenant B. You need row-level security, proper Hibernate multi-tenancy/filters, repository predicates, and authorization.

Likewise, never allow clients to pass arbitrary SQL sort/filter parameters to "include deleted"; admin APIs require explicit authorization.

### 22.3. Tenant-Aware Native Admin Operations

Restore/purge SQL should include tenant constraints right in the WHERE clause:

```sql
UPDATE customer_accounts
SET deleted = false
WHERE tenant_id = :tenantId
  AND id = :id
  AND deleted = true;
```

This expresses a business guard in SQL, while the application must still obtain `tenantId` from a trusted security context and check affected row counts. If the database uses RLS, configure DB roles/sessions properly.

### 22.4. `@SQLDelete` with RowCount Verification

Custom SQL guarded by `AND deleted=false` affects 0 rows when deleting an already-tombstoned row or one modified/deleted concurrently. Without checking affected row counts, callers may assume deletion succeeded. Consider `verify = Expectation.RowCount.class` in Hibernate 6.5+ where appropriate.

## 23. Transaction Timing and Concurrency

### 23.1. `remove` Does Not Always Run SQL Immediately

```java
@Transactional
public void delete(Long id) {
    CustomerAccount a = em.find(CustomerAccount.class, id);
    em.remove(a);

    // Hibernate may execute the custom UPDATE at flush/commit.
}
```

`remove` changes entity state in the persistence context. Custom SQL can be sent at flush time via the action queue depending on generators, mappings, and flush mode.

### 23.2. Flush Is Not Commit

```java
em.remove(a);
em.flush();
```

SQL may have executed inside the transaction, yet if the transaction rolls back, the DB row reverts per transactional database semantics. Never treat "called flush" as a committed deletion event.

### 23.3. Two Concurrent Deletes

Two concurrent requests soft-deleting the same row:

- With `SET deleted=true WHERE id=?`, both may overwrite the same state without detecting any conflict.
- With `AND deleted=false` and RowCount verification, the second request may fail as stale/missing.
- With `@Version` in WHERE, one transaction may receive an optimistic locking failure.
- If business rules want idempotent DELETE, a "second delete" may be considered API-level success even if the DB row is already deleted; status codes are a service-layer decision.

Do not assume `Expectation.RowCount` is always mandatory; it fits when stale/duplicate calls should fail, whereas idempotent APIs handle 0 affected rows differently.

### 23.4. Concurrent Restore and Create with the Same Email

With a partial unique index, database uniqueness is the final line of defense preventing two active accounts with the same email. Even if the app checked "email available", another transaction can insert a new record before restore commits. Handle unique constraint violations, rollbacks, and retry/conflict responses properly.

### 23.5. Deletion During an In-Flight Background Job

A worker may have loaded an account before it was soft-deleted. If it keeps a long-lived managed instance or cached data, the job could keep processing an inactive account. Enforce boundaries, version/token/active checks, and side-effect policies rather than merely hiding the row in APIs.

## 24. Migrating from Physical Delete to Soft Delete in Production

This is a schema and behavioral migration, not swapping one annotation and deploying.

### 24.1. Phase 1: Inventory

Identify:

- Entities needing soft delete.
- All `remove`/Spring Data repository delete calls.
- Bulk DML, native SQL, JDBC jobs, ETLs, and external writers.
- Cascades and `orphanRemoval`.
- FK/unique constraints, indexes, queries, admin/search/caches.
- Retention/compliance and rollback requirements.

### 24.2. Phase 2: Schema Expansion

PostgreSQL example:

```sql
ALTER TABLE customer_accounts
ADD COLUMN deleted BOOLEAN NOT NULL DEFAULT FALSE;
```

On very large tables and across database versions, DDL can trigger locking or table rewrites. You may need a staged nullable column + backfill + `NOT NULL` constraint validation rather than a single statement; tailor to your actual DB/dialect.

If using `@SQLDelete` with `deleted_at`, add the required columns and indexes. If using `@SoftDelete`, ensure the indicator column type/default/values match the strategy.

### 24.3. Phase 3: Roll Out Write/Read Policies

Pick one approach:

**A — Modern Hibernate 6.4+:** built-in `@SoftDelete`.

**B — Legacy Hibernate:** `@SQLDelete` + version-compatible `@SQLRestriction`/`@Where` or filter, plus dedicated read/admin paths.

**C — Business status:** service-managed updates to `deleted`/`deletedAt` + explicit repository query policies.

Never mix and match all annotations without understanding precedence and mapping ownership.

### 24.4. Phase 4: Legacy Data and Read Paths

If existing rows default to active, backfill `deleted=false`. Add indexes supporting active-only queries. Verify null semantics and unique constraints. Ensure all HQL/named/native queries, reports, and search indexes respect the new policy.

### 24.5. Phase 5: Mixed-Version Deployment

If older nodes still issue physical DELETEs during a rolling deployment, some requests can physically erase rows while newer nodes soft-delete. If zero data loss is required, block old delete paths first or enforce DB-level protection/cutover.

Code rollbacks can also leave older versions unaware of the new indicator. Never treat an additive schema change as proof older writers are safe.

### 24.6. Phase 6: Verification and Monitoring

Measure:

- Rows physically DELETED after cutover.
- Rows with `deleted=true`.
- Active-only API query counts.
- Delete success/failure/stale row counts.
- Soft-deleted child/parent consistency.
- Restore conflicts and purge job behavior.
- Cache/search freshness.
- Query latency and index selectivity.

## 25. Direct Experiment with Both Mappings

### 25.1. Initial Schema

```sql
CREATE TABLE notes (
    id BIGINT PRIMARY KEY,
    title VARCHAR(100) NOT NULL,
    deleted BOOLEAN NOT NULL DEFAULT FALSE
);

INSERT INTO notes (id, title, deleted)
VALUES
  (1, 'Note A', FALSE),
  (2, 'Note B', FALSE);
```

### 25.2. Legacy-Style Mapping

```java
@Entity
@Table(name = "notes")
@SQLDelete(
    sql = "UPDATE notes SET deleted = true WHERE id = ?",
    verify = Expectation.RowCount.class
)
@SQLRestriction("deleted = false")
public class Note {

    @Id
    private Long id;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false)
    private boolean deleted = false;

    protected Note() {}

    public Long getId() { return id; }
    public String getTitle() { return title; }
}
```

Imports:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.SQLDelete;
import org.hibernate.annotations.SQLRestriction;
import org.hibernate.jdbc.Expectation;
```

On Hibernate 6.5+, the `verify` example matches the annotation API. On older versions, consult the matching API.

### 25.3. Observation Steps

Inside a transaction:

```java
Note note = em.find(Note.class, 1L);
em.remove(note);
em.flush();
```

Semantically expected SQL:

```sql
UPDATE notes SET deleted = true WHERE id = ?;
```

After commit, query the database directly:

```sql
SELECT id, title, deleted FROM notes ORDER BY id;
```

Result:

| id | title | deleted |
|---:|---|---|
| 1 | Note A | true |
| 2 | Note B | false |

However:

```java
List<Note> notes = em.createQuery(
        "from Note n order by n.id",
        Note.class
    )
    .getResultList();
```

in a fresh EntityManager returns only Note#2 because the SQL restriction excludes Note#1.

### 25.4. Try Removing `@SQLRestriction`

If you remove `@SQLRestriction` from the mapping while keeping custom SQL and re-run:

- `remove` still updates `deleted=true`.
- `from Note` can return both rows 1 and 2.
- This proves **`@SQLDelete` only alters the delete statement; it does not hide records automatically**.

### 25.5. Try Keeping Only `@SQLRestriction`

With the restriction but **no `@SQLDelete`**, `em.remove(note)` typically emits a physical DELETE. Queries see only active rows, yet row 1 is gone from the database.

This proves **read restrictions do not create soft-delete write behavior either**.

### 25.6. Try `@SoftDelete` Replacing Both Annotations

On Hibernate 6.4+, you can use the newer mapping:

```java
@Entity
@Table(name = "notes")
@SoftDelete(
    strategy = SoftDeleteType.DELETED,
    columnName = "deleted"
)
public class Note {
    @Id
    private Long id;
    private String title;
}
```

Do not declare `@SQLDelete`/`@SQLRestriction` alongside it on this entity just to repeat the behavior. Test `remove` and active-only HQL/`find`, inspecting the actual SQL and semantics of your version.

## 26. Integration Testing in Spring Boot

An integration test should run against a database matching the production dialect with real committed transactions. The goal is not just asserting "repository cannot find entity" but confirming the row **still physically exists**.

### 26.1. Using `TransactionTemplate` to Separate Transactions

```java
@SpringBootTest
class NoteSoftDeleteIT {

    @Autowired
    private TransactionTemplate tx;

    @PersistenceContext
    private EntityManager em;

    @Test
    void removeMarksRowDeletedButKeepsItInDatabase() {

        tx.executeWithoutResult(status -> {
            Note note = em.find(Note.class, 1L);
            assertThat(note).isNotNull();

            em.remove(note);
        });

        tx.executeWithoutResult(status -> {
            Note visible = em.find(Note.class, 1L);
            assertThat(visible).isNull();
        });

        Object raw = tx.execute(status ->
            em.createNativeQuery(
                "SELECT deleted FROM notes WHERE id = 1"
            ).getSingleResult()
        );

        // JDBC type may be Boolean, numeric, or another representation
        // depending on database; convert per matching dialect.
        assertThat(raw).isNotNull();
    }
}
```

This example assumes fixture Note#1 already exists, mappings are configured, and AssertJ/JUnit imports are present. **Do not** place an outer `@Transactional` on the test method when testing **post-commit** state, because the test framework rolls it back at the end of the test.

To verify the physical row remains, add a native count query:

```java
Number count = (Number) em.createNativeQuery(
        "SELECT COUNT(*) FROM notes WHERE id = 1"
    ).getSingleResult();

assertThat(count.longValue()).isEqualTo(1L);
```

Checking `deleted` should assert the dialect's exact representation (`BOOLEAN` vs `0/1`/`CHAR`). Do not hard-code `(Boolean) raw` casts without verifying the test database's return type.

### 26.2. Essential Test Cases

| Scenario | What to verify |
|---|---|
| `persist` new entity | Indicator defaults to active |
| `remove` entity | Row remains physically, indicator flips |
| HQL list query | Deleted rows absent when filter policy requires |
| `em.find` with deleted ID | Does not return entity as active per mapping |
| Native SELECT | Does not auto-apply ORM restriction |
| HQL bulk delete | Does not silently violate soft-delete policy |
| Spring Data `deleteAllInBatch` | Whether it bypasses lifecycle |
| To-one association to deleted target | Clear semantics, no unexpected detail-page crash |
| To-many collection | Only valid members appear |
| Unique key reuse | Constraint enforces active-only uniqueness if business wants it |
| Restore | Authorized, version-guarded, handles unique conflict |
| Concurrent delete | Row count/version/idempotency policy |
| Transaction rollback | DB and audit do not commit failed deletion state |
| L2/query cache | Fresh Session does not read stale state |
| External JDBC delete/update | Monitoring/invalidation/protection works |
| Multi-tenant | Tenant A cannot affect Tenant B rows |

### 26.3. Inspect Real SQL, Not Just Return Values

`repository.findById(id).isEmpty()` is not enough to prove soft delete: physical DELETE gives the same return value. Inspect raw SQL tables after commit, check emitted DML, and assert the policy directly.

You can enable:

```properties
spring.jpa.show-sql=true
spring.jpa.properties.hibernate.format_sql=true
logging.level.org.hibernate.SQL=DEBUG
```

Never enable sensitive bind-parameter logging unconditionally in production.

## 27. Soft Delete Performance

### 27.1. Accumulating Tombstones

Physical DELETE shrinks row counts; soft delete retains deleted rows. Over years, tombstones can outnumber active rows, impacting:

- Table and index sizes.
- Query execution plans and statistics.
- Backup/restore/replication costs.
- Scans/sorts across numerous deleted rows.
- Vacuum/maintenance and partitioning strategies.
- Unique indexes and storage retention.

`@SQLDelete` does not eliminate these impacts. It only changes the mutation form.

### 27.2. Indexes for Active-Only Queries

If the application regularly runs:

```sql
SELECT *
FROM customer_accounts
WHERE deleted = false
  AND email = ?;
```

consider pattern-matched indexes such as a PostgreSQL active-only partial index or dialect-compatible composite index. Index choice depends on active/deleted ratio, selectivity, and write volume.

### 27.3. UPDATEs Are Not Free

Soft delete is an UPDATE; it still writes WAL/redo, updates indexes (if indexed columns change), acquires row locks, and can generate MVCC bloat. Never assume soft delete is cheaper than physical DELETE in all cases.

### 27.4. Query Filters Also Have Costs

Adding `deleted = false` can help the optimizer filter rows early when indexed well, yet can complicate composite predicates, joins, and query plans. Measure p95 latency, plans, and row counts rather than judging by SQL line count.

### 27.5. Retention May Require Partitioning/Archival

If soft-deleted rows must stay for 90 days before purging, a batched job may fit. If auditing/retention spans years, consider archive tables/storage separating active data from historical data—which is a broader data architecture concern beyond `@SQLDelete`.

## 28. Common Pitfalls and Solutions

| Symptom | Typical cause | Solution |
|---|---|---|
| Added `@SQLDelete` yet list API still shows deleted | Missing read restriction/query policy | Add `@SQLRestriction`/`@SoftDelete` or intentional WHERE |
| `remove` still physically deletes | Misplaced annotation, bulk/native path, or other mapping | Check ORM lifecycle and actual SQL |
| `@SQLRestriction` present yet row vanished from DB | Read filtering only, physical DELETE still used | Implement proper write semantics |
| Admin cannot view deleted rows | Static restriction cannot be disabled | Separate authorized read path |
| Restore `em.find` returns null | ORM filter hides tombstones | Dedicated admin-native/status path |
| Second delete throws stale exception | `deleted=false` guard + RowCount | Define idempotent vs conflict semantics |
| `@Version` no longer guards custom delete | SQL lacks version predicate/verification | Add proper placeholders/row-count checks |
| INSERT fails due to NULL `deleted` | Non-null column lacks default/mapping | Consistent backfill and defaults |
| Cannot recreate email | Unique index still covers deleted rows | Define active-only uniqueness if desired |
| Restore fails unique check | Active row already uses the email | Business conflict resolution workflow |
| Children physically deleted when parent soft-deleted | Child cascade differs from parent mapping | Review REMOVE/`orphanRemoval`/child policy |
| Order detail fails when Product deleted | Filter hides target FK still present | Snapshot or historical read model |
| `@Filter` works inconsistently | Session filter not enabled in right scope | Centralize policy; test direct loads |
| Native reports contain tombstones | ORM restriction skips native SQL | Write explicit WHERE or DB view/policy |
| Spring Data `deleteAllInBatch` hard-deletes | Bulk DML bypasses custom remove path | Ban/swap API; integration test |
| Search index still shows deleted account | External caches/search out of sync | CDC/event-driven invalidation |
| Restore does not show new state | L1/L2/query cache stale | Clear/evict/sync caches |
| Envers logs DEL while DB updates flag | ORM lifecycle is still removal | Check audit semantics; use domain UPDATE for MOD |
| Old nodes keep physically deleting | Rolling deploy still has old writers | Protected cutover/migration plan |
| Hibernate fails boot on missing annotation | ORM version lacks `@SQLRestriction`/`@SoftDelete` | Verify version and imports |
| Custom SQL bind parameter error | Count/order of `?` mismatches mapping | Check Javadoc and test SQL for ID/version/secondary table |

## 29. Choosing the Right Solution for Your Needs

### Case A — Modern Hibernate, Simple Boolean Soft Delete

**Prefer `@SoftDelete`** on the entity when running Hibernate 6.4+ and the mapping fits. It is the built-in soft-delete abstraction, avoiding manual SQL + filter wiring.

### Case B — Legacy Hibernate 5/6.2, Wanting to Keep `delete()` API

Use `@SQLDelete` and a version-compatible read restriction, plus tests for cascades, restores, bulk deletes, and caches. When upgrading Hibernate, evaluate migrating to `@SoftDelete`.

### Case C — Rich Lifecycle States, `deletedBy`, `deletedAt`, Frequent Restores

Consider a status field updated via **domain service UPDATE** rather than repurposing `remove`. Keep physical purge as a separate operation. Use explicit repository predicates/views/filters to prevent leaking deleted rows.

### Case D — Multiple Writers Outside Hibernate

ORM annotations alone are insufficient. Consider DB-level policies/triggers/CDC, a unified write API, or refactoring writers to obey one lifecycle.

### Case E — Full, Immutable Compliance History Needed

Soft delete does not replace an audit trail. Pair with Envers or a dedicated history solution plus retention/permission/immutability controls. Do not store unnecessary secrets in tombstones or audit records.

### Case F — Complex Parent-Child Associations

Design per aggregate: does deleting a parent hide children or do children live independently? Should historical references use snapshots or entities? Never rely on one annotation across the whole graph.

## 30. Practice Exercises

**Exercise 1 — Conceptual distinction.** Explain why `@SQLDelete(sql="DELETE ...")` is not soft delete and why `@SQLRestriction` does not turn DELETE into UPDATE.

**Exercise 2 — Legacy mapping.** Create entity `Note` with `@SQLDelete UPDATE deleted=true`, call `remove`, then `SELECT` the raw table to verify the row remains.

**Exercise 3 — Missing restriction.** Remove `@SQLRestriction` and run an HQL list query. Observe deleted rows reappearing.

**Exercise 4 — Missing SQLDelete.** Keep the restriction but remove custom SQL. Run `remove` and observe physical deletion.

**Exercise 5 — Built-in SoftDelete.** Use Hibernate 6.4+ and `@SoftDelete(strategy=DELETED)`; compare SQL/mappings with the legacy approach.

**Exercise 6 — `ACTIVE` strategy.** Use an `active` column, set `SoftDeleteType.ACTIVE`, and verify true/false semantics.

**Exercise 7 — `@Version`.** Add optimistic locking, custom SQL with `WHERE id=? AND version=?`, and verify RowCount on concurrent deletes.

**Exercise 8 — `@Filter`.** Toggle a Session filter, test list queries and load-by-id. Explain why Session scope must be tightly controlled.

**Exercise 9 — Restore.** Build an admin SQL restore service with authorization and concurrency guards; test restoring twice.

**Exercise 10 — Unique email.** Create an active-only partial unique index (on PostgreSQL), verify recreating an account after soft delete and hitting a conflict when restoring the old account.

**Exercise 11 — Cascade.** Parent Order has child OrderLine. Compare behavior when the child also has a soft-delete mapping vs when it does not.

**Exercise 12 — Historical FK.** OrderLine references a soft-deleted Product; design a DTO displaying the historical product name without loading the hidden Product.

**Exercise 13 — Bulk JPQL.** Compare `em.remove(entity)` with `delete from Entity` and Spring Data `deleteAllInBatch`. Inspect raw SQL and row counts.

**Exercise 14 — Native SQL.** Run a `JdbcTemplate` physical DELETE in a test environment to prove Hibernate annotations do not intercept it.

**Exercise 15 — Caching.** Warm L2/query caches, then soft-delete via ORM and via raw JDBC. Check a fresh Session, query results, and invalidation.

**Exercise 16 — Auditing.** Integrate Envers; inspect how a `REMOVE` event + custom UPDATE is recorded in history compared to a service-managed UPDATE.

**Exercise 17 — Migration.** Add a deleted column to a large table, backfill, prepare indexes/constraints, roll out across old/new nodes, and write a rollback plan.

**Exercise 18 — Retention.** Design a purge job deleting only aged deleted rows while respecting legal holds and FKs.

## 31. Self-Check Questions

**1. What is soft delete?**

A policy keeping rows in the database while marking them inactive so the system treats them as deleted in business logic.

**2. What does `@SQLDelete` do?**

Replaces the SQL statement emitted when Hibernate deletes an entity/collection row through the ORM lifecycle with developer-supplied SQL.

**3. Is adding `@SQLDelete` alone enough for soft delete?**

No. It does not filter reads, build restore workflows, or handle unique constraints, cascades, or bulk/native writes.

**4. What does `@SQLRestriction` do?**

Applies a static SQL predicate to Hibernate-generated SQL for applicable entity/collection mappings. It cannot be disabled or parameterized at runtime.

**5. Is `@Where` still the primary choice in Hibernate 6.6?**

No. `@Where` was deprecated in Hibernate 6.3; use `@SQLRestriction` or `@SoftDelete` where appropriate.

**6. Which annotation did Hibernate 6.4 introduce for soft delete?**

`@SoftDelete`.

**7. How do `DELETED` and `ACTIVE` differ?**

`DELETED`: true means deleted. `ACTIVE`: true means active.

**8. Does `EntityManager.remove` with a custom `@SQLDelete` UPDATE still mark the entity removed in L1?**

Yes, per the ORM lifecycle; custom SQL does not keep an entity managed as active after remove.

**9. Does `@SQLDelete` automatically apply to bulk HQL `delete from Entity`?**

Never assume so; bulk mutations do not call `remove` per entity. Inspect generated SQL and design write policies explicitly.

**10. What must an admin do to restore a row hidden by `@SQLRestriction`?**

Use an authorized admin write/read path that does not depend on normal entity loads blocked by the restriction, such as guarded native SQL.

**11. Why can unique emails be blocked after soft delete?**

The old row stays present, so `UNIQUE(email)` still enforces uniqueness. Pick an active-only uniqueness policy and matching index.

**12. Does soft-deleting a parent trigger DB `ON DELETE CASCADE`?**

No, because the DB never receives a physical DELETE on the parent.

**13. Must `@Version` be handled in custom delete SQL?**

Yes. SQL placeholders and version predicates must match the mapping; verify affected row counts/optimistic conflicts.

**14. Does `em.clear()` fix all stale caches?**

No. It clears L1; L2/query caches and external caches still need separate handling.

**15. Does soft delete automatically record history, actor, and deletion reason?**

No. Those require dedicated metadata, Envers, or business auditing.

## 32. Key Takeaways

- **Soft delete** is a policy keeping rows marked deleted; **`@SQLDelete` only customizes Hibernate's DELETE SQL**.
- `@SQLDelete` can execute `UPDATE ... SET deleted=true` yet **does not automatically make SELECT queries hide tombstones**.
- In legacy mappings, `@SQLDelete` is typically paired with `@SQLRestriction` or an appropriate filter. `@Where` is a deprecated legacy annotation.
- Hibernate 6.4+ provides `@SoftDelete` for ORM-level soft delete, usually better suited than manual combinations for Boolean-indicator use cases.
- `@SQLRestriction` is a static, non-toggleable SQL predicate; `@Filter` is dynamic per Session but easy to leak if forgotten or untested on all load paths.
- `@SQLDelete` must have exact `?` placeholders matching Hibernate's mapping; with `@Version`, IDs typically precede version. Use `verify = Expectation.RowCount.class` when stale/zero-row detection is required.
- `EntityManager.remove` differs from HQL bulk DELETE, native SQL, and JDBC; paths outside the ORM entity lifecycle do not automatically invoke custom delete statements.
- Restoration and hard purge are separate use cases needing proper transactions, authorization, constraints, and cache invalidation.
- Soft-deleted rows still participate in UNIQUE/FK constraints and consume storage/index space; design active-only uniqueness and retention upfront.
- Soft-deleting a parent never triggers DB `ON DELETE CASCADE`; Hibernate cascades/`orphanRemoval` and relation filters must be verified.
- Envers/audit history, actor/reason tracking, multi-tenant isolation, and distributed cache freshness are not solved automatically by one annotation.
- **Inspect generated SQL and check raw database rows after commit**; a query returning nothing does not prove a row was soft-deleted rather than physically deleted.

### References

- [Hibernate ORM 6.6 User Guide — Soft Delete](https://docs.hibernate.org/orm/6.6/userguide/html_single/#soft-delete)
- [Hibernate ORM 6.6 JavaDoc — `@SQLDelete`](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/SQLDelete.html)
- [Hibernate ORM 6.6 JavaDoc — `@SQLRestriction`](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/SQLRestriction.html)
- [Hibernate ORM 6.6 JavaDoc — `@SoftDelete`](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/SoftDelete.html)
- [Hibernate ORM 6.6 JavaDoc — `@Filter`](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/Filter.html)
- [Hibernate ORM 6.6 JavaDoc — `@Where` (deprecated)](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/Where.html)
- [Hibernate ORM 6.4 Migration Guide — Soft Delete](https://docs.hibernate.org/orm/6.4/migration-guide/#soft-delete)
- [Hibernate ORM 6.6 Introduction — Soft-delete and custom SQL](https://docs.hibernate.org/orm/6.6/introduction/html_single/)
- [Spring Data JPA Reference — JPA Query Methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html)
- [Jakarta Persistence Specification 3.1](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
- [PostgreSQL Documentation — CREATE INDEX](https://www.postgresql.org/docs/current/sql-createindex.html)
