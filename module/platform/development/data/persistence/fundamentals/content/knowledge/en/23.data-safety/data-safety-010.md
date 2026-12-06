# Tracking Data Changes with Audit Logs

When an order changes from **PAID** to **CANCELLED**, a customer record is edited, or a staff member adjusts a credit limit, the final row in the table shows only the **current state**. It does not answer by itself: *who made the change, when did it happen, from what value to what value, on behalf of which request, and did the operation actually commit?*

An **audit log (audit trail)** records structured evidence of noteworthy actions and changes to support incident investigation, accountability, internal controls, and reconciliation. At the persistence layer, audit trails matter because a syntactically valid SQL update can still be wrong in business terms or violate access boundaries.

This lesson belongs to the **Data Safety** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**. It focuses on designing the persistence boundary in Java: data written via JDBC/transactions, trails bound to authenticated identities, commits/rollbacks reflected accurately, and logs protected from unauthorized access or post-hoc tampering.

The examples use **PostgreSQL and Java JDBC**. This is not legal advice for any specific regulation: retention windows, personal data rules, evidence preservation, and access controls must be defined according to your organization, system, and applicable regulations.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain how an **audit trail** differs from **application logs**, **WAL**, **CDC**, and **event sourcing**.
2. Design audit records carrying **actor, action, target, before/after state, timestamp, and correlation/request ID**.
3. Distinguish **committed** data changes from actions that were **attempted yet rejected or rolled back**.
4. Implement row-change auditing using **PostgreSQL triggers** guaranteed to share the same transaction as the source data.
5. Pass actor identity from Java to PostgreSQL via **transaction-local context**, preventing context leaks across connection pools.
6. Recognize security limitations of triggers, the role of **least privilege**, read/write separation, and techniques to make log tampering detectable.
7. Weigh trade-offs in storage size, latency, WAL amplification, indexing, retention, and sensitive-data exposure.
8. Build tests covering rollbacks, `UPDATE`s, `DELETE`s, concurrency, retries, and connection drops near `COMMIT`.

## 2. What Questions Must an Audit Log Answer?

A useful audit event typically answers six questions:

| Question | Suggested fields | Example |
|---|---|---|
| **Who?** | `actor_id`, `actor_type`, `service_id` | `user-42`, `system-job` |
| **Did what?** | `action`/`operation` | `UPDATE`, `DELETE`, `APPROVE` |
| **To what?** | `entity_type`, `entity_id`, `tenant_id` | `orders`, `19002`, `tenant-7` |
| **When?** | `recorded_at` (UTC) | `2026-11-22T09:10:01Z` |
| **Before and after?** | `before_value`, `after_value`, `changed_fields` | `status: PAID → CANCELLED` |
| **For which request?** | `request_id`, `trace_id`, `reason`, `operation_id` | `req-...`, `adjustment-...` |

Beyond technical metadata, many domains require a **reason** and **approval reference**. For instance, a user modifying their own limit differs from an administrator adjusting it for a support ticket. Reason/approval fields come from the application and must be validated and governed separately; they **do not become trustworthy evidence automatically** merely by sitting in an audit table.

### 2.1. Distinguishing Business Actor from DB User

If an API connects using database account **`app_runtime`**, SQL statements from thousands of HTTP users all execute under that same DB role. Thus **`current_user`** in PostgreSQL does not reveal which employee or customer clicked the button.

Two identity layers are needed:

- **DB identity:** the authenticated role opening the connection and executing SQL.
- **Business actor:** the user or service authenticated and authorized by the application layer.

The audit actor should come from the **application's trusted security principal** after authentication/authorization, never straight from an unverified client-supplied HTTP header like `X-User-Id`.

### 2.2. Auditing Committed Events vs. All Attempts

These are two distinct record types:

1. **Committed data-change audit:** describes data changes that became committed state. Audit and source data should share a transaction.
2. **Security/access/attempt audit:** records denied actions, failed logins, unauthorized queries, rolled-back requests, and suspicious attempts. This usually requires a logging/monitoring channel **independent** of the business transaction.

A trigger writing into an audit table inside the same transaction **rolls back alongside the data**, so it **cannot persist failed attempts**. That is the right semantics for *committed change history*, yet it does not replace access auditing or intrusion detection.

## 3. Audit Trails vs. WAL, Application Logs, CDC, and Event Sourcing

| Mechanism | Primary purpose | What it does not automatically guarantee |
|---|---|---|
| **Business audit trail** | Track actor, target, before/after, reason, request | Immutability against a high-privilege DBA |
| **Application logs** | Observe errors, execution flow, latency, correlation | 1-to-1 correspondence with committed DB transactions |
| **Database WAL/redo logs** | Durability, crash recovery, replication | Business actor identity or business reason |
| **CDC (Change Data Capture)** | Stream committed row changes out of the database | Actor or business intent unless recorded alongside changes |
| **Transactional outbox** | Persist outbound events in the same transaction as data | End-to-end exactly-once external delivery |
| **Event sourcing** | Store domain events as the source of truth to rebuild state | Automatic security/retention or access auditing |
| **DB access/statement audit** | Record who connected and which SQL executed | Entity-level business semantics |

**WAL is not a business audit log.** It is optimized for crash recovery and replication, with lifecycles and formats ill-suited to answering "who changed the order status?". **CDC can feed audit or analytics pipelines**, yet a raw CDC `UPDATE` row does not know the end user unless the application persists actor/correlation context somewhere observable.

**Event sourcing differs from an audit trail:** event sourcing uses domain events as the authoritative state store; an audit trail supplements state-storing tables. A system can use both.

## 4. Defining "Correct Auditing" Before Picking Tools

A sound data-change audit design targets these invariants:

1. **Completeness within scope:** every `INSERT`/`UPDATE`/`DELETE` on protected tables emits a matching audit event when the transaction commits.
2. **Atomicity:** business data and audit events **commit together or roll back together**.
3. **Attribution:** events carry a trusted actor/correlation or clear system-job attribution.
4. **Integrity:** normal data writers cannot alter/delete audit records, and privileged tampering is independently detectable.
5. **Confidentiality:** logs omit secrets, tokens, payment credentials, and unnecessary PII.
6. **Availability:** audit write failures obey a deliberate rule—**fail closed** (abort business commit if mandatory audit fails) or an approved consistent alternative.
7. **Queryability:** searchable by tenant, entity, request ID, actor, and time range.
8. **Retention:** governed retention windows, archiving, legal holds, and controlled disposal.

**No single mechanism satisfies all invariants alone.** Database triggers excel at single-DB atomicity, yet must be paired with privilege separation, backups, independent storage, and access auditing to meet the rest.

## 5. Choosing Granularity: Snapshots, Diffs, or Business Events?

Three common ways to represent changes:

### 5.1. Before/After Snapshots

~~~json
{
  "entity": "orders",
  "id": "19002",
  "action": "UPDATE",
  "before": {"status": "PAID", "amount": 120000},
  "after":  {"status": "CANCELLED", "amount": 120000}
}
~~~

Pros: easy to inspect and reconstruct certain states. Cons: verbose duplication, higher storage cost, and greater risk of copying sensitive fields into audit logs.

### 5.2. Field-Level Diffs

~~~json
{
  "entity": "orders",
  "id": "19002",
  "action": "UPDATE",
  "changes": {
    "status": {"from": "PAID", "to": "CANCELLED"}
  }
}
~~~

Pros: smaller payloads, immediately highlights modified fields. Cons: diff logic is subtler with nested JSON/arrays, `NULL`s, and schema evolution; not always enough to reconstruct full state.

### 5.3. Business Events

~~~json
{
  "event_type": "OrderCancelled",
  "order_id": "19002",
  "reason_code": "CUSTOMER_REQUEST",
  "actor_id": "support-17",
  "request_id": "req-abc"
}
~~~

Pros: captures business intent clearly. Cons: one cancellation may touch multiple tables, requiring clear mapping between business events and physical changes. If events are emitted only from Java while an admin SQL/ETL script edits tables directly, off-path edits go unrecorded.

**Practical approach:** use row-level auditing on critical tables, optionally pairing with business event/operation IDs for intent. Record only approved fields rather than blindly dumping sensitive columns.

## 6. Illustrative SQL Model: `orders` and `audit.change_events`

Assume a Java app manages orders in PostgreSQL. The table below intentionally **omits sensitive personal data** to keep JSONB before/after examples readable. Real tables holding emails, addresses, national IDs, or secrets must narrow which fields are audited.

### 6.1. Business Table

~~~sql
CREATE TABLE public.orders (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('CREATED', 'PAID', 'CANCELLED')),
    amount NUMERIC(14, 2) NOT NULL CHECK (amount >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

INSERT INTO public.orders (id, tenant_id, status, amount)
VALUES (19002, 7, 'PAID', 120000.00);
~~~

Constraints enforce basic integrity at the DB; auditing does not replace constraints or tenant access control.

### 6.2. Structured Audit Table

~~~sql
CREATE SCHEMA audit;

CREATE TABLE audit.change_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    entity_table TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    tenant_id BIGINT NOT NULL,
    action TEXT NOT NULL
        CHECK (action IN ('INSERT', 'UPDATE', 'DELETE')),
    actor_id TEXT NOT NULL,
    request_id TEXT,
    old_row JSONB,
    new_row JSONB
);

CREATE INDEX change_events_target_time_idx
    ON audit.change_events (entity_table, entity_id, recorded_at DESC);

CREATE INDEX change_events_actor_time_idx
    ON audit.change_events (actor_id, recorded_at DESC);

CREATE INDEX change_events_request_idx
    ON audit.change_events (request_id)
    WHERE request_id IS NOT NULL;
~~~

**Column meanings:**

- **`event_id`** identifies the event; helpful for referencing and checking gaps.
- **`recorded_at`** is assigned by the DB when the trigger executes, not necessarily the exact transaction commit instant.
- **`entity_table`/`entity_id`** identify the modified table/row; composite primary keys require an explicit representation.
- **`tenant_id`** supports filtering and tenant-scoped read authorization.
- **`action`** distinguishes `INSERT`, `UPDATE`, `DELETE`.
- **`actor_id`/`request_id`** link to business actors and application traces.
- **`old_row`/`new_row`** store policy-approved row snapshots.

**Never infer strict global `COMMIT` ordering from `event_id` or `recorded_at`.** Sequences allocate IDs before commit, leave gaps on rollbacks, and concurrent transactions can commit in a different order than they drew sequence values. When strict global ordering is required, use commit-ordering metadata suited to your architecture.

### 6.3. Do Not Reflexively Index Every JSONB Column

Audit tables grow fast. Every extra index adds `INSERT` overhead, WAL volume, and disk usage. Design for core investigation queries first: entity history, request ID, actor, or time window. Add extra indexes only with evidence from real workloads and `EXPLAIN`; consider time partitioning and archival lifecycles as volume grows.

## 7. PostgreSQL Triggers: Writing Audits in the Same Transaction

One way to observe every row change reaching the database is an **`AFTER` row trigger**. When SQL modifies `orders` in a transaction, the trigger inserts into `audit.change_events` **within the same transaction**. If the transaction rolls back, its audit rows roll back too.

PL/pgSQL example:

~~~sql
CREATE OR REPLACE FUNCTION audit.capture_order_change()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, audit
AS $$
DECLARE
    v_actor TEXT;
    v_request TEXT;
    v_entity_id TEXT;
    v_tenant BIGINT;
    v_old JSONB := NULL;
    v_new JSONB := NULL;
