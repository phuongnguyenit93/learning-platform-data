# Restoration, Permanent Deletion, and History Retention Requirements

**Soft delete** does not immediately remove a record from the database. Instead, the application marks the record inactive so ordinary business queries no longer display it. This approach opens the door to **restoration (undelete)**, incident investigation, and temporary data retention.

However, "the row is still in the database" does not automatically mean:

- You can restore it via `EntityManager.persist()` as a new entity.
- Unique keys, foreign keys, and collection associations remain compatible.
- Admin queries can view hidden records through the same ordinary repository.
- Hibernate caches and other nodes automatically learn a row was restored via SQL outside the ORM.
- Data can be kept forever regardless of privacy laws, retention periods, legal holds, or permanent erasure requests.
- Envers captured complete history for every change, including bulk/native SQL.
- Hard-deleting from the main table means all PII vanished from audit tables, backups, search indexes, and external systems.

Therefore, you must explicitly design the **data lifecycle**:

```text
               CREATE
                 |
                 v
        +----------------+
        | ACTIVE         |
        | In active use  |
        +----------------+
          |            ^
   soft delete          | restore
          |            |
          v            |
        +----------------+
        | SOFT_DELETED   |
        | Hidden         |
        +----------------+
          |
          | retention expired + eligible for purge
          v
        +----------------+
        | PURGED         |
        | Hard deleted   |
        +----------------+
```

Some systems add `PENDING_DELETION`, `ARCHIVED`, `LEGAL_HOLD`, `ANONYMIZED`, `RESTORE_REQUESTED`, or `PURGE_FAILED`. These states do not necessarily live in one column of one table, yet must be represented clearly in the domain, APIs, and operations.

This lesson spans Hibernate `@SoftDelete`, `@SQLRestriction`/`@Filter` filters, controlled restoration, retention-driven hard deletion, Envers history retention and audit data, foreign keys, unique constraints, concurrency, multi-tenant security, caching, transactional outbox, migrations, and integration tests.

## 1. Distinguishing Business Actions

| Action | Intent | Row in main table | Normal queries | Recoverable? |
| --- | --- | --- | --- | --- |
| Deactivate | Temporarily suspend usage | Present | May still show depending on policy | Usually yes |
| Soft delete | Hide from active business operations | Present, marked | Usually excluded | Yes, if eligible |
| Archive | Move to cold/low-access storage | Present or moved to archive store | Usually absent from main screens | Depends on policy |
| Anonymize | Strip/transform identifying data | Record may remain without PII | Varies | Not necessarily reversible |
| Hard delete / purge | Physically remove data in purge scope | Row is DELETED | Gone | Not guaranteed, aside from policy backups |
| Legal hold | Prevent purging due to valid mandate | Usually kept or stored in controlled store | May be hidden | Per workflow |

**Soft delete is a visibility state of a record, not a license to retain data indefinitely.** A hidden record still requires security, retention, backup, and data-governance management.

### 1.1. "Restore" Is a Domain Operation, Not an Arbitrary SQL Toggle

When restoring an order, account, or document, the application may need to verify:

- Does the requester have permission to restore?
- Is the record actually in a soft-deleted state?
- Is the restoration window still open?
- Is the parent Customer/organization still active?
- Have unique keys (email, slug, external ID) been claimed by someone else?
- Should child records, links, and files be restored alongside it?
- Was the data partially anonymized or purged?
- Does any legal hold, fraud flag, or compliance rule block restoration?
- When are search indexes, caches, and materialized views resynchronized?

Updating a flag is only one step inside that workflow.

## 2. Domain Example: `Customer` and `Document`

Assume an application storing customers and documents:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email VARCHAR(320) NOT NULL,
    display_name VARCHAR(120) NOT NULL,
    deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMP WITH TIME ZONE,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE documents (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    title VARCHAR(255) NOT NULL,
    deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMP WITH TIME ZONE,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT fk_documents_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(id)
);
```

This is illustrative PostgreSQL-style DDL. `deleted_at` can be managed separately by the application or by a compatible Hibernate soft-delete timestamp strategy. **Never configure two mechanisms writing the same indicator without an explicit contract.**

In PostgreSQL, if email only needs to be unique across **active customers**:

```sql
CREATE UNIQUE INDEX uk_customers_active_email
ON customers (tenant_id, lower(email))
WHERE deleted = FALSE;
```

This index allows two rows with the same email as long as at least one is soft-deleted—which directly creates **conflicts during restoration**, analyzed later.

In this multi-tenant model, every native SQL/admin job must filter `tenant_id` accurately. Never rely solely on `id` if the DB model/policy permits duplicate IDs across tenants.

## 3. Hibernate `@SoftDelete`: First-Class Mechanism

Starting in Hibernate ORM 6.4, `org.hibernate.annotations.SoftDelete` supports soft deletion directly. Example using a `deleted` flag strategy:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.SoftDelete;
import org.hibernate.annotations.SoftDeleteType;

@Entity
@Table(name = "customers")
@SoftDelete(
    strategy = SoftDeleteType.DELETED,
    columnName = "deleted"
)
public class Customer {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(nullable = false, length = 320)
    private String email;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Version
    private long version;

    protected Customer() {}

    public Long getId() { return id; }
}
```

When calling `em.remove(customer)` on a managed entity, Hibernate with `@SoftDelete` applies soft-delete semantics instead of physically deleting the row in normal flows.

Conceptually, the SQL looks like:

```sql
UPDATE customers
SET deleted = TRUE
WHERE id = ? AND deleted = FALSE;
```

**This is simulated SQL**, not a promise of exact statement text. Hibernate may add predicates/version/tenant handling or use different syntax depending on mapping, dialect, and version.

Ordinary Hibernate queries against this entity are configured to omit rows marked deleted.

### 3.1. `SoftDeleteType.DELETED` and `SoftDeleteType.ACTIVE`

| Strategy | Meaning of `true` | Meaning of `false` | Typical default column |
| --- | --- | --- | --- |
| `DELETED` | Deleted | Active | `deleted` |
| `ACTIVE` | Active | Deleted | `active` |

Example:

```java
@SoftDelete(
    strategy = SoftDeleteType.ACTIVE,
    columnName = "active"
)
@Entity
public class Account {
    // ...
}
```

Never invert booleans arbitrarily. If a legacy schema has `is_active = 1`, use the `ACTIVE` strategy and an appropriate converter rather than treating it as a `DELETED` flag.

### 3.2. Converters and SQL Types

A converter can be declared:

```java
@SoftDelete(
    columnName = "deleted",
    converter = org.hibernate.type.YesNoConverter.class
)
```

Here the converter maps the boolean soft-delete indicator to `'Y'`/`'N'` per Hibernate/JPA converters—it is not a place to embed permission checks or retention deadlines.

If the DB column is `CHAR(1)`, DDL/constraints must match the converter; if the DB uses native boolean, no converter is needed.

## 4. Timestamp Strategy in Newer Hibernate Versions

Hibernate ORM 7.1+ introduces `SoftDeleteType.TIMESTAMP` for a timestamp-based soft-delete marker:

```java
@SoftDelete(
    strategy = SoftDeleteType.TIMESTAMP,
    columnName = "deleted_at"
)
@Entity
@Table(name = "customers")
public class Customer {
    // ...
}
```

Under this strategy, the concept is typically:

- `deleted_at IS NULL`: active.
- `deleted_at IS NOT NULL`: soft-deleted, storing the deletion timestamp.

Advantage: a single indicator captures **both status and timestamp**, helpful when identifying rows eligible for purge.

### 4.1. Do Not Use Boolean Converters with `TIMESTAMP`

Hibernate Javadoc states `converter` is valid only with `DELETED` or `ACTIVE`; combining a converter with `TIMESTAMP` is unsupported.

Hence, the following is **invalid** under the API contract:

```java
@SoftDelete(
    strategy = SoftDeleteType.TIMESTAMP,
    converter = YesNoConverter.class
)
```

### 4.2. Version Scope

`@SoftDelete` arrived in Hibernate 6.4, yet **do not assume every 6.x release has the `TIMESTAMP` strategy**. Check the `SoftDeleteType` Javadoc for your exact version.

If running Hibernate 6.4/6.5 and needing `deleted_at`, choose manual soft delete or a separate tombstone table rather than copying the `TIMESTAMP` annotation from newer Hibernate and hitting compile errors.

### 4.3. Timestamp Source Must Be Consistent

When the deletion timestamp starts a retention clock, determine:

- Does the timestamp come from the DB clock or application clock?
- Column timezone and precision.
- Time of user request, transaction commit, or SQL execution?
- If the transaction rolls back, does the timestamp stay?
- Does it align with timestamps in audit/outbox tables?

Do not assume `deleted_at` matches exact commit time down to the microsecond if the implementation does not guarantee it.

