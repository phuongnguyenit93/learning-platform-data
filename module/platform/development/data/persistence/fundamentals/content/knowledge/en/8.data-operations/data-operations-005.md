# Deleting a Record and Its Impact on Related Data

> **Chapter:** Data Operations  
> **Module:** `DATA_PERSISTENCE_FUNDAMENTALS` — durable data persistence in Java, from data models, schemas, queries, and indexes to transactions, isolation, concurrency control, connection failures, schema evolution, security, backups, and performance.

In a project management application, a user clicks **Delete Project**. The project has 200 work items, 10,000 comments, 20 attachments in object storage, and three issued invoices. If the application simply runs `DELETE FROM project WHERE id = ?`, what happens?

The answer depends on **foreign-key relationships**, **data lifecycle policies**, **transaction** execution, data stored in external systems, and the permissions of the user issuing the command. The database might automatically delete child rows via `ON DELETE CASCADE`, block the operation with `RESTRICT`, set foreign keys to `NULL`, or merely mark the record as deleted. No single option fits every business rule.

This lesson teaches how to anticipate and control the full consequences of deleting a record. The goal is not merely running SQL successfully, but **leaving no orphaned data, never accidentally destroying business evidence, never exposing logically deleted data, and enabling recovery/reconciliation on failure**.

After this lesson, learners can:

- Read and explain the impact of `DELETE` on records referenced via `FOREIGN KEY`.
- Distinguish `RESTRICT`, `NO ACTION`, `CASCADE`, `SET NULL`, `SET DEFAULT`, and logical deletion (*soft delete*).
- Choose deletion rules based on each entity's dependency level and retention obligations.
- Write PostgreSQL/JDBC transactions with permission checks, concurrency control, audit records, and outbox entries for cleaning up external data.
- Forecast how large-scale deletions affect locks, MVCC, WAL, indexes, and response latency.
- Design recovery policies, retention rules, and failure-case tests.

## 1. What can a single DELETE command touch?

A record can be referenced by many parts of a system, not only the tables immediately adjacent to it.

```mermaid
flowchart TD
    P["Project P-101"] --> T["Work items"]
    T --> C["Work item comments"]
    P --> A["Attachment metadata"]
    P --> I["Issued invoices"]
    P --> L["Member / tag links"]
    P --> U["Audit / business history"]
    A -. "Contains object_key" .-> O["Files in object storage"]
    P -. "Indexed" .-> S["Search index / cache"]
```

From a business perspective, these branches have fundamentally different natures:

| Related data | Example | When deleting the project, what should happen? |
| --- | --- | --- |
| **Lifecycle-dependent components** | Draft work items, comments bound strictly to work items | Delete with the project if no retention obligation exists |
| **Many-to-many relationships** | Links to tags, participant groups | Remove only the *link edge*, not the tags or users |
| **Independent records with retention duties** | Invoices, payments, approval minutes | Block deletion or archive/hide the project; never destroy financial documents |
| **History / audit** | Who deleted, when, and why | Retain trace per policy; never cascade-delete |
| **Data in external systems** | Files in object storage, search indexes, caches | Clean up or invalidate separately; SQL transactions do not span them directly |
| **Operational copies** | Replicas, backups, WAL, exports | Manage via lifecycle/retention; do not treat as immediately vanished |

**Who enforces deletion?** The database enforces only the relationships explicitly declared in the schema. Links that exist only in Java code, standalone files, or analytics stores do not automatically follow foreign keys.

## 2. What do foreign keys decide when a parent row is deleted?

A **foreign key** protects referential integrity. When a referenced record is deleted, the `ON DELETE` policy dictates how referencing rows are handled.

