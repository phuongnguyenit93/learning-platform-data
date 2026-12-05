# Soft Deletes, TTL, and Record Validity Rules in Spring Data Cassandra

In applications built with **Spring Data Cassandra**, a record still existing in Apache Cassandra is not necessarily allowed to be displayed or used. For instance, a user may have deleted a resource, a login session may have expired, or a verification code may be past its validity window. Good design must clearly separate **business state**, **expiration timestamps**, and Cassandra's **storage cleanup mechanism**.

This lesson belongs to the **Application Design** chapter. It focuses on query-driven table design, Spring Data Cassandra entity/repository mapping, using CQL and `CqlSession` for operations requiring TTL or conditional writes, and managing tombstone costs, consistency, and performance in a distributed system.

## 1. Three Easily Confused Concepts

| Mechanism | Purpose | Typical Implementation | What to Remember |
| --- | --- | --- | --- |
| **Soft delete** | Hide or disable data per business decision while keeping a trail | `deleted`, `deleted_at`, or `status` columns | The row remains in the table; every read and write path must respect the deleted state |
| **TTL (Time To Live)** | Set a lifetime on written data cells | `INSERT/UPDATE ... USING TTL`, `default_time_to_live` | TTL expiration stops data from being returned, then compaction collects it later; not instantaneous physical deletion |
| **Validity condition** | Decide whether data *can be used right now* | `deleted = false`, `status = ACTIVE`, `now < expires_at`, ownership... | A business rule; must be enforced at the point of use |

Suppose a share link has `expires_at = 15:00` and is deleted by the user at `14:45`. From `14:45` onward, the link must no longer be accessible even though TTL was scheduled to expire at `15:00`. Conversely, when the clock reaches `15:00`, the link loses validity even if its data still sits in Cassandra awaiting compaction.

A read rule can be written as:

```text
isVisible(resource, now, requester)
  = resource exists
    AND resource.deleted != true
    AND resource.status == ACTIVE
    AND (resource.expires_at IS NULL OR now < resource.expires_at)
    AND requester is authorized to access resource
```

This rule runs in the service layer after a key lookup. Cassandra does not support arbitrary filtering like a relational database: adding `WHERE deleted = false` or `WHERE expires_at > now()` to an arbitrary query is often invalid or leads to inefficient query plans. **Query shape dictates table shape.**

## 2. Designing Tables from Access Paths

Suppose a service frequently reads a resource by `(tenantId, resourceId)`. Designing one partition per identifier pair keeps lookups explicit and partition sizes bounded:

```sql
CREATE TABLE resources_by_id (
    tenant_id uuid,
    resource_id uuid,
    title text,
    status text,
    deleted boolean,
    deleted_at timestamp,
    expires_at timestamp,
    PRIMARY KEY ((tenant_id, resource_id))
) WITH default_time_to_live = 0;
```

Here, `tenant_id` and `resource_id` together form the **composite partition key**; each pair defines one partition. On creation, the application sets `deleted = false` and `status = 'ACTIVE'`. `deleted` should be initialized consistently, especially when later mutations use `IF deleted = false`.

Query to read one resource:

```sql
SELECT tenant_id, resource_id, title, status, deleted, deleted_at, expires_at
FROM resources_by_id
WHERE tenant_id = ? AND resource_id = ?;
```

If you need to list resources by tenant, the table above **cannot** directly serve queries supplying only `tenant_id` because part of the partition key is missing. You must design an additional read table such as `active_resources_by_tenant`, with a partition-bounding strategy (e.g., time buckets or groups) based on real traffic. On soft delete, the system must update or remove the resource from list tables; asynchronous sync can introduce lag, so opening details or executing actions must still verify the source record.

### Mapping Keys and Entities with Spring Data Cassandra

The condensed example below illustrates mapping a two-part partition key. When implementing, add constructors, getters/setters, and `equals`/`hashCode` for the key class.