## 5. Legacy Approach: `deleted` Flag and SQL Restriction

Projects built before `@SoftDelete` often used:

```java
import org.hibernate.annotations.SQLDelete;
import org.hibernate.annotations.SQLRestriction;

@Entity
@Table(name = "customers")
@SQLDelete(sql = """
    UPDATE customers
    SET deleted = TRUE
    WHERE id = ?
    """)
@SQLRestriction("deleted = FALSE")
public class Customer {
    @Id
    private Long id;

    // ...
}
```

Here:

- `@SQLDelete` replaces Hibernate's generated SQL DELETE on certain ORM remove paths with a SQL UPDATE.
- `@SQLRestriction` injects a fixed predicate hiding deleted rows on eligible loads.
- `@SQLRestriction` is a fixed SQL expression that **cannot be toggled per admin request**.
- Custom `@SQLDelete` SQL requires bind parameter/identifier/version ordering matching your mapping/provider; the snippet above is for a simple entity and cannot be copied verbatim for composite IDs/`@Version`.

**Never combine first-class `@SoftDelete` and custom `@SQLDelete` on the same entity without understanding their interaction**; pick one mechanism to own delete semantics.

### 5.1. Legacy Custom SQL Delete Easily Breaks Optimistic Locking

If an entity has `@Version`, custom `@SQLDelete(sql=...)` must handle the version column and parameter positions per your Hibernate version. Omitting the version check can soft-delete a row modified concurrently by another transaction without detecting the conflict.

Use built-in `@SoftDelete` where appropriate, or write integration tests verifying stale versions cannot delete mistakenly.

## 6. Do `@Filter` and `@SQLRestriction` Serve the Same Purpose?

No.

`@SQLRestriction` applies a static SQL predicate that cannot be disabled per request:

```java
@SQLRestriction("deleted = false")
```

Hibernate `@Filter` can be enabled/disabled per Session and accepts parameters per mapping:

```java
@FilterDef(name = "tenantVisibility")
@Filter(
    name = "tenantVisibility",
    condition = "tenant_id = :tenantId"
)
```

Parameter declarations in `@FilterDef` must follow your Hibernate version, such as `@ParamDef(name="tenantId", type=Long.class)` in modern versions.

Combining a tenant filter with a deleted filter requires thorough testing across:
- Load by identifier (`find`/`getReference`).
- Eager/lazy to-one associations.
- Collection initialization.
- Native queries.
- Current Persistence Context.
- Query caches.

Never assume all Hibernate versions apply filters identically across every load path. Never use filter toggling as the sole authorization mechanism.

### 6.1. When Admins Need to See Deleted Rows Too

With `@SoftDelete` or static `@SQLRestriction`, normal repositories/entity queries are not designed as an easy `includeDeleted=true` toggle.

Better approaches:

- A native SQL/admin JDBC repository with explicit queries and authorization.
- A read-only projection/DTO from the real table for admin functions.
- A dedicated persistence model with explicitly designed visibility rules.
- A secured database view for admin screens.
- A dynamic filter design from the start if admin/support toggling is a primary use case, verified across all load paths.

Never try to disable a static predicate via `session.disableFilter("deleted")` when the predicate comes from `@SQLRestriction` or built-in `@SoftDelete`, because those are not dynamic filters with that name.

## 7. `EntityManager.remove()` Is Not a Restoration API

Hibernate flow:

```java
Customer customer = em.find(Customer.class, 42L);

em.remove(customer);
em.flush();
```

With `@SoftDelete`, the row stays in the DB with a deleted marker, yet at the ORM level the entity went through the remove lifecycle.

After commit:

```java
em.find(Customer.class, 42L);
```

in a fresh EntityManager normally **cannot see** the soft-deleted row.

There is no standard JPA API like:

```java
em.restore(customer); // Does not exist on standard EntityManager.
```

And calling:

```java
em.persist(customer);
```

on an object already holding an ID is not an undelete tool. It may be treated as detached, rejected, or attempt a duplicate primary-key INSERT depending on lifecycle/config.

### 7.1. Why Is Restoration Harder Than Soft Delete?

ORM `remove()` transitioned the object lifecycle to removed; the entity is no longer visible to ordinary entity queries. To restore, you need an access path to **hidden data**, validate business preconditions, and execute an UPDATE.

Do not simply construct a new entity with the same primary key and call `merge()`, because:
- The physical row may still exist.
- The soft-delete mapping filters that row out of loads.
- `merge()` may attempt an insert or throw exceptions depending on provider behavior.
- Cascades may mutate the object graph unexpectedly.
- Query/collection caches and versions remain unhandled.

Design explicit restoration operations instead of relying on implicit ORM state transitions.

## 8. Restoring via Conditional UPDATE

With a boolean `deleted` schema and `@Version`, a restore command can be native SQL:

```sql
UPDATE customers
SET deleted = FALSE,
    deleted_at = NULL,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :id
  AND tenant_id = :tenantId
  AND deleted = TRUE
  AND version = :expectedVersion;
```

If affected row count = 1, the restore updated the DB row within the current transaction.

If count = 0, reasons may include:
- Row does not exist.
- Wrong tenant.
- Row was not soft-deleted.
- Stale version.
- Row already purged.
- Constraints or row-level security blocked the update.

**Never infer a single cause solely from `0`.** The API can return a security-neutral `NOT_FOUND_OR_CONFLICT`, logging specifics only to internal audit logs.

### 8.1. Sample Code with JDBC

An admin path can use explicit JDBC:

```java
import javax.sql.DataSource;
import java.sql.*;
import java.util.Objects;

public final class CustomerRestoreDao {

    private final DataSource dataSource;

    public CustomerRestoreDao(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public boolean restore(
            long tenantId,
            long customerId,
            long expectedVersion
    ) throws SQLException {
        String sql = """
            UPDATE customers
            SET deleted = FALSE,
                deleted_at = NULL,
                version = version + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
              AND tenant_id = ?
              AND deleted = TRUE
              AND version = ?
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps =
                 connection.prepareStatement(sql)) {

            ps.setLong(1, customerId);
            ps.setLong(2, tenantId);
            ps.setLong(3, expectedVersion);

            return ps.executeUpdate() == 1;
        }
    }
}
```

This is a **DAO illustrating only the SQL portion**, not a complete production restore service: transaction management, permissions, cache invalidation, and domain checks must live outside it.

Inside Spring-managed transactions, prefer `JdbcTemplate`/`NamedParameterJdbcTemplate` bound to the same `DataSource` and transaction manager so the UPDATE participates in the same transaction as audits/outbox writes. Calling `dataSource.getConnection()` directly does not automatically enlist in Spring/JPA transactions without proper connection integration.

### 8.2. Timestamp Strategy

When using `@SoftDelete(strategy=TIMESTAMP, columnName="deleted_at")`, the update focuses on:

```sql
UPDATE customers
SET deleted_at = NULL,
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenantId
  AND deleted_at IS NOT NULL
  AND version = :expectedVersion;
```

The boolean and timestamp examples in these two sections **must not be mixed blindly**. Choose one indicator semantic for the actual entity.

## 9. Pre-Restore Validation Checks

A reliable workflow:

```text
RESTORE request
      |
      v
Authorize actor + tenant
      |
      v
Load deleted row via admin access path
      |
      v
Check deleted state, age, legal holds, purge status
      |
      v
Check parent/children + unique conflicts
      |
      v
Conditional UPDATE in transaction
      |
      v
Write audit/outbox event in same transaction
      |
      v
COMMIT
      |
      v
Invalidate/reindex/publish
```

Never run just:

```sql
UPDATE customers SET deleted = false WHERE id = ?;
```

because it skips tenant, version, authorization, and concurrency checks.

### 9.1. In-Transaction Validation Does Not Replace Unique Constraints

A service might check:

```sql
SELECT COUNT(*)
FROM customers
WHERE tenant_id = ?
  AND lower(email) = lower(?)
  AND deleted = false;
```

before allowing restore. Yet another concurrent transaction can INSERT the same email right after that check.

The database `UNIQUE` index must still serve as the final guardian. The service catches unique violations and returns an appropriate conflict rather than trusting prechecks alone.

## 10. Unique Constraints When a Record Is Restored

Suppose:

```text
Customer#42: email=an@example.org, deleted=true
Customer#99: email=an@example.org, deleted=false
```

With a partial unique index:

```sql
CREATE UNIQUE INDEX uk_active_email
ON customers (tenant_id, lower(email))
WHERE deleted = FALSE;
```

both rows currently coexist validly. However:

```sql
UPDATE customers SET deleted = FALSE WHERE id = 42;
```

violates uniqueness.

A restore API needs an explicit policy:
- Reject the restore and require changing the email first.
- Restore into `PENDING_REVIEW` status without activating the old identity/email yet.
- Route conflicts to manual resolution.
- Assign a new email after ownership verification.
- Never merge two customer identities automatically.

