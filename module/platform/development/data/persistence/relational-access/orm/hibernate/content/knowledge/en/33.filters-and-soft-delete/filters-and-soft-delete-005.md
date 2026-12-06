# Soft Delete with `@SoftDelete` in Supported Hibernate Versions

## 1. Why Is Soft Delete Needed in Hibernate Applications?

Normally, when calling `EntityManager.remove(entity)`, an application wants to delete a row from a database table. Hibernate can generate:

```sql
DELETE FROM customer_accounts
WHERE id = ?;
```

Once the transaction commits, the row is gone from the table. This is a **physical delete** (*hard delete*). However, many systems must retain records for business needs, recoverability, reconciliation, or preserving relationships.

For instance, a customer account stops being active. The product does not want the account appearing in active user lists, yet still needs references kept from existing invoices. One approach is adding an indicator column:

```sql
CREATE TABLE customer_accounts (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    display_name VARCHAR(255) NOT NULL,
    deleted BOOLEAN NOT NULL DEFAULT FALSE
);
```

When "deleting":

```sql
UPDATE customer_accounts
SET deleted = TRUE
WHERE id = ?;
```

When "reading the active list":

```sql
SELECT id, email, display_name
FROM customer_accounts
WHERE deleted = FALSE;
```

That is **soft delete**: the row stays in the database but is marked as no longer participating in normal access flows.

The biggest issue with doing this manually is easily forgetting the `deleted = FALSE` condition in some query. Hibernate provides `@SoftDelete` in supported versions to attach soft-delete policy directly to the ORM mapping.

## 2. Scope of This Lesson

This lesson focuses on the annotation:

```java
org.hibernate.annotations.SoftDelete
```

and related behaviors in Hibernate ORM:

- Configuring `@SoftDelete` on an entity.
- Meaning of `SoftDeleteType.DELETED` and `SoftDeleteType.ACTIVE`.
- Indicator columns, SQL data types, and `AttributeConverter`.
- Effects on `persist`, `find`, HQL/Criteria, `remove`, and Spring Data repositories.
- Associations, cascades, collections, and optimistic locking.
- Deleted data, restoration, uniqueness, foreign keys, and auditing.
- Differences from `@SQLDelete`, `@Where`, `@SQLRestriction`, and `@Filter`.
- Testing against the target database management system.

Do not assume every example in documentation applies to every Hibernate generation. This is a **Hibernate-specific** API, not part of standard Jakarta Persistence. `@SoftDelete` was introduced in the **Hibernate ORM 6.4** line; usage, strategy options, and mapping limits can evolve across 6.x/7.x releases. Before adopting it, check your actual Hibernate runtime version and its corresponding documentation.

## 3. Three Terms to Distinguish

| Term | Meaning | Data after operation |
|---|---|---|
| Hard delete | Physical `DELETE` of data row | Row usually disappears |
| Soft delete | Updating a flag or metadata marking deletion | Row remains present |
| Archival | Moving/storing old data to another store per policy | May stay in or be removed from main table |

Soft delete is not:

- A backup capable of recovering from every mistake.
- A full change-history system like Envers.
- An automatic access-control and data-protection solution.
- Proof that a record cannot be physically deleted by a DBA, JDBC, or non-Hibernate job.
- A default substitute for personal data protection laws and retention policies.

Soft delete makes ordinary ORM operations treat a row as inactive while the database retains it.

## 4. Which Layer Does `@SoftDelete` Belong To?

Visualizing the process:

```text
Java service
   |
   v
EntityManager.remove(customer)
   |
   v
Hibernate ORM mapping
   |
   +-- Entity has @SoftDelete?
   |        |
   |        +-- Yes -> DML marks inactive/deleted
   |        |
   |        +-- No -> Standard physical DELETE
   |
   v
JDBC + Database

On SELECT:
   Hibernate emits predicate to avoid loading deleted rows
   along supported ORM access paths.
```

Spring Boot only helps configure the provider and beans; Jakarta Persistence provides `EntityManager.remove()`; the **Hibernate mapping engine** decides this entity is soft-deleted via `@SoftDelete`.

That annotation does not rewrite native SQL written by developers and does not instruct the database to block physical `DELETE` statements from every client.

## 5. Minimal Example: `@SoftDelete` on an Entity

An entity:

```java
package com.example.accounts.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.SoftDelete;

@Entity
@Table(name = "customer_accounts")
@SoftDelete
public class CustomerAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String email;

    @Column(nullable = false)
    private String displayName;

    protected CustomerAccount() {}

    public CustomerAccount(String email, String displayName) {
        this.email = email;
        this.displayName = displayName;
    }

    public Long getId() { return id; }
    public String getEmail() { return email; }
    public String getDisplayName() { return displayName; }
}
```

With the default `DELETED` strategy, Hibernate usually uses an indicator column named `deleted`, where the value representing **not deleted** differs from **deleted**. The physical SQL type depends on dialect, converter, and mapping.

Illustrative DDL for a DBMS supporting Boolean:

```sql
CREATE TABLE customer_accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    display_name VARCHAR(255) NOT NULL,
    deleted BOOLEAN NOT NULL DEFAULT FALSE
);
```

This DDL is not a portable migration across all DBMSs; identity and Boolean syntax must match your target database.

### 5.1. Standard Removal Operation

```java
@Transactional
public void closeAccount(long id) {
    CustomerAccount account =
        entityManager.find(CustomerAccount.class, id);

    if (account == null) {
        return;
    }

    entityManager.remove(account);
}
```

Instead of physically deleting the entity row, Hibernate can generate equivalent SQL:

```sql
UPDATE customer_accounts
SET deleted = TRUE
WHERE id = ?
  AND deleted = FALSE;
```

This is **illustrative** SQL, not a promise of exact syntax: the actual statement varies with Hibernate version, mapping, version columns, and dialect. The essence is that the deletion marker state changes while the row stays in the database.

## 6. Querying After Soft Delete

Service example:

```java
CustomerAccount account =
    entityManager.find(CustomerAccount.class, 100L);
```

If row #100 has been marked deleted, normal ORM queries treat it as no longer existing to load. Conceptually at the SQL level:

```sql
SELECT id, email, display_name
FROM customer_accounts
WHERE id = ?
  AND deleted = FALSE;
```

Similarly in HQL:

```hql
select a
from CustomerAccount a
where a.email = :email
```

Hibernate can add the soft-delete condition to the generated SQL. Applications do not need to repeat `a.deleted = false` in every HQL query, and in many mappings the soft-delete indicator column is not mapped directly as a business property.

### 6.1. Do Not Confuse the SQL Condition with an Arbitrary Toggleable Filter

`@SoftDelete` is a mapping policy keeping deleted data hidden from normal Hibernate access paths. It is not like `@Filter`, where the application enables/disables filters and sets parameters per session. Never assume a standard `session.disableSoftDelete()` API exists to bring back deleted rows.

## 7. Two Strategies: `DELETED` and `ACTIVE`

Hibernate provides strategies defining the meaning of the indicator column.

| Strategy | Meaning of logical true | Meaning of false | Common default column name |
|---|---|---|---|
| `SoftDeleteType.DELETED` | Row is deleted | Row is active | `deleted` |
| `SoftDeleteType.ACTIVE` | Row is active | Row is deleted | `active` |

With `DELETED`:

```java
@Entity
@SoftDelete(strategy = SoftDeleteType.DELETED)
public class CustomerAccount {
    @Id
    private Long id;
}
```

Conceptual states:

```text
deleted = false -> currently active
deleted = true  -> deleted
```

With `ACTIVE`:

```java
@Entity
@SoftDelete(strategy = SoftDeleteType.ACTIVE)
public class CustomerAccount {
    @Id
    private Long id;
}
```

States:

```text
active = true  -> currently active
active = false -> deleted
```

**Never mix up the column meaning** when switching from one strategy to another. Changing the annotation without migrating existing data causes Hibernate to invert all active and deleted rows.

### 7.1. Which Strategy Should You Pick?

- Pick `DELETED` when the database/model uses `is_deleted` or `deleted`.
- Pick `ACTIVE` when the schema already has `active` where `true = active`.
- Keep the decision consistent across mappings, DDL, default values, migrations, and other apps reading the table.

