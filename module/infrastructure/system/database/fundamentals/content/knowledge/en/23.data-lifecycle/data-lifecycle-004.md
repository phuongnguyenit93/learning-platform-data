# Change History and Audit Trail Requirements

> **Chapter:** Data Lifecycle  
> **Module:** DATABASE_FUNDAMENTALS

A student requests an email address change. Later, the support team needs to know who made the change, when it occurred, what the before and after values were, which request initiated the operation, and whether the change was approved. If the system only stores the new email value, the answers to those questions may already be lost.

**Change history** preserves versions or change events of data over time. An **audit trail** records important actions along with enough information to explain who did what, to which object, when, through which flow, and with what outcome. The two concepts are related but not identical: version history focuses on data state across points in time; an audit trail focuses on evidence of actions and accountability.

A sound design must determine which data requires history, what level of detail to record, whether the actor identity source is trustworthy, how to protect logs from modification/deletion, retention periods, and how to locate events during an investigation. Storing everything indefinitely is not a good traceability strategy: logs may contain personal data, secrets, or massive volumes, creating security, privacy, and operational cost risks.

This lesson belongs to the **DATABASE_FUNDAMENTALS** module and connects to SQL, transactions, integrity constraints, access control, data security, backups, and DBMS operations.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish change history, audit trails, application logs, database logs, CDC, temporal tables, and event sourcing.
2. Identify the fields required for a change event to be traceable.
3. Design history tables using event-based or versioned-data models.
4. Explain how to write audit events in the same transaction as business changes to ensure consistency.
5. Choose among application-layer logging, triggers, temporal features, and CDC based on requirements.
6. Protect actor identity, integrity, read permissions, and modification/deletion controls for audit data.
7. Establish retention, archiving, partitioning, and sensitive-data handling policies.
8. Query history to answer who, what, when, on which record, and via which request.
9. Test history recording across commits, rollbacks, bulk updates, and system failures.
10. Recognize the limitations of audit trails and build verifiable traceability workflows.

## 1. Why Store Change History?

### 1.1. Current Values Do Not Explain the Past

A regular table typically holds the latest state:

```sql
SELECT student_id, email
FROM students
WHERE student_id = 101;
```

The result shows the current email. It does not answer:

- What was the previous email?
- Who requested the change?
- When did the change happen?
- Did the change come through the UI, an API, or a background job?
- Was there an associated ticket or approval request?
- Was the record modified multiple times within a period?

If business requirements or internal controls need these answers, storing only the current state is insufficient.

### 1.2. Common Scenarios Requiring Traceability

- **User support:** finding out why a profile or order status changed.
- **Incident investigation:** identifying which operations occurred before data became corrupted.
- **Access control:** recording who read, modified, exported, or deleted sensitive data when policy requires it.
- **Reconciliation:** explaining changes in balances, payment statuses, or inventory quantities.
- **Business recovery:** finding previous values to fix data through an approved workflow.
- **Compliance and auditing:** providing evidence per applicable policies, contracts, or regulations.
- **Process analysis:** understanding which steps a record passed through and how long each took.

Not every table and column needs the same level of history. Determine the purpose before designing.

### 1.3. Distinguishing Log and History Types

| Mechanism | Primary Question Answered | Typical Contents |
|---|---|---|
| **Change history** | From what value to what value did data change? | Old/new versions, effective timestamps |
| **Audit trail** | Who performed what action on which object? | Actor, action, object, time, source, outcome |
| **Application log** | How did the application handle requests and what events occurred? | Request ID, endpoint, errors, processing time |
| **Database log** | What does the DBMS record for recovery and operations? | WAL, redo, transaction log, error log |
| **CDC** | What data changes occurred to forward to other systems? | Insert/update/delete stream, log position |
| **Temporal table** | What state did a row have during each time interval? | Row versions with start/end timestamps |
| **Event sourcing** | What domain events produced the current state? | Domain events stored as the primary source of data |

These mechanisms can complement one another. For example, an audit trail records the actor and reason; temporal history stores row versions; CDC forwards changes to an analytical warehouse. Do not treat one mechanism as automatically replacing all others.

## 2. What Should an Audit Event Record?

A valuable traceability event must carry enough context for an investigator to understand what happened without guessing.

### 2.1. Common Fields

| Field | Meaning | Example |
|---|---|---|
| **event_id** | Unique identifier of the event | UUID or incrementing number |
| **occurred_at** | Time the event occurred per system convention | Timestamp with timezone |
| **actor_id** | User, service account, or process performing the action | Employee ID, service ID |
| **actor_type** | Principal type | USER, SERVICE, SYSTEM |
| **action** | Operation performed | CREATE, UPDATE, DELETE, EXPORT |
| **entity_type** | Type of affected object | STUDENT, ORDER, PAYMENT |
| **entity_id** | Object identifier | student_id = 101 |
| **old_values** | Values before change, if needed | Old email, old status |
| **new_values** | Values after change, if needed | New email, new status |
| **request_id / correlation_id** | Link to a request or cross-service trace | UUID from API gateway |
| **source** | Origin of the operation | Web, mobile, batch, admin |
| **reason / ticket_id** | Reason or business reference | Support ticket |
| **outcome** | Result of the action | SUCCESS, DENIED, FAILED |
| **metadata** | Controlled additional context | Normalized IP, application version |