### 10.1. Global Uniqueness Has a Different Trade-Off

If the database enforces:

```sql
UNIQUE (tenant_id, email)
```

across deleted rows too, a deleted record's email can never be reused. That simplifies restoration yet may clash with products allowing email re-registration.

Neither choice is universally right; define the business meaning of "delete" and "identity reuse".

### 10.2. Composite Unique with a Deleted Flag Is Often Insufficient

A design:

```sql
UNIQUE (tenant_id, email, deleted)
```

permits at most **one** deleted record per email. If history involves creating and deleting the same email multiple times, this constraint breaks.

A partial unique index for active rows usually expresses intent far more cleanly on PostgreSQL. On other DBMSs, use generated columns, functional indexes, or matching patterns.

## 11. Concurrency Between Restore, Delete, and Update

Two requests:

```text
T1: restore Customer#42
T2: purge Customer#42
```

Or:

```text
T1: restore Customer#42
T2: rename Customer#42 / change email
```

If SQL statements lack state/version preconditions, whichever transaction finishes last can overwrite the intent of the earlier operation.

A conditional restore:

```sql
UPDATE customers
SET deleted = FALSE, version = version + 1
WHERE id = :id
  AND deleted = TRUE
  AND version = :expectedVersion;
```

acts as **compare-and-set**. The affected row count detects conflicts.

Purging should also evaluate state/retention/hold conditions inside the same transaction rather than checking earlier and issuing an unconditional DELETE.

### 11.1. When Does Pessimistic Locking Fit?

You can use `SELECT ... FOR UPDATE` on hidden rows via native SQL/admin repositories when complex restore/purge decisions must be serialized. However:
- The query must lock the exact DB row and transaction.
- Never hold locks across network service calls.
- Deadlocks and timeouts can still occur.
- Locks do not replace DB unique constraints.

For simpler workflows, conditional UPDATEs + unique indexes + optimistic versions are usually sufficient and scale better.

## 12. Persistence Context and Caches After Restoration

A request may have loaded Customer before someone else soft-deleted/restored it. `EntityManager` keeps an L1 identity map of managed entities.

If restoration runs via native/JDBC SQL:

```java
jdbcTemplate.update("UPDATE customers SET deleted = FALSE ...");
```

Hibernate **does not automatically invoke entity lifecycle setters/dirty checking** on already-loaded objects, and an older EntityManager may hold state out of sync with the updated database.

After the operation completes:
- If the context holds pending changes, decide whether to flush before clearing.
- `em.clear()` detaches managed entities in **that context**.
- `em.refresh()` should only be used when the entity can validly load and semantics fit.
- Closing/opening a fresh EntityManager isolates the identity map.
- Second-level cache and query cache must be handled separately.

### 12.1. `Cache.evict` by ID

With Hibernate L2 caching:

```java
EntityManagerFactory emf = ...;

emf.getCache().evict(Customer.class, customerId);
```

Evicting by ID is narrower than `emf.getCache().evictAll()`.

If documents/collections cache association memberships or query caches store active customer counts, invalidate all dependent regions properly.

Native SQL executed through Hibernate may trigger broad invalidation/query-space synchronization depending on API/version. JDBC from another process **never automatically notifies Hibernate**. Never assume evicting one entity key clears search caches, HTTP caches, or distributed nodes.

### 12.2. Multi-Node Impact

Node A restores a row and evicts local L2. Node B still serves stale local cache entries without invalidation propagation. Use a shared coherent cache, event fanout, or appropriate TTLs, and test read-after-write under your consistency policy.

### 12.3. Do Not Call `clear()` to Mask a Failed Transaction

If a SQL restore fails due to a unique constraint, the transaction may no longer be safe to continue. Roll back and discard the context, then handle the conflict in a fresh transaction. `clear()` does not "heal" a failed transaction.

## 13. Dynamic Filters and Query-Layer Restoration

Some apps combine a manual `deleted` flag with Hibernate `@Filter`, letting an admin Session toggle the filter when needed:

```java
Session session = em.unwrap(Session.class);
session.enableFilter("activeOnly");
```

and:

```java
session.disableFilter("activeOnly");
```

However, clearly separate:
- User queries: active only.
- Admin queries: may include deleted rows when authorized.
- Write paths: must honor lifecycle and constraints.
- Security: tenant/role filters must never be disabled arbitrarily by users.

### 13.1. Never Carelessly Toggle Filters on a Shared Session

If an admin request disables a filter and a long-lived Session is later reused for a user request, deleted data can leak.

In web applications, each unit of work should own its own session/context lifecycle with explicit initialization policies. Never store filter state in a Session shared across threads: Hibernate Sessions are not thread-safe.

### 13.2. Native SQL Queries Do Not Automatically Inherit Filters

Example:

```sql
SELECT * FROM customers WHERE tenant_id = :tenantId;
```

lacks `deleted = FALSE`, so native SQL returns deleted rows even while JPQL entity queries hide them.

When native SQL is used on public read paths, write explicit predicates and permission checks. Never treat `@SoftDelete` as a database row-level security policy for all clients.

## 14. Hard Delete/Purge Is a Different Operation from `remove`

For entities with `@SoftDelete`:

```java
em.remove(customer);
```

is designed to **soft delete**, not physically erase rows.

Purging requires a dedicated admin path, usually SQL/JDBC:

```sql
DELETE FROM customers
WHERE id = :id
  AND tenant_id = :tenantId
  AND deleted = TRUE;
```

Yet the snippet above **is not production-ready**. It ignores:
- Retention periods.
- Legal holds.
- FK constraints.
- Audit/outbox records.
- File/blob attachments and external search indexes.
- Transactions and versions.
- Batch limits and locking.
- Retries and idempotency.
- Audit history retention.
- Backups and replicas.

### 14.1. "Permanent Deletion" Is a Scope, Not One SQL Statement

Explicitly define everything a purge covers:
1. Live entity row.
2. Children and join tables.
3. Audit/history rows if policy requires.
4. File/object storage.
5. Search indexes, caches, and materialized views.
6. Export snapshots and analytics datasets.
7. Message/event payloads containing PII.
8. Backups per retention/expiry policy.
9. Other accounts belonging to the same user if applicable.
10. Evidence logs containing no prohibited retained data.

You cannot claim data has vanished **everywhere** simply because `DELETE FROM customers` reported an affected count of 1.

## 15. Retention Policy: How Long to Keep and Why?

Policies vary by data category:

| Data category | After soft delete | After retention expires | Notes |
| --- | --- | --- | --- |
| User profile | Hidden from public reads | Can purge/anonymize | Depends on laws, contracts, purpose |
| Invoice/financial ledger | Protected from arbitrary edits | May require mandatory retention | Distinct from profile |
| Temporary export | Removed from UI | Delete blob promptly | Often has short TTL |
| Security logs | Retain minimum needed | Delete/anonymize per policy | Avoid storing secrets |
| Reference data | Inactive/soft-deleted | Often hard to purge due to FKs/history | Needs domain review |
| Audit revisions | Retained per requirements | Controlled purge/partition/archive | Do not assume kept forever |

Never pick retention numbers just because "Hibernate supports soft delete". Deadlines must come from approved policies, legal/contractual obligations, and organizational risk assessments.

### 15.1. Define When the Retention Clock Starts

It might start from:
- `deleted_at`.
- Official account closure date.
- Contract termination date.
- Last financial activity date.
- Legal hold release date.
- Another business event specified by policy.

Never use `updated_at` as a generic purge clock: technical updates unrelated to deletion can shift deadlines erroneously.

### 15.2. Retention Does Not Mean "Restoration Allowed"

A record may be held for legal retention while **forbidden from being restored** into an active account. `retained=true` and `restorable=true` are two independent decisions.

## 16. Legal Hold: Do Not Purge Under Active Holds

A simple model:

```sql
CREATE TABLE data_holds (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    subject_type VARCHAR(60) NOT NULL,
    subject_id BIGINT NOT NULL,
    hold_reason VARCHAR(200) NOT NULL,
    released_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL
);
```

A hold is active while `released_at IS NULL`.

A purge service must verify holds inside the same consistency boundary as the DELETE. Checking separately:

```sql
SELECT ...
-- no hold found
DELETE ...
```

still has a race if another transaction places a hold between those two steps.

### 16.1. Resolving the Legal Hold Race

Options:
- Serialize hold placement and purging via a lock on a stable **parent/control row**.
- Use DB constraints/triggers blocking purges while active holds exist.
- Use a shared control table and transaction protocol.
- Use conditional DELETE inside a transaction with matching locking/isolation.
- Use a delete queue with a final approval step.

Test the actual race between placing a hold and purging rather than testing only isolated single requests.