Never change strategy just to make a Java field name look nicer.

## 8. Renaming the Soft-Delete Column

Hibernate allows configuring the column name:

```java
import org.hibernate.annotations.SoftDelete;
import org.hibernate.annotations.SoftDeleteType;

@Entity
@SoftDelete(
    strategy = SoftDeleteType.DELETED,
    columnName = "is_deleted")
@Table(name = "customer_accounts")
public class CustomerAccount {
    @Id
    private Long id;
}
```

Illustrative schema:

```sql
ALTER TABLE customer_accounts
ADD COLUMN is_deleted BOOLEAN NOT NULL DEFAULT FALSE;
```

From here on, `is_deleted` must be the column Hibernate manages for soft deletion. If an older table already had another `deleted` column, the migration must decide explicitly whether to keep, convert, or drop the old column.

### 8.1. Avoid Accidentally Mapping the Indicator Twice as Writable

Do not let Hibernate manage the indicator via `@SoftDelete` while also mapping a writable property with `@Column(name="is_deleted")` on the same entity without checking mapping limits. Two update paths targeting the same column can cause conflicts, schema validation failures, or unpredictable semantics.

If business logic needs to display deletion status, consider a dedicated DTO read via an admin query or an explicit read model rather than exposing the internal indicator through an arbitrary setter.

## 9. Boolean Is Not the Only Physical Storage Type

Some DBMSs have native Boolean columns; others store flags as numbers or characters. Hibernate supports `AttributeConverter<Boolean, T>` for the indicator.

Example storing `Y`/`N`:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import org.hibernate.annotations.SoftDelete;
import org.hibernate.annotations.SoftDeleteType;
import org.hibernate.type.YesNoConverter;

@Entity
@SoftDelete(
    strategy = SoftDeleteType.ACTIVE,
    columnName = "active_flag",
    converter = YesNoConverter.class)
public class FeatureFlag {
    @Id
    private Long id;
}
```

With `SoftDeleteType.ACTIVE`:

```text
logical true  = active
YesNoConverter maps true  -> "Y"
YesNoConverter maps false -> "N"

active_flag = 'Y' -> active
active_flag = 'N' -> soft-deleted
```

Illustrative schema:

```sql
CREATE TABLE feature_flag (
    id BIGINT PRIMARY KEY,
    active_flag CHAR(1) NOT NULL DEFAULT 'Y',
    CONSTRAINT ck_feature_active_flag
        CHECK (active_flag IN ('Y', 'N'))
);
```

If using `DELETED` with the same converter:

```text
deleted_flag = 'N' -> not deleted
deleted_flag = 'Y' -> deleted
```

**A converter only changes the physical representation** of the logical state; it does not flip the strategy's meaning. Confusing converter with strategy can treat every row as deleted.

### 9.1. A Custom `AttributeConverter`

Example schema using `0`/`1`:

```java
import jakarta.persistence.AttributeConverter;

public class BooleanToZeroOneConverter
        implements AttributeConverter<Boolean, Integer> {

    @Override
    public Integer convertToDatabaseColumn(Boolean value) {
        return Boolean.TRUE.equals(value) ? 1 : 0;
    }

    @Override
    public Boolean convertToEntityAttribute(Integer dbValue) {
        if (dbValue == null) {
            return null;
        }
        return dbValue == 1;
    }
}
```

Usage:

```java
@SoftDelete(
    strategy = SoftDeleteType.DELETED,
    columnName = "deleted_flag",
    converter = BooleanToZeroOneConverter.class)
```

This is an illustrative converter. When the database has a `NOT NULL` constraint allowing only 0/1, the application should also handle invalid values rather than silently treating anything other than 1 as false. JDBC parameter types, casts, and DDL must be verified on the target DBMS.

### 9.2. Do Not Confuse the Soft-Delete Indicator Converter with `@Convert` on Business Fields

Hibernate `@SoftDelete(converter=...)` expects a converter whose domain side is `Boolean` representing the indicator's logical state. It is not an arbitrary converter for any domain enum.

If a mapping uses newer types/strategies introduced in later Hibernate versions, read that version's API contract before reusing a Boolean converter.

## 10. About Supported Versions

This is crucial because many Hibernate tutorials show older soft-delete techniques.

| Hibernate generation | Option to note |
|---|---|
| Before 6.4 | Cannot assume built-in `@SoftDelete`; usually requires `@SQLDelete` + custom predicates/filters |
| 6.4 and versions with matching API | Supports `@SoftDelete` per that version's features and limits |
| Newer 6.x/7.x releases | May add options, strategies, or mapping extensions; verify Javadoc/docs for exact version |

Never assume Spring Boot supports `@SoftDelete` based solely on seeing `spring-boot-starter-data-jpa`. You must check the **actual Hibernate ORM version on the runtime classpath**.

Example checking the version via Hibernate:

```java
String version =
    org.hibernate.Version.getVersionString();
System.out.println("Hibernate ORM version: " + version);
```

This snippet is for local/test diagnostics. In production, manage versions through dependency locks/BOMs and build metadata; avoid dumping unnecessary environment info in logs.

### 10.1. Do Not Copy New APIs into Older Projects

If compilation fails with:

```text
Cannot resolve symbol 'SoftDelete'
```

the usual cause is an older Hibernate version, missing dependency, or wrong import. Never "fix" it by creating your own annotation with the same name. Inspect your dependency graph and the provider version Spring uses.

## 11. Comparison with Legacy `@SQLDelete` and `@Where`

Before `@SoftDelete`, a common pattern was:

```java
@Entity
@SQLDelete(
    sql = "UPDATE customer_accounts SET deleted = true WHERE id = ?")
@Where(clause = "deleted = false")
public class CustomerAccount {
    @Id
    private Long id;
}
```

Idea:

- `@SQLDelete` replaces ORM SQL DELETE with a developer-written UPDATE.
- `@Where` appends a predicate to certain ORM read statements.

However, the legacy pattern has limitations:

1. Hand-written SQL can break when adding `@Version` or changing identifier mappings.
2. Fixed predicates may apply differently across access paths/associations.
3. Portability across DBMSs is affected by SQL literals and column names.
4. Bulk HQL/native SQL and non-Hibernate operations need separate handling.
5. Some legacy annotations are deprecated or replaced by APIs like `@SQLRestriction` depending on Hibernate version.

The legacy snippet is shown only to explain the mechanism; **do not copy it directly into production** without checking placeholder order, optimistic locking, affected row counts, filter behavior, and ORM version.

### 11.1. Benefits of Built-In `@SoftDelete`

When supported by your mapping features, built-in `@SoftDelete` expresses soft delete directly at the metadata level, letting Hibernate coordinate SQL generation and visibility policy instead of developers manually wiring two separate mechanisms.

This lowers the risk of forgetting predicates on Hibernate-supported ORM access paths, though it does not make every SQL operation across the entire ecosystem safe by default.

## 12. How Does `@SoftDelete` Differ from `@Filter`?

Hibernate `@Filter` expresses dynamic conditions enabled/disabled per Session:

```java
@FilterDef(
    name = "tenantFilter",
    parameters = @ParamDef(
        name = "tenantId",
        type = Long.class))
@Filter(
    name = "tenantFilter",
    condition = "tenant_id = :tenantId")
@Entity
public class Invoice {
    @Id
    private Long id;
}
```

This example illustrates a tenant filter; column names and types must match the mapping and Hibernate version.

```java
Session session = em.unwrap(Session.class);
session.enableFilter("tenantFilter")
       .setParameter("tenantId", tenantId);
```

Comparison:

| Characteristic | `@SoftDelete` | `@Filter` |
|---|---|---|
| Primary goal | Mapping-level logical deletion policy | Session-scoped dynamic condition |
| Auto-coordinates logical deletion | Yes, for supported mappings | Does not auto-convert `remove()` into soft delete |
| Hides deleted data by default | Yes, per mapping | Depends on filter being enabled/defined |
| Runtime parameters | Not in the Filter style | Yes |
| Easy to forget to enable? | Less so on supported ORM paths | Yes, if the app forgets to enable it |
| Supports admin views including deleted? | No built-in bypass toggle by default | Can design appropriate dynamic filter |

Never confuse `@Filter` with Spring Security authorization. Filters control SQL predicates, while access rights must be enforced using trusted contexts and proper security design.

## 13. `@SoftDelete` and Spring Data JPA

Repository:

```java
public interface CustomerAccountRepository
        extends JpaRepository<CustomerAccount, Long> {

    Optional<CustomerAccount> findByEmail(String email);
}
```

Service:

```java
@Service
public class AccountService {
    private final CustomerAccountRepository accounts;