| Behavior | When parent record is deleted | Appropriate when | Risk if mischosen |
| --- | --- | --- | --- |
| `ON DELETE RESTRICT` | Blocks deletion while child rows still reference it | Invoices or independent data must never lose their link | Users cannot delete until dependencies are resolved |
| `ON DELETE NO ACTION` (often default) | Checks constraint and rejects if invalid at check time | Relationship must be protected; can use deferrable constraints where supported | Confused with `RESTRICT` inside transactions that reorder operations |
| `ON DELETE CASCADE` | Deletes referencing child rows | Child data has no independent meaning and shares the same lifecycle | One small delete can wipe millions of records |
| `ON DELETE SET NULL` | Sets child FK column to `NULL` | Link is optional; child row remains meaningful without parent | Fails if column is `NOT NULL`; loses historical context |
| `ON DELETE SET DEFAULT` | Sets FK to a default value | A valid business "default" parent exists | Default value must still satisfy FK; does not auto-create a parent |

In PostgreSQL, `NO ACTION` can be deferred if the constraint is declared `DEFERRABLE`; `RESTRICT` does not allow deferring the check in that way. In many routine cases both appear as "cannot delete parent while children exist," yet they should not be treated as identical when designing transactions.

**CASCADE applies only to child rows of that relationship.** It does not mean "delete everything related across the entire system." In a chain `project → work_item → comment` where all links use `CASCADE`, deleting a project triggers multi-level deletes; if an invoice has `RESTRICT`, the entire statement can be rejected.

Simple example:

```sql
CREATE TABLE department (
    id BIGINT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE employee (
    id BIGINT PRIMARY KEY,
    department_id BIGINT REFERENCES department(id)
        ON DELETE SET NULL
);

-- Deleting a department can leave employees existing with department_id = NULL.
-- If department_id is NOT NULL, this schema needs a different policy.
```

Without a foreign key, the database can leave dangling `department_id` values pointing to vanished records. A successful delete **does not prove** data remains consistent if referential integrity is checked only in Java.

## 3. Deciding deletion policies by business relationship

Before writing SQL, build a "deletion matrix":

| Object | Can it exist independently? | Recommended rule | Business rationale |
| --- | --- | --- | --- |
| Work items without separate retention obligation | No, dependent on project | `CASCADE` when **hard delete** of project is permitted | Shared lifecycle |
| Comments attached solely to a work item | Usually no | `CASCADE` with work item, or retain history if required | Depends on usage and audit requirements |
| Project–tag link | Link edge has no independent meaning | Delete link; **never** delete tag | Tag is shared across other projects |
| Issued invoice | Yes, must be retained per policy | `RESTRICT`; forbid direct hard delete | Accounting records must be kept/reconciled |
| Independent note referencing project | Possibly | `SET NULL` if losing the link is acceptable; or store snapshot | Not an ownership relationship |
| Project-exclusive attachment | Metadata may depend; object lives externally | Delete DB metadata; clean object via outbox | Database does not manage object storage |
| Deletion audit event | Independent meaning within retention window | Never cascade-delete; store minimal snapshot | Needed for investigation and workflow recovery |

Never pick `CASCADE` solely for convenience. **Core question:** if child records vanish, is irrecoverable data lost or is a commitment violated? If yes, retain them, block deletion, or build a dedicated archival workflow.

Do not assume "every table named `project_*` belongs to the project lifecycle." A table named `project_invoice` may hold issued invoices with independent retention obligations, whereas `project_tag_link` is merely a join table.

## 4. Illustrative PostgreSQL schema: projects, work items, invoices, and files

Suppose each project belongs to a `workspace`. To prevent cross-tenant links, several foreign keys include `workspace_id`.