**Never declare it race-safe simply because `NOT EXISTS` is written** if another workflow can concurrently insert a hold without sharing a compatible locking/transaction protocol.

## 17. Purge Only Eligible Records

A query to **list** candidates:

```sql
SELECT c.id, c.tenant_id
FROM customers c
WHERE c.deleted = TRUE
  AND c.deleted_at < :cutoff
  AND NOT EXISTS (
      SELECT 1
      FROM data_holds h
      WHERE h.subject_type = 'CUSTOMER'
        AND h.subject_id = c.id
        AND h.tenant_id = c.tenant_id
        AND h.released_at IS NULL
  )
ORDER BY c.deleted_at, c.id
LIMIT :batchSize;
```

This is PostgreSQL-style SQL using application parameters.

Notes:
- `deleted_at` must be non-null on purgeable rows.
- `:cutoff` is computed from policy, not an arbitrary hard-coded value.
- Match subject type, tenant, and hold scope accurately.
- Candidates may change between `SELECT` and `DELETE`.
- Do not put `LIMIT` on a large `DELETE` if your DBMS/dialect does not support that syntax directly.

### 17.1. Recheck Conditions at DELETE Time

After selecting candidates, the per-ID/chunk DELETE should repeat critical conditions:

```sql
DELETE FROM customers c
WHERE c.id = :id
  AND c.tenant_id = :tenantId
  AND c.deleted = TRUE
  AND c.deleted_at < :cutoff
  AND NOT EXISTS (
      SELECT 1
      FROM data_holds h
      WHERE h.subject_type = 'CUSTOMER'
        AND h.subject_id = c.id
        AND h.tenant_id = c.tenant_id
        AND h.released_at IS NULL
  );
```

Even so, as noted above, protecting against concurrent hold creators still needs an appropriate transaction/locking protocol.

### 17.2. Keyset Pagination for Purge Jobs

When tables hold many deleted rows and a job reads while deleting, avoid incrementing `OFFSET` over a shrinking set. Scan by `(deleted_at, id)` or a stable ID depending on indexes:

```sql
WHERE deleted = true
  AND deleted_at < :cutoff
  AND id > :lastProcessedId
ORDER BY id
LIMIT :batchSize
```

Handle concurrent changes, checkpointing, and idempotency. If IDs are not monotonically ordered or span tenants, use a keyset tuple like `(tenant_id, id)` or an appropriate composite key.

## 18. Delete in Chunks Instead of One Giant Transaction

A single statement:

```sql
DELETE FROM customers WHERE deleted = TRUE;
```

can:
- Run for hours and hold transaction resources.
- Cause lock waits.
- Generate massive WAL/redo/undo logs.
- Trigger unintended FK cascades.
- Spike replication lag.
- Make it hard to control exactly which rows stay.
- Delete rows still inside their retention period.

A purge worker should:
1. Select a small eligible batch.
2. Lock/claim work if multiple workers run.
3. Delete children/attachments per dependency policy.
4. Delete parents conditionally.
5. Record events/receipts in the proper transaction.
6. Commit.
7. Checkpoint and retry idempotently.
8. Monitor lock waits, DB load, and error rates.

### 18.1. Per-Chunk Commits Have Trade-Offs

If chunk 1 commits and chunk 2 fails, chunk 1 stays physically deleted. This is intentional **partial success**, not all-or-nothing atomicity.

Maintain job state/idempotency and resumability rather than blindly re-running everything.

## 19. Foreign Keys: When the Parent Is Soft-Deleted, What Happens to Children?

Suppose:

```text
Customer#42
  ├── Document#101 (active)
  ├── Document#102 (soft-deleted)
  └── Document#103 (active)
```

Soft-deleting Customer#42 leaves the row intact, so FKs from Documents keep a physical target. Still, **business rules may want documents hidden alongside the customer**.

Two models exist:

**Model A — Explicit Cascading Soft Delete**
- When the customer is soft-deleted, the service also marks each document deleted.
- Restoration can decide which documents to recover.
- Record *why* a document was deleted to avoid resurrecting documents deleted independently earlier.

**Model B — Parent-Dependent Visibility**
- Documents stay active in DB rows, yet public queries only return them if the customer is also active.
- Restoring the customer makes documents visible again without touching child rows.
- Avoids updating many child rows, yet every read path must enforce parent visibility and tenant predicates.

You cannot pick either model simply by writing `cascade = CascadeType.REMOVE`. ORM cascades belong to entity removal lifecycles, whereas business visibility must be designed explicitly.

### 19.1. Restoring the Parent Must Not Blindly Restore Every Child

Suppose Document#102 was deleted independently by a user before the customer was soft-deleted. If restoring the customer blindly runs `UPDATE documents SET deleted=false WHERE customer_id=42`, Document#102 resurfaces unexpectedly.

Track `deletion_reason`, `deleted_by_operation_id`, or an event history rich enough to distinguish:
- Child soft-deleted due to parent.
- Child soft-deleted independently.
- Child purged/anonymized.
- Child no longer valid per policy.

Restoration plans must rely on that metadata rather than blind cascades.

## 20. Permanently Deleting Parents and FK Dependencies

Hard-deleting Customer may be blocked by FKs while Documents still reference it.

Options:

| Approach | When appropriate | Trade-offs |
| --- | --- | --- |
| `RESTRICT` / `NO ACTION` | Must protect child data | Parent cannot purge while children exist |
| `ON DELETE CASCADE` | Children completely owned by parent with matching delete policy | Chain deletion; requires audit/retention checks |
| `ON DELETE SET NULL` | Children live independently and FK is nullable | Loses direct parent link |
| Delete children first, then parent | Controlled dependency pipeline | Multiple SQL statements/transactions, strict order |
| Anonymize parent, keep ID | Must keep ledgers/historical references | Not a full hard delete |
| Archive immutable snapshot | Must retain records while stripping unneeded PII | Extra storage and retention policy |

**An FK `ON DELETE CASCADE` does not generate Envers revisions for each child** when the database deletes rows directly outside Hibernate's lifecycle.

Never turn on physical cascades just to silence a `ConstraintViolationException` without reviewing historical and retention needs.

## 21. Soft Delete on Join Tables and Collections

Hibernate `@SoftDelete` supports entities and certain collection mappings, such as `@ElementCollection` or `@ManyToMany` join-table rows depending on annotation target and version.

Conceptual example:

```java
@ElementCollection
@CollectionTable(
    name = "customer_tags",
    joinColumns = @JoinColumn(name = "customer_id")
)
@SoftDelete(columnName = "deleted")
private Set<String> tags;
```

On collection tables, soft delete applies to **link rows / collection elements**, not the entire Customer entity.

### 21.1. `@OneToMany` Is Not a Join Table

In `@OneToMany(mappedBy="customer")`, the child is its own entity. If children need soft-delete lifecycles, configure mappings/policies on the child; do not assume placing `@SoftDelete` on `@OneToMany` shares `@ManyToMany` join-row semantics.

### 21.2. Restoring Collection Memberships Is Trickier Than Entity Rows

If a `customer_tags` link was soft-deleted, re-adding the same tag can:
- Attempt to insert a new row.
- Violate the link's unique key.
- Fail to revive the older row.
- Create duplicate rows representing the same logical link in differing states.

Test your exact mapping when collection membership restoration is required. For important link history, an explicit join entity (`CustomerTagAssignment`) with its own ID, status, reason, and timestamps is often easier to manage than implicit many-to-many.

## 22. Filtering Children by Parent: Why Load-by-ID Needs Testing

`@SQLRestriction("deleted = FALSE")` on Document hides self-deleted documents. Yet when parent Customer is soft-deleted, Document's own column may still say active.

Query example:

```hql
select d
from Document d
where d.id = :documentId
```

if restrictions sit only on Document, parent status **does not automatically become a uniform policy** across every load path.

Test:
- `find(Document.class, id)`.
- JPQL/HQL queries.
- Fetch joins to Customer.
- Lazy `document.getCustomer()`.
- Native SQL.
- Collection loads.
- Multi-tenant filters.
- Second-level caching.
- Hibernate version-specific to-one behavior.

Never assume every path fetching a child enforces `parent.deleted=false` just because one repository method does.

## 23. Soft Delete and Optimistic Locking

An entity:

```java
@Version
private long version;
```

helps Hibernate catch lost updates during managed updates.

However, restores/hard purges via JDBC must implement version semantics **themselves** when needed:

```sql
UPDATE customers
SET deleted = false, version = version + 1
WHERE id = :id
  AND tenant_id = :tenantId
  AND deleted = true
  AND version = :expectedVersion;
```

Without incrementing version, a previously loaded detached entity could be merged/updated under stale assumptions without noticing lifecycle changes occurred.

### 23.1. Native Bulk SQL Bypasses ORM Lifecycles