Not every event needs all fields. Select according to traceability goals, verifiability, and data minimization principles.

### 2.2. Who Is the Actor?

An actor can be:

- An authenticated user.
- A support agent or administrator.
- An application service account.
- A background task, scheduler, or data import job.
- An integration process from an external system.

Do not record all actions under a generic actor such as `application` if the system can distinguish users and services. Equally, never accept an unverified identity directly from a client-supplied field.

If the DBMS only sees a single shared application account, the DBMS's `current_user` typically identifies only that connection account and does not know the end user. The application must pass the authenticated actor context through a trusted channel. Understand the limitation: if every request uses the same DB credential, the DBMS cannot independently prove that the application-declared actor is an actual authenticated user.

### 2.3. Which Timestamps Need Recording?

It may be necessary to distinguish:

- **Event time:** when the business action occurred.
- **Recorded time:** when the audit event was written to the log store.
- **Effective time:** when the change begins taking effect in business terms.
- **Ingest time:** when the event was received by a downstream system.

These times can differ due to queues, batches, system clocks, or delayed processing. Use timestamps with timezones, synchronize server clocks, and document the meaning of each field. Do not treat timestamp ordering across multiple machines as a total order unless the system has an appropriate synchronization or sequencing mechanism.

### 2.4. Store Before/After or Only Delta?

Two common approaches:

- **Snapshot:** store the entire state before and after.
- **Delta:** store only the fields that actually changed, along with old and new values.

Snapshots make version reconstruction easier but can duplicate sensitive data and bloat log tables. Deltas are more compact, but require knowing the schema and interpretation rules to reconstruct state. For large or sensitive data, explicitly select tracked columns and exclude secrets.

Do not write passwords, password hashes (unless required for a specialized control), tokens, API keys, credentials, payment card data, or secret contents into regular audit payloads. Password hashes are also sensitive data and do not belong in change history.

## 3. Designing the Audit Trail Table

### 3.1. Event Table Model

An append-oriented table can store each action as a row:

```sql
CREATE TABLE audit_events (
    event_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    occurred_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actor_id       TEXT NOT NULL,
    actor_type     TEXT NOT NULL,
    action         TEXT NOT NULL,
    entity_type    TEXT NOT NULL,
    entity_id      TEXT NOT NULL,
    old_values     JSONB,
    new_values     JSONB,
    request_id     TEXT,
    source         TEXT,
    reason         TEXT,
    outcome        TEXT NOT NULL DEFAULT 'SUCCESS'
);
```

This is a PostgreSQL example. Identity, timestamp, and JSON syntax vary by DBMS. If supporting multiple DBMSs, map to equivalent data types and features.

### 3.2. Choosing Appropriate Identifier Types

`entity_id` can be text to hold keys of multiple object types, though if the system only tracks one table, using the exact key type can be better for validation and querying. `event_id` can be an incrementing integer or UUID; the choice depends on ordering, distribution, and integration requirements.

Do not use a generic key column to replace real foreign keys without understanding the trade-off. A multi-entity audit model typically cannot have a single simple foreign key referencing multiple distinct tables; existence must be checked at the application layer, or separate audit tables used if referential constraints are critical.

### 3.3. Indexing for Investigation Queries

Queries typically look up:

- Full history of an entity.
- All operations by an actor within a time range.
- Events tied to a request/ticket.
- Events by action type or outcome.

Example indexes:

```sql
CREATE INDEX idx_audit_entity_time
    ON audit_events (entity_type, entity_id, occurred_at DESC);

CREATE INDEX idx_audit_actor_time
    ON audit_events (actor_id, occurred_at DESC);

CREATE INDEX idx_audit_request
    ON audit_events (request_id);
```

Do not index every field. Each index increases storage and write overhead; prioritize real investigative and reporting queries.

### 3.4. Splitting Audits by Data Category When Needed

A single unified table is convenient for cross-entity queries, but can forfeit type constraints and yield heterogeneous payloads. Separate audit tables for `student_audit`, `payment_audit`, or `permission_audit` allow stricter schemas, separate access permissions, and distinct retention policies.

Organize based on scale, sensitivity, query needs, and retention policy. No single model fits every system.

## 4. Writing Audits in the Same Transaction as Business Changes

This is an important principle to avoid history claiming a change happened when the actual business data never committed.

### 4.1. Why Same Transaction?

Suppose an application updates a student's email and writes an audit event as two independent operations:

1. Update the `students` table.
2. Insert into `audit_events`.

If step 1 commits and step 2 fails, the data changed without corresponding history. If the audit is written first and the update fails, the log may describe a change that never occurred.

When both operations belong to the same transaction, the DBMS commits or rolls back both as one unit.

```mermaid
flowchart TD
    A["BEGIN"]
    B["UPDATE business data"]
    C["INSERT audit event"]
    D{"Both operations succeed?"}
    E["COMMIT"]
    F["ROLLBACK"]
    G["State and audit exist together"]
    H["No partial change or audit saved"]
    A --> B --> C --> D
    D -->|Yes| E --> G
    D -->|No| F --> H
```