BEGIN
    -- Context must be set by authenticated Java/job layers.
    v_actor := NULLIF(current_setting('app.actor_id', true), '');
    v_request := NULLIF(current_setting('app.request_id', true), '');

    IF v_actor IS NULL THEN
        RAISE EXCEPTION 'Missing trusted audit actor'
            USING ERRCODE = 'P0001';
    END IF;

    IF TG_OP = 'DELETE' THEN
        v_entity_id := OLD.id::text;
        v_tenant := OLD.tenant_id;
        v_old := to_jsonb(OLD);
    ELSIF TG_OP = 'INSERT' THEN
        v_entity_id := NEW.id::text;
        v_tenant := NEW.tenant_id;
        v_new := to_jsonb(NEW);
    ELSE
        -- Skip no-op UPDATEs that leave all column values identical.
        IF to_jsonb(OLD) IS NOT DISTINCT FROM to_jsonb(NEW) THEN
            RETURN NULL;
        END IF;
        v_entity_id := NEW.id::text;
        v_tenant := NEW.tenant_id;
        v_old := to_jsonb(OLD);
        v_new := to_jsonb(NEW);
    END IF;

    INSERT INTO audit.change_events
        (entity_table, entity_id, tenant_id, action,
         actor_id, request_id, old_row, new_row)
    VALUES
        (TG_TABLE_SCHEMA || '.' || TG_TABLE_NAME,
         v_entity_id, v_tenant, TG_OP,
         v_actor, v_request, v_old, v_new);

    -- AFTER ROW triggers ignore return value.
    RETURN NULL;
END;
$$;

CREATE TRIGGER orders_change_audit
AFTER INSERT OR UPDATE OR DELETE
ON public.orders
FOR EACH ROW
EXECUTE FUNCTION audit.capture_order_change();
~~~

**Design points:**

1. **`AFTER INSERT/UPDATE/DELETE FOR EACH ROW`** captures row mutations; it never captures `SELECT`s or rejected attempts.
2. **`OLD`** holds the prior row on `UPDATE`/`DELETE`; **`NEW`** holds the new row on `INSERT`/`UPDATE`. On `DELETE`, `new_row` is `NULL`; on `INSERT`, `old_row` is `NULL`.
3. **`current_setting(..., true)`** reads transaction-supplied context. If no actor is set, the trigger **raises an exception**, failing the business write (*fail closed* within this example's scope).
4. **`SECURITY DEFINER`** lets the trigger insert into `audit` using the function owner's privileges while the runtime role needs no direct `INSERT` privilege on `audit`. Protect the owning role, `EXECUTE`/`ALTER` grants, schema, and **`search_path`** per security policy.
5. **`RETURN NULL`** is standard for `AFTER` triggers since return values do not modify the target row.
6. If the audit `INSERT` fails, the business statement fails too; callers must handle/roll back transactions cleanly.

**Limitation:** this example serializes full **`to_jsonb(OLD/NEW)`** for `orders`. On real tables with personal data, secrets, tokens, payment fields, or large columns, replace it with an explicit column whitelist/masking and inspect nested JSONB fields. Never copy full-row snapshots blindly across tables.

### 7.1. Triggers Are Not Absolute Tamper Protection

A database superuser, broad object owner, or specialized replication/maintenance path can edit audit rows, disable triggers, or bypass normal write paths. Therefore:

- Never grant ownership of audit tables/triggers to runtime roles.
- Separate roles permitted to alter schemas from roles reading audits.
- Monitor `ALTER`/`DROP`/`DISABLE TRIGGER` and privilege changes via an **independent DDL/DB access audit**.
- Where tamper-evident evidence is needed, export events to an independent **tamper-evident/immutable store** with separated credentials and keys.

Calling an audit table **"append-only"** relies primarily on **permissions and operational controls**; an ordinary DB table does not automatically resist high-level administrative privileges.

### 7.2. What Row Triggers Do Not Capture

- `SELECT` queries and users **viewing sensitive data**.
- Blocked `UPDATE` attempts rejected by permissions/constraints or rolled back.
- Structural changes like `CREATE TABLE`, `ALTER ROLE`, or policy edits.
- **`TRUNCATE`** when triggers cover only `INSERT`/`UPDATE`/`DELETE`.
- Special admin/replication operations configured to bypass triggers.

Add **application/security audits**, DB access audits, or event triggers/monitoring for those paths. Never claim a row trigger audits "everything in the database".

## 8. Java JDBC: Passing Actor and Request ID Within the Same Transaction

With connection pools, **never** set actor identity at session scope and risk leaving it on a connection reused by another user. A classic hazard is running session-scoped **`SET app.actor_id = ...`** and forgetting to reset, causing the next request to log the wrong actor.

PostgreSQL provides **`set_config(setting_name, new_value, is_local)`**. With **`is_local = true`**, the value lasts only for the current transaction. Java must **disable auto-commit first**, set actor/request ID, run SQL on the **exact same `Connection`**, and commit/roll back.

Java 17 example:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderStatusGateway {
    private final DataSource dataSource;

    public OrderStatusGateway(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void changeStatus(
            long tenantId,
            long orderId,
            String expectedStatus,
            String newStatus,
            String authenticatedActorId,
            String requestId) throws SQLException {

        if (tenantId <= 0 || orderId <= 0
                || authenticatedActorId == null
                || authenticatedActorId.isBlank()) {
            throw new IllegalArgumentException("Invalid audit context");
        }

        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                        "Example requires Connection owning a fresh transaction");
            }

            connection.setAutoCommit(false);
            boolean commitAttempted = false;
            boolean transactionEnded = false;

            try {
                // Transaction-scoped context never leaks across pooled requests.
                String setContext = """
                        SELECT set_config('app.actor_id', ?, true),
                               set_config('app.request_id', ?, true)
                        """;

                try (PreparedStatement context =
                             connection.prepareStatement(setContext)) {
                    context.setString(1, authenticatedActorId);
                    context.setString(2,
                            requestId == null ? "" : requestId);
                    context.execute();
                }

                String updateSql = """
                        UPDATE public.orders
                        SET status = ?,
                            updated_at = clock_timestamp()
                        WHERE tenant_id = ?
                          AND id = ?
                          AND status = ?
                        """;

                try (PreparedStatement update =
                             connection.prepareStatement(updateSql)) {
                    update.setString(1, newStatus);
                    update.setLong(2, tenantId);
                    update.setLong(3, orderId);
                    update.setString(4, expectedStatus);

                    if (update.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Order not found or status already changed");
                    }
                }

                commitAttempted = true;
                connection.commit();
                transactionEnded = true;
            } catch (SQLException | RuntimeException failure) {
                if (!commitAttempted) {
                    try {
                        connection.rollback();
                        transactionEnded = true;
                    } catch (SQLException rollbackError) {
                        failure.addSuppressed(rollbackError);
                    }
                }
                throw failure;
            } finally {
                if (transactionEnded) {
                    connection.setAutoCommit(true);
                }
                // If COMMIT outcome is unknown, let the pool/driver discard
                // the untrusted connection per safety policy.
            }
        }
    }
}
~~~