    public AccountService(CustomerAccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional
    public void deactivate(long id) {
        CustomerAccount account = accounts.findById(id)
            .orElseThrow();
        accounts.delete(account);
    }
}
```

Because the repository uses the JPA/Hibernate entity removal path, an entity mapped with `@SoftDelete` is normally marked deleted under ORM semantics rather than hard-deleted.

After commit:

```java
accounts.findById(id) // typically Optional.empty()
```

when accessed from a fresh persistence context with no overrides or version quirks.

### 13.1. `deleteById`, `delete(entity)`, `deleteAll`

Spring Data CRUD methods follow distinct execution paths depending on version. In particular, bulk/batch methods such as `deleteAllInBatch()` can issue HQL mutations instead of calling `EntityManager.remove()` per entity.

Never assert all `delete*` methods share identical cascades, callbacks, or SQL without verification. Inspect your Spring Data/Hibernate versions and emitted SQL in integration tests.

## 14. Lifecycle of a Soft-Deleted Entity

Scenario:

```java
CustomerAccount account = em.find(
    CustomerAccount.class, id);

em.remove(account);
```

In the JPA lifecycle, `remove()` transitions a managed entity to the removed state inside the persistence context. The soft-delete mechanism dictates what database operation executes at flush time.

```text
Before remove():
  Entity managed
  DB row deleted = false

remove(entity):
  Entity participates in remove lifecycle
  Hibernate schedules logical deletion

flush/commit:
  DB row deleted = true

New EntityManager:
  find(id) -> active entity not found
```

Do not continue manipulating a removed object as if it were an ordinary managed entity. An in-memory Java reference kept after `remove()` does not make the row active again.

### 14.1. Soft Delete Can Still Trigger Lifecycle Callbacks

Because the application invokes `EntityManager.remove()`, remove-related lifecycle events may fire according to JPA/Hibernate mapping rules. However, do not take callback execution as proof that `deleted_at` or `deleted_by` columns get filled automatically.

Business callbacks must be tested per version and flush order; modifying other properties inside a callback may not persist as guessed because the entity is already scheduled for removal.

## 15. Transactions, Flush, and Rollback

```java
@Transactional
public void closeAccount(long id) {
    CustomerAccount a = em.find(
        CustomerAccount.class, id);
    em.remove(a);
    em.flush();

    // If a RuntimeException is thrown afterward causing rollback,
    // the soft-delete UPDATE also rolls back.
}
```

`flush()` synchronizes SQL to the DB inside the transaction; **it does not mean committed**.

```text
BEGIN
  SELECT customer_accounts WHERE deleted=false
  UPDATE customer_accounts SET deleted=true
FLUSH
  (row may be modified within transaction)
ROLLBACK
  (uncommitted logical deletion is undone)
```

When a transaction rolls back, Java state held by the application may no longer match the rolled-back database; close/discard the persistence context appropriately and never trust entities from a failed transaction.

## 16. Optimistic Locking with `@Version`

An entity with:

```java
@Entity
@SoftDelete
public class CustomerAccount {
    @Id
    private Long id;

