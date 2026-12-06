# Tracking Creation Time, Update Time, and Change Provenance

In the **Data Lifecycle** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, every record has not only a current value but also a history of creation and mutation. When a Java application manages customers, orders, or business configurations, operators frequently must answer: **when was the record created, when was it last modified, who or what system made the change, which request triggered it, and was that change durably persisted?**

Storing temporal metadata and change provenance helps troubleshoot bugs, reconcile data, detect concurrent updates, and support migrations and recovery. It is an integral part of persistence boundary design alongside schemas, transactions, isolation, security, backups, and query optimization—not an arbitrary set of extra columns.

**Learning Objectives**

- Distinguish record creation/update timestamps from business event occurrence times and system ingestion times.
- Design timestamp, actor, change-source, trace-ID, and record-version fields with clear semantics.
- Perform data updates and change-log writes in the same Java/JDBC transaction.
- Explain trade-offs among application-managed auditing, triggers, CDC, and event sourcing.
- Handle concurrent updates, retries, late-arriving data, audit log security, and history recovery.

## 1. Distinguishing Easily Confused Timestamps

Suppose a customer changes their phone number at 09:00, but the device loses connectivity and only sends the request at 09:07. At 09:08, the ingestion system receives and writes the new profile version to the database. With only a single `updated_at` field, it is unclear which moment is being represented.

| Suggested Field | Question Answered | Who Typically Sets It? |
| --- | --- | --- |
| `created_at` | When was this record created in the data store? | Database at write time |
| `updated_at` | When was the most recent state-changing write performed? | Database or authoritative writer |
| `occurred_at` | When did the real-world or source-system event happen? | Event-originating system; may not be fully trusted |
| `received_at` / `ingested_at` | When did the system receive the event or ingest the data? | Ingestion component |
| `effective_at` | From when does the business rule or value take effect? | Business logic |
| `deleted_at` | When was the object marked soft-deleted? | Component owning the data |
| `recorded_at` | When was the audit log entry recorded? | Logging/audit storage system |

These timestamps can legitimately differ. For instance, a product price entered at 15:00 takes effect at 00:00 the next day: `updated_at` expresses **write time**, while `effective_at` expresses **business effective time**. When you must answer both "what did the system know at time X?" and "what value was effective at time Y?", the system may need both **transaction time** and **valid time** (a bitemporal model) rather than guessing from a single column.

### 1.1. Time Is Not a Totally Reliable Change Order

Two writes can share the same timestamp due to clock resolution. Clocks on different hosts can drift or be adjusted; even the database clock should not replace transaction ordering mechanisms. Whether a write timestamp reflects transaction start, statement start, or function execution time can also vary.

Therefore:

- Use **timestamps** for lookup, display, latency analysis, and time-range queries.
- Use **versions**, sequences, log positions, or authoritative sequence identifiers to determine newer updates or control contention.
- Use **commit status** or durably persisted events to conclude an operation succeeded; request timestamps are insufficient evidence.

## 2. Knowing "Who," "From Where," and "Why"

Time answers only part of the question. Two simultaneous edits might come from a user, an automated job, a partner sync, an admin tool, or a migration flow. **Change provenance** explains where data came from and through which process; it should be separated from the acting **actor**.

For example: a support agent initiates a shipping-address change through the admin portal; a background worker processes and writes it to the database. The business actor is the support agent, the executing actor is the worker, and the change channel is `ADMIN_PORTAL`. Recording only the worker's name obscures who requested the change.

| Metadata | Meaning | Illustrative Values |
| --- | --- | --- |
| `actor_id` / `updated_by` | Authenticated identity of the initiating actor | `user:42`, `service:importer` |
| `executed_by` | Service/job actually executing the write | `service:profile-worker` |
| `source_kind` | Channel or type of change source | `API`, `ADMIN`, `IMPORT`, `WEBHOOK`, `MIGRATION` |
| `source_reference` | Event key in the source system | `partner-event-927` |
| `request_id` | Business request ID for duplicate detection | UUID of a single operation |
| `correlation_id` | Groups processing steps across services into one trace | Input request ID |
| `reason_code` | Why the change was permitted or required | `CUSTOMER_REQUEST`, `DATA_CORRECTION` |
| `entity_version` | State version after the change | 7 |