**Read the example carefully:**

- **`authenticatedActorId`** must be obtained server-side from the authenticated principal, never letting clients impersonate another actor.
- **`requestId`** links HTTP traces to audits; it is **not an idempotency key** preventing duplicate writes by itself.
- **`set_config(..., true)`** persists strictly inside the transaction and never leaks across pooled connections when used properly.
- The `UPDATE` checks **`tenant_id`, `id`, and expected `status`**, enforcing tenant isolation and optimistic state checking.
- The trigger logs inside the same transaction as `UPDATE`; if zero rows match and the app rolls back, **no committed data-change event exists**.
- When `COMMIT` fails, the code rethrows **without claiming rollback occurred**. Status reconciliation and idempotency belong at the business boundary.

This assumes the pool cleans up or discards broken connections and handles uncertain `COMMIT` outcomes safely. With **Spring `@Transactional`**, never call `connection.commit()`/`rollback()` manually on Spring-managed connections; use transaction-aware Spring/JDBC hooks to bind context to the **exact connection enlisted in the transaction**.

### 8.1. Querying After a Status Transition

~~~sql
SELECT event_id, recorded_at,
       entity_table, entity_id, actor_id, request_id,
       action, old_row, new_row
FROM audit.change_events
WHERE entity_table = 'public.orders'
  AND entity_id = '19002'
ORDER BY event_id;
~~~

If the `UPDATE` commits and actually alters a value, the event holds matching `OLD` and `NEW`. If a transaction edits `orders` and rolls back, the trigger event created inside that transaction **never appears afterward**.

**Never verify correctness merely by seeing "UPDATE sent" in Java logs.** Check the actual committed state and audit table at the authoritative database.

## 9. Which Changes Actually Get Recorded?

| Scenario | `orders` changed after `COMMIT`? | Same-transaction audit trigger |
|---|---|---|
| `INSERT` new order, `COMMIT` succeeds | Yes | `INSERT` event with `new_row` |
| `UPDATE` status, `COMMIT` succeeds | Yes | `UPDATE` event with `old_row` and `new_row` |
| `DELETE` order, `COMMIT` succeeds | Row removed | `DELETE` event with `old_row` |
| `UPDATE` then `ROLLBACK` | No | Event rolls back with data |
| `UPDATE` violates constraint, statement fails | No committed change | No committed audit event |
| `UPDATE` matches zero rows | No | No row trigger event |
| `UPDATE` assigns identical values | Logical state unchanged | Sample trigger skips if `OLD`/`NEW` identical |
| `SELECT` reads data | No | No row trigger event |
| `TRUNCATE TABLE` | Deletes rows | Not captured by the sample row trigger |
| DDL modifies table/trigger | Schema changes | Requires separate DB/DDL auditing |

A row can be updated **multiple times in one transaction**, emitting a trigger event per `UPDATE`. After `COMMIT`, the history shows those physical steps rather than one consolidated business event. When you want **one event per business decision**, consider service-level/outbox auditing alongside or instead of pure row triggers.

## 10. Reading, Filtering, and Investigating Audit Logs

Investigations usually begin from a **request ID or entity ID**, then cross-reference actor, action, timestamp, and related payloads.

### 10.1. History of an Order

~~~sql
SELECT event_id, recorded_at, action,
       actor_id, request_id,
       old_row ->> 'status' AS old_status,
       new_row ->> 'status' AS new_status
FROM audit.change_events
WHERE tenant_id = 7
  AND entity_table = 'public.orders'
  AND entity_id = '19002'
ORDER BY recorded_at, event_id;
~~~

This presents **observational ordering** by timestamp/ID, not proof of absolute `COMMIT` order across concurrent transactions.

### 10.2. Finding Changes by Actor

~~~sql
SELECT recorded_at, entity_table, entity_id,
       action, request_id
FROM audit.change_events
WHERE actor_id = 'support-17'
  AND recorded_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND recorded_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
ORDER BY recorded_at;
~~~

### 10.3. Correlating a Request

~~~sql
SELECT event_id, entity_table, entity_id, action,
       old_row, new_row
FROM audit.change_events
WHERE request_id = 'req-abc'
ORDER BY event_id;
~~~

If zero events appear, several explanations exist: the request made no data changes, matched zero rows, rolled back, wrote to an untriggered table, or failed to attach `request_id`. **Never conclude "the request never happened" simply because no committed data-change audit exists.**

### 10.4. Minimal Investigation Flow

~~~text
Incident / support ticket
         |
         v
Gather request_id, entity_id, tenant_id
         |
         v
Query committed audit events
         |
         v
Verify actor and permissions at operation time
         |
         v
Compare before/after against current state
         |
         v
Correlate application logs, auth/access logs, traces
         |
         v
Evidence-backed conclusion + preserved evidence
~~~

When exposing audit queries, restrict access by tenant, assigned team, and need-to-know. Someone allowed to view order history in Tenant A must never automatically read `old_row`/`new_row` across all tenants.

## 11. Auditing via Trigger, Application, Outbox, or CDC?

No single mechanism fits every architecture. Choose based on **real write paths**, atomicity needs, failure handling, and investigation requirements.