Hibernate/JPA does not automatically invoke per-entity callbacks, Envers listeners, or `@Version` checks row by row when you run custom native/bulk SQL.

Handle explicitly:
- Version predicates/increments.
- Explicit audit events.
- Cache invalidation.
- Transaction state checks.
- Ownership/tenant predicates.

Never assume `@PreUpdate` fires when `JdbcTemplate` restores rows.

## 24. Envers: Keeping History Differs from Keeping Soft-Deleted Rows

Hibernate Envers records audit revisions for `@Audited` entities when changes flow through lifecycles Envers supports.

```java
import org.hibernate.envers.Audited;

@Entity
@Audited
@SoftDelete(columnName = "deleted")
public class Customer {
    // ...
}
```

When an entity is removed via Hibernate, at the ORM level it is a **delete lifecycle event** even though the DB row only updates its soft-delete indicator.

An audit setup may record `RevisionType.DEL` on soft delete, yet exact audit flags, snapshots, and SQL must be tested on your **actual Hibernate + Envers versions**.

Never assume `@SoftDelete` automatically turns every tombstone/restore/hard delete into a complete, business-meaningful audit revision chain.

### 24.1. Data Needed at Restore Time

Envers helps with:
- Reading entity fields at prior revisions.
- Inspecting states an entity held across its lifecycle.
- Querying audited relationship history.
- Investigating changes made via Hibernate.

Yet Envers does not replace:
- Domain events like `CustomerRestored`.
- Actor/reason/approval workflows.
- Retention periods and legal holds.
- Hard purge audit receipts.
- Events caused by external JDBC or bulk SQL.

### 24.2. Does a Native SQL Restore Create an Envers Revision?

Normally **no**. Direct JDBC SQL bypasses Envers's managed entity listeners. When a service restores via direct SQL, write a separate audit/outbox record or database-level audit mechanism to preserve a restoration trail.

Never insert directly into Envers `_AUD` tables without fully understanding revision numbering, audit strategies, delete semantics, and composite keys. Maintaining a dedicated **business audit log** for restore/purge operations is often cleaner.

## 25. Soft Delete, Envers, and Purged State

Example audit database:

```text
customers:
  Customer#42 deleted=true

customers_AUD:
  REV1 ADD
  REV5 MOD
  REV9 DEL
```

After hard-DELETING Customer#42:

```text
customers:
  Customer#42 gone

customers_AUD:
  may still contain REV1/REV5/REV9
```

**Purging the main table does not automatically purge audit tables.**

If the goal is completely erasing personal data within controlled systems, evaluate Envers history too. Conversely, some businesses/policies require keeping partial history without retaining active profiles.

### 25.1. Hard-Purging Audit Tables Can Break the Historical Graph

Deleting all `Customer_AUD` rows for Customer#42 can leave an earlier `Order_AUD` pointing to Customer#42 unable to resolve its historical target.

Options:
- Retain customer audit rows while anonymizing fields marked for erasure, if policy allows.
- Retain a minimal tombstone/key record.
- Decouple financial/legal snapshots from PII.
- Replace historical references with immutable non-PII business identifiers.
- Define separate retention timelines for customer profiles vs financial records.

Never turn on `ON DELETE CASCADE` from audit tables to live entities just to "auto-clean" on purge. Audit references and historical integrity require deliberate design.

## 26. History Can Live in Many Places

A real system often spans:

```text
Primary DB
   ├─ customers (live + soft-deleted)
   ├─ documents
   ├─ _AUD / REVINFO (Envers)
   └─ outbox / audit events

Object storage
   └─ document files, thumbnails

Search
   └─ customer/document indexes

Analytics
   └─ warehouse, exports, materialized views

Infrastructure
   └─ backups, replicas, snapshots, logs
```

A "purge request" requires an inventory of all systems storing copies per policy.

### 26.1. Avoid Storing PII in Purge Evidence Logs

Logs proving a purge completed may only need:

```text
deletion_request_id
subject_type
hashed_or_internal_subject_reference
tenant_id
policy_version
started_at / completed_at
status
approved_by_role
error_code
```

Never copy full user emails, addresses, or JSON payloads into an "evidence log" just to prove deletion—doing so defeats the purpose of purging.

## 27. Anonymization Differs from Physical Deletion

For example, an invoice must retain financial totals while stripping the buyer's name/email from the main table.

You can transform:

```text
customer_name = "An Nguyen"
customer_email = "an@example.org"
```

into:

```text
customer_name = "REDACTED"
customer_email = NULL
```

with compatible constraints and schema.

However:
- If email is `UNIQUE`/`NOT NULL`, schema/migrations must accommodate it.
- Names may still linger in audit tables, JSON payloads, or outbox logs.
- A pseudonym or email hash **can still be personal/linkable data** depending on context.
- Reversible encryption is not equivalent to anonymization.
- Once irreversibly anonymized, full "restoration" is no longer possible.

### 27.1. Keep a Minimal Snapshot

For historical documents/orders, you often only need:
- Document number.
- Date/time.
- Amount.
- Payment status.
- Properly pseudonymized buyer identifier per policy.

There is no need to retain the entire Customer object graph.

## 28. Backups: Never Promise Instant Erasure Everywhere

After hard deletion on the primary DB:
- Replicas apply changes via replication.
- Point-in-time recovery/WAL logs retain older data within their retention window.
- Older backups still hold deleted records.
- Logs, exports, and analytics pipelines may hold copies.

Deletion policies must document:
- Backup retention and expiry windows.
- Restore procedures ensuring backups never "resurrect" purged data.
- Re-applying deletion tombstones after disaster recovery where needed.
- Encryption/key lifecycles and crypto-erasure limits.
- Verifiable audit evidence.
- Rules forbidding using backups as ordinary queryable stores.

Never claim data is gone from every system without verifying retention, replication, and backup pipelines.

## 29. Tombstones and Deletion Request Tables

When a live row is purged, systems may still need to remember that ID was deleted to block replay/reimports.

A minimal tombstone table:

```sql
CREATE TABLE purge_tombstones (
    subject_type VARCHAR(60) NOT NULL,
    tenant_id BIGINT NOT NULL,
    subject_id BIGINT NOT NULL,
    purge_request_id VARCHAR(100) NOT NULL,
    purged_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (subject_type, tenant_id, subject_id)
);
```

Tombstones must not contain the PII that the purge aimed to erase.

Benefits:
- Prevents imports/replays from recreating deleted subjects accidentally.
- Serves as job checkpointing and idempotency tracking.
- Helps search/external sync consumers process deletion events.
- Provides a minimal trail.

Tombstone retention still needs its own policy; storing less data does not justify keeping it forever unexamined.

## 30. Transactional Outbox for Restore/Purge Events

A restore service updates the DB and notifies downstream systems:

```text
Restore Customer#42
    |
    +-- UPDATE customers SET deleted=false ...
    |
    +-- INSERT outbox(
          event_type='CustomerRestored',
          subject_id=42,
          event_id=...
        )
    |
    v
DB COMMIT
    |
    v
Outbox relay -> search/cache/other services
```

Writing the outbox record inside the same DB transaction avoids committing DB state and crashing before emitting the event.

For purges, you can:
- Record the request, preconditions, and progress.
- Hard-delete live rows via worker batches.
- Write minimal completion/tombstone/outbox metadata in the matching transaction.
- Relay notifications to object storage, search, and analytics workers.
- Mark the overall request completed **only once required steps meet their conditions**.

### 30.1. Outbox Does Not Guarantee Exactly-Once Delivery

Relays can republish events if crashing between publish and acknowledgment. Consumers must be idempotent by `event_id` or deletion request ID.

Purge events should avoid carrying PII slated for deletion. Consumers only need identifiers/tombstones sufficient to delete their local copies per policy.

### 30.2. Never Make Network Calls Inside JPA Callbacks to Delete Files Immediately

`@PostRemove`/Hibernate `POST_DELETE` can execute before DB commit. If you immediately delete an object-storage file and the transaction rolls back, the DB keeps the record while the file is lost.

Use an outbox or post-commit workflow with compensation and retries.

## 31. Are Bulk Soft Deletes and Bulk Purges Audited?

A statement:

```java
em.createQuery("""
    update Customer c
    set c.status = :status
    where c.tenantId = :tenant
    """)
    .setParameter("status", "INACTIVE")
    .setParameter("tenant", tenantId)
    .executeUpdate();
```

is bulk DML. It does not invoke per-entity `@PreUpdate`/Envers handlers for every row like mutating managed entities.

A native query:

```sql
UPDATE customers SET deleted=true WHERE tenant_id=:tenantId;
```

also lacks full lifecycle, version, cache, and audit semantics of `em.remove(entity)`.