Not every system needs all of these fields on every table. Choose data needed for **troubleshooting, investigation, and operational compliance**. A business table might hold only the latest metadata, while a change log preserves fuller history. Identities and sources must be extracted from **authenticated contexts or trusted ingestion systems**, never trusted directly from a client-supplied `updated_by` string.

### 2.1. Source of Truth and Provenance History

The system originating a value is not always the **final authority** on that value. For example, a partner sends a shipping address via webhook, yet the Order service may need to verify address-change eligibility and order status before accepting it. Logs should record "proposal received from partner" and "Order accepted/updated" as distinct events when the business requires it.

Also distinguish **requester**, **approver**, and **executor** in multi-step workflows. Never record an uncommitted operation as a succeeded change merely because a request was received.

## 3. Choosing an Appropriate Tracking Level

Three common levels offer increasing traceability:

| Tracking Level | What Is Stored | Can Answer | Limitations |
| --- | --- | --- | --- |
| **Current metadata** | `created_at`, `updated_at`, `created_by`, `updated_by`, `version` | Who edited last, when, whether record changed | Cannot tell the full history of prior edits |
| **Audit log** | One row per confirmed operation, source, actor, time, version, change type | Sequence of actions, origin, link between request and record | If storing metadata only, cannot restore old values |
| **State history / event log** | Snapshots, record versions, or business events needed for reconstruction | Values at historical points and how state evolved | Costs storage; adds schema, security, and historical read complexity |

If the requirement is simply showing "last updated," metadata fields may suffice. If you need to explain why a balance changed or satisfy audit inquiries, you generally must store **controlled immutable history**. If you must reconstruct any value at an earlier point in time, logs containing only `actor_id` and `updated_at` are insufficient; state data or events capable of reconstruction must be retained.

## 4. Illustrative Schema Design

The example below uses **PostgreSQL** to illustrate `UUID`, `TIMESTAMPTZ`, and `RETURNING` syntax; adapt data types, time functions, and statements for other DBMSs.

~~~sql
CREATE TABLE customer_profile (
    customer_id UUID PRIMARY KEY,
    display_name TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1 CHECK (version >= 1),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by TEXT NOT NULL,
    updated_by TEXT NOT NULL,
    change_source TEXT NOT NULL
);

CREATE TABLE customer_change_log (
    event_id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    request_id UUID NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('CREATED', 'UPDATED', 'DELETED')),
    entity_version BIGINT NOT NULL CHECK (entity_version >= 1),
    actor_id TEXT NOT NULL,
    source_kind TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (customer_id, request_id),
    UNIQUE (customer_id, entity_version)
);

CREATE INDEX idx_profile_updated_at
    ON customer_profile (updated_at);

CREATE INDEX idx_change_log_customer_recorded
    ON customer_change_log (customer_id, recorded_at DESC);
~~~

**Design decisions explained:**

1. `created_at` is set at record creation and never modified on updates. `updated_at` updates whenever an accepted modification occurs. On creation, both values can be equal.
2. `version` increments on state changes and serves **optimistic locking**; timestamps serve informational and analytical purposes.
3. `created_by` and `updated_by` describe actors for the current record. `change_source` reflects the source of the **most recent change**, not the entire source history.
4. `customer_change_log` stores metadata history. The unique constraint on `(customer_id, entity_version)` catches multiple log entries for the same version; `(customer_id, request_id)` prevents duplicate effects from the same request, provided the application honors the request ID contract.
5. The log table has no direct foreign key to the profile table so audit trails can still persist after a valid hard delete. This requires explicit protection, access control, retention, and deletion policies.
6. Create indexes only for actual query needs. An index on `updated_at` helps find recently modified records but increases write overhead; the log index helps view per-customer history. Measure query plans and write volume before adding more indexes.