### 4.2. Example Update and Audit Write in PostgreSQL

```sql
BEGIN;

WITH changed AS (
    UPDATE students
    SET email = $1,
        updated_at = CURRENT_TIMESTAMP
    WHERE student_id = $2
    RETURNING student_id, email
)
INSERT INTO audit_events (
    actor_id,
    actor_type,
    action,
    entity_type,
    entity_id,
    new_values,
    request_id,
    source,
    reason
)
SELECT
    $3,
    'USER',
    'UPDATE',
    'STUDENT',
    changed.student_id::text,
    jsonb_build_object('email', changed.email),
    $4,
    'WEB',
    $5
FROM changed;

COMMIT;
```

The example shows the update and audit insert in the same transaction. It records only the new value; if the old value is needed, read and lock the row before updating, use a trigger, or structure the statement accordingly. Do not read the old value in a separate transaction and assume it still holds at update time.

In a real application, if the statement finds no matching row, the `changed` CTE produces no rows and creates no audit event. The application must distinguish "object not found" from "successfully updated."

### 4.3. If the Transaction Rolls Back, the Audit Rolls Back Too

If an audit event is in the same transaction, when the transaction rolls back, that event also rolls back. This is the desired behavior for history of **committed data changes**.

However, certain security actions need recording even when a business operation fails—such as failed logins, denied access, or rejected data modification requests. Such events should not depend on a rolled-back business transaction. They can be written via a security event pipeline or a controlled independent transaction/connection. Design error logging so events are not lost when the DBMS itself is unavailable; durable queues or dedicated logging systems may be appropriate.

### 4.4. Passing Actor and Request Context

If an application uses a shared DB account, it can pass the authenticated actor within the transaction:

```sql
BEGIN;

SELECT set_config('app.actor_id', $1, true);
SELECT set_config('app.request_id', $2, true);

UPDATE students
SET email = $3
WHERE student_id = $4;

COMMIT;
```

The third parameter of `set_config` is `true` to scope the setting to the current PostgreSQL transaction. Triggers can read the context via `current_setting('app.actor_id', true)`.

This is trusted application-set context, not independent DBMS-verified evidence. Never populate actor directly from an unverified request field. If application users can execute arbitrary SQL using the same DB credential, they can spoof session variables. For high-assurance requirements, consider distinct DB identities, separated roles, a trusted intermediary service, or external event signing/verification.

## 5. Application-Layer Logging vs. Triggers

Both options have pros and cons.

### 5.1. Application-Layer Logging

The application knows rich business context:

- Authenticated actor.
- Request ID and interface source.
- Reason for change, ticket, and approval workflow.
- Business meaning of the action.
- Which data is permitted in logs.

The advantage is rich semantic audit events that integrate easily with workflows. The drawback is every write path must adhere to the same rule. An admin script, batch job, or another service might update a table and forget to write an audit if there is no shared control.

### 5.2. Database Trigger Logging

Triggers execute whenever table operations occur, so they can record history even when updates come from multiple applications or direct SQL statements.

PostgreSQL example illustrating a row-change audit trigger:

```sql
CREATE OR REPLACE FUNCTION audit_student_change()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    v_old JSONB;
    v_new JSONB;
    v_actor TEXT;
    v_request TEXT;
    v_student_id TEXT;
BEGIN
    v_actor := nullif(current_setting('app.actor_id', true), '');
    v_request := nullif(current_setting('app.request_id', true), '');

    IF v_actor IS NULL THEN
        RAISE EXCEPTION 'Missing trusted audit actor context';
    END IF;

    IF TG_OP = 'INSERT' THEN
        v_new := to_jsonb(NEW);
        v_student_id := v_new ->> 'student_id';
    ELSIF TG_OP = 'UPDATE' THEN
        v_old := to_jsonb(OLD);
        v_new := to_jsonb(NEW);
        v_student_id := v_new ->> 'student_id';
    ELSIF TG_OP = 'DELETE' THEN
        v_old := to_jsonb(OLD);
        v_student_id := v_old ->> 'student_id';
    END IF;

    INSERT INTO audit_events (
        actor_id,
        actor_type,
        action,
        entity_type,
        entity_id,
        old_values,
        new_values,
        request_id,
        outcome
    )
    VALUES (
        v_actor,
        'USER',
        TG_OP,
        'STUDENT',
        v_student_id,
        v_old,
        v_new,
        v_request,
        'SUCCESS'
    );

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_students_audit
AFTER INSERT OR UPDATE OR DELETE ON students
FOR EACH ROW
EXECUTE FUNCTION audit_student_change();
```

This is an illustrative PostgreSQL example. In actual deployments, exclude sensitive columns before building `old_values` and `new_values`, verify trigger permissions, define actor policies for background jobs, and account for bulk update behavior. If a trigger logs entire rows, it can duplicate sensitive data or produce huge logs.

### 5.3. Comparing the Two Approaches