    @Version
    private long version;
}
```

Optimistic locking uses `@Version` to detect concurrent updates/deletions against stale state. Hibernate may include the version predicate in deletion SQL depending on mapping/version:

```sql
UPDATE customer_accounts
SET deleted = TRUE
WHERE id = ?
  AND version = ?
  AND deleted = FALSE;
```

This is only illustrative SQL; **do not assume** soft delete always increments version like an ordinary entity update across every version/strategy. Version checks, update counts, and callback behavior must be verified via concurrency tests.

### 16.1. A Realistic Race Condition

```text
Transaction A                     Transaction B
-------------                     -------------
Load Account #42 version 3        Load Account #42 version 3
Change display name               Remove Account #42
Commit                            Commit

One transaction may conflict,
depending on version checks,
order of execution and locking.
```

If an update must never silently resurrect a deleted record, testing the race between update and remove is mandatory. Database constraints, optimistic locking, and active-row deleted predicates must be evaluated together as a system.

## 17. Can the Indicator Be Used as a Business Field?

The soft-delete indicator is ORM metadata, not necessarily a Java field:

```java
@SoftDelete(columnName = "deleted")
public class CustomerAccount {
    // No boolean deleted field needed for Hibernate soft-delete.
}
```

Do not write:

```java
account.setDeleted(false);
repository.save(account);
```

assuming it restores a row when the `deleted` column is owned by `@SoftDelete`. Many mappings lack such a setter, and dual mapping easily causes conflicts.

If the domain needs statuses like "suspended", "pending verification", or "closed" while still allowing admins to look up the account, add a dedicated domain status/enum and reserve `@SoftDelete` for rows truly meant to be treated as deleted from normal ORM paths.

## 18. Soft Delete Does Not Replace Business Statuses

Example statuses:

```java
enum AccountStatus {
    PENDING_VERIFICATION,
    ACTIVE,
    SUSPENDED,
    CLOSED
}
```

Differences:

- `SUSPENDED`: the user may be blocked from logging in, yet the account remains an existing entity admins need to inspect.
- `CLOSED`: may still require keeping the entity queryable for reconciliation.
- `@SoftDelete`: the ORM defaults to hiding the entity from ordinary lookups/queries.

Do not use soft delete for every business status transition. Hiding an entity from all normal repositories can break support, appeal, or chargeback workflows.

Choosing soft delete should stem from aggregate lifecycle and history/recovery access rules, not simply needing to flip a Boolean flag.

## 19. Handling `@ManyToOne` References to Deleted Records

Suppose Order references Customer:

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private CustomerAccount customer;
}
```

After `CustomerAccount` is soft-deleted, the DB foreign key remains valid because the Customer row still exists physically. However, ORM access to that hidden Customer can behave differently depending on fetch plan, mapping, and version.

Questions to test:

- Does `find(PurchaseOrder.class, id)` return the Order?
- When accessing `order.getCustomer()`, can Hibernate return a proxy or load the target?
- Does an inner join fetch make the Order vanish because the Customer is soft-deleted?
- Does a left join yield `null` for an inactive target?
- Does proxy initialization throw an exception when the target is not found?

**Never rely on a blanket assumption about associations.** For historical records like invoices/orders, consider saving snapshot fields (customer name/address) on the Order or building a read model so relevant info remains displayable after a Customer is soft-deleted.

## 20. `CascadeType.REMOVE` and Its Impact on Children

An aggregate:

```java
@Entity
@SoftDelete
public class Basket {

    @Id
    private Long id;

    @OneToMany(
        mappedBy = "basket",
        cascade = CascadeType.ALL,
        orphanRemoval = true)
    private List<BasketLine> lines = new ArrayList<>();
}
```

When deleting `Basket` via `EntityManager.remove()`, Hibernate can cascade removal to `BasketLine` per the mapping.

Crucial points:

- `Basket` having `@SoftDelete` does not automatically make `BasketLine` soft-deleted.
- If `BasketLine` does **not** have soft-delete configured, cascaded removal can physically delete `BasketLine`.
- If `BasketLine` also has an appropriate soft-delete mapping, per-entity removal can apply logical deletion.
- `orphanRemoval=true` on a collection is a lifecycle operation requiring testing; it does not mean "mark all children deleted" automatically under the parent's policy.

A DB foreign key `ON DELETE CASCADE` reacts only to a physical SQL `DELETE` on the parent—it **never** fires just because the parent received `UPDATE deleted=true`.

### 20.1. Do Not Enable Cascades Blindly

With orders and invoices, soft-deleting an Order does not mean soft-deleting Invoices. In financial domains, invoice data often requires independent preservation and a different retention policy.

Define aggregate boundaries and reference rules before enabling cascading removes.

## 21. `@SoftDelete` on Collection Tables

In supported Hibernate versions, `@SoftDelete` can also apply to collection mappings backed by appropriate collection/join tables, such as `@ElementCollection` or supported join-table associations.

Example:

```java
@Entity
public class Article {

    @Id
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "article_tags",
        joinColumns = @JoinColumn(name = "article_id"))
    @Column(name = "tag_value")
    @SoftDelete(
        strategy = SoftDeleteType.DELETED,
        columnName = "removed")
    private Set<String> tags = new HashSet<>();
}
```

In this example, the soft-delete indicator sits on **rows of the `article_tags` table**, not on the Article row or a standalone Tag entity. When an element is removed from the collection, Hibernate can mark that collection row instead of physically deleting it.

### 21.1. Entity-Level and Collection-Level Are Two Scopes

```text
article
  id=10, title="Hibernate"

article_tags
  article_id=10, tag_value="orm", removed=false
  article_id=10, tag_value="java", removed=true
```

Accessing `article.getTags()` along eligible ORM paths usually shows only active elements.

If you want to soft-delete a system-wide shared **Tag entity**, annotate the Tag entity itself and keep that distinct from soft-deleting association link rows.

### 21.2. Mapping Restrictions

Not every collection association uses the same deletion strategy:

- `@ElementCollection` stores value rows in a collection table.
- `@ManyToMany` typically uses a join table.
- `@OneToMany` often uses a foreign key directly on the child entity table.

Where `@SoftDelete` can be placed and how collection deletions behave differ across mappings and Hibernate versions. Do not place the annotation arbitrarily on a `@OneToMany` expecting Hibernate to add an indicator to the child entity table. For child entities, if entity-level logical deletion is desired, consider `@SoftDelete` on the child entity.

## 22. `@ManyToMany`: Soft-Deleting a Relationship vs Soft-Deleting an Entity

Suppose a User belongs to several Groups:

```java
@Entity
public class AppUser {

    @Id
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "user_group_memberships",
        joinColumns = @JoinColumn(name = "user_id"),
        inverseJoinColumns = @JoinColumn(name = "group_id"))
    @SoftDelete(columnName = "removed")
    private Set<AppGroup> groups = new HashSet<>();
}
```

In Hibernate mappings supporting soft delete on collection join tables, the `removed` indicator describes the membership row. When a user leaves a group, the membership row is marked deleted without deleting the Group entity.

```text
user #10 -- membership(active) --> group #5
user #10 -- membership(removed) --> group #8

group #8 remains an existing entity;
only the link between user #10 and group #8 is removed.
```

If you need to record history across multiple join/leave events for the same user/group pair, the join table's unique constraints and identity model must be designed carefully. A collection join table with a soft-delete indicator does not automatically turn into an event log permitting duplicate historical rows.

## 23. Unique Keys Become a Critical Issue

Suppose `email` has a unique constraint:

```sql
CREATE TABLE customer_accounts (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    deleted BOOLEAN NOT NULL DEFAULT FALSE
);
```

After an account with `a@example.test` is soft-deleted, the row remains. Creating a new account with the same email:

```sql
INSERT INTO customer_accounts
    (id, email, deleted)
VALUES (102, 'a@example.test', FALSE);
```

may be rejected by the database because of the existing unique constraint.

This is not a Hibernate bug; it is an unfinished **business and schema decision**:

- Must emails be unique **forever**, even after deletion?
- Or unique only among active accounts?
- Should reusing emails after deletion be allowed?
- Must historical accounts and invoice links still be preserved?

Do not alter unique constraints if business policy still demands absolute identity uniqueness.

## 24. Partial/Filtered Unique Indexes When Only Active Rows Must Be Unique

On PostgreSQL, a unique index can target only non-deleted rows:

```sql
CREATE TABLE customer_accounts (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    deleted BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE UNIQUE INDEX uq_customer_email_active
ON customer_accounts (lower(email))
WHERE deleted = FALSE;
```

Here, only active accounts are constrained uniquely by normalized lowercase email. Old deleted accounts remain for reconciliation while a new active account can reuse the email per policy.

Notes:

- This syntax is **PostgreSQL-specific**; SQL Server has filtered indexes, while other DBMSs may require generated columns or different designs.
- `lower(email)` has its own collation/Unicode semantics; define email uniqueness carefully.
- If the DB already has a table-wide `UNIQUE(email)`, migrate/drop the old constraint cleanly.
- Restoring an older account can fail if another active account currently holds the same email.

### 24.1. Why `UNIQUE(email, deleted)` Is Not Always Right

```sql
UNIQUE (email, deleted)
```

allows at most one active row and one deleted row for the same email in a DBMS with non-null Booleans. Once two accounts sharing an email are sequentially soft-deleted, the second row cannot flip to `deleted=true` because the first deleted row already occupies that tuple.

If business rules allow multiple historical accounts per email, that naive composite unique constraint **is insufficient**. You need an "active-only" constraint or a separate identity model.

## 25. Unique Constraints on Collection Tables

With `@ElementCollection Set<String>`, the collection table may have a key/candidate key like:

```text
(article_id, tag_value)
```

If row `article_id=10, tag_value="orm"` is soft-deleted, and the app later re-adds tag `orm`:

```text
Old row:
  (10, "orm", removed=true)

New active membership:
  (10, "orm", removed=false)
```

A plain unique constraint on `(article_id, tag_value)` can block inserting the new row even though the old one was deleted.

Solutions depend on collection mapping and Hibernate's supported reinsertion strategy:

- Use a key/constraint applying only to active rows if the DB supports it.
- Model an explicit link entity with its own ID and lifecycle if membership history is needed.
- Redesign "re-add" and idempotency requirements.
- Test remove → flush/commit → re-add, not just a single removal.

Never assume every Set/Map/List restores removed elements with the same semantics.

## 26. Soft Delete Does Not Break Physical Foreign Keys

Example:

```sql
CREATE TABLE invoices (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customer_accounts(id)
);
```

When `CustomerAccount` is soft-deleted, the row keeps its ID in the database, so the foreign key from Invoice stays valid. This is a major advantage for preserving transaction history.

However, it introduces two challenges:

1. Normal ORM reads may fail to load the deleted Customer due to visibility rules.
2. Flows displaying historical invoices still have to decide where customer details come from.

A common pattern is storing needed snapshot fields on Invoice:

```java
@Entity
public class Invoice {
    @Id
    private Long id;

    private Long customerId;
    private String billedName;
    private String billedAddress;
}
```

This snippet illustrates a domain design choice, not advice to replace every association with raw IDs. The point is that historical documents must remain meaningful regardless of whether the current customer entity is still visible in Hibernate.

## 27. Soft Delete and `orphanRemoval`

With:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true)
private List<OrderLine> lines = new ArrayList<>();
```

When removing an `OrderLine` from the collection, Hibernate schedules child removal per the mapping. If the child entity has soft delete, physical-vs-logical deletion follows the child's annotation. Otherwise, it may be hard-deleted.

Some cases require "removing a line from an order" while auditing all line versions; soft-deleting every OrderLine may suit that or may leave older rows that are awkward to query. Do not treat `orphanRemoval` and `@SoftDelete` as synonyms.

If `OrderLine` has a unique/order index and can be re-added, test constraints, collection keys, and Hibernate's DML sequence.

## 28. Native SQL Is Unaware of `@SoftDelete`

JDBC example:

```java
String sql = """
    SELECT id, email
    FROM customer_accounts
    WHERE email = ?
    """;
```

The database executes this exact SQL without reading Java annotations. Without:

```sql
AND deleted = FALSE
```

the native query can return deleted rows.

This is a frequent cause of data leaks when developers assume Hibernate `@SoftDelete` guards every query.

### 28.1. What About Native SELECTs Run via `EntityManager`?

```java
entityManager.createNativeQuery("""
    SELECT id, email
    FROM customer_accounts
    """);