| Approach | Strengths | Limitations |
|---|---|---|
| **Database row trigger** | Covers standard `INSERT`/`UPDATE`/`DELETE` paths on the table; shares transaction | Hard to express business intent; write overhead; misses `SELECT`/DDL; high privileges can bypass |
| **Application writes audit in same transaction** | Captures actor, reason, operation ID, and domain intent | Every write path must comply; direct SQL/ETL scripts bypass it |
| **Transactional outbox** | Writes outbound event in same transaction, then dispatches externally | Needs dispatcher, retries, idempotent consumers, backlog monitoring |
| **CDC from WAL/binlog** | Streams committed changes, suited for external sync | Lacks actor/domain intent unless recorded alongside; offset/lag/retention management |
| **DB access/statement audit** | Tracks logins, `SELECT`s, or privileged actions per config | Often lacks entity-level before/after snapshots |
| **Event sourcing** | Business events serve as reconstructible source of truth | Architectural shift; does not automatically replace access audits |

### 11.1. Writing Inside the Application Service

A service can share **the same `Connection` and transaction**:

~~~text
BEGIN
  UPDATE orders SET status = 'CANCELLED' WHERE id = ...
  INSERT INTO audit_events (actor, reason, before, after, ...) VALUES (...)
COMMIT
~~~

Strength: captures clear domain intent ("order cancelled by customer request"). Weakness: an admin SQL script or batch job modifying `orders` outside the service emits no event unless it obeys the same contract.

**Avoid accidental double-logging:** if both a row trigger and service code insert into the same audit stream, one edit generates two events. If you want both, separate **data-change audits** from **business-action audits** and link them via operation/request ID.

### 11.2. Outbox Moves Audits to an Independent Store

~~~text
Java Transaction
    |
    +-- UPDATE orders
    +-- INSERT outbox_events(event_id, payload)
    |
  COMMIT
    |
    v
Dispatcher / CDC
    |
    v
Independent audit store / Event broker
~~~

Data and outbox rows commit or roll back atomically. A dispatcher crashing mid-publish will redeliver; consumers must **deduplicate by `event_id`** and handle ordering per contract. Never assume end-to-end "exactly-once" delivery merely because an outbox is used.

An outbox pushes evidence outside the reach of the application DB's DBAs. Yet service code forgetting to write to the outbox remains possible. When coverage of every raw SQL `UPDATE` on a table matters, triggers or tightly gated write boundaries remain relevant.

### 11.3. CDC Does Not Automatically Carry the Business Actor

CDC streams committed `INSERT`/`UPDATE`/`DELETE` row changes. However, raw row changes show table, keys, and column values—**not which HTTP user acted**. To preserve attribution, record actor/operation context in an audit table, outbox, or row metadata accessible to the connector.

CDC can encounter lag, WAL retention bloat from stuck replication slots, lost offsets, or incompatible schema changes. Monitor lag, restart recovery, replay, and duplicates.

## 12. Protecting Privileges and Actor Trustworthiness

Audits are only as trustworthy as their **threat model**. If the same role can `UPDATE` orders, `UPDATE` the audit table, `ALTER` triggers, and disable pipelines, you cannot claim immutable auditing.

### 12.1. Separation of Privileges

| Role | Recommended privileges |
|---|---|
| **`app_runtime`** | Scoped DML on business tables; zero direct write/alter access to audit tables or triggers |
| **`audit_function_owner`** | Owns trigger function with `INSERT` on audit via `SECURITY DEFINER`; non-interactive |
| **`audit_reader`** | `SELECT` via tenant-filtered, masked views/APIs |
| **`migration_role`** | Reviewed, versioned DDL; never used for HTTP requests |
| **`auditor/security role`** | Evidence retrieval and supervised review of admin activity |
| **`DBA/superuser`** | High privilege requiring separation of duties and independent monitoring |

With **`SECURITY DEFINER`**, lock down the owning role, restrict `CREATE`/`ALTER`/`EXECUTE`, and pin a safe **`search_path`**; avoid uncontrolled dynamic SQL. Runtime roles must never directly mutate audit tables.

Values read via **`current_setting('app.actor_id', true)`** are merely session/transaction settings. Anyone able to run arbitrary SQL under the runtime role can spoof that setting. You still need **authenticated principals, authorization, `PreparedStatement`, connection controls, and monitoring**—never treat a GUC setting as a cryptographic signature.

### 12.2. Restricting Audit Read Access

Audit tables often contain details regular users must never see:

- Never grant broad `SELECT` on raw audit tables.
- Query through services/views filtering by tenant, role, and permitted entities.
- Mask sensitive values on read if truly necessary, though omitting secrets upfront is best.
- Audit bulk exports and sensitive audit queries where required.
- Never dump raw audit payloads into HTTP responses, debug logs, or public dashboards.
- Never permit normal applications to delete or edit committed audit rows.

Permission to view order history in Tenant A never grants permission to view `old_row`/`new_row` for Tenant B.

## 13. Increasing Tamper Detectability

### 13.1. Permission-Based Append-Only

The runtime role lacks `UPDATE`/`DELETE`/`TRUNCATE` on audit tables; triggers only `INSERT`. This is baseline hygiene, **not protection against high-privilege owners or DBAs**.

### 13.2. Independent Storage

Export committed audit events to an external store with separate credentials, deletion/mutation controls, and retention—such as an immutable/WORM central log archive or dedicated audit store.

Ask: who controls encryption keys, who can shorten retention policies, can someone silence the exporter undetected, how do backlog/replay behave during outages, and have restores/verifications been rehearsed?

### 13.3. Hash Chains and External Anchors

A **tamper-evident** design can chain each event's hash to the prior hash:

~~~text
event1 -> H1 = HASH(canonical(event1), anchor0)
event2 -> H2 = HASH(canonical(event2), H1)
event3 -> H3 = HASH(canonical(event3), H2)
                  |
                  v
       Export H3 to an independent trusted sink
~~~

To be meaningful, this requires:

1. **Canonical serialization** standardizing field ordering, encoding, timezones, and number formatting.
2. **Well-defined logical ordering**; sequence `event_id`s do not automatically reflect `COMMIT` order.
3. **Serialized writes** if maintaining a single linear unbranched chain.
4. **Anchors/signatures stored outside the reach of actors able to edit the DB**.
5. Periodic verification, gap detection, and procedures for archival/key rotation.