| Criterion | Application Layer | DBMS Trigger |
|---|---|---|
| Business context | Rich, easy to log reason/request | Requires passing context from the application |
| Coverage of multiple write paths | Requires shared conventions and control across all callers | Covers operations on the triggered table |
| DBMS dependency | Generally lower | Depends on syntax and trigger engine |
| Performance | Can be tailored per business flow | Adds work inside write transactions |
| Missed audits | Can happen if callers forget | Harder to skip in normal operations, though high privileges can still bypass |
| Maintenance | Audit logic lives in code | Audit logic sits near the schema and needs migration management |
| Change semantics | Easy to record business actions | Triggers typically see physical INSERT/UPDATE/DELETE |

They can be combined: the application records semantic business events; triggers record critical row changes to cover other write paths. Avoid duplicate events or ambiguity about which event is the source of truth.

## 6. Storing Data Versions Over Time

### 6.1. History Table with valid_from and valid_to

A simple design can maintain a current table and a history table:

```sql
CREATE TABLE student_history (
    history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL,
    email TEXT NOT NULL,
    status TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    changed_by TEXT,
    change_reason TEXT,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);
```

Each version has a validity interval from `valid_from` to `valid_to`. The standard interval convention is half-open: `[valid_from, valid_to)`. The current version has `valid_to IS NULL`.

### 6.2. Querying State at a Point in Time

```sql
SELECT student_id, email, status
FROM student_history
WHERE student_id = $1
  AND valid_from <= $2
  AND (valid_to > $2 OR valid_to IS NULL);
```

The condition finds the version effective at the passed timestamp. Ensure no two versions of the same object have overlapping intervals. This can be enforced using exclusion constraints in PostgreSQL or corresponding logic/constraints in other DBMSs.

### 6.3. Updating Versions in the Same Transaction

When modifying a student, the typical process is:

1. Lock the current row or use an appropriate concurrency mechanism.
2. Close the old version's validity interval by setting `valid_to`.
3. Create the new version with `valid_from`.
4. Update the current table if the design has a separate current table.
5. Commit both the change and history in the same transaction.

If multiple transactions update the same object, handle locking or optimistic concurrency to prevent overlapping ranges or lost versions. A version column or concurrency token can help detect updates based on stale data.

### 6.4. Audit Events vs. Temporal History

| Audit Event | Version History |
|---|---|
| Records actions and context | Records state over time intervals |
| Includes actor, source, reason, request | Includes valid_from, valid_to, version data |
| Can record denied or failed actions | Usually reflects committed/existing versions |
| Does not necessarily store enough data to rebuild rows | Targets querying state at a point in time |
| Good for investigating who did what | Good for answering what value data had at that time |

A system may need both. Temporal history does not automatically record who viewed data; audit events do not automatically guarantee accurate full-state reconstruction if payloads record only a few fields.

## 7. What Roles Do CDC and Event Sourcing Play?

### 7.1. Change Data Capture (CDC)

CDC reads changes from the transaction log or DBMS mechanisms and streams events to other systems, such as data warehouses, search indexes, or message brokers.

CDC is suitable when you need to:

- Synchronize data across systems.
- Update near-real-time reports.
- Build data pipelines.
- Track database-level inserts/updates/deletes.

CDC can provide before/after values or partial information depending on the connector and configuration. It generally does not automatically know the business reason, end user, or approval ticket. If actor/reason is needed, that context must be included in source data or business events.

### 7.2. Event Sourcing

In event sourcing, business events are the primary data source. Current state is built from a stream of events such as `StudentRegistered`, `EmailChanged`, and `EnrollmentCancelled`.

This is a fundamentally different architecture from merely adding an audit table to an existing CRUD application. Event sourcing requires managing event schemas, ordering, idempotency, replay, snapshots, event correction, and version compatibility. Do not switch to event sourcing solely to get an audit trail.

### 7.3. Choosing Mechanisms by Goal

| Need | Commonly Suitable Mechanism |
|---|---|
| Know who edited which field and why | Business-layer audit trail |
| View record state on an earlier date | Temporal/version history |
| Stream changes to a data warehouse | CDC |
| Store domain events as source of truth | Event sourcing |
| Investigate application errors and requests | Application logs + correlation IDs |
| Recover from DBMS crash | WAL/redo/transaction logs + backups |

## 8. Ensuring Integrity and Trustworthiness of the Audit Trail

An audit table does not automatically become trustworthy evidence. Control who can write, read, edit, delete, and alter the logging mechanism.

### 8.1. Append-Only by Principle

For already-written audit events, normal application runtime should only have necessary INSERT and SELECT permissions, without UPDATE/DELETE privileges:

```sql
REVOKE UPDATE, DELETE, TRUNCATE
ON audit_events
FROM app_runtime;

GRANT INSERT
ON audit_events
TO app_runtime;

GRANT SELECT
ON audit_events
TO audit_reader;
```

This is a PostgreSQL permission example; configure owners, schemas, sequences, and real permissions per environment. Table owners or superusers can still alter structures/permissions and intervene more deeply. Thus, application-level append-only is not synonymous with absolute immutability against DBAs or infrastructure administrators.