```java
@PrimaryKeyClass
public class ResourceKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "resource_id", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID resourceId;

    // Constructors, accessors, equals(), and hashCode()
}

@Table("resources_by_id")
public class Resource {
    @PrimaryKey
    private ResourceKey key;

    private String title;
    private String status;
    private Boolean deleted;

    @Column("deleted_at")
    private Instant deletedAt;

    @Column("expires_at")
    private Instant expiresAt;

    // Constructors and accessors
}

public interface ResourceRepository
        extends CassandraRepository<Resource, ResourceKey> {
}
```

Spring Data Cassandra handles object mapping and repository access. However, entity annotations **do not automatically** append `deleted = false` to every query. The application must structure read paths so validity checks are never skipped.

## 3. Designing Soft Deletes

### 3.1. Flagging Instead of Physical Deletion

Typical soft delete mutation:

```sql
UPDATE resources_by_id
SET deleted = true, deleted_at = ?
WHERE tenant_id = ? AND resource_id = ?;
```

This statement has **upsert semantics** in CQL: if no row exists yet, a plain `UPDATE` can still create cells for that key. Therefore, if the requirement is to delete only a resource that truly exists and is active, use a conditional operation:

```sql
UPDATE resources_by_id
SET deleted = true, deleted_at = ?
WHERE tenant_id = ? AND resource_id = ?
IF deleted = false;
```

`IF` triggers a **lightweight transaction (LWT)** on the target partition. The CQL result includes `[applied]` indicating whether the condition held. LWTs cost more resources and latency than regular writes; use them only when preventing state races, not automatically on every mutation.

Example via the Java Driver alongside Spring Data Cassandra:

```java
SimpleStatement statement = SimpleStatement.newInstance(
    "UPDATE resources_by_id " +
    "SET deleted = true, deleted_at = ? " +
    "WHERE tenant_id = ? AND resource_id = ? " +
    "IF deleted = false",
    Instant.now(), tenantId, resourceId
);

Row row = cqlSession.execute(statement).one();
boolean applied = row != null && row.getBoolean("[applied]");
```

If `applied = false`, do not automatically assume the row was already deleted: it might not exist, might already be deleted, or might not have `deleted = false`. Read current state to craft the business response; repeated deletes can be treated as idempotently successful if the resource is genuinely already deleted.

### 3.2. Blocking Writes After Deletion

Guarding only the `delete` command is not enough. Another write path might accidentally resurrect content or flip `deleted` back to `false`. For resources obeying "once deleted, never updated," competing mutations must follow the same conditional protocol:

```sql
UPDATE resources_by_id
SET title = ?
WHERE tenant_id = ? AND resource_id = ?
IF deleted = false;
```

This requires initializing the deleted flag upon creation and ensuring all relevant write paths obey the rule. An unconditional `INSERT`/`UPDATE` from another process can still break that assumption. If business rules allow restoration, build a dedicated *restore* operation with permission checks, state checks, and read-table updates.

Soft delete is also **not physical deletion of sensitive data**. If retention policies demand hard deletion, implement a hard-delete workflow covering related tables, replicas, indexes/read tables, and operational requirements.

## 4. TTL: Data Lifetime in Cassandra

### 4.1. What Does TTL Affect?

TTL in Cassandra attaches to **non-primary-key data cells written by a mutation**. Do not think of TTL as a Java object lifetime or a scheduled row-deletion job. If you update only one column with a TTL, other columns can remain after that column expires.

```sql
UPDATE resources_by_id USING TTL 600
SET title = 'Temporary Title'
WHERE tenant_id = ? AND resource_id = ?;
```

After roughly 600 seconds, the `title` cell from this mutation expires; `deleted`, `status`, and `expires_at` can remain. Conversely, rewriting a cell without a TTL changes or clears the new value's expiration (unless the table has a default TTL). Therefore, explicitly define **which columns share a lifecycle**.

Example for short-lived data such as temporary sessions or verification codes:

```sql
CREATE TABLE sessions_by_id (
    tenant_id uuid,
    session_id uuid,
    subject_id uuid,
    expires_at timestamp,
    PRIMARY KEY ((tenant_id, session_id))
) WITH default_time_to_live = 0;

INSERT INTO sessions_by_id (
    tenant_id, session_id, subject_id, expires_at
) VALUES (?, ?, ?, ?) USING TTL 900;
```

In this example, all non-primary-key data is written with a 900-second (15-minute) TTL. Once no live cells remain, the row stops appearing in normal read results. Expiration markers stay on disk until appropriate garbage collection runs.

### 4.2. Per-Statement TTL vs. Table Default TTL

- `INSERT ... USING TTL n` or `UPDATE ... USING TTL n`: applies TTL in **seconds** to the values written by that statement.
- `default_time_to_live = n`: sets the table's default TTL when the application omits an explicit TTL; fits when every record in the table shares the same retention policy.
- `TTL(column)` in `SELECT`: reads remaining seconds on a live cell when the column supports TTL; `null` typically means no TTL or no live value to return.
- TTL of `0` on a mutation can write a new value **with no TTL**, depending on the table's default TTL rules; it does not make other existing cells permanent.

Inspecting a cell's TTL:

```sql
SELECT subject_id, expires_at, TTL(subject_id) AS remaining_seconds
FROM sessions_by_id
WHERE tenant_id = ? AND session_id = ?;
```

Do not treat `remaining_seconds` as an exact business clock. TTL depends on write time and node clocks; values can fluctuate across reads. Licensing, billing, or legal validity rules need `expires_at` and a standardized time evaluation.

### 4.3. Writing TTL from a Spring Application

When business logic actively determines each record's lifetime, execute CQL through `CqlSession`. This pairs with repositories for normal reads/mapping:

```java
int ttlSeconds = 900;
Instant now = Instant.now();
Instant expiresAt = now.plusSeconds(ttlSeconds);

SimpleStatement statement = SimpleStatement.newInstance(
    "INSERT INTO sessions_by_id " +
    "(tenant_id, session_id, subject_id, expires_at) " +
    "VALUES (?, ?, ?, ?) USING TTL ?",
    tenantId, sessionId, subjectId, expiresAt, ttlSeconds
);
cqlSession.execute(statement);
```

Application values are bound via placeholders rather than concatenated into CQL strings. For frequently repeated statements, prepare a `PreparedStatement` once and bind values per write to avoid parse/prepare overhead. Depending on your Spring Data Cassandra version, `@TimeToLive` or `CassandraTemplate` options may also declare TTL; verify the exact API for your project version before choosing. Whichever API you pick, enforce the same TTL policy across every create and update path.

## 5. `expires_at` Is a Business Rule; TTL Is Storage Lifecycle

A read service should centralize validity checks in one place. Example using `ResourceRepository` above:

```java
public Optional<Resource> findVisible(ResourceKey key, Instant now) {
    return resourceRepository.findById(key)
        .filter(resource -> !Boolean.TRUE.equals(resource.getDeleted()))
        .filter(resource -> "ACTIVE".equals(resource.getStatus()))
        .filter(resource -> resource.getExpiresAt() == null
            || now.isBefore(resource.getExpiresAt()));
}
```

In a real system, add caller authorization checks and inject `Instant now` from a shared `Clock` for testability. Define the validity boundary clearly—for example, **`now < expires_at`** means the record expires right at `expires_at`. Every detail read, download, action execution, and background consumer path must share this condition, not just the UI.

For example, with a 900-second session TTL, storing `expires_at = issued_at + 900s` lets the service reject an expired session immediately even if physical cleanup has not finished. If a user explicitly revokes a session early, store a revocation state (`revoked_at`/`deleted`) or use a suitable revocation mechanism; waiting solely for TTL leaves a window where the session stays accepted.

### Decision Matrix