```sql
CREATE TABLE workspace (
    id BIGINT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE workspace_member (
    workspace_id BIGINT NOT NULL REFERENCES workspace(id),
    user_id BIGINT NOT NULL,
    role VARCHAR(10) NOT NULL CHECK (role IN ('OWNER', 'ADMIN', 'VIEWER')),
    PRIMARY KEY (workspace_id, user_id)
);

CREATE TABLE project (
    id UUID PRIMARY KEY,
    workspace_id BIGINT NOT NULL REFERENCES workspace(id),
    name TEXT NOT NULL,
    status VARCHAR(12) NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'ARCHIVED', 'DELETING')),
    deleted_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (id, workspace_id)
);

CREATE TABLE work_item (
    id UUID PRIMARY KEY,
    workspace_id BIGINT NOT NULL,
    project_id UUID NOT NULL,
    title TEXT NOT NULL,
    FOREIGN KEY (project_id, workspace_id)
        REFERENCES project(id, workspace_id) ON DELETE CASCADE
);

CREATE TABLE invoice (
    id UUID PRIMARY KEY,
    workspace_id BIGINT NOT NULL,
    project_id UUID NOT NULL,
    invoice_number TEXT NOT NULL UNIQUE,
    issued_at TIMESTAMPTZ NOT NULL,
    FOREIGN KEY (project_id, workspace_id)
        REFERENCES project(id, workspace_id) ON DELETE RESTRICT
);

CREATE TABLE project_attachment (
    id UUID PRIMARY KEY,
    workspace_id BIGINT NOT NULL,
    project_id UUID NOT NULL,
    object_key TEXT NOT NULL,
    FOREIGN KEY (project_id, workspace_id)
        REFERENCES project(id, workspace_id) ON DELETE CASCADE
);

-- Preserve intent to delete objects even after attachment metadata cascades.
CREATE TABLE object_deletion_outbox (
    id UUID PRIMARY KEY,
    workspace_id BIGINT NOT NULL,
    project_id UUID NOT NULL,
    object_key TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMPTZ
);

-- Audit does not depend on an FK to the purged project.
CREATE TABLE deletion_audit (
    id UUID PRIMARY KEY,
    workspace_id BIGINT NOT NULL,
    subject_project_id UUID NOT NULL,
    actor_user_id BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    project_name_snapshot TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_work_item_project ON work_item (project_id);
CREATE INDEX idx_invoice_project ON invoice (project_id);
CREATE INDEX idx_attachment_project ON project_attachment (project_id);
CREATE INDEX idx_pending_object_delete
    ON object_deletion_outbox (created_at, id)
    WHERE processed_at IS NULL;
```

**Schema semantics:**

1. Deleting a `project` with no referencing invoices removes its `work_item` and `project_attachment` rows via `CASCADE`.
2. If any `invoice` references it, `RESTRICT` blocks deleting the project. Never solve this by auto-deleting invoices.
3. Within each child row, `(project_id, workspace_id)` must match the project's unique key pair. This guards tenant boundaries even if a Java service passes the wrong workspace.
4. Foreign keys act only on database rows. They **do not delete files** at `object_key` in object storage.
5. `object_deletion_outbox` retains keys for post-commit cleanup. `deletion_audit` retains the trail per policy without depending on the project continuing to exist.
6. The example treats `object_key` as owned by a single attachment. If an object can be shared across multiple records, reference counting or separate ownership rules are needed; an object cannot be deleted just because one link is removed.

For **logical deletion**, the schema provides `deleted_at` and `status` to model business states. Synchronization rules between those columns and query flows must be defined explicitly—never add the columns and assume every query remembers to filter on them.

## 5. Testing deletion and observing foreign-key effects

Before actually deleting, count dependencies so operators know the expected blast radius:

```sql
SELECT 'work_items' AS relation, count(*) AS rows_count
FROM work_item
WHERE project_id = :project_id
UNION ALL
SELECT 'invoices', count(*)
FROM invoice
WHERE project_id = :project_id
UNION ALL
SELECT 'attachments', count(*)
FROM project_attachment
WHERE project_id = :project_id;
```

`:project_id` here is **illustrative parameter notation** for tools supporting named parameters. Plain PostgreSQL SQL does not interpret `:project_id`, and JDBC `PreparedStatement` uses `?` by default. Never construct commands by concatenating IDs into SQL strings.

In a test environment with seeded data:

```sql
BEGIN;

DELETE FROM project
WHERE id = '00000000-0000-0000-0000-000000000101'
  AND workspace_id = 42;

-- If an invoice exists, DELETE fails due to FK RESTRICT.
-- After a SQL error in a PostgreSQL transaction, ROLLBACK is required;
-- do not continue using an aborted transaction.

ROLLBACK;
```

A single `DELETE` statement is transactionally atomic: if cascading deletes hit a failing constraint partway through, PostgreSQL rolls back the statement's effects. However, if an application deletes table by table across **multiple auto-committed transactions**, a mid-way failure leaves the system in a half-deleted state.

**Pre-counting deletion scope is only a preview.** Between counting and deleting, another request may add an invoice or attachment. Never treat `SELECT COUNT(*)` as the sole safety check; use transactions, appropriate locks, and FK constraints to arbitrate at execution time.

## 6. Hard delete, soft delete, and archival

Not every user action labeled "delete" should execute a `DELETE` immediately.

| Option | Execution | Pros | Risks / costs |
| --- | --- | --- | --- |
| **Hard delete** | `DELETE` DB rows | Current rows removed; logically freed | Hard to undo without backups; cascades can be wide |
| **Soft delete** | `UPDATE ... SET deleted_at = NOW()` | Recoverable; supports approval or delayed purge flows | Data stays in DB; every read path must filter properly |
| **Archive** | Change status or move to archive store | Shrinks active working set; retains evidence/history | Requires access rules, history queries, and restore flow |
| **Anonymize / retention purge** | Delete/anonymize per policy | Reduces unnecessary sensitive data | Must address related data, copies, and legal holds |

### Soft delete does **not** trigger `ON DELETE CASCADE`

```sql
UPDATE project
SET deleted_at = CURRENT_TIMESTAMP,
    status = 'ARCHIVED',
    version = version + 1
WHERE id = ?
  AND workspace_id = ?
  AND deleted_at IS NULL;
```

This statement **does not** delete work items, invoices, or attachments; foreign keys still see the project. If an API queries work items directly by ID without checking project state, users can still reach data they thought was deleted. Enforce visibility across all read/write paths via repositories, services, and authorization policies.

Query returning only active projects:

```sql
SELECT id, name
FROM project
WHERE workspace_id = ?
  AND deleted_at IS NULL
  AND status = 'ACTIVE'
ORDER BY created_at DESC, id DESC;
```

A partial index can speed up this query while letting project names be reused among active records if business rules permit:

```sql
CREATE UNIQUE INDEX uq_active_project_name
ON project (workspace_id, lower(name))
WHERE deleted_at IS NULL;
```

However, **restoring an old project** can be blocked if another active project took the same name after the soft delete. Define an explicit restore/rename policy rather than dropping constraints to "restore at all costs."

Soft delete does not equate to compliance with personal-data erasure requests. Data may still reside in databases, caches, search indexes, files, exports, WAL, replicas, and backups. Evaluate retention, legal holds, and purge workflows per applicable requirements.

## 7. Java JDBC transaction: authorize, protect, and delete

A delete API must determine **who is allowed to request it** and **what the outcome is**. The following example illustrates a conditional hard delete: only a workspace `OWNER` or `ADMIN` has permission; referencing invoices **reject** the delete; object keys are recorded in the outbox **in the same transaction** before attachment metadata cascades away.