**Do not confuse**:
- ORM `remove` with built-in `@SoftDelete`.
- Bulk HQL/JPQL `DELETE`.
- Bulk HQL/JPQL `UPDATE`.
- Native SQL `DELETE`/`UPDATE`.
- JDBC from external processes.
- Database `ON DELETE CASCADE`.

Depending on Hibernate version, some bulk operations may be rewritten to handle soft-deletable entities, yet never treat that as a guarantee of full per-row Envers auditing or custom policy enforcement. Test actual SQL and `@SoftDelete` interactions before running in production.

## 32. Soft Delete and Row-Level Security (RLS)

Hibernate filters and annotations live in the application/ORM. Writers or readers outside Hibernate can bypass soft-delete predicates.

PostgreSQL Row-Level Security can help ensure DB users only see matching tenant/eligible rows, yet:
- RLS policies depend on DB roles and session context.
- Admin/maintenance roles may need controlled bypass privileges.
- DB soft deletion interacts with RLS `UPDATE`/`DELETE` policies.
- A `SELECT` policy limited to active rows can hide deleted rows from admins trying to restore unless a separate admin role/policy exists.
- RLS does not replace domain rules or retention.

Never enable a sample RLS policy assuming every `UPDATE`/`DELETE` is safe. Test under real DB roles across restore and purge flows.

## 33. Authorization: Who Can Restore and Purge?

Distinguish permissions:

| Permission | Example actor | Risk |
| --- | --- | --- |
| Soft delete own document | Owner | Might delete shared data |
| Restore own document | Owner within grace window | Re-exposes previously hidden data |
| Restore customer account | Support/admin after verification | Identity takeover or bypassing fraud flags |
| Purge record | Approved retention worker | Irrecoverable deletion |
| Override legal hold | Strictly controlled special role | High compliance risk |
| Read deleted data | Authorized admin/auditor | PII exposure |

Never trust roles or tenant IDs taken directly from request bodies. User-facing APIs must not reveal the existence of deleted rows in other tenants through overly detailed `CONFLICT` messages.

### 33.1. Two-Person Approval When Needed

For high-impact data, consider requiring:
- A purge requester.
- An approver.
- A least-privilege job executor.
- PII-free audit evidence.
- A dry-run report before execution.

That is a governance workflow, not a Hibernate annotation.

## 34. API Contracts for Restore and Purge

Example endpoints:

```text
POST /api/customers/{id}/restore
POST /api/customers/{id}/deletion-requests
GET  /api/deletion-requests/{requestId}
```

Avoid exposing hard delete directly like:

```text
DELETE /api/customers/{id}?force=true
```

to public clients; hard purging should be an authorized, stateful, idempotent workflow.

### 34.1. Restore Outcomes

| Scenario | Recommended outcome |
| --- | --- |
| Deleted row restored | `200`/`204` per API contract |
| Already active on repeated request | Idempotent `200`/`204` or `409` per policy |
| Unique key conflict | `409` with message leaking zero cross-tenant data |
| Waiting period incomplete | `409`/`422` per API policy |
| Restore window expired / purged | `404`/`410` or neutral domain error |
| Insufficient permissions | `403`/`404` per security policy |
| Concurrent version mismatch | `409`/`412` when preconditions/versions used |
| Database temporarily unavailable | `5xx`/retry with idempotency |

Standardize HTTP codes per product; this table is illustrative.

### 34.2. Purge APIs Are Typically Asynchronous

When purging spans DB, object storage, search, and analytics:

```text
202 Accepted
{
  "requestId": "delreq-..."
}
```

States may include:
- `REQUESTED`
- `ELIGIBILITY_CHECK`
- `WAITING_RETENTION`
- `BLOCKED_BY_HOLD`
- `PURGING`
- `PARTIAL_FAILURE`
- `COMPLETED`
- `REJECTED`

Never return "permanently deleted" right after enqueueing a request if downstream execution has not finished.

## 35. Migrations When Adding Soft Delete to Legacy Systems

PostgreSQL example migration:

```sql
ALTER TABLE customers
ADD COLUMN deleted BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE customers
ADD COLUMN deleted_at TIMESTAMP WITH TIME ZONE;
```

Steps needed:
1. Choose indicator semantics, nullability, and defaults.
2. Backfill existing rows as active.
3. Update queries/repositories to hide deleted rows per policy.
4. Review unique indexes with deleted rows in mind.
5. Add/update indexes for active queries.
6. Check FKs and cascades.
7. Add retention metadata and legal hold models.
8. Ensure old/new app nodes remain compatible during rolling deploys.
9. Test Hibernate mappings alongside raw SQL/admin paths.
10. Plan rollback or forward remediation if errors occur.

### 35.1. Do Not Add `@SoftDelete` Before Migrating the Column

If Hibernate expects `deleted` before the column exists in the database, startup or queries will fail. In migration-owned schemas, run Flyway/Liquibase before Hibernate validation.

### 35.2. Do Not Rely Only on a Java Default

`boolean deleted=false` in Java does not ensure non-Hibernate SQL writers supply the right default. DB `NOT NULL DEFAULT FALSE` and constraints remain essential.

### 35.3. Migrating from Legacy `@SQLDelete` to `@SoftDelete`

Verify:
- Indicator column name and type are compatible.
- Whether legacy queries rely on `@Where`/`@SQLRestriction`.
- Fetch join, to-one, and filter behavior.
- Collection deletion semantics.
- Cache invalidation.
- Envers event/revision behavior.
- No leftover custom `@SQLDelete` or cascades conflicting with `@SoftDelete`.
- Optimistic locking / versioning.
- Legacy tombstone rows.
- Whether upgrading Hibernate 6.4 → 7.x alters semantics.

Never just swap annotations assuming all restore and purge use cases continue working identically.

## 36. Indexes for Soft-Delete Queries and Purge Jobs

Common query:

```sql
SELECT id, display_name
FROM customers
WHERE tenant_id = :tenant
  AND deleted = false
ORDER BY id;
```

Can benefit from:

```sql
CREATE INDEX idx_customers_active_by_tenant
ON customers (tenant_id, id)
WHERE deleted = FALSE;
```

For purging:

```sql
CREATE INDEX idx_customers_purge_candidates
ON customers (deleted_at, id)
WHERE deleted = TRUE;
```

These are PostgreSQL partial indexes, not portable DDL across all DBMSs.

### 36.1. Do Not Add Indexes Blindly from Looking at SQL

Evaluate:
- Active/deleted ratio.
- Tenant cardinality.
- Index selectivity.
- Query plans and sorting.
- Write volume and index maintenance costs.
- Vacuuming and partitioning.
- FKs and join paths.
- Admin queries needing deleted rows.

A standalone boolean `deleted` column has low cardinality; indexing the actual composite/filtered condition usually helps far more, though it must be measured against real data.

## 37. Dedicated Audit/Event Log for Restore and Purge

Envers history tracks entity state snapshots, whereas restore/purge operations also need actor, reason, request ID, and approval metadata.

Consider creating:

```sql
CREATE TABLE data_lifecycle_events (
    event_id UUID PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    subject_type VARCHAR(60) NOT NULL,
    subject_id BIGINT NOT NULL,
    action VARCHAR(40) NOT NULL,
    actor_ref VARCHAR(100),
    reason_code VARCHAR(100),
    request_id VARCHAR(100),
    occurred_at TIMESTAMP WITH TIME ZONE NOT NULL
);
```

Action values such as:
- `SOFT_DELETE_REQUESTED`
- `SOFT_DELETED`
- `RESTORE_REQUESTED`
- `RESTORED`
- `PURGE_BLOCKED`
- `PURGED`
- `ANONYMIZED`

This table also needs its own retention/PII policy. If `actor_ref` or reason text contains sensitive info, protect it accordingly.

### 37.1. Event Log vs Audit Snapshots

- `Customer_AUD` shows field values at a revision.
- `data_lifecycle_events` records who requested/executed an action and why.
- `purge_tombstones` records that a subject was physically purged.
- Outbox ensures downstream synchronization.

Do not force one table to handle every concern while ignoring each type's distinct transaction and retention traits.

## 38. Integration Test: Soft Delete Hides Row While DB Retains It

With `@SoftDelete` mapping and a properly migrated test database:

```java
@Test
void softDeleteHidesCustomerButKeepsPhysicalRow() {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Customer customer = em.find(Customer.class, customerId);
        assertNotNull(customer);

        em.remove(customer);
        em.flush();

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    } finally {
        em.close();
    }

    EntityManager verify = emf.createEntityManager();

    try {
        assertNull(verify.find(Customer.class, customerId));
    } finally {
        verify.close();
    }

    // Via separate JDBC/admin SQL:
    // assertEquals(true, SELECT deleted FROM customers WHERE id=?);
}
```

Requires `emf`, `customerId`, migrations, JUnit imports, and test isolation. Avoid `try-with-resources` on `EntityManager` on Jakarta Persistence versions where `EntityManager` is not `AutoCloseable`.