```

That is still raw SQL supplied by the application; never assume Hibernate injects soft-delete predicates into native SQL text. When mapping results to entities, hydration/caching details can vary by version, so **raw SQL must always be verified explicitly**.

### 28.2. Stored Procedures, Triggers, and External Jobs

Writers outside Hibernate—such as ETL jobs, stored procedures, or DBA scripts—can update or delete rows without honoring `@SoftDelete`. If an organization requires an inescapable policy, evaluate DB permissions, views, RLS, and migration constraints rather than relying solely on ORM annotations.

## 29. Bulk HQL Mutations Must Be Verified Separately

Example:

```hql
delete from CustomerAccount a
where a.lastLoginAt < :cutoff
```

This is a bulk mutation, unlike:

```java
for (CustomerAccount a : accounts) {
    entityManager.remove(a);
}
```

Bulk HQL statements operate at the query level, bypassing full per-entity lifecycles, callbacks, and cascades. With `@SoftDelete`, how Hibernate translates bulk deletions and applies visibility rules depends on version, strategy, and mapping.

Never claim all versions always emit hard DELETEs or always emit soft UPDATEs for all bulk HQL. The right approach is:

1. Seed fixtures with active and deleted rows.
2. Execute the exact bulk HQL on your Hibernate version.
3. Inspect the emitted SQL.
4. Assert actual table rows and soft-delete indicators.
5. Verify entity callbacks, children, caches, and transaction behavior.

### 29.1. Bulk UPDATEs Still Require Extra Care

```hql
update CustomerAccount a
set a.displayName = :name
where a.id = :id
```

A bulk update does not run entity setters or per-row dirty checking. Verify whether soft-delete predicates are applied under your version's HQL mutation semantics. A query accidentally updating a deleted row can violate a "deleted records are immutable" policy.

For native bulk UPDATEs, add `deleted=false` explicitly where appropriate.

## 30. Beware of Managed Data Already in the Session

Example:

```java
CustomerAccount a = em.find(
    CustomerAccount.class, id);

// Another native/bulk operation marks the row deleted.

CustomerAccount again = em.find(
    CustomerAccount.class, id);
```

If `a` remains a managed instance in the first-level cache, Hibernate can return that same Java object without re-reading the database immediately. That is standard persistence context identity behavior, not a failure of the soft-delete mapping.

When mixing ORM operations with native DML:

- `flush()` pending changes you want preserved before bulk/native mutations.
- `clear()` if many managed entities may have become stale.
- `refresh()` works on entities that still exist and need fresh state, but may fail or behave unexpectedly if the row was soft-deleted and is no longer ORM-loadable.
- Do not let code keep modifying stale state and accidentally corrupt lifecycle state.

Hibernate L2/query caches can also become stale if non-ORM SQL flips the indicator without notifying the provider.

## 31. Soft Delete and Second-Level Cache

If an entity is cacheable:

```java
@Entity
@SoftDelete
@Cacheable
@org.hibernate.annotations.Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE)
public class CustomerAccount {
    @Id
    private Long id;
}
```

Hibernate coordinates entity state and cache when removing via ORM paths. However, if you run a direct native UPDATE:

```sql
UPDATE customer_accounts
SET deleted = TRUE
WHERE id = 10;
```

Hibernate may not know cache entry #10 needs invalidation. Another Session can observe stale state depending on cache strategy and timing.

Safe design:

- Prefer a single consistent supported mutation path.
- Where out-of-band writes exist, implement explicit cache eviction/invalidation.
- Test reading in a fresh Session after both soft delete and native updates.
- Measure cache churn, hit/miss ratios, and stale-read behavior per provider.

Do not enable L2 caching on access-sensitive entities without verifying freshness and consistency.

## 32. `@SoftDelete` Is Not an Audit History System Like Envers

Soft delete keeps the current row with a deleted flag. It does not automatically record:

- Previous values of every field.
- Who changed the entity on each update.
- Exact timestamps of every status transition.
- A revision timeline queryable as-of time.

Example:

```text
Before deletion:
  email="new@example.test"
  deleted=false

After soft deletion:
  email="new@example.test"
  deleted=true

Older email values:
  cannot be recovered from a soft-delete flag alone.
```

If audit history is required, consider Hibernate Envers or another event/audit mechanism. When combining `@Audited` and `@SoftDelete`, verify on your exact Hibernate/Envers version that soft deletion records the expected revision rather than assuming it works.

### 32.1. Two Different Retention Policies

Soft delete keeps data in the main table; Envers keeps historical snapshots. If privacy policies demand erasing personal data after a retention period, consider both current soft-deleted rows and audit tables, backups, logs, and caches.

## 33. `DeletedAt` and `DeletedBy`

Many systems also want:

```text
deleted_at
deleted_by
delete_reason
```

`@SoftDelete(strategy=DELETED)` with a Boolean indicator does not populate those columns automatically. You must design how that metadata is written.

One option is a domain service:

```java
@Transactional
public void closeAccount(long id, String reason) {
    CustomerAccount account =
        accounts.findById(id).orElseThrow();

    account.recordClosureReason(reason);
    accounts.flush();  // to ensure business fields are written
    accounts.delete(account);
}
```

This is an illustrative approach; evaluate audit/version/transaction impacts and flush ordering. Some applications prefer writing an `account_deletion_events` table capturing actor/reason inside the same transaction rather than storing metadata on the soft-deleted row itself.

If using timestamp-capable converters/strategies in newer Hibernate versions, verify the exact version API, semantics, and DDL instead of assuming Boolean converters apply. The goal is a **clear storage contract** for the deletion indicator and its metadata.

## 34. Restoring Soft-Deleted Records

The main challenge: even though the row stays in the DB, normal ORM reads cannot load it:

```java
CustomerAccount deleted = em.find(
    CustomerAccount.class, deletedId);
// typically returns null in a fresh persistence context
```

Thus there is no universal "load deleted entity normally, set `deleted=false`, save" restore flow across `@SoftDelete` mappings.

### 34.1. Steps Required During Restoration

1. Verify the user has permission to restore.
2. Confirm the row was soft-deleted and still exists.
3. Verify tenant/ownership/security.
4. Check unique constraints, especially email/username/slug.
5. Check foreign keys and parent/child lifecycle state.
6. Decide whether associated/collection rows must also be restored.
7. Write an audit/recovery event.
8. Commit the transaction and invalidate caches per policy.

### 34.2. Technical Option: Admin Repository with Controlled SQL

If the Hibernate mapping offers no `includeDeleted` mode, an application can build an **admin-only** native SQL query and mutation inside a dedicated repository protected by authorization and tenant predicates.

```sql
SELECT id, email, deleted
FROM customer_accounts
WHERE id = :id
  AND tenant_id = :tenantId;
```

And once business preconditions pass:

```sql
UPDATE customer_accounts
SET deleted = FALSE
WHERE id = :id
  AND tenant_id = :tenantId
  AND deleted = TRUE;
```

This example assumes the table has a `tenant_id` column; otherwise adjust predicates to your actual security model. This SQL illustrates the `DELETED` strategy with Booleans—do not use it verbatim for `ACTIVE` or `YesNoConverter`.

Native restores bypass ORM lifecycles, optimistic locking, and cache synchronization. Check affected row counts, handle concurrency, and invalidate caches. Never treat a raw UPDATE by itself as a complete public endpoint.

## 35. Restoring Is Not Simply Flipping a Boolean

Suppose:

```text
T1: Account A uses email "user@example.test"
T2: Soft-delete Account A
T3: Account B is created with the same email as A
T4: Admin attempts to restore Account A
```

If a unique index protects active rows, restoring A violates the constraint because B is currently active.

Business policy options include:

- Reject restoration and require conflict resolution.
- Assign a new email after verification.
- Merge accounts via a dedicated workflow.
- Disallow email reuse from the start.

Never temporarily drop a unique constraint just to "force the restore through". The database constraint is what prevents duplicate active identities.

## 36. Repeated Soft Deletes and Idempotency

A DELETE API may be retried due to network timeouts:

```text
Request 1: DELETE /accounts/42
   -> soft delete succeeds
   -> response lost on network

Request 2: DELETE /accounts/42
   -> ORM find typically sees no record
```

The API must define its semantics:

- Return 204/200 for "ensure the resource is no longer active" (idempotent).
- Or return 404 when the resource is no longer accessible, if the contract specifies it.

Do not turn retries into hard transaction errors or emit duplicate audit/delete events. If an `AccountDeleted` event must fire only once, use idempotency keys and a durable event/outbox mechanism.

### 36.1. Race Between Two DELETEs

Two concurrent transactions deleting the same active row can hit row-count mismatches/stale state depending on optimistic locking and Hibernate version. That does not mean hard deletion occurred; test the driver/DBMS and mapping to return proper responses/retries.

## 37. Hard Purge After Retention Period

Soft delete is sometimes just the first stage:

```text
ACTIVE
   |
   v