| Record Exists? | `deleted` | `expires_at` | Business Read Outcome |
| --- | --- | --- | --- |
| No | Any | Any | Not found / no longer available |
| Yes | `true` | Valid | Reject as soft-deleted |
| Yes | `false` | Reached or past | Reject as expired |
| Yes | `false` | Not expired or `null` | Evaluate `status`, permissions, and remaining rules |

Missing `expires_at` does not automatically mean permanent: depending on the domain, `null` may be forbidden or carry specific semantics. Define it from business requirements and validate consistently on every write path.

## 6. Interactions Between Soft Deletes, TTL, and Updates

### Scenario A: Data Is Soft-Deleted, Then TTL Expires

If TTL also applies to `deleted`/`deleted_at` cells, the deletion marker itself can vanish. If other cells live longer or are rewritten, state becomes ambiguous—especially dangerous if the application interprets `deleted = null` as "not deleted."

**Solution:** apply a uniform lifecycle to the entire temporary entity; or retain deletion markers long enough per data policy and block writers from recreating records. For records needing long-term auditability, separate status/audit logs from TTL-bound payloads. Never put a shorter TTL on markers while payloads or read tables can outlive them.

### Scenario B: Updates Extend or Strip TTL

An `UPDATE` rewriting `subject_id` 5 minutes later alters that cell's expiration. Rewriting with TTL 900 seconds pushes expiration to ~15 minutes from the update rather than from session creation. Writing without a TTL on a table with no default TTL makes the new cell live indefinitely.

**Solution:** store `expires_at` as an absolute deadline; on update, compute remaining TTL toward that deadline and reject updates if already expired. For an "absolute 15-minute expiry" rule, never reset TTL to 900 seconds on every write. When computing TTL from remaining time, check for positive values, valid bounds, and second-level rounding. `expires_at` remains the business source of truth at read time.

### Scenario C: Soft Delete and Update Happen Concurrently

Two processes can both read `deleted = false`, then one deletes while the other edits `title`. Reading before writing is insufficient because state can change between steps. Use mutations with `IF deleted = false` for conditional transitions; if using LWT, all participating writers must obey that protocol.

**Note:** Cassandra does not automatically provide atomic transactions across multiple tables. With `resources_by_id` and `active_resources_by_tenant`, build retryable updates, partial-failure handling, and reconciliation. List-table sync may lag, so sensitive operations must verify the source record.

### Scenario D: Rewriting the Same Primary Key After Expiration

An expired TTL on a key does not mean the application can freely reuse that identifier. Delayed messages, retrying workers, or stale rows in other tables could combine with a new write on the same key to resurrect an expired link or resource.

**Solution:** use sufficiently unique identifiers, avoid reusing keys, make create commands idempotent, and consider retaining a separate business marker when re-creation must be blocked for a window.

## 7. Consistency and Tombstones in Operations

### 7.1. TTL and Hard Deletes Create Tombstones

When TTL expires, Cassandra treats the data as logically deleted and records tombstone metadata so replicas do not resurrect old values. Physical `DELETE` statements also create tombstones. Tombstones are not necessarily reclaimed immediately: compaction and conditions around `gc_grace_seconds` govern safe cleanup. **Arbitrarily lowering `gc_grace_seconds`** can cause deleted data to reappear when an offline replica returns without proper repair/sync.

Pure soft deletes are state updates and avoid some storage consequences of TTL or `DELETE`; yet maintaining delete flags across multiple tables still increases write and maintenance costs. Large volumes of expired cells inside widely queried partitions can force reads to scan many tombstones, inflating latency or hitting warning/failure thresholds.

### 7.2. Designing to Reduce Read Cost

- Query by full partition key and bound returned rows; avoid wide scans hunting for a few active rows.
- For events sharing a retention policy, consider time-bucketed partitions and an appropriate compaction strategy such as **TimeWindowCompactionStrategy (TWCS)**; verify write patterns, TTLs, and out-of-order updates before adopting it.
- Distinguish Cassandra **paging** from business filtering: a single CQL page may contain many soft-deleted or `expires_at`-expired records; define how API page counts and continuation tokens behave.
- Track tombstones scanned, read latency, partition sizes, compaction activity, and sync lag between source deletes and list tables; validate with real queries and operational metrics.
- If high-traffic endpoints must "list only active items," design a dedicated query-driven read table; avoid relying on `ALLOW FILTERING` in production.