Assumes a PostgreSQL version supporting `gen_random_uuid()`, the schema above exists, and the HTTP layer has authenticated `actorUserId`. Outer layers must map thrown exceptions to appropriate HTTP statuses.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class ProjectDeletionService {
    private final DataSource dataSource;

    public ProjectDeletionService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void deleteProject(UUID projectId, long workspaceId, long actorUserId)
            throws SQLException {
        if (projectId == null || workspaceId <= 0 || actorUserId <= 0) {
            throw new IllegalArgumentException("Invalid delete request");
        }

        try (Connection conn = dataSource.getConnection()) {
            conn.setAutoCommit(false);
            try {
                // Lock project and membership; check permissions inside transaction.
                String authorization = """
                    SELECT p.name
                    FROM project p
                    JOIN workspace_member m
                      ON m.workspace_id = p.workspace_id
                    WHERE p.id = ? AND p.workspace_id = ?
                      AND p.deleted_at IS NULL
                      AND p.status = 'ACTIVE'
                      AND m.user_id = ?
                      AND m.role IN ('OWNER', 'ADMIN')
                    FOR UPDATE OF p
                    FOR SHARE OF m
                    """;
                String projectName;
                try (PreparedStatement ps = conn.prepareStatement(authorization)) {
                    ps.setObject(1, projectId);
                    ps.setLong(2, workspaceId);
                    ps.setLong(3, actorUserId);
                    try (ResultSet rs = ps.executeQuery()) {
                        if (!rs.next()) {
                            throw new SecurityException(
                                "Project unavailable or deletion not allowed");
                        }
                        projectName = rs.getString("name");
                    }
                }

                // Surface clear business error; FK remains the final safeguard.
                try (PreparedStatement ps = conn.prepareStatement(
                        "SELECT count(*) FROM invoice " +
                        "WHERE project_id = ? AND workspace_id = ?")) {
                    ps.setObject(1, projectId);
                    ps.setLong(2, workspaceId);
                    try (ResultSet rs = ps.executeQuery()) {
                        rs.next();
                        if (rs.getLong(1) > 0) {
                            throw new IllegalStateException(
                                "Project has invoices; archive it instead");
                        }
                    }
                }

                // Record intent to delete objects before metadata cascades.
                String insertOutbox = """
                    INSERT INTO object_deletion_outbox
                      (id, workspace_id, project_id, object_key)
                    SELECT gen_random_uuid(), workspace_id, project_id, object_key
                    FROM project_attachment
                    WHERE project_id = ? AND workspace_id = ?
                    """;
                try (PreparedStatement ps = conn.prepareStatement(insertOutbox)) {
                    ps.setObject(1, projectId);
                    ps.setLong(2, workspaceId);
                    ps.executeUpdate();
                }

                String insertAudit = """
                    INSERT INTO deletion_audit
                      (id, workspace_id, subject_project_id, actor_user_id,
                       event_type, project_name_snapshot)
                    VALUES (gen_random_uuid(), ?, ?, ?, 'PROJECT_HARD_DELETED', ?)
                    """;
                try (PreparedStatement ps = conn.prepareStatement(insertAudit)) {
                    ps.setLong(1, workspaceId);
                    ps.setObject(2, projectId);
                    ps.setLong(3, actorUserId);
                    ps.setString(4, projectName);
                    ps.executeUpdate();
                }

                try (PreparedStatement ps = conn.prepareStatement(
                        "DELETE FROM project WHERE id = ? AND workspace_id = ?")) {
                    ps.setObject(1, projectId);
                    ps.setLong(2, workspaceId);
                    if (ps.executeUpdate() != 1) {
                        throw new IllegalStateException("Project changed");
                    }
                }

                conn.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    conn.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

**Why does this ordering matter?** Once the project is deleted, `ON DELETE CASCADE` removes attachment metadata. If the application waited until then to query `object_key`, the list of objects needing cleanup would be gone. Writing to the outbox first and committing alongside the delete guarantees **no DB delete commits while losing the file-cleanup work list**.

Limitations to understand:

- `count(*)` only produces a friendlier message; **the `RESTRICT` FK is the final guard** if an invoice is inserted concurrently. When rejected, the entire transaction rolls back both outbox and audit entries.
- `FOR UPDATE OF p` locks the project; `FOR SHARE OF m` locks the membership row used for authorization during the transaction. Complex permission models may require extra checks on child objects and handling races when permissions are revoked.
- This snippet executes **one successful deletion**. If HTTP times out after commit and the client retries, the project is gone; you need an idempotency key/record or an `already deleted` policy to distinguish retries from deleting a wrong ID. Never assume every `SecurityException` means the project truly does not exist.
- In multi-tenant environments, `workspaceId` must be bound to the authenticated principal. Never trust a client-supplied tenant parameter without verifying membership.
- Never call object storage delete APIs **inside the DB transaction** expecting rollback to restore deleted files. Files deleted in an external system do not come back when SQL rolls back.

With millions of work items or attachments, synchronous deletion inside a single HTTP request creates a massive transaction, holds locks too long, and spikes WAL and replication lag. In such cases, use a stateful, batched deletion workflow instead of forcing everything into one real-time command.

## 8. Outbox: deleting external data after commit

Object storage, caches, search engines, and message brokers do not participate directly in standard JDBC transactions. A safe design typically splits into two phases:

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant API as Java API
    participant DB as PostgreSQL
    participant Worker as Cleanup worker
    participant Store as Object storage
    User->>API: Delete project
    API->>DB: BEGIN + check permissions/constraints
    API->>DB: Save object_key to outbox + audit
    API->>DB: DELETE project (cascade children)
    API->>DB: COMMIT
    DB-->>API: Commit succeeded
    API-->>User: Deletion result per contract
    Worker->>DB: Fetch unprocessed outbox rows
    Worker->>Store: Delete object by key
    Store-->>Worker: Deleted / object not found
    Worker->>DB: Mark outbox row processed
```

Design the outbox worker for **at-least-once** delivery: if the worker deletes an object and crashes before setting `processed_at`, it will attempt to delete it again. With object deletion APIs, "object already gone" can usually be treated as success, subject to the storage provider's exact semantics.

If objects are shared across multiple records, deleting by `object_key` immediately can break other documents. You need **object ownership records**, reference counts, or garbage collection verifying no valid references remain before purging; never confuse attachment metadata with content ownership.

For search indexes and caches, record or publish a `PROJECT_DELETED` event in the same transaction or outbox so workers can update them. Between DB commit and cache invalidation, stale data may briefly remain visible; if security forbids that, read paths must check status/authorization against the source of truth or use an immediate revocation mechanism.

**Never delete files before the database commits** if restoring files after rollback is impossible. When business policy requires permanent erasure of sensitive content, track progress states, run reconciliation, and enforce purge SLAs on external systems rather than treating an HTTP response as proof all copies have disappeared.

## 9. Concurrency: adding child data during deletion

Suppose two requests run concurrently:

- Request A deletes a project.
- Request B adds an invoice or work item to that project.

If A only checked `count(*)` while B inserted a child row, there is a race. The database uses locks and FK checks at write time; in PostgreSQL, FK validation and parent deletion coordinate concurrent transactions. Valid outcomes include: child insertion is rejected, parent deletion is blocked by `RESTRICT`, or one transaction waits until the condition resolves.

Business policy must answer:

1. Once a project enters logical deletion, can new work items still be created?
2. While a project is in `DELETING` state, which endpoints must reject writes?
3. If two admins delete the same project concurrently, should the second receive `already deleted` or an error?
4. If a worker runs slowly, what lease/idempotency controls prevent two purge workers from overlapping?

Example adding a work item while locking the project's state:

```sql
-- Inside the work_item creation transaction:
SELECT id
FROM project
WHERE id = ? AND workspace_id = ?
  AND status = 'ACTIVE' AND deleted_at IS NULL
FOR SHARE;

-- Only while the project row remains valid and properly locked:
INSERT INTO work_item (id, workspace_id, project_id, title)
VALUES (?, ?, ?, ?);
```

`FOR SHARE` may wait on a concurrent transaction deleting or changing the project's status; it protects the existence condition during the transaction. Creator authorization, deadlock/serialization failure handling, and safe retries must still be implemented. Never use JVM-local `synchronized` blocks as a consistency mechanism across multiple Java instances.

For logical deletion:

```sql
UPDATE project
SET status = 'DELETING',
    version = version + 1
WHERE id = ?
  AND workspace_id = ?
  AND status = 'ACTIVE'
  AND version = ?;
```

Consider the claim successful only when affected rows equal **1**. Then a worker executes the purge steps via a tracked workflow with idempotency; ensure records do not get stuck in `DELETING` indefinitely if a worker dies.

## 10. JPA/Hibernate: ORM cascades differ from database cascades

In JPA, settings such as `CascadeType.REMOVE` and `orphanRemoval = true` control **persistence-context/ORM** behavior when operating on entities or collections. `ON DELETE CASCADE` is a **database** constraint. Both can coexist, but they are not always equivalent.

```java
@Entity
class ProjectEntity {
    @Id
    UUID id;

    @OneToMany(mappedBy = "project",
               cascade = CascadeType.REMOVE,
               orphanRemoval = true)
    private java.util.List<WorkItemEntity> items =
        new java.util.ArrayList<>();
}
```

The snippet describes lifecycle dependency at the ORM level, yet is **insufficient** to replace DB schemas and delete checks. When an ORM removes an entity, it may load related rows or emit individual deletes; when executing native/bulk `DELETE` SQL directly, JPA cascades **do not run**. Likewise, `orphanRemoval` can delete a work item simply when removed from the collection, even if the caller only intended to unlink it.

Be especially cautious with `@ManyToMany`: both sides are usually independent entities. Never enable `CascadeType.REMOVE` toward tags, users, or shared assets where removing a link must not destroy the other entity.

**Implementation rule:** decide ownership and lifecycles first, then align ORM `cascade` and database `ON DELETE` to match that policy. Test against the real DBMS, especially with native SQL, batch deletes, and concurrent deletions.

## 11. Operations: MVCC, WAL, indexes, and large-volume deletes

In PostgreSQL, `DELETE` marks row versions as invisible to newer snapshots; it usually **does not immediately shrink data files on disk**. VACUUM reclaims dead tuples for space reuse; returning physical space to the filesystem is a separate operational concern with its own trade-offs.

Deleting a project with millions of work items and comments can cause:

- **Prolonged locks**, blocking concurrent reads/writes and spiking response latency.
- **Massive WAL/redo logs**, pressuring replication and backups.
- **Dead tuples / index bloat**, inflating storage and cleanup overhead.
- **Slow rollbacks**, if the operation fails after modifying huge amounts of data.
- **Timeouts or connection pool exhaustion**, impacting unrelated APIs.

Strategies to consider:

| Volume / characteristics | Suitable strategy | Caveats |
| --- | --- | --- |
| Few child rows, no retention duties | Single hard-delete transaction with FK cascade | Observe outcome, handle errors, write audit |
| Many deletable child rows | Mark `DELETING`, stop new writes, delete in batches | Durable workflow; avoid half-finished states |
| Time-partitioned / isolated data | Drop/detach partition when the entire partition qualifies | Never do this if retained data or FKs remain |
| Invoices/audits requiring retention | Archive/hide instead of hard delete | Authorization, retention, history visibility |
| External objects outside DB | Outbox + cleanup worker, reconciliation | Idempotency, shared objects, retries, monitoring |

If `DELETE` has no `WHERE` clause:

```sql
DELETE FROM work_item;
```

every accessible row in the table can be deleted, along with cascading effects. For admin jobs, prepare filters, preview row counts, wrap in transactions, verify affected rows/`RETURNING`, and restrict operational access. Never use `TRUNCATE ... CASCADE` as a shortcut to delete an entity: that command has table-wide scope and locking/deletion behavior.

## 12. Recovery, auditing, and deleted data

**Hard deletes rarely have a simple Undo button.** Before commit, `ROLLBACK` cancels DB changes. After commit, recovery usually requires backups or stored reconstruction data, while ensuring valid updates committed afterward are not overwritten.

Scenarios:

- **Accidental delete already committed:** use backups/point-in-time recovery into an isolated environment and selectively reconcile; avoid blindly rolling back all of production into the past.
- **Accidental soft delete:** transition status back after verifying permissions, uniqueness, links, and related data remain valid.
- **DB deleted, worker has not cleaned files yet:** outbox still has pending rows; retry/monitor until finished.
- **Files deleted, DB rolled back:** if the system ordered operations wrongly, a JDBC transaction cannot restore external files; you must rely on object versioning/backups if configured.
- **Personal data erasure requests:** account for retention, backups, logs, caches, analytics copies, and legal bases; deleting one row does not prove all copies are gone.

Recovery planning must distinguish **RPO** (acceptable data loss in a defined incident) and **RTO** (target recovery time). Replication does not replace backups: an accidental delete replicates quickly to replicas.

**Minimal audit records** should capture who requested the deletion, which entity, workspace/tenant, when, policy decision, commit outcome, request ID, and cleanup steps. If stored in the same DB, structure it so no FK to the deleted row blocks keeping the audit; store a minimal snapshot and protect sensitive data. Never treat out-of-DB application logs as proof a transaction committed.

## 13. Applied exercises

**Exercise A — choose ON DELETE.** A library system has `book`, `book_copy`, `borrow_record`, and `book_tag_link`. Choose deletion rules for each relationship. Why might borrowing history need to be preserved even when a physical copy is retired?

**Exercise B — trace cascade behavior.** A project has two work items, three attachments, and one invoice. Under this lesson's schema, does `DELETE project` succeed or fail? What changes in child tables and the outbox if the transaction fails?

**Exercise C — SQL and failures.** Delete a project with no invoices and multiple attachments. Why must the outbox be written *before* the delete? What happens if the cleanup worker deletes an object and crashes before updating `processed_at`?

**Exercise D — soft delete.** A user soft-deletes a project, yet `GET /work-items/{id}` still queries `work_item` directly. Identify the access vulnerability and fix the read conditions and authorization.

**Exercise E — data contention.** Transaction A prepares to delete a project while Transaction B adds an invoice to it. Why is pre-checking invoice count with `COUNT(*)` insufficient? What do FK constraints and locks guarantee?

**Exercise F — operations.** A project has 10 million work items. Sketch a `DELETING` + batched-worker pipeline, how to block new item creation, checkpointing, retry handling, and metrics to track.

**Exercise G — recovery.** An administrator accidentally hard-deleted and committed a project two hours ago, while other projects received valid updates since then. Why shouldn't you simply restore all of production from a two-hour-old snapshot? Propose a scoped recovery and reconciliation plan.

## 14. Pre-implementation checklist for data deletion

- [ ] Identified the **root entity**, all direct/indirect foreign keys, and related external data.
- [ ] Classified data by lifecycle: dependent children, shared links, legal/financial records, audits, files, and caches.
- [ ] Selected `RESTRICT`, `NO ACTION`, `CASCADE`, `SET NULL`, or another strategy based on business rules, not convenience.
- [ ] Clarified whether the operation is hard delete, soft delete, archive, or purge, using matching API and UI terminology.
- [ ] Verified actor permissions and workspace/tenant scope; never trust client-supplied IDs or roles.
- [ ] Used proper transactions, FKs, and locks/versions; guarded link changes and concurrent requests.
- [ ] Implemented audits and outbox/idempotency for files, caches, search, and external systems; never treat SQL cascade as erasing all copies.
- [ ] Defined policies for invoices, retention, legal holds, and restoring deleted records.
- [ ] Tested on the real DBMS: blocked deletes, successful deletes, rollbacks, crashes near commit/response, and worker retries.
- [ ] Forecasted affected row counts, locks, WAL, dead tuples/index bloat, replica lag, and recovery time; batched where needed.

**Core principle:** deleting a record modifies a **relationship graph and data lifecycle**, not just a single row. Determine which relationships must be deleted, which must be preserved, where external data must be cleaned post-commit, and how to verify results. When these boundaries are codified in schemas, transactions, access controls, and recovery workflows, Java applications can delete data safely and predictably.