SOFT_DELETED (hidden in ORM)
   |
   | After retention period and approval
   v
PHYSICAL_PURGE (delete or anonymize data)
```

A purge job can physically delete aged deleted rows:

```sql
DELETE FROM customer_accounts
WHERE deleted = TRUE
  AND deleted_at < :retentionCutoff;
```

This SQL assumes a verified `deleted_at` column exists. With only a Boolean and no timestamp, the database cannot tell how long a row has been deleted; additional metadata is needed.

Purging must account for:

- Foreign keys and dependent rows.
- Envers/audit history or snapshot backups.
- Partitioning/archiving if tables are large.
- Privacy/legal retention rules.
- Batch sizes and transaction log growth.
- Deleting corresponding data in caches, search indexes, and object storage.

Never run purges in production without finalized retention requirements and legal hold checks.

## 38. Do Reporting Queries Need to See Deleted Rows?

Question 1:

> "How many active customers do we have?"

usually needs only active rows. Question 2:

> "How many accounts ever existed and closed this quarter?"

needs deleted rows along with closure timestamp metadata.

Because JPA repositories on a `@SoftDelete` entity are designed to hide deleted rows, historical summary reports must not call `repository.count()` assuming it returns the total database row count.

A reporting model should distinguish:

```sql
SELECT COUNT(*)
FROM customer_accounts
WHERE deleted = FALSE;
```

from:

```sql
SELECT COUNT(*)
FROM customer_accounts;
```

When using native SQL/reporting queries, define access control and consistency clearly; never let ordinary endpoints accidentally expose deleted records.

## 39. Security: A Flag Is Not an ACL

Hiding an entity with `@SoftDelete` does not replace authentication/authorization.

A native query:

```sql
SELECT *
FROM customer_accounts
WHERE id = :id;
```

can return deleted rows if no SQL policy restricts it. An attacker reaching a mis-scoped admin endpoint can read data "deleted" in the UI.

Enforce:

- Authorization at service/API boundaries.
- Tenant context obtained from trusted authentication.
- Tenant predicates on all necessary read/write paths.
- Database least privilege or RLS where appropriate.
- Safe logging that never leaks deleted PII.
- Direct testing of raw SQL and admin endpoints.

### 39.1. Multi-Tenancy and Soft Delete Are Two Separate Axes

```sql
WHERE tenant_id = :tenantId
  AND deleted = FALSE
```

these are two independent conditions. A soft-delete mapping does not know which tenant owns a row if multi-tenancy has not been configured. Never assume `@SoftDelete` adds tenant isolation automatically.

## 40. Migrating from Legacy `@SQLDelete`/`@Where`

An older project might have:

```java
@SQLDelete(sql =
    "UPDATE customer_accounts SET deleted = true WHERE id = ?")
@Where(clause = "deleted = false")
```

Upgrading to `@SoftDelete` is not simply swapping two annotations for one.

Process:

1. Confirm your Hibernate version supports the built-in feature.
2. Inspect the current column: name, type, default, nullability, and logical values.
3. Choose `DELETED` or `ACTIVE` to preserve exact semantics.
4. If storing `Y/N` or `0/1`, configure a compatible converter.
5. Review indexes, unique constraints, and soft-delete collections.
6. Remove legacy delete/predicate annotations that risk duplication or conflicts.
7. Test CRUD, derived queries, Criteria, joins, cascades, and bulk operations.
8. Test schema validation, SQL logging, and concurrency.
9. Deploy with a rollback strategy compatible with both mapping and DDL changes.

### 40.1. Do Not Keep Two Competing Deletion Strategies Unintentionally

Leaving a custom `@SQLDelete` alongside `@SoftDelete` can cause Hibernate to generate/interpret SQL unexpectedly or fail with mapping conflicts. Never assume stacking both "doubles safety".

Choose **one primary deletion contract** and cover it with clear integration tests.

## 41. Migration Strategy When Switching from `DELETED` to `ACTIVE`

Old schema:

```text
deleted = FALSE -> active
deleted = TRUE  -> deleted
```

New schema:

```text
active = TRUE -> active
active = FALSE -> deleted
```

The data migration must invert the logic:

```sql
ALTER TABLE customer_accounts
ADD COLUMN active BOOLEAN;

UPDATE customer_accounts
SET active = NOT deleted;
```

Once data is backfilled, enforce `NOT NULL`/defaults appropriately and transition the application to the new mapping in a controlled rollout. Do not drop the legacy `deleted` column while older application instances are still running unless compatibility is planned.

`NOT deleted` is valid only when the column is non-null and the DB supports that Boolean syntax. For legacy columns containing NULLs, define what NULL means before migrating.

## 42. Schema Defaults and Nullability

A Boolean column:

```sql
deleted BOOLEAN NULL
```

permits NULL. In SQL three-valued logic, the predicate:

```sql
WHERE deleted = FALSE
```

does not match rows with `deleted` = NULL. If legacy data used NULL to signify "not deleted", built-in soft-delete mappings may hide those rows unexpectedly.

Therefore:

- Backfill NULLs per business policy.
- Make the column `NOT NULL` where appropriate.
- Set a default representing active rows for non-Hibernate INSERTs.
- Check all writers, ETLs, and migrations.

Example:

```sql
UPDATE customer_accounts
SET deleted = FALSE
WHERE deleted IS NULL;

ALTER TABLE customer_accounts
ALTER COLUMN deleted SET NOT NULL;
```

This `ALTER` uses illustrative PostgreSQL syntax. MySQL/SQL Server/Oracle have different DDL syntax; run migrations on your target DBMS.

## 43. Query Plans and Indexes with Soft-Delete Predicates

A typical query:

```sql
SELECT id, email
FROM customer_accounts
WHERE deleted = FALSE
  AND email = :email;
```

Once soft delete is appended to every query, existing indexes may no longer be optimal.

On PostgreSQL, consider a partial index over active rows:

```sql
CREATE INDEX idx_customer_active_email
ON customer_accounts (email)
WHERE deleted = FALSE;
```

If queries need active-only uniqueness, a **unique partial index** can serve both constraint and access path, avoiding redundant indexes.

### 43.1. Why Not Always Index the `deleted` Column Alone?

If 99% of rows have `deleted=false`, an index solely on Boolean `deleted` has low selectivity and often helps little. A composite index like `(tenant_id, email)` or a partial index usually fits real queries much better.

Measure:

- Ratio of active vs deleted rows.
- Frequently used predicates.
- Hibernate-generated SQL.
- `EXPLAIN`/execution plans.
- UPDATE cost when marking rows deleted.
- Table bloat/vacuum or DBMS storage behavior.

Every index helping SELECTs adds maintenance overhead to INSERTs/UPDATEs; choose based on workload.

## 44. Performance: How Does Soft Delete Change Costs?

Hard delete vs soft delete trade-offs:

| Cost factor | Hard delete | Soft delete |
|---|---|---|
| Delete operation | DELETE row/index entries | UPDATE indicator/index membership |
| Row history retention | Gone from main table | Retained as current row |
| Recoverability | Relies on backups/other audits | Can restore per policy |
| Reading active rows | No deleted predicate needed | Usually adds predicate |
| Table size over time | Can shrink | Deleted rows accumulate |
| FKs from other tables | Can block deletion | Typically remain valid |
| Key reuse uniqueness | Key freed after DELETE unless constrained elsewhere | Requires partial/filtered indexes |
| ORM referential semantics | Entity vanishes physically | Entity hidden though row remains |

Soft delete is not automatically cheaper than hard delete. A huge table full of deleted rows without purging increases scan, index, and vacuum costs.

When choosing long-term soft delete, plan retention, partitioning/archival, and monitoring of deleted row growth.

## 45. Minimum Tests for `@SoftDelete`

An integration test suite should verify:

1. Persist entity → indicator column starts in active state.
2. Find/query entity → active row is visible.
3. Remove inside a transaction and commit → row stays physically present, marked deleted.
4. Open a fresh EntityManager/Session → find/query no longer returns the deleted entity.
5. Native SQL reading the table → row still exists with the expected indicator value.
6. Rollback a remove transaction → row remains active.
7. Repeated delete requests → honors API idempotency contract.
8. Queries over mixed active/deleted rows → counts and lists reflect visibility.

Add tests for associations, cascades, caches, uniqueness, restored rows, and bulk HQL if used.

### 45.1. Do Not Test Everything in One Persistence Context

Example:

```java
CustomerAccount before = em.find(
    CustomerAccount.class, id);