### 8.2. Separation of Duties

Roles can be separated into:

- **Application runtime:** writes events via permitted APIs, cannot edit/delete history.
- **Audit reader:** reads and queries history within job scope.
- **Security auditor:** investigates security events, with broader yet controlled access.
- **Database administrator:** administers the system; privileged sensitive operations must be logged in an independent layer.
- **Retention service:** deletes/archives per approved policy, with separate logs and two-person control if needed.

Do not use one shared account with full read, edit, and delete permissions over all audit data for every component.

### 8.3. Off-DBMS Copies and Immutable Storage

If someone with DBMS admin rights could delete both business data and audit tables, forward a copy of events to an independent system:

- Log collector or SIEM.
- Object storage with retention lock/WORM.
- Dedicated log store with separate credentials and permissions.
- Encrypted backups with integrity verification and separate deletion rights.

External copies help detect or limit tampering at the source. They still require access control, retention, retrievability, and recovery procedures.

### 8.4. Hash Chains and Tamper Detection

Some systems compute a hash chaining the previous event to the next event:

```text
event_hash = HASH(previous_hash || canonical_event_payload)
```

If an old event's content is altered, downstream hashes no longer match. This can help detect tampering, but is effective only when:

- Payloads are canonicalized before hashing.
- Keys or hash checkpoints are protected separately.
- Late-arriving events and concurrent writes are handled properly.
- Periodic hashes are exported to an independent location.
- Verification procedures run and alert on mismatches.

A hash chain does not prevent a privileged attacker from rewriting the entire chain if they also control the keys and checkpoints. Therefore, do not call it "immutable/tamper-proof"; it is a tamper-detection mechanism under a specific threat model.

## 9. Privacy and Sensitive Data in History

History can be more sensitive than current tables because it retains older values, including data that was updated or hidden from the UI.

### 9.1. Record Only What Is Necessary

Before storing before/after values, ask:

- Is this field needed to explain the change?
- Can we log the field name and status instead of the full value?
- Can it be partially masked?
- Does old personal data need to be kept for the entire retention period?
- Can a reference ID be used instead of the payload?

Do not write passwords, tokens, session cookies, secrets, private keys, or authentication credentials into audit logs. For payment or health data, apply specialized policies and restricted access controls.

### 9.2. Policy-Driven Retention and Deletion

Retention policies should define:

- Which event types must be kept.
- Hot-tier retention period.
- Archive-tier retention period.
- Handling of legal holds or open investigations.
- Who approves deletion.
- How to prove data was deleted or expired.
- How backups and replicas affect when data is actually removed.

There is no universal retention period for all audits. Periods must align with purpose, contracts, applicable regulations, and organizational legal review.

### 9.3. Audit Read Access Must Also Be Controlled

Audit logs may contain IP addresses, old emails, approvers, customer information, and administrative details. Enforce role-based access control, log access to audit logs when needed, and avoid exposing full payloads on general dashboards.

### 9.4. Personal Data Erasure and History

Personal data erasure requests can conflict with evidence retention needs. Do not unilaterally decide to retain all data forever or delete all history immediately. Establish a process to determine retention bases, required retention scope, anonymization/pseudonymization feasibility, and backup handling per applicable policy.

## 10. Performance and Scale of History Tables

Audit data tends to grow quickly, especially when logging every update or access.

### 10.1. Impact on Write Transactions

Every audit insert adds I/O, WAL/redo, index maintenance, and can lengthen lock duration. Synchronous triggers inside transactions also slow business operations. Measure write overhead and verify whether audit inserts become a bottleneck.

Do not silently drop audits under high load. If asynchronous processing is needed, use an outbox or durable queue and clearly define the window during which events have not yet reached the central audit store.

### 10.2. Time-Based Partitioning

For large tables, monthly or quarterly partitioning can help manage retention and time-range queries:

```text
audit_events
├── audit_events_2026_10
├── audit_events_2026_11
├── audit_events_2026_12
└── audit_events_2027_01
```

Partitioning is DBMS-dependent. Design primary keys/unique constraints compatible with the partition key, per-partition indexes, and future partition creation plans. Do not make partitions excessively granular without clear benefit.

### 10.3. Archiving and Querying Old History

Frequently used data can reside in the hot database; older events move to lower-cost archive storage. Ensure investigators can query archives via defined workflows, verify integrity, and understand retrieval latency.

Do not drop an old partition merely because a new month started. Before deleting, verify retention, legal holds, backups, downstream copies, and approval workflows.

### 10.4. Indexes and JSON Payloads

Indexing full JSON payloads can consume significant space. If queries frequently search by actor, entity, action, time, or request ID, store those fields as dedicated columns and index them according to query patterns. Use JSON only for flexible payload portions; do not push every frequent search predicate into JSON.

## 11. Querying for Investigation and History Reconstruction

### 11.1. Viewing Full History of an Object

```sql
SELECT
    occurred_at,
    actor_id,
    action,
    old_values,
    new_values,
    request_id,
    reason
FROM audit_events
WHERE entity_type = 'STUDENT'
  AND entity_id = $1
ORDER BY occurred_at, event_id;
```