PostgreSQL `TIMESTAMPTZ` stores an absolute instant and formats it per the session time zone; it **does not store the original time zone name separately**. If you need the user's chosen location or time zone, store that field separately. Use `Instant` in Java for absolute timestamps, converting to the user's time zone for display.

**Note on timestamps:** `CURRENT_TIMESTAMP` in PostgreSQL represents transaction start time and can stay constant across multiple statements in the same transaction. `clock_timestamp()` reads the actual wall-clock time when the function executes. Align your choice with business definitions; never use timestamps alone to arbitrate transaction ordering, and never infer absolute commit time from `updated_at`.

### 4.1. Update and Delete Conventions

With the schema above, every write path must follow the same convention:

- **CREATE:** write version 1, `created_at`, `updated_at`, `created_by`, `updated_by`, and a `CREATED` event in the same transaction.
- **UPDATE:** preserve `created_at`/`created_by`, increment `version`, update last-write metadata, and insert an `UPDATED` event.
- **DELETE:** choose soft delete (`deleted_at`, `deleted_by`, deletion status) or hard delete per business rules. If a `DELETED` event with the next version is needed, write the log before/within the delete transaction per the appropriate identity rules.
- **No-op:** if the new data matches the old state, explicitly define whether it counts as an update. A common convention is not incrementing version or writing a change log when state did not actually change, while optionally logging *request received* elsewhere.

Conventions must apply across APIs, batch jobs, imports, and migrations. Setting `updated_at` only in controllers fails to ensure all write paths maintain the field.

## 5. Writing Data and Change History in the Same Transaction

Suppose a customer renames their display name via API. We want to guarantee two updates **succeed together or fail together**:

1. Update the row in `customer_profile` conditioned on current version.
2. Insert a row into `customer_change_log` with the post-update version and metadata from a trusted context.

If the profile updates yet the audit write fails, the system loses provenance for the change. Writing both in the **same transaction** ensures atomicity.

~~~mermaid
flowchart TB
    A["Authenticated request / Job / Import"] --> B["Application service (Java)"]
    B --> C["Verify permissions and business rules"]
    C --> T["Database transaction"]
    T --> D["UPDATE profile if version matches"]
    D --> E["INSERT change log"]
    E --> F{"Both succeeded?"}
    F -->|"Yes"| G["COMMIT"]
    F -->|"No"| H["ROLLBACK"]
    G --> I["Result + event/outbox if needed"]
~~~

### 5.1. Conditional Update Statement

~~~sql
UPDATE customer_profile
SET display_name = :display_name,
    updated_at = clock_timestamp(),
    updated_by = :actor_id,
    change_source = :source_kind,
    version = version + 1
WHERE customer_id = :customer_id
  AND version = :expected_version
RETURNING version, updated_at;
~~~

If **zero rows** are returned, the record does not exist or the version changed: the application must not insert an `UPDATED` event as if the update succeeded. The `:param` notation here is for readability; standard JDBC `PreparedStatement` uses `?` placeholders.

### 5.2. Java/JDBC Example

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;
import javax.sql.DataSource;

record ChangeContext(String actorId, String sourceKind, UUID requestId) {}
record UpdateResult(long newVersion, Instant updatedAt) {}

public final class CustomerProfileWriter {
    private final DataSource dataSource;