**Two distinct assertions:**
- Normal Hibernate reads cannot see the row.
- Raw JDBC queries still see the row with the deleted marker.

Asserting only `find()==null` does not prove soft delete rather than hard delete.

## 39. Integration Test: Restore and Unique Conflicts

Flow:

1. Create Customer#42 with `an@example.org`, commit.
2. Soft-delete Customer#42, commit.
3. Create Customer#99 with the same email (under an active partial unique index), commit.
4. Attempt to restore Customer#42 via conditional UPDATE.
5. Database rejects due to unique constraint.
6. Roll back transaction and verify Customer#42 remains deleted.
7. Resolve conflict per policy and retry restoration.
8. Verify Hibernate `find(Customer#42)` in a fresh context returns expected state.

### 39.1. Test Restore Versioning

- Read `version` of the deleted row via admin SQL.
- Transaction T1 restores with `expectedVersion=3`.
- Transaction T2 attempts restore with `expectedVersion=3`.
- T2 gets affected rows = 0 because deleted flag/version changed.

Never assume Hibernate manages `@Version` automatically for direct JDBC updates.

### 39.2. Test Purged Records

After hard purge:
- `em.find()` returns null.
- Raw SQL finds no row either.
- Tombstone/event evidence shows completed status per policy.
- Restore cannot recreate a new row with the same identity without an explicit data recreation process.

## 40. Integration Test: Associations and Idempotency

Scenario:

```text
Customer#42
  Document#101 soft-deleted independently
  Document#102 active
```

After soft-deleting Customer:
- Under the **cascade model**, Document#102 is deleted with reason `PARENT_DELETED`.
- Document#101 keeps reason `USER_DELETED`.
- Under the **parent visibility model**, Document#102 stays active in its row while public reads hide it due to the deleted parent.

Restoring Customer:
- Document#101 **does not automatically reappear**.
- Document#102 can reappear per the chosen model.
- Search, authorization, and tenant scopes never leak deleted records.

This test requires SQL assertions and API read-path assertions, not just checking JPA cascade annotations.

### 40.1. Retrying Purge Does Not Delete Extra Scope

- Run purge worker for Customer#42 and commit.
- Replay the same request ID.
- Worker checks tombstone/checkpoint and returns idempotent completion.
- Never deletes Customer#99 or another tenant's children.
- Never emits duplicate fake "deleted successfully" lifecycle events if the target is already gone.

## 41. Testcontainers and Production-Like Testing

When production uses PostgreSQL, use Testcontainers PostgreSQL to test:
- Partial unique indexes.
- Boolean/timestamp soft-delete SQL.
- `SELECT ... FOR UPDATE`/locking.
- Transaction isolation.
- FK `ON DELETE` actions.
- Envers audit tables and rollbacks.
- Native UPDATE version behavior.
- Retention candidate indexes.
- Concurrent restore and purge.
- Query filter behavior on exact Hibernate versions.
- Cache invalidation if L2/query caches are enabled.

Simple setup:

```java
@Testcontainers
@SpringBootTest
class LifecycleIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProps(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
        registry.add(
            "spring.jpa.hibernate.ddl-auto",
            () -> "validate"
        );
        registry.add(
            "spring.flyway.enabled",
            () -> "true"
        );
    }
}
```

Requires Spring Boot, JUnit 5, and Testcontainers imports/dependencies; migration files and `Customer` mapping must be on the test runtime classpath. Never use auto-generated H2 schemas to conclude PostgreSQL partial indexes or locking are right.

## 42. Operational Monitoring

Useful metrics:

- Soft-delete request counts, commit successes, and failures.
- Restore attempts, successes, unique conflicts, and stale version conflicts.
- Records eligible for purge yet still present.
- Age of the oldest soft-deleted record under policy.
- Active legal holds and purges blocked by holds.
- Purge throughput and p95/p99 chunk duration.
- Database lock waits, replication lag, and transaction log growth.
- Outbox backlog and downstream deletion retry counts.
- Objects/files/search docs remaining after purge.
- Envers audit table size and retention pressure.
- Cache miss spikes after restore/delete.
- Subjects inadvertently resurrected from backups/imports.

Never log emails, access tokens, or PII payloads when collecting metrics. Use internal IDs and authorized aggregate counts.

## 43. Common Pitfalls

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `persist()` fails to "restore" soft-deleted row | Physical row still exists; removed/detached lifecycle | Conditional admin restore command |
| Admin repository cannot find deleted row | `@SoftDelete`/`@SQLRestriction` hides it | Explicitly authorized native/JDBC read path |
| Restore violates `UNIQUE` | Key already claimed by another active row | Conflict policy + DB unique index |
| API still returns 404 after restore | Stale L1/L2/query cache or un-reindexed search | Fresh context, targeted eviction/events |
| `clear()` drops unrelated changes | Unflushed pending changes | Avoid careless clears; clean transaction boundaries |
| Bulk SQL flips deleted flag without Envers revision | Bypasses per-entity lifecycle | Business audit events / DB auditing |
| Hard DELETE leaves audit rows behind | Audit tables are independent | Retention policy for historical data |
| Hard DELETE blocked by FK | Children still reference parent | Dependency plan, restrict/anonymize |
| Restoring parent revives user-deleted child | Blind cascade restore | Deletion reason/operation ID tracking |
| Purge runs just as legal hold is created | Race during eligibility check | Locking/transaction protocol |
| `DeletedAt` is null on deleted row | Migration/backfill or indicator mismatch | Data validation; unify on one strategy |
| TTI/cache TTL serves stale state | External SQL skipped invalidation | Explicit invalidation + multi-node tests |
| Soft delete does not filter native query | ORM predicates skip raw SQL | Write explicit tenant/deleted filters |
| `@SQLDelete` with `@Version` fails binding | Custom SQL parameter positions wrong | Test/fix SQL or use `@SoftDelete` |
| `@SoftDelete TIMESTAMP` fails to compile | Older Hibernate version | Check `SoftDeleteType` version |
| Partial index works on Postgres, fails on H2 | DB-specific DDL | Test on target DBMS |
| System claims "purged" while file remains | Async delete pipeline unfinished | Job state, checkpoints, inventory |
| Backup restore brings purged data back | Missing tombstone reapplication | Recovery runbook + deletion ledger |
| Public API leaks cross-tenant deleted record | Broken admin path/tenant check | RLS/authorization + tests |
| Giant DELETE locks DB | Unchunked, missing indexes | Keyset batch purge + metrics |
| Pseudonym still identifies user | Linkable hashes/identifiers remain | Privacy assessment, minimization |
| Legally required data purged early | Failed to separate legal retention | Hold/policy enforcement and approvals |
| Cannot restore after anonymization | Irreversible fields erased | Explicitly mark non-restorable in API/lifecycle |

## 44. Per-Use-Case Decision Process

**Step 1 — Define deletion semantics.** Do users want UI hiding, account deactivation, temporary recovery holding, or physical deletion?

**Step 2 — Pick the indicator.** Boolean `deleted`, boolean `active`, timestamp `deleted_at`, or a dedicated state machine. Never keep conflicting columns without invariants.

**Step 3 — Choose Hibernate mapping.** Where fitting, use first-class `@SoftDelete`; for legacy/manual visibility use tested `@SQLRestriction`/`@Filter`. Never confuse native SQL with ORM rules.

**Step 4 — Design read paths.** Public reads hide deleted rows; admin reads require authorization and auditing. Keep ID loads, joins, collections, and caches consistent.

**Step 5 — Design restoration.** Explicit SQL path checking tenant, version, deleted state, conflict resolution, and business rules.

**Step 6 — Define relationship behavior.** Does parent soft delete cascade or affect visibility only? Which children restore, and which stay deleted independently?

**Step 7 — Configure DB constraints/indexes.** Active-row `UNIQUE` semantics, FK actions, versioning, and query/purge indexes.

**Step 8 — Separate retention from restore windows.** Expired restore eligibility does not mean immediate purge eligibility; active retention does not mean restorable.

**Step 9 — Coordinate legal holds.** Locking/check protocols strong enough to avoid purging under concurrent hold creation.

**Step 10 — Define purge scope.** Live rows, children, audits, blobs, search, analytics, backups; never promise "erased everywhere" if gaps remain.

**Step 11 — Record minimal evidence.** Audits/outbox/tombstones holding zero PII violating erasure goals.

**Step 12 — Batch transactions/chunks.** Chunked deletions, retries/idempotency, observability, avoiding giant locks.

**Step 13 — Test the exact stack.** ORM remove vs native SQL, restores, unique conflicts, FKs, Envers, multi-tenancy, caching, concurrency.

**Step 14 — Prepare runbooks.** Alerts for backlogs, legal hold conflicts, backup-restore reapplication, and manual intervention.

## 45. Scenario Exercises