The sort includes `event_id` for deterministic ordering when multiple events share a timestamp. If causal ordering across services is needed, correlation IDs or business sequences may be required; timestamps alone do not prove causality.

### 11.2. Viewing an Actor's Activity

```sql
SELECT occurred_at, action, entity_type, entity_id, request_id
FROM audit_events
WHERE actor_id = $1
  AND occurred_at >= $2
  AND occurred_at < $3
ORDER BY occurred_at DESC;
```

This query can support reviewing activity within a time range. Enforce strict permissions because it can aggregate an individual user's or employee's behavior.

### 11.3. Finding Events by Request

```sql
SELECT occurred_at, actor_id, action, entity_type, entity_id, outcome
FROM audit_events
WHERE request_id = $1
ORDER BY occurred_at, event_id;
```

One request may generate multiple events across multiple services. Consistent correlation IDs connect application logs, audit events, and distributed traces. Do not rely on request ID alone as sole proof of actor identity or transaction ordering.

### 11.4. Detecting Anomalous Changes

Reports can be built for:

- One actor updating a large number of records in a short period.
- Deletions or data exports outside business hours.
- Role/permission changes.
- Repeated failures or denied attempts.
- Sensitive field changes without a ticket or reason.

Detection rules must account for legitimate batch jobs and operational tasks to reduce false positives. Assign ownership to act on alerts rather than merely storing logs.

## 12. Differences Across DBMSs

Database management systems provide different features and syntax. Always verify the exact version and configuration in use.

| DBMS | Available Mechanisms | Key Considerations |
|---|---|---|
| **PostgreSQL** | Triggers, audit tables, WAL/CDC, audit extensions | Session context must be set by the app; WAL does not automatically provide full business actor info |
| **MySQL** | Triggers, history tables, binary log/CDC, audit plugins depending on distribution | Engine, binlog format, and plugins affect capture behavior |
| **SQL Server** | Temporal tables, Change Data Capture, Change Tracking, SQL Server Audit, triggers | Mechanisms serve different goals; do not confuse Change Tracking with auditing |
| **Oracle Database** | Flashback/Flashback Data Archive, Unified Auditing, redo-based capture | Must understand retention, privileges, and features per edition/configuration |
| **SQLite** | Triggers and application-managed history tables | Lacks centralized server-style auditing; OS file permissions and storage security are critical |

### 12.1. PostgreSQL

Triggers can write OLD/NEW to an audit table, or the application can write events in the same transaction. PostgreSQL WAL serves recovery and can feed logical decoding/CDC, though WAL does not automatically include context like end users or business reasons.

### 12.2. MySQL

Triggers can populate history tables; binary logs support replication and CDC. Binary logs record database-level changes per configuration and do not automatically replace a business audit trail. Check `binlog_format`, storage engine, and downstream tools.

### 12.3. SQL Server

Temporal tables automatically manage time-based row versions for certain historical query cases. Change Data Capture records changes for downstream consumption; Change Tracking provides lighter-weight change indicators rather than a full copy of every old/new value. SQL Server Audit captures audit events within configured scopes. Choose the right feature for the objective.

### 12.4. Oracle Database

Oracle provides features such as Flashback and Unified Auditing. Flashback supports viewing/recovering historical state subject to configuration and retention; Unified Auditing records configured actions for auditing. Do not assume all editions or configurations have identical features.

### 12.5. SQLite

SQLite can use triggers to record history in another table within the same database file. Since the database is typically a local file, audit protection also depends on file permissions, backups, encryption, and how the application distributes the file. If users can modify the file directly, triggers are not a strong security boundary.

## 13. Difficult Scenarios Requiring Explicit Design

### 13.1. Bulk Updates

A single UPDATE statement can modify thousands of rows. A `FOR EACH ROW` trigger records one event per row, whereas the application might log only a single summary event for the batch.

Decide whether requirements call for:

- Per-entity change tracking.
- A batch event with count, predicate, and list of referenced IDs.
- Combining a batch event with per-row history.

Logging only "ran UPDATE on 5,000 rows" may leave investigators unable to tell which records changed. Logging full row payloads for every row can create huge logs. Balance according to need.

### 13.2. Deleting Data

On hard delete, current data disappears. If traceability is required, audit events or history must be recorded before or alongside DELETE. Soft delete (`deleted_at`, `deleted_by`) helps operations but does not replace an audit trail when full action context and reasons are needed.

### 13.3. Changes from Migrations or Administration

Not every change comes from an end user. Migrations, emergency data fixes, imports, and scheduled jobs need dedicated actors/services, reasons, change request IDs, and scope. Do not attribute these operations to a fictitious user.

### 13.4. Schema Changes

Row-level data audits do not necessarily capture all DDL changes. If table creation/deletion, permission changes, function edits, or security configuration changes must be tracked, use corresponding DDL/database audit mechanisms. Define scope clearly: DML auditing and DDL auditing are distinct.

### 13.5. Read and Export Operations

Some policies require logging access to or export of sensitive data, not just modifications. Audit events can record READ, EXPORT, DOWNLOAD, or ACCESS_DENIED, but scope carefully. Logging every SELECT on every table can produce massive log volume; focus on policy-mandated data and actions.