Hashes stored solely inside the same DB where an attacker with full DB rights can recompute them **do not prove integrity**. Hash chains also cannot prove zero events were missed if triggers can be disabled silently.

### 13.4. Replication and Backups

Backups/WAL support recovery yet do not turn an audit table into tamper-proof evidence. Under asynchronous replication, failover can lose recently acknowledged transactions depending on settings and timing. Define **RPO/RTO for both business data and audits**, reconciling against external audit sinks upon recovery.

## 14. Minimizing Sensitive Data

Audit trails are often kept **longer** than operational tables, so copying full `OLD`/`NEW` rows amplifies PII and secret exposure.

### 14.1. What Should Not Be Logged by Default?

- Passwords, password hashes, reset tokens, refresh/access tokens, API keys.
- Private keys and DB/service connection credentials.
- Full payment card numbers, CVVs, or sensitive authentication secrets.
- National IDs, health records, and personal profiles exceeding approved need.
- HTTP request/response bodies unrelated to the audited state decision.

For a `users` table with `email`, `password_hash`, and `reset_token`, **never log full-row `to_jsonb(NEW)`** by default.

### 14.2. Explicitly Whitelist Audited Fields

Select only fields needed for investigation:

~~~sql
SELECT jsonb_build_object(
    'id', o.id,
    'status', o.status,
    'updated_at', o.updated_at
)
FROM public.orders AS o
WHERE o.id = 19002;
~~~

Inside triggers, build JSONB with **`jsonb_build_object`** over `OLD`/`NEW` using an explicit allowlist. Whenever a migration adds sensitive columns, review the audit allowlist explicitly rather than letting full-row snapshots capture them automatically.

- **Masking** limits displayed detail.
- **Hashing** supports equality checks yet does not anonymize low-entropy domains.
- **Encryption** protects at rest/in transit while still requiring key and access governance.
- **Tokenization** separates raw data from audits via a trusted token vault.

## 15. Retention, Privacy, and Legal Holds

Audits must be retained long enough for investigation without keeping every piece of PII indefinitely by default. Policies must define **per event class and approved purpose**:

- Retention duration per audit event type and read access rules.
- Archiving, export, and completeness verification.
- **Legal hold** conditions or investigations extending retention.
- Expiration workflows: deletion/anonymization, approvals, and proof of execution.
- Copies inside backups, replicas, central logs, and external sinks.
- Procedures for data-subject requests where laws/policies impose specific duties.

Never assume a single fixed retention number applies across every country, data type, or organization.

### 15.1. Time Partitioning

For high-volume audits, partition by time period:

~~~text
audit.change_events
    |
    +-- change_events_2026_11
    +-- change_events_2026_12
    +-- change_events_2027_01
~~~

This is a diagram, not runnable DDL to convert a live table in place. Partition lifecycles/archiving can reduce deletion overhead when expiring old data, provided **primary keys, unique constraints, indexes, permissions, and migrations/backfills** are designed properly for PostgreSQL. Only archive/drop partitions once retention permits and required copies are verified.

## 16. Performance Cost of Audit Trails

Same-transaction triggers sit directly on the **business write path**: every modified row can add an audit `INSERT`, JSONB serialization, index updates, and WAL writes.

| Source of overhead | Consequence |
|---|---|
| Row trigger firing across many rows | CPU grows with modified row count |
| Full `OLD`/`NEW` JSONB | More bytes, increased WAL and storage |
| Audit indexes | Extra work on every audit `INSERT` |
| Transactions holding audit writes | Longer `Connection` and lock hold times |
| Querying audits on primary | Contends for I/O/cache/CPU with live traffic |
| CDC/outbox export | Potential lag/backlog and network cost |
| Unbounded retention | Bloated tables/indexes, slower backups and vacuum |

There is no universal overhead percentage. Benchmark using realistic workloads and anonymized data, measuring:

1. `INSERT`/`UPDATE`/`DELETE` throughput and p50/p95/p99 latency.
2. `COMMIT` times, transaction durations, and pool active/pending counts.
3. WAL bytes/s, replication lag, and audit table/index growth.
4. Investigation query performance by entity/actor/request.
5. Rollback/error rates when triggers or audit storage experience issues.
6. Impact of batch updates, backfills, and large migrations.

**Never casually disable triggers during imports/backfills for speed** if omitting audits violates safety requirements. Follow a reviewed data policy and alternative evidence mechanism proving what changed during that window.

## 17. Connection Failures, Retries, and Idempotency in Auditing

### 17.1. Audit Failure Inside the Same Transaction

If an audit trigger fails to `INSERT` due to missing permissions, constraints, full disk, or DB errors, the business statement fails too. In a **fail-closed** design, the system refuses to `COMMIT` business changes without mandatory audit records.

Conversely, if a service `COMMIT`s first and emits audits externally afterward:

~~~text
UPDATE orders -> COMMIT succeeds
      |
      v
Send audit message -> Broker timeout
      |
      v
Data changed yet external audit missing
~~~

Thus "DB `COMMIT` followed by direct message send" **is not atomic**. Transactional outboxes or CDC narrow this gap, while still requiring backlog, retry, and deduplication operations.

### 17.2. Uncertain `COMMIT` Outcomes

If Java sends `COMMIT` and loses the connection, the transaction may have **committed together with its audit event** even though the client got no reply. Never assume "nothing changed" and blindly retry with a new business ID.

Persist a stable **`operation_id`/idempotency key** inside the business transaction protected by `UNIQUE` or equivalent. On failure, reconcile by `operation_id` and current authoritative state. **`request_id`** helps trace lookups yet does not enforce idempotency without uniqueness and replay logic.

### 17.3. Retries Can Emit Multiple Events

- Transaction aborted by PostgreSQL with **`40001`**: the audit event rolled back too; only the successful retry creates a committed event.
- Transaction committed yet client lost the reply: re-running without idempotency creates a **second real change** and a second audit event.
- Two genuinely independent business actions modify the same row: two events occurred and both must be kept.

Never delete "duplicate" trails by keeping only the latest event. Reconcile `operation_id`s to distinguish retries from distinct business executions.