em.remove(before);

// Do not treat another find() in the same EM
// as proof that data is hidden across all requests.
```

The persistence context retains entity state and tracks removed status separately. To prove visibility after commit, use **a fresh transaction and EntityManager** or `clear()` as appropriate.

## 46. Integration Test Example with Spring Boot and Testcontainers

Test structure:

```java
@Testcontainers
@SpringBootTest
class CustomerSoftDeleteIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("soft_delete_test");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add(
            "spring.datasource.username",
            postgres::getUsername);
        registry.add(
            "spring.datasource.password",
            postgres::getPassword);
    }

    @Autowired
    CustomerAccountRepository repository;

    @Autowired
    TransactionTemplate tx;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void removeMarksRowButNormalFindCannotSeeIt() {
        Long id = tx.execute(status -> {
            CustomerAccount account =
                new CustomerAccount(
                    "sample@example.test", "Sample");
            return repository.saveAndFlush(account).getId();
        });

        tx.executeWithoutResult(status ->
            repository.deleteById(id));

        Boolean markedDeleted = jdbc.queryForObject(
            "SELECT deleted FROM customer_accounts WHERE id = ?",
            Boolean.class,
            id);

        assertEquals(Boolean.TRUE, markedDeleted);

        Boolean visibleToOrm = tx.execute(status ->
            repository.findById(id).isPresent());

        assertEquals(Boolean.FALSE, visibleToOrm);
    }
}
```

This assumes JUnit 5, Spring Boot Test, Spring JDBC, Testcontainers PostgreSQL dependencies, and proper schema migrations. Tests need the corresponding imports. `@SpringBootTest` does not wrap test methods in a rollback transaction by default; `TransactionTemplate` calls establish explicit transaction boundaries.

If datasource routing or caching prevents independent reads, isolate fixtures and sessions properly. Do not use sample DDL if production schemas differ.

### 46.1. Assert the Right Physical Indicator

If configured as:

```java
@SoftDelete(
    strategy = SoftDeleteType.ACTIVE,
    columnName = "active_flag",
    converter = YesNoConverter.class)
```

tests must no longer query a `deleted BOOLEAN` column. Assert `active_flag = 'N'` after removal and `'Y'` when active.

## 47. Testing Repository Methods and Bulk Operations

Do not test only `delete(entity)`:

| Operation | Test question |
|---|---|
| `save()` | Does a new insert set the active indicator? |
| `findById()` | Does it hide deleted entities? |
| `findAll()` | Does it omit deleted rows? |
| Derived query `findByEmail` | Does it include the visibility predicate? |
| `count()` | Does it count active rows or the whole table? |
| `deleteById()` | Does it mark soft-deleted properly? |
| `deleteAll()` | How do lifecycle/cascade and SQL behave? |
| `deleteAllInBatch()` | What are bulk semantics in the running version? |
| JPQL bulk `delete` | Is the physical DML an UPDATE or DELETE? |
| JPQL bulk `update` | How do deleted predicates and cache state behave? |
| Native query | Can it see deleted rows if unfiltered? |
| JDBC/ETL writer | Does it obey the deleted policy? |

Run these checks on the **real Hibernate/Spring Data versions**, as method code paths may differ from assumptions in older tutorials.

## 48. Testing Association and Cascade Behavior

Essential scenario:

```text
1. Create active Customer.
2. Create Invoice referencing Customer.
3. Soft-delete Customer and commit.
4. Read Invoice in a fresh Session.
5. Check fetching Customer via:
     - EntityManager.find
     - lazy association
     - join fetch
     - DTO projection
6. Assert behavior matches the business contract.
```

Another test:

```text
1. Create Parent and Child with CascadeType.REMOVE.
2. Remove Parent.
3. Check Parent indicator.
4. Check whether Child row remains or vanished physically.
5. Check FKs and queries.
```

You cannot deduce cascade behavior merely by looking at `@SoftDelete` on the Parent.

## 49. Testing Uniqueness, Restoration, and Migrations

Scenarios:

| Scenario | What to verify |
|---|---|
| Create account email X | Succeeds when no active X exists |
| Delete account X | Row retained and hidden |
| Create account email X again | Matches uniqueness policy |
| Restore old account when X was reused | Conflict detected and handled properly |
| Remove → re-add identical collection value | No unexpected unique key violation |
| Legacy row with NULL indicator | Backfill migration and visibility work |
| Switch strategy DELETED → ACTIVE | Data semantics inverted accurately |
| Custom converter used | SQL types/values map cleanly |
| Rollback remove | No committed soft deletion remains |
| Concurrent remove/update | No lost updates or resurrection |

These are the bugs that surface only with legacy data, foreign keys, or concurrent traffic; a basic CRUD test usually misses them.

## 50. Test on the Target DBMS Instead of Only H2

Reasons:

- Boolean storage representations vary.
- Partial/filtered unique indexes are DBMS-specific.
- DDL defaults/nullability differ.
- Foreign keys and cascade behaviors can vary.
- Generated SQL differs by dialect.
- Locking, isolation, and optimistic concurrency differ.
- Query planners choose different indexes.

If production runs PostgreSQL, run integration tests against PostgreSQL with real migrations. For MySQL, SQL Server, or Oracle, test on the exact supported engine/major version. H2 works for quick unit tests but never proves production migrations, indexes, or locking.

### 50.1. Use Real Migrations

```text
Start DBMS container
        |
        v
Apply Flyway/Liquibase migrations
        |
        v
Hibernate validates mapping
        |
        v
Seed active/deleted fixtures
        |
        v
Run JPA and raw SQL tests
        |
        v
Assert indicator, row counts,
uniqueness, FK and concurrency
```

Never rely solely on Hibernate `ddl-auto=create` in integration tests when production schemas are managed by migrations: doing so can miss critical soft-delete indexes and constraints.

## 51. Impact on Batch Deletions and Jobs

A job soft-deleting millions of rows has options:

- Iterate entities and call `remove()`: preserves ORM lifecycle/cascades, but can incur high SELECT, memory, and round-trip costs.
- HQL bulk mutations: database processes by predicate, though soft-delete semantics/versions/callbacks must be verified.
- Native `UPDATE ... SET deleted=true`: predictable performance, but bypasses ORM lifecycle and cache synchronization.
- Partition/archive/purge strategy: fits massive datasets with long retention.

Never pick HQL/JDBC solely for speed if it skips mandatory events, cascades, or auditing.

When running jobs:

- Chunk by key/cursor when large transactions cause lock contention.
- Record checkpoints and idempotency keys.
- Monitor affected rows and retries.
- Avoid firing duplicate notifications for the same logical deletion.
- Maintain indexes supporting both deletion predicates and subsequent active queries.

## 52. Soft Delete in Multi-Service Architectures

Suppose Customer service soft-deletes an account while Billing service maintains its own read model. `@SoftDelete` on the Customer entity **does not** automatically:

- Publish an event to Billing.
- Evict Billing's caches.
- Mark the read model deleted in search indexes.
- Ensure external APIs stop serving account details.

When downstream sync is needed:

```text
Customer transaction
   |
   +-- soft-delete Customer
   +-- append AccountClosed outbox event
   |
   v
COMMIT
   |
   v
Outbox relay
   |
   +-- Billing consumer: adjust visibility
   +-- Search index consumer: remove index entry
   +-- Analytics consumer: update projection