    public CustomerProfileWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<UpdateResult> rename(
            UUID customerId, long expectedVersion,
            String newName, ChangeContext context) throws SQLException {

        // Application service must authenticate actor, source, and permissions before calling.
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                UpdateResult changed;
                try (PreparedStatement statement = connection.prepareStatement("""
                        UPDATE customer_profile
                        SET display_name = ?,
                            updated_at = clock_timestamp(),
                            updated_by = ?,
                            change_source = ?,
                            version = version + 1
                        WHERE customer_id = ? AND version = ?
                        RETURNING version, updated_at
                        """)) {
                    statement.setString(1, newName);
                    statement.setString(2, context.actorId());
                    statement.setString(3, context.sourceKind());
                    statement.setObject(4, customerId);
                    statement.setLong(5, expectedVersion);

                    try (ResultSet result = statement.executeQuery()) {
                        if (!result.next()) {
                            connection.rollback();
                            return Optional.empty();
                        }
                        changed = new UpdateResult(
                                result.getLong("version"),
                                result.getTimestamp("updated_at").toInstant()
                        );
                    }
                }

                try (PreparedStatement statement = connection.prepareStatement("""
                        INSERT INTO customer_change_log
                            (event_id, customer_id, request_id, action,
                             entity_version, actor_id, source_kind)
                        VALUES (?, ?, ?, 'UPDATED', ?, ?, ?)
                        """)) {
                    statement.setObject(1, UUID.randomUUID());
                    statement.setObject(2, customerId);
                    statement.setObject(3, context.requestId());
                    statement.setLong(4, changed.newVersion());
                    statement.setString(5, context.actorId());
                    statement.setString(6, context.sourceKind());
                    statement.executeUpdate();
                }

                connection.commit();
                return Optional.of(changed);
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
~~~

This example illustrates **a single UPDATE operation** using Java text blocks (Java 15+), PostgreSQL, and JDBC. CREATE/DELETE paths must also write logs transactionally per policy. For production readiness, add input validation, access control, application-level transaction management, error mapping, and timeout bounds. Returning `Optional.empty()` currently conflates "record not found" and "version conflict"; a complete API should return distinct errors after controlled checks.

**Retries must be designed explicitly:** the `request_id` constraint prevents writing two logs for one request, yet does not automatically return the previous outcome if a client retries after `COMMIT` succeeded and the response dropped. For full idempotency, look up the processed request, verify payload compatibility, and return the stored outcome—never mint a new request ID for retries of the same business action. A connection drop during commit can leave the outcome **indeterminate from the client's perspective**; reconcile using the request ID or version.

## 6. Concurrency and Accuracy of "Last Updated"

Two users open version 4 of a profile:

1. User A submits a rename with `expectedVersion = 4`.
2. User B also submits a rename from version 4.
3. Whichever reaches the database first and commits updates the record to version 5.
4. The other request cannot overwrite version 5 due to `WHERE version = 4`; the application returns a conflict, reloads data, and lets the user decide.

Checking `updated_at` in Java and then issuing an unconditional `UPDATE` allows one thread to overwrite the other, causing a **lost update**. Checking the version directly in the SQL statement controls this case.

When ordering history, `version` defines the mutation sequence of **a single record**, not a global order across multiple tables or services. If the system uses an event stream/outbox, include aggregate info, version, and per-aggregate ordering guarantees. A `recorded_at` column alone cannot resolve commit-order and event-delivery issues.

## 7. Mechanisms for Recording History and Provenance

No single mechanism fits every system. Choose based on granularity, number of write paths, and audit requirements.

| Mechanism | How It Works | Strengths | Limitations |
| --- | --- | --- | --- |
| **Application-managed audit** | Application service writes state and log in the same transaction | Rich business context, actor, reason, and request ID | Every write path must follow the convention |
| **Database trigger** | Trigger runs on table INSERT/UPDATE/DELETE | Covers all SQL paths, even writes outside the app | Hard to know business actor without safely passing context; logic hidden in DB |
| **Change Data Capture (CDC)** | Reads change stream from WAL/binlog or equivalent | Captures committed DB changes; great for syncing | Lacks business reason or initiator on its own; requires managing log retention, schemas, and lag |
| **Event sourcing** | Persists business event sequence as source of truth and derives state | Very clear business behavior history if events are modeled well | Demands careful event design, replay, versioning, and complex data fixes |
| **Temporal/history tables** | DB or app stores row versions over time | Easy to query past state when configured properly | DB-dependent support; still needs actor/source context |

For example, CDC detects `display_name` changing from A to B, but cannot reliably tell whether it was a customer request or an admin correction. If investigation needs that context, capture it at the write site or emit business events carrying authenticated metadata.

### 7.1. Outbox Helps Propagate Provenance to Other Systems

When search, analytics, or caches need notification, you can insert an **outbox event** in the same transaction as the record and audit entry. A publisher reads committed outbox rows and dispatches them to a broker. If sending fails, it retries; recipients must handle duplicate messages.

~~~mermaid
flowchart LR
    A["Java command"] --> DB[("Transaction: business row + audit + outbox")]
    DB --> P["Outbox publisher"]
    P --> Q["Message broker"]
    Q --> R["Read model / cache / analytics"]
~~~

Outbox and CDC can **complement** auditing, yet do not automatically replace business history. Outbox payloads should carry event ID, aggregate ID, version, source, and correlation ID as needed, while avoiding unnecessary personal data exposure to downstream consumers.

## 8. Late-Arriving Data, Backfills, and Schema Evolution

A historical batch import may insert records into the database today for transactions that happened last year. Writing the historical time into `created_at` misleads operators about when the system *created the record*; replacing `occurred_at` with the current time corrupts business reports.

For late-arriving data, record:

- `occurred_at`: when the event happened in the source system.
- `ingested_at`: when the application received it.
- `created_at`: when the record was created in the current store.
- `source_kind`, `source_reference`: source system and reconciliation key.

When adding these columns to a live table, migrate cautiously:

1. **Expand schema:** add new columns, initially nullable so running app instances do not break.
2. **Add write logic:** all new write paths populate accurate source metadata, avoiding fake defaults like `updated_by = 'system'` for everything.
3. **Backfill old data:** populate only values backed by logs or source systems. If exact timestamps or actors are unknown, use NULL or an explicit "unknown" state per data contract—never fabricate migration timestamps as real creation times.
4. **Verify:** compare row counts, validate timestamps and sources, and measure impact on write throughput and indexes.
5. **Tighten constraints:** only after all write paths and historical data qualify, enforce `NOT NULL`, indexes, or new rules.

Records imported during migration may need both **original timestamps** and **ingestion timestamps**. Document semantics clearly so historical metrics do not mix with current operational metrics.

## 9. Security, Reliability, and Log Retention

Change logs are often sensitive data: they can reveal user identities, profile edit histories, transaction codes, and operational details. Design protections from the start:

- **Source authentication:** obtain `actor_id` and `source_kind` from verified server context; distinguish end users from service accounts. For webhooks, verify signatures, tokens, or agreed authentication schemes.
- **Access control:** restrict who can read full histories; application accounts should only have appropriate write privileges; never grant arbitrary update/delete permissions on logs.
- **Integrity:** favor append-only logs, identity constraints, backups, and tampering detection; for strict audit needs, use immutable storage, signatures, or hash chains per verified design.
- **Data minimization:** never log passwords, tokens, secret keys, sensitive payment info, or full payloads unnecessarily. If storing before/after diffs, whitelist allowed fields, encrypt, and enforce case-specific access controls.
- **Retention and deletion:** define retention durations, long-term archival, and personal-data erasure handling per applicable obligations. Auditing is not an excuse to retain all data forever.
- **Recoverability:** back up business and audit data synchronously to a consistent recovery point. Upon restore, reconcile versions, logs, outboxes, and downstream systems that already received prior events.

Do not confuse **application logs** with **audit logs**: technical debug logs typically have short retention, can drop lines, get filtered, or contain sensitive stack traces; business audit logs require defined schemas, durability, and access-control contracts.

## 10. Querying and Monitoring Change History

Typical operational questions include "which source just modified this record?" or "how many updates came from batch imports in the last 24 hours?" Depending on needs, query the state and log tables:

~~~sql
-- Recently updated records:
SELECT customer_id, updated_at, updated_by, change_source, version
FROM customer_profile
WHERE updated_at >= :from_time
ORDER BY updated_at DESC;

-- One customer's history by version:
SELECT entity_version, action, actor_id, source_kind,
       request_id, recorded_at
FROM customer_change_log
WHERE customer_id = :customer_id
ORDER BY entity_version DESC;

-- Changes by source within a time range:
SELECT source_kind, COUNT(*) AS change_count
FROM customer_change_log
WHERE recorded_at >= :from_time
  AND recorded_at < :to_time
GROUP BY source_kind;
~~~

In JDBC, bind parameters in the SQL examples using `PreparedStatement` rather than concatenating user input. For fast-growing audit tables, consider query-driven indexes, time-based partitioning, cold archival, and defined retention; avoid full table scans on API paths.

Metrics worth tracking include: version-conflict rates, audit-write failure rates, duplicate request ID counts, lag between `occurred_at` and `ingested_at`, outbox/CDC lag, pending event counts, and records missing provenance metadata. These measurements help separate genuine write failures from slow read-model propagation.

## 11. Practical Scenario

An order shows "paid" in the primary table, while the customer-support portal still shows "pending." On the orders table:

| Field | Illustrative Value |
| --- | --- |
| `order_id` | `ORD-205` |
| `status` | `PAID` |
| `updated_at` | 10:05:13 UTC |
| `updated_by` | `service:payment-consumer` |
| `change_source` | `WEBHOOK` |
| `version` | 9 |

The audit log records the version 9 update with the webhook's `request_id`. The support read model has only applied up to version 8.

**Analysis steps:**

1. Identify Order as the authoritative source for order status; the support read model serves display needs and can lag.
2. Compare `version = 9` in the audit log with the version applied by the read model. Do not conclude based solely on timestamps.
3. Trace `request_id` and `correlation_id` through outbox, broker, and consumer; check for unpublished, failed, or duplicate events.
4. Allow the read model to apply valid events only according to version-ordering rules. If an event is missing, replay or rebuild from the authoritative source via a reliable procedure.
5. If the audit shows the payment webhook ran twice, inspect idempotency constraints and retry policy; verify the business event mutated state only once.

**Self-assessment check:** If a record shows `updated_at = 10:05:13` without `updated_by` or `request_id`, can you prove who changed it? No: timestamps do not prove identity, intent, or execution path. If the audit log only stores `"UPDATED"` without prior values, can you reconstruct the old name from the log? No: you need snapshots, state versions, or events carrying sufficient information to rebuild.

## 12. Pre-Implementation Design Checklist

- [ ] Clearly defined `created_at`, `updated_at`, `occurred_at`, `ingested_at`, and `effective_at` when used.
- [ ] Established rules for absolute time, UTC vs. display time zone, clock source, and resolution.
- [ ] Captured actor, source, request ID, and correlation ID from verified contexts.
- [ ] Every CREATE/UPDATE/DELETE write path enforces the same metadata and audit conventions.
- [ ] Audits and business changes commit atomically when integrity requires it.
- [ ] Versions/locking protect against lost updates; timestamps are never used as concurrency checks.
- [ ] Retries and connection drops at commit have identifier-based reconciliation paths.
- [ ] Selected an appropriate history level: current metadata, audit metadata, snapshots, or event logs.
- [ ] Planned indexes, retention, backups/restores, access controls, and sensitive-data handling.
- [ ] Migrations/backfills never fabricate "unknown" timestamps or actors as authoritative facts.

**Remember:** Tracking the data lifecycle requires combining **time**, **actor**, **source**, **request identity**, and **version**. `created_at`/`updated_at` tell you the latest state; transactional auditing explains the sequence of changes; and full state history or event logs enable reconstructing prior values. A sound persistence boundary in Java always clarifies what each piece of metadata means and how to verify it when failures occur.