## 18. Schema Evolution and Special Modification Paths

### 18.1. Schema Changes Affect Auditing Too

If a trigger uses full-row **`to_jsonb(NEW)`**, adding a sensitive column in a migration automatically leaks it into audit logs. Every migration must check:

1. Are new fields permitted to be audited?
2. Do masking/allowlist projections need updates?
3. Do JSONB audit consumers support the new schema version?
4. How many audit events and WAL bytes will bulk backfills generate?
5. Do any jobs update the table without setting actor context?
6. Do investigation queries and retention rules need adjustments?

### 18.2. `TRUNCATE`, DDL, `SELECT`

The sample row-level trigger captures `INSERT`/`UPDATE`/`DELETE`—not `SELECT`, `TRUNCATE`, `ALTER TABLE`, or `ALTER ROLE`. Track those via **DB statement/access/DDL auditing** or dedicated monitoring; never treat row triggers as complete activity audits.

### 18.3. Bulk Imports, Maintenance, and Replication

`COPY` and normal batch imports invoke PostgreSQL row triggers, whereas certain replication modes or admin operations have special trigger semantics. Test against your exact PostgreSQL version/config rather than assuming every path fires the same triggers.

Authorized migrations/backfills should use an authenticated **system actor** such as `migration-job:release-123` with a matching request/operation ID—never spoof an end user to mask batch writes.

## 19. Testing Correctness and Tamper Resistance

Use a separate test database, synthetic data, and production-like permissions.

| Scenario | Expectation |
|---|---|
| `INSERT` then `COMMIT` | `INSERT` event with accurate `new_row` |
| `UPDATE` then `COMMIT` | `UPDATE` event with accurate `old`/`new`, actor, request ID |
| `DELETE` then `COMMIT` | `DELETE` event with `old_row` |
| `UPDATE` then `ROLLBACK` | Data and audit roll back together |
| `UPDATE` violates constraint | Zero committed data-change events for the failed statement |
| `UPDATE` matches no rows | Zero row trigger events |
| Missing actor context | Trigger rejects per fail-closed policy |
| Two actors reuse pooled connection | Context never leaks from earlier request to next |
| Runtime role tries editing/deleting audit | Denied by DB privileges |
| Admin disables/`ALTER`s trigger | Action detected by independent monitoring |
| Schema adds a secret field | Audit does not start capturing the secret |
| Bulk `UPDATE` across many rows | Event counts and latency stay within expectations |
| Lost `COMMIT` reply | Retries do not duplicate business changes; reconcilable |
| Temporary CDC/outbox outage | Measurable backlog, idempotent replay |
| Backup restore | Data reconciled against audit and external store |
| Retention expiry or legal hold | Only eligible data purged, process logged |

### 19.1. Testing `ROLLBACK`

~~~sql
BEGIN;

SELECT set_config('app.actor_id', 'test-user', true);
SELECT set_config('app.request_id', 'test-rollback', true);

UPDATE public.orders
SET status = 'CANCELLED',
    updated_at = clock_timestamp()
WHERE id = 19002 AND tenant_id = 7;

ROLLBACK;

SELECT id, status
FROM public.orders
WHERE id = 19002 AND tenant_id = 7;

SELECT event_id
FROM audit.change_events
WHERE request_id = 'test-rollback';
~~~

**Expectation:** `orders.status` remains unchanged after `ROLLBACK`, and zero committed events exist for `test-rollback`. Use unique request IDs/isolated fixtures so tests never collide with earlier runs.

### 19.2. Testing `COMMIT`

~~~sql
BEGIN;

SELECT set_config('app.actor_id', 'test-user', true);
SELECT set_config('app.request_id', 'test-commit', true);

UPDATE public.orders
SET status = 'CANCELLED',
    updated_at = clock_timestamp()
WHERE id = 19002
  AND tenant_id = 7
  AND status = 'PAID';

COMMIT;

SELECT action, actor_id, request_id,
       old_row ->> 'status' AS old_status,
       new_row ->> 'status' AS new_status
FROM audit.change_events
WHERE request_id = 'test-commit'
ORDER BY event_id;
~~~

If the row started in `PAID` and `UPDATE` modified one row, expect an event showing **`PAID → CANCELLED`**. Reset fixtures between runs: if already `CANCELLED`, the conditional `UPDATE` matches nothing and emits nothing. Never run demo `UPDATE`s on production.

### 19.3. Testing Actor Context and Connection Pools

An essential Java test:

1. Request A authenticates as Alice, runs `UPDATE` on a pooled `Connection`, and `COMMIT`s.
2. Request B authenticates as Bob, borrows the exact same physical `Connection`, and runs `UPDATE`.
3. Verify A's audit records Alice and B's records Bob with zero carryover from A.
4. Omit actor context in a test request and verify the trigger rejects it.
5. Trigger mid-flight exceptions and rollbacks, confirming zero context leaks into subsequent requests.

This proves transaction-local context works under connection reuse; it remains complementary to protecting principals from spoofing at the auth layer.

## 20. Rollout, Operations, and Observability

Rollout checklist for a business-critical table:

1. **Define scope:** tables, operations, before/after fields, actor, correlation.
2. **Define correctness:** committed changes vs. attempted actions, approved fail-closed/fail-open behavior.
3. **Design schema:** event columns, lookup indexes, JSON versioning, retention, tenant isolation.
4. **Assign privileges:** app runtime, trigger owner, audit readers, DBAs, migration roles.
5. **Implement:** same-transaction triggers or same-`Connection` audit/outbox under clear contracts.
6. **Propagate principals:** trusted actor, transaction-local context, system actors for background jobs.
7. **Test:** commit/rollback, exceptions, pool reuse, retries, uncertain `COMMIT`s, concurrent updates.
8. **Benchmark:** write p95/p99, WAL, table growth, replication lag, investigation query times.
9. **Export externally if needed:** outbox/CDC, immutable retention, verify offsets/hashes/counts.
10. **Operate continuously:** alert on exporter failures, enforce access controls, retention, backups/restores, and migration reviews.

### 20.1. Suggested Metrics