### Exercise 1 — Is `persist()` a Restore?

Customer#42 was soft-deleted, leaving the row in the DB. Can you construct `new Customer(id=42)` and call `em.persist()` to restore it?

**Answer:** No. The physical row still exists; PK/lifecycle conflicts occur. You need a DB-state-aware restore command.

### Exercise 2 — Restore and Uniqueness

A deleted account and an active account share an email thanks to a partial unique index. What happens when restoring the deleted account?

**Answer:** Violates uniqueness unless the conflict is resolved. Restore policies must handle email/identity reassignment before activation.

### Exercise 3 — `@SQLRestriction`

An entity has `@SQLRestriction("deleted=false")`. Will an admin calling `disableFilter("deleted")` see deleted rows?

**Answer:** No. `SQLRestriction` is a static predicate, not that dynamic filter. Use a dedicated admin read path.

### Exercise 4 — Soft-Deleted Parent with Intact Foreign Keys

Customer is soft-deleted while Document keeps its FK to Customer. Does the database auto-delete the child?

**Answer:** Not simply from flipping the parent flag. FK `ON DELETE CASCADE` applies to physical DELETEs, not UPDATEs to a deleted flag.

### Exercise 5 — Parent Restoration

Document#101 was deleted by a user before parent Customer was deleted. Should restoring the parent automatically restore Document#101?

**Answer:** Not by default. Distinguish deletion reasons and scopes.

### Exercise 6 — Retention

Policy requires keeping invoices while erasing user profiles. Should you delete all invoices just to purge the profile?

**Answer:** Not automatically. Keep minimal financial snapshots/anonymized records under separate compliant retention rules.

### Exercise 7 — Legal Hold

A purge job checks there are no holds, and another worker inserts a hold right before `DELETE`. Was the earlier check safe enough?

**Answer:** No. Use a transaction/locking protocol or DB enforcement to eliminate the race.

### Exercise 8 — Envers Restore

You restore via `JdbcTemplate.update(...)`. Does Envers automatically record a `MOD` revision?

**Answer:** No, because direct JDBC bypasses Hibernate Envers per-entity listeners. Write a separate business audit/event record.

### Exercise 9 — Purge and Audit

`DELETE FROM customers WHERE id=42` succeeds. Is `customers_AUD` guaranteed to contain no PII?

**Answer:** No. Audit tables need their own retention/remediation policies.

### Exercise 10 — Cache After Restore

A row is restored, yet Node B still returns 404. Why?

**Answer:** Stale L1/L2/query cache or downstream search state; use targeted invalidation, clean context lifecycles, and multi-node propagation.

### Exercise 11 — Timestamp Strategy

Is `@SoftDelete(strategy=TIMESTAMP, converter=YesNoConverter.class)` valid?

**Answer:** No. Boolean converters are invalid with `TIMESTAMP` under the Hibernate API.

### Exercise 12 — Bulk SQL

Is `UPDATE customers SET deleted=true` across 10,000 rows equivalent to calling `em.remove()` on each Customer?

**Answer:** No. Bulk/native SQL skips identical per-entity callbacks, Envers events, version handling, and cascades.

### Exercise 13 — Backups

The primary DB purged a user, yet last month's backup still contains the user's data. Can you promise erasure from everywhere?

**Answer:** No. Account for backup retention/recovery policies and handling reappearance after backup restores.

### Exercise 14 — Restore Version Conflict

T1 restores successfully; T2 tries restoring with the stale `expectedVersion`. How should T2 respond?

**Answer:** The conditional update affects 0 rows; return an idempotent/conflict response per API policy and reload state in a new transaction if needed.

### Exercise 15 — Admin Security

An API accepts `includeDeleted=true` without checking roles. What is the risk?

**Answer:** Exposing hidden/PII records and cross-tenant data; enforce authorization, tenant checks, and auditing.

### Exercise 16 — Unique Key with Deleted Flag

How many deleted rows with the same email does `UNIQUE(tenant_id, email, deleted)` allow?

**Answer:** Typically at most one when all three match; unsuitable when storing multiple historical deleted duplicates. Partial unique indexes express "unique when active" cleanly on PostgreSQL.

### Exercise 17 — Defining `COMPLETED`

A purge job deleted the DB row while the object-storage file remains undeleted. Should it mark `COMPLETED`?

**Answer:** No, if storage files are within mandatory scope. Use partial/in-progress states, retries, and verification.

### Exercise 18 — Audit Evidence

After purging, should you store the user's raw email inside `purge_tombstones` for reconciliation?

**Answer:** Not by default. Store minimal policy-compliant identifiers/evidence to avoid creating a new PII leak source.

### Exercise 19 — `ON DELETE CASCADE`

The database automatically deletes children when hard-deleting a parent. Does Envers add a `DEL` revision for every child?

**Answer:** No. DB cascades do not pass through ORM per-child entity delete events.

### Exercise 20 — Active or Inactive Entity?

An entity uses `SoftDeleteType.ACTIVE`; the DB field is `active=false`. Is it treated as soft-deleted?

**Answer:** Yes. Under the `ACTIVE` strategy, true means active and false means soft-deleted.

## 46. Official References

- [Hibernate ORM User Guide — Soft Delete](https://docs.hibernate.org/orm/7.1/userguide/html_single/#soft-delete): `@SoftDelete`, boolean/timestamp strategies, entities, and collection tables.
- [Hibernate ORM Javadocs — `SoftDelete`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/annotations/SoftDelete.html): annotation target, indicator column, converters, and strategy.
- [Hibernate ORM Javadocs — `SoftDeleteType`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/annotations/SoftDeleteType.html): `DELETED`, `ACTIVE`, `TIMESTAMP`.
- [Hibernate ORM User Guide — Filtering entities and associations](https://docs.hibernate.org/orm/7.1/userguide/html_single/#pc-filter): `@SQLRestriction`, `@Filter`, associations, and Session visibility.
- [Hibernate ORM Javadocs — `SQLRestriction`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/annotations/SQLRestriction.html): static SQL predicates.
- [Hibernate ORM Javadocs — `SQLDelete`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/annotations/SQLDelete.html): custom delete SQL and mapping constraints.
- [Hibernate ORM User Guide — Envers](https://docs.hibernate.org/orm/7.1/userguide/html_single/#envers): revision auditing and lifecycle/bulk DML limits.
- [Hibernate Envers](https://hibernate.org/orm/envers/): versioning/auditing module and intended usage.
- [Hibernate ORM User Guide — Caching](https://docs.hibernate.org/orm/7.1/userguide/html_single/#caching): L2 cache and query cache behavior.
- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): remove/merge lifecycle, transactions, persistence context, bulk operations.
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): transaction boundaries, rollback, and propagation.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): after-commit application events and limits.
- [PostgreSQL Documentation — Indexes on Expressions](https://www.postgresql.org/docs/current/indexes-expressional.html): `lower(email)` index.
- [PostgreSQL Documentation — Partial Indexes](https://www.postgresql.org/docs/current/indexes-partial.html): unique constraints over active-row subsets.
- [PostgreSQL Documentation — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): FK, UNIQUE, CHECK, and referential integrity.
- [Testcontainers Java — PostgreSQL](https://java.testcontainers.org/modules/databases/postgres/): integration tests on a production-equivalent DBMS.

**Version and operational boundaries:** `@SoftDelete` is Hibernate-specific and gained capabilities across major/minor releases; `TIMESTAMP` is not guaranteed in Hibernate 6.4. `@SQLRestriction`, filters, bulk DML, and to-one association visibility change across versions. Partial unique indexes in the examples are PostgreSQL-specific. Retention, privacy, backups, and legal holds must follow legal/organizational policies rather than any default timeframe dictated by Hibernate.

## Conclusion

**Soft delete is a state in the data lifecycle, not a complete solution for deletion and history retention.** Hibernate `@SoftDelete` hides rows instead of issuing physical DELETEs in the ORM lifecycle, while **restoration** requires a conditional admin path because entities are hidden from normal loads and no standard JPA `restore()` exists. Native/JDBC restores must handle tenants, optimistic versions, unique conflicts, cache invalidation, and auditing themselves.

**Hard purging** is an explicitly authorized, time-bounded workflow: delete only eligible rows, respect legal holds, resolve FKs/children, address audit records/PII and files/search/analytics/backups in scope, and maintain idempotency and monitoring. Envers records ORM revision history yet does not automatically capture native restores, bulk purges, DB cascades, or external writers; audit table retention must be decided independently.

The best designs start from **the business meaning of deletion, restoration, and retention**, and only then select annotations, SQL schemas, transaction protocols, and purge workers. Test active, soft-deleted, restored, and purged states on a real DBMS—including concurrency, multi-tenant authorization, history, and failure paths—before trusting a `deleted` flag to manage the entire data lifecycle.