```

With an outbox, domain updates and events commit in the same local transaction. Consumers must be idempotent and support replay/reconciliation. ORM-level soft delete does not make an entire distributed system consistent immediately.

## 53. Is Soft Delete Suitable for Personal Data?

If a user requests data erasure under privacy regulations, setting `deleted=true` may **not satisfy** actual deletion requirements. Data still exists and can be read via direct SQL, backups, or audit tables.

Before applying soft delete to PII:

- Determine legal basis and retention requirements.
- Distinguish closing an account from erasure/anonymization requests.
- Identify which records must stay for accounting/legal obligations.
- Define purge or anonymization deadlines.
- Review audit tables, replicas, backups, and caches.
- Restrict access to deleted data.

Never turn soft delete into a legal promise that data has been erased from all systems.

## 54. Complete Account Design Example

Suppose the business contract states:

1. Users can close accounts.
2. Closed accounts are hidden from regular user APIs.
3. Billing records remain preserved per policy.
4. Emails can be reused later if eligible.
5. Admins can inspect closure history without bypassing normal ORM visibility.
6. Sensitive data is purged/anonymized after the retention period.

Model:

```text
CustomerAccount (@SoftDelete)
   |
   +-- current account identity
   +-- soft-delete indicator
   |
   +-- AccountClosureEvent
   |     closedBy / closedAt / reason / requestKey
   |
   +-- BillingRecord (separate lifecycle)
   |     immutable billed snapshot
   |
   +-- OutboxEvent
         AccountClosed notification
```

Account-closing transaction:

```java
@Transactional
public void closeAccount(
        long accountId,
        String requestKey,
        String reason) {

    CustomerAccount account =
        accounts.findById(accountId).orElse(null);

    if (account == null) {
        return; // Illustrative idempotent policy.
    }

    closureEvents.save(
        AccountClosureEvent.create(
            accountId, requestKey, reason));

    accounts.delete(account);

    outbox.save(
        OutboxEvent.accountClosed(
            accountId, requestKey));
}
```

This is an illustrative design assuming all three repositories share **the same transaction resource** and that the referenced classes/factory methods are implemented by the application. Real implementations still require authorization, request-key uniqueness, and validation; one snippet cannot replace an entire business workflow.

### 54.1. Read Behavior

```text
CustomerAccountRepository.findById(id)
   -> Not visible after soft deletion

InvoiceRepository.findByCustomerId(id)
   -> Financial records remain visible per permissions

AdminClosureHistoryService
   -> Reads authorized closure events/DTOs

RetentionPurgeJob
   -> Deletes/anonymizes once eligible
```

Clearly separating active data, historical records, and reporting data yields a far cleaner architecture than overloading one `deleted` flag for every purpose.

## 55. Common Pitfalls

| Symptom | Common cause | Resolution |
|---|---|---|
| `@SoftDelete` not found | Hibernate version lacks support or wrong dependency | Check Hibernate version/BOM |
| Row vanishes physically after soft delete | Entity/mapping/delete path skipped feature | Check SQL, version, query path |
| Deleted row appears in native reports | Native SQL missing predicate | Add explicit visibility rule and check auth |
| `find()` returns null after delete while DB row stays | Expected soft-delete semantics | Distinguish ORM visibility from DB existence |
| Soft-deleted Customer breaks Order fetch | Association points to hidden target | Test fetch plan, use snapshot read model |
| Child rows get hard-deleted | Cascaded remove on child lacking `@SoftDelete` | Define lifecycle per entity |
| Duplicate email insert fails after soft delete | Table-wide UNIQUE still includes deleted rows | Choose fitting uniqueness policy/index |
| Restore conflict | Email/slug already reused | Validate uniqueness and policy |
| Cannot re-add collection value | Unique constraint blocks soft-deleted row | Design collection index/row identity |
| Switching ACTIVE/DELETED hides everything | Indicator semantics not migrated | Backfill accurately and test |
| Nullable Boolean column hides rows | Three-valued predicate logic | Backfill, `NOT NULL`, and default |
| Version/callbacks behave unexpectedly | Assumed soft-delete UPDATE acts like ordinary update | Test generated SQL/lifecycle |
| Cache still serves old object | Native writer bypassed invalidation | Evict/clear/sync cache |
| Bulk HQL differs from `remove()` | Bulk mutations skip per-entity lifecycle | Test/design semantics separately |
| Admin cannot load deleted via repository | Built-in visibility rule | Authorized admin-only SQL/read model |
| `DeletedAt` not populated | `@SoftDelete` manages indicator only | Design separate closure metadata |
| Retried DELETE API throws confusing error | Missing idempotency contract | Pick 204/404 policy and event dedup |
| Table bloats | No retention/purge | Monitor bloat/storage, archive |
| Account deleted yet PII remains | Soft delete is not erasure | Design legal retention/anonymization |

## 56. Safe Adoption Workflow for `@SoftDelete`

**Step 1 — Verify version.** Confirm the Hibernate ORM runtime supports `@SoftDelete` and the strategies/mappings your project needs.

**Step 2 — Define lifecycle.** Does "deleted" mean hidden from ORM, inactive, or truly erased? Do not use soft delete for every business status.

**Step 3 — Pick strategy.** `DELETED` vs `ACTIVE`, column name, and converter matching the schema.

**Step 4 — Manage schema.** Create a non-null indicator with proper defaults, migrate/backfill legacy rows, and add constraints.

**Step 5 — Review unique constraints.** Emails, slugs, external IDs, and collection keys may be blocked from reuse after soft delete without proper indexes.

**Step 6 — Review associations.** Parent/child cascades, deleted `@ManyToOne` targets, `@OneToMany` orphan removal, and collection-table semantics.

**Step 7 — Review read/write paths.** Spring Data CRUD, HQL, Criteria, bulk mutations, native SQL, JDBC, and external integrations.

**Step 8 — Design admin/restore.** Read deleted rows via authorized mechanisms; handle conflicts, versions/caches, and auditing.

**Step 9 — Design retention.** Align soft delete, audit history, anonymization, purge, and backup policies.

**Step 10 — Test on the target DBMS.** Inspect real SQL, transactions, constraints, concurrency, associations, and repository methods.

## 57. Decision Diagram

```text
                     Need to "delete" a record
                                 |
                                 v
                  Must data vanish physically?
                       /                 \
                     YES                  NO
                     |                     |
                     v                     v
              Hard delete/purge      Still need normal
              per retention          ORM access?
                                       /         \
                                     YES          NO
                                     |             |
                                     v             v
                              Business status   Is soft delete
                              (SUSPENDED...)    appropriate?
                                                /       \
                                               YES       NO
                                               |          |
                                               v          v
                                      Hibernate version  Another
                                      has @SoftDelete?   lifecycle model
                                           /     \
                                         YES      NO
                                         |         |
                                         v         v
                                  Use built-in   SQLDelete /
                                  @SoftDelete    legacy filter or
                                  per mapping    upgrade version
                                         |
                                         v
                                 DDL + uniqueness + FK
                                         |
                                         v
                                 Test CRUD/cascade/bulk
                                         |
                                         v
                                Restore / retention / audit
```

## 58. Summary

In supported Hibernate ORM versions (starting in the **6.4** release line), `@SoftDelete` expresses logical deletion policy directly in the mapping. When an entity is removed along eligible ORM paths, Hibernate replaces a physical DELETE with updating the indicator and injects conditions excluding deleted rows into supported ORM queries. `SoftDeleteType.DELETED` treats logical true as deleted; `SoftDeleteType.ACTIVE` treats true as active. Column names and `AttributeConverter<Boolean, T>` can be configured to match the schema.

The big win is eliminating manual coordination between `@SQLDelete` and predicates like `@Where`/`@SQLRestriction`. Yet `@SoftDelete` does not protect native SQL/JDBC, nor does it replace authorization, audit history, long-term archival, or physical erasure under retention policies. Associations, cascades, collection tables, optimistic locking, caching, and bulk HQL must all be verified against your **exact mapping and Hibernate version**.

Two schema decisions are especially critical: **unique constraints** (since deleted rows remain, keys can stay occupied) and **foreign-key/association semantics** (since the database keeps references to rows the ORM may refuse to load). Restoring deleted data requires an authorized workflow handling conflicts and cache synchronization rather than arbitrarily flipping a Boolean.

**Guiding rule:** Soft delete is an ORM data-lifecycle policy; keeping it safe and maintainable long-term requires pairing version-appropriate mappings with migrations, explicit query design, security, retention, and integration tests on the target database.