- **`audit_events_inserted_total`**: total audit events written.
- **`audit_write_failure_total`**: audit insertion failures.
- **`audit_missing_actor_total`**: writes rejected due to missing actor.
- **`audit_export_backlog`** and **`audit_export_lag_seconds`**.
- **`audit_storage_bytes`** per period/partition.
- **`audit_query_duration_p95/p99`**.
- **`audit_integrity_check_failures_total`**.
- **`audit_access_denied_total`** or audit export counts.
- **`unknown_commit_outcome_total`** at the service layer.
- Correlation between **business writes** and **audit events** per operation, accounting for no-op `UPDATE`/`DELETE`s.

These are **suggested metric names**, not built-in PostgreSQL or JDBC names. Avoid putting `user_id`, `event_id`, or `request_id` on every metric label due to high cardinality; keep investigation identifiers in access-controlled logs/traces.

## 21. Common Design Mistakes

| Mistake | Problem | Fix |
|---|---|---|
| Treating app logs as data audits | Logs may emit before `COMMIT` or miss off-app writes | Transactional auditing tracking committed changes |
| Treating WAL as actor history | WAL serves durability/replication | Audit events carrying actor/context |
| Expecting triggers to save rolled-back `UPDATE`s | Same-transaction trigger rows roll back too | Separate attempt/security log channel |
| Assuming audit tables are inherently immutable | High-privilege roles can modify them | Privilege separation and external stores/anchors |
| Recording `current_user` as the HTTP user | Pooled DB roles are shared | Authenticated app principal via transaction-local context |
| Setting session-wide actor across pools | Identity leaks between requests | Transaction-local `set_config(..., true)` |
| Treating `request_id` as deduplication | Lacks `UNIQUE` enforcement/protocol | `operation_id`/idempotency keys |
| Using `to_jsonb(NEW)` on all tables | Accidentally logs password hashes/PII | Explicit column allowlists and masking |
| Treating `event_id` as strict `COMMIT` order | Sequences allocate before `COMMIT` with gaps | Never infer commit order without commit-ordering design |
| Assuming CDC knows end-user actors | CDC sees only row changes | Record actor at source/outbox |
| Publishing audits to brokers after `COMMIT` | Broker timeouts drop audits | Transactional outbox/CDC |
| Hashing inside the same DB to stop DBAs | Privileged attackers can recompute hashes | Anchors/signatures outside DB control |
| Keeping all audits forever | Privacy and storage bloat | Retention, data minimization, legal holds |
| Assuming row triggers catch `SELECT` and DDL | Outside row-trigger scope | Dedicated access/DDL audits |
| Disabling triggers to speed up backfills | Leaves un-audited blind spots without replacements | Review, benchmark, and use approved workflows |
| Ignoring audit errors to keep APIs up | Data mutates without mandatory audit trail | Fail closed or use approved alternative protocol |

## 22. Self-Check Exercises

### Exercise 1 — Committed or Attempted?

A service updates `orders` then rolls back because a downstream step fails. Does the sample trigger leave an audit event? How should failed attempts be tracked?

**Hint:** Same-transaction trigger events roll back. Use a separate attempt/security log channel to record aborted or rejected actions.

### Exercise 2 — Trusted Actor

An API connects as `app_runtime` for all customers. Why is logging `current_user` insufficient?

**Hint:** The DB sees only the shared role. Pass the authenticated app principal via transaction-local context.

### Exercise 3 — Pool Context Leak

Request A sets a session-scoped actor to Alice and returns the `Connection`. Request B borrows it and updates an order. What is the risk?

**Hint:** B's audit may record Alice. Use transaction-local `set_config(..., true)` and test pool reuse.

### Exercise 4 — Never Store Secrets

A `users` table holds `email`, `password_hash`, `reset_token`, and `status`. A trigger uses full-row `to_jsonb(NEW)`. What must change?

**Hint:** Audit only allowlisted fields, never tokens/password hashes, and minimize PII and read access.

### Exercise 5 — CDC Missing Context

CDC captures an `UPDATE` on `orders`. Why can't you tell which employee edited it?

**Hint:** Row-change events do not carry business actors automatically. Capture actor context at the source.

### Exercise 6 — ID Ordering

Transaction A draws `event_id` 100 and B draws 101, yet B commits before A. Can you conclude 100 committed before 101?

**Hint:** No. Sequence order is not commit order.

### Exercise 7 — Tamper Resistance

A DB owner can update the audit table and recompute in-DB hashes. Are hashes alone proof against tampering?

**Hint:** No. Use external anchors, signatures, or independent stores per threat model.

### Exercise 8 — Sending Audits Post-Commit

A service commits an order, then sends an audit message, and the broker times out. Were the two actions atomic?

**Hint:** No. Consider transactional outbox or CDC.

### Exercise 9 — Schema Evolution with PII

A migration adds `identity_document`; a trigger uses full-row `to_jsonb(NEW)`. What needs review?

**Hint:** The new column enters audits automatically and may carry sensitive data; switch to explicit allowlists/masking.

### Exercise 10 — Uncertain `COMMIT`

Java sends `COMMIT` and loses the connection. Should it log "transaction failed" and generate a new order ID to retry?

**Hint:** No. The server may already have committed. Use a stable operation ID and reconcile state.

## 23. Takeaways and Application

**Audit logs must answer who changed what, when, from what state to what state, and for which request.** To capture *committed data changes*, audit events should commit and roll back together with business data. PostgreSQL row triggers or same-transaction audit/outbox writes work well, yet never automatically capture `SELECT`s, denied requests, DDL, or high-privilege tampering.

In Java, pass **authenticated** actors on the right `Connection` within transaction scope to prevent pool identity leaks. On uncertain `COMMIT`s, reconcile idempotently rather than retrying blindly. Protect audits with least privilege, sensitive-data minimization, retention, monitoring, and external storage/verification when tamper evidence is required.

**A good audit trail does more than insert many rows**: it is transactionally accurate, reliably attributed, searchable during investigations, avoids multiplying privacy risks, and preserves persistence recoverability.