### 13.6. Commits with Uncertain Outcomes

If a client loses connection during commit, the application may not know whether the transaction committed. Do not write a success audit event in another transaction and assume the business operation succeeded. Use idempotency keys, status lookups, or a consistent outbox design to determine the outcome.

## 14. Process for Investigating a Data Change

When data is reported as incorrectly modified, an investigation process may include:

1. Identify the entity, key, and relevant time window.
2. Retrieve version history or audit events for the entity.
3. Find actor, actor type, source, request ID, and reason.
4. Look up the correlation ID in application logs and distributed traces.
5. Check other changes in the same transaction or batch.
6. Reconcile current state with previous versions and source data.
7. Determine whether the operation came from a user, service, migration, or background job.
8. Verify the actor's permissions at event time if stored.
9. Assess whether events are missing, duplicated, late, or tampered with.
10. Document conclusions, evidence, approvers, and corrective actions.

Do not directly edit audit records to "clean up" investigation history. If an erroneous log entry is found, create an adjusting event or record investigation findings through a formal process while preserving traces of the original entry.

## 15. Testing History Recording Systems

An audit design must be tested for correctness, completeness, and protection.

| Test | Execution | Expected Result |
|---|---|---|
| Insert | Create an entity | CREATE event exists with accurate actor and entity |
| Update | Change a field | Accurate before/after or delta recorded |
| Delete | Delete an entity | DELETE event and entity identifier recorded |
| Rollback | Write data then intentionally roll back | No successful audit event for uncommitted changes |
| Missing actor | Perform change without actor context | Rejected or explicitly logged as SYSTEM per policy |
| Concurrent update | Two transactions edit same object | No lost history or overlapping versions |
| Bulk update | Update multiple rows | Event count and scope match policy |
| Sensitive fields | Modify secret fields | Audit does not store unintended secrets |
| Permissions | Runtime attempts UPDATE/DELETE on audit | Denied |
| Retention | Run expiration process on test data | Only eligible data is archived/deleted |
| Restore | Restore backup and audit data | Traceability links and ordering remain usable |
| Tamper check | Modify test payload | Integrity mechanism detects it if configured |

### 15.1. Test All Write Paths

If there are multiple write paths such as APIs, workers, imports, admin scripts, and triggers, test every path. A single CRUD test does not prove all sources are audited.

### 15.2. Count Reconciliation

For critical business tables, reconcile the count of successful changes against audit events over the same period, action type, and source. Discrepancies can stem from retries, batches, disabled triggers, rolled-back transactions, or late events; investigate rather than assuming every difference is a bug.

## 16. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Keeping the current value is enough." | You cannot know old values, actors, and reasons without storing history. |
| "Application logs and audit trails are the same." | Application logs describe technical processing; audit trails require action semantics and evidence. |
| "WAL/binlog automatically identifies end users." | DBMS logs mainly record database-level changes; business actor info may be absent. |
| "Triggers automatically guarantee audits cannot be altered." | High-privilege users can alter triggers, permissions, or tables; independent copies and DBA controls are required. |
| "Just store full-row before/after JSON." | Can copy secrets and personal data; select fields, mask, and apply retention. |
| "Audits must always commit even if the business transaction rolls back." | History of committed changes should usually share the transaction; failed/denied events need a separate security stream. |
| "Timestamps definitively determine order across all machines." | Clocks drift and events arrive late; use sequences, transaction/request correlation, or causal mechanisms when needed. |
| "CDC is a complete audit trail." | CDC often lacks actor/reason and business semantics. |
| "Temporal tables record who made the edit." | Temporal history mainly stores versions and time; actor info requires additional mechanisms. |
| "Event sourcing is just an audit table." | Event sourcing uses domain events as the primary source of state and has specific architectural demands. |
| "Append-only means DBAs cannot delete." | Runtime permissions can be restricted, but administrative privileges still need controls and independent copies. |
| "A hash chain makes logs unforgeable." | Hash chains aid tamper detection when keys/checkpoints are protected; they do not eliminate all threats. |
| "Keeping audits forever is safer." | Retaining too long increases privacy risks, costs, and breach exposure. |
| "Only UPDATE needs auditing." | Depending on requirements, CREATE, DELETE, access, exports, denied actions, and DDL may also need auditing. |

## 17. Audit Trail Design Checklist

Before release:

- [ ] Traceability goals and action types to record are defined.
- [ ] Actor, actor type, entity, action, and timestamp have clear definitions.
- [ ] Request/correlation IDs propagate across relevant layers.
- [ ] Actor identity comes from authenticated sources, never trusting arbitrary client fields.
- [ ] Before/after values include only strictly necessary fields.
- [ ] Passwords, tokens, secrets, and sensitive data are excluded or separately protected.
- [ ] Business changes and audit events are written in the same transaction when consistency is required.
- [ ] Failed/denied events have a suitable separate logging stream.
- [ ] Decided whether to use application audits, triggers, temporal history, CDC, or a combination.
- [ ] Runtime has no permission to modify/delete audit events outside policy.
- [ ] Audit read permissions are restricted and monitored.
- [ ] Independent copies or tamper-detection mechanisms exist per threat model.
- [ ] Retention, archiving, legal hold, and data deletion rules are defined.
- [ ] Indexes and partitions suit query patterns, scale, and retention.
- [ ] Rollbacks, concurrent updates, bulk changes, and all write paths are tested.
- [ ] Investigation, reconciliation, and remediation procedures exist.
- [ ] Backup/restore covers historical data and has been tested.