### 7.3. Consistency Level Does Not Replace Business Rules

Replication and consistency levels control whether reads observe the latest update. A lagging replica can briefly serve stale data under weaker consistency. For strict revocation/deletion guarantees, choose read/write consistency levels, replication factors, LWT where contention occurs, and latency SLAs deliberately. No single setting fits all workloads: stronger consistency typically trades off latency and availability.

Even when using LWT for status transitions, the application must still enforce read-time validity rules and ensure other write paths respect the protocol. Never mistake `IF` for a multi-table transaction or an automatic filter across repository methods.

## 8. Choosing the Right Approach by Requirement

| Requirement | Recommended Design | Checkpoints |
| --- | --- | --- |
| Hide resource after user deletes, still recoverable | `deleted` & `deleted_at` flags; service validity filter; conditional transitions as needed | No API bypasses deleted state; read tables updated |
| Verification code valid for only 10 minutes | Dedicated table with 600s TTL and `expires_at` | Updates do not accidentally extend life; service blocks expired codes |
| Session revocable immediately, otherwise expires in 15 minutes | `expires_at` + revocation mechanism, TTL for cleanup | Revocation takes effect across all auth checks; consistency meets SLA |
| Logs with fixed retention period | TTL/buckets/compaction tailored to query patterns | Tombstones, compaction, time-based queries, mandatory retention |
| Hard delete data per policy | Hard-delete workflow purging all related tables/copies | Never treat `deleted = true` or TTL expiry as proof of instant physical erasure |

## 9. Recommended Test Cases

1. **Valid read:** records with `deleted = false`, `status = ACTIVE`, and future `expires_at` are returned.
2. **Soft deleted:** row remains in Cassandra, yet service returns "unavailable"; test both detail and action endpoints.
3. **Expiration boundary:** test just before, right at, and after `expires_at`; verify `now < expires_at`.
4. **Repeated delete and concurrent update:** delete twice, update concurrently with delete; verify LWT `[applied]` and conditional-failure handling.
5. **Real TTL:** write short-lived data in integration tests, read `TTL(column)`, confirm expired rows stop returning; do not expect instant physical compaction.
6. **Update near expiration:** ensure updates do not accidentally extend absolute lifetime; verify remaining TTL.
7. **Read tables and paging:** when many items are soft-deleted, lists leak zero deleted items and still page cleanly per API contract.
8. **Clocks and lag:** inject a controllable `Clock` in unit tests and measure read-table sync lag in integration tests; test multiple concurrent writers for strong consistency needs.

## 10. Production Readiness Checklist

- Explicitly define `deleted`, `status`, `expires_at`, and the exact expiration boundary.
- Design tables from actual required queries, including detail views, lists, validity checks, and updates.
- Centralize validity rules in services or shared domain layers; never expect repositories to auto-filter soft deletes.
- Apply TTL uniformly across columns sharing a lifecycle; align updates so TTL is never accidentally extended or stripped.
- Use LWT intentionally when transition rules must block races; inspect `[applied]` and handle retries/idempotency.
- Balance consistency, latency, and availability; verify behavior across multiple replicas and read tables.
- Monitor tombstones, compaction, partition sizes, and paging; maintain a physical retention/deletion plan compliant with data policies.

**Conclusion:** in Spring Data Cassandra, **soft deletes** express business intent, **`expires_at`** decides whether data remains usable, and **TTL** manages storage lifecycle. Combining all three cleanly requires query-driven table design, disciplined control over every read/write path, and awareness of distributed storage costs; a single delete flag or TTL alone cannot shoulder all of those responsibilities.