## 18. Self-Check Questions

**Question 1.** Distinguish change history and audit trails.

**Question 2.** Why is storing only the current email value insufficient to investigate a change?

**Question 3.** Name at least six useful fields of an audit event.

**Question 4.** Is the actor seen by the DBMS always the end user? Explain.

**Question 5.** Distinguish event time, recorded time, and effective time.

**Question 6.** Compare snapshot vs. delta when storing before/after values.

**Question 7.** Why should business updates and audit inserts usually be in the same transaction?

**Question 8.** When a transaction rolls back, what happens to an audit event in the same transaction? When is a separate logging stream needed?

**Question 9.** Compare auditing at the application layer vs. using triggers.

**Question 10.** What question does temporal/version history help answer that audit events may not answer directly?

**Question 11.** How does CDC differ from an audit trail in goal and context?

**Question 12.** Is event sourcing merely adding an audit table to a CRUD application?

**Question 13.** Why is INSERT-only permission for runtime insufficient to protect audits from all administrators?

**Question 14.** How does a hash chain help detect tampering? Why can it not be called absolutely immutable?

**Question 15.** Why shouldn't passwords, tokens, or full payloads be written to audit logs?

**Question 16.** When an audit table grows large, how can time-based partitioning help? What needs attention?

**Question 17.** How do you trace a change from an audit event to application logs across multiple services?

**Question 18.** Describe how to handle auditing when a batch updates thousands of rows.

**Question 19.** If a client disconnects during commit, why shouldn't the application assume both the audit and business operation succeeded?

**Question 20.** List at least five tests required for an audit trail system.

### Suggested Answers

1. Change history stores versions/values over time; an audit trail records who performed what action on which object, when, and in what context.
2. Current values lack old email, actor, timestamp, source, or reason for change.
3. event_id, occurred_at, actor_id, actor_type, action, entity_type, entity_id, request_id, source, reason, outcome, old/new values.
4. No. If the application uses a shared DB account, the DBMS typically sees only that account; the application must pass the authenticated actor through a trusted context.
5. Event time is when the action occurred; recorded time is when the log was written; effective time is when the change takes business effect.
6. Snapshots save full state, making reconstruction easy but consuming storage and risking sensitive-data duplication; deltas save only changed fields, which is leaner but requires schema/interpretation rules.
7. To avoid having committed business state without an audit, or a successful audit recorded for a rolled-back change.
8. An audit event in the same transaction also rolls back; failed/denied events like invalid logins need a dedicated security log stream.
9. The application layer has rich business context but can be missed on other write paths; triggers cover DML on the attached table but lack rich context and depend on the DBMS.
10. The state of a row at a specific point in time or validity interval.
11. CDC forwards data changes to other systems; an audit trail needs actor, reason, and action semantics, which CDC does not necessarily have.
12. No. Event sourcing uses domain events as the primary source of state and requires replay, versioning, idempotency, and event schema management.
13. Owners/superusers can modify permissions, triggers, or tables; separation of duties, DBA activity logging, and off-DBMS copies are needed.
14. Each hash depends on the previous hash and payload; editing one event breaks the chain. If an attacker controls the keys/checkpoints, they can rewrite the chain.
15. Because audit logs often have wider access scopes and longer retention; logging secrets increases breach impact and is unnecessary for normal traceability.
16. Partitioning helps manage time-range queries, archiving, and retention; attention is needed for unique keys, indexes, future partition creation, and legal holds.
17. Use a unified request/correlation ID to look up events in the audit store, application logs, and distributed traces; verify actor and ordering via related data.
18. Choose per-row logging, a batch event with references, or a combination of batch events and row history; ensure the exact scope of changed records can be identified.
19. Commit outcome may be unknown when connection drops; use idempotency keys or status checks before retrying or recording conclusions.
20. Insert, update, delete, rollback, missing actor, concurrent update, bulk update, sensitive fields, runtime permissions, retention, restore, and tamper checks.

## Key Takeaways

- **Change history** answers how data changed from one value to another; **audit trails** answer who did what, when, to which object, and in what context.
- Record authenticated actor, action, object, timestamp, request ID, and reason as needed; do not trust arbitrary client-declared identities.
- Write audits for committed changes in the same transaction as business data; failed or denied events require an appropriate separate stream.
- Application audits, triggers, temporal history, CDC, and event sourcing serve different objectives; choose based on the questions to be answered.
- Protect audits with least privilege, append-only runtime permissions, independent copies, DBA controls, and tamper-detection mechanisms.
- Minimize sensitive data, define retention/archiving, and thoroughly test all write paths, rollbacks, concurrency, restores, and investigations.
