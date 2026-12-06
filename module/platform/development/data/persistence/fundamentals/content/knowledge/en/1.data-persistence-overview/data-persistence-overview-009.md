# Why Application-Level Write Success Is Not Enough to Conclude Data Is Safe

An API returns `201 Created`, the UI displays “Saved”, and the logs record `save succeeded`. Minutes later, the user cannot find the data. That does not necessarily mean the API lied: the operation may have **succeeded at one layer** without meeting the level of guarantee that users mean by “safe”.

In the **DATA_PERSISTENCE_FUNDAMENTALS** module, we learn how to choose data models, design schemas, queries, indexes, transactions, isolation, concurrency control, and Java persistence boundaries—while also handling connection errors, schema evolution, security, backups, and performance. This lesson belongs to the **Orientation** chapter and answers a foundational question: *where was “save succeeded” actually confirmed, which failures can the data survive, and who can recover data when something goes wrong?*

After this lesson, you will be able to:

- Distinguish between an application accepting a request, a write statement executing, a transaction committing, and data being durably recorded.
- Identify gaps between `COMMIT`, HTTP acknowledgments, caches, replicas, and backups.
- Properly handle cases where it is unknown whether a transaction committed, preventing duplicate writes on retry.
- Ask the right questions and design verification tests matching data-loss, recovery, and security requirements.

## 1. “Saved” Is Not Specific Enough

Consider placing an order: the buyer clicks **Place Order**, and the server returns an order ID and success message. We must separate at least six events:

| Event | What can be concluded | What cannot yet be concluded |
| --- | --- | --- |
| Application receives and validates request | Input data passed some validation rules | Data reached the database |
| `INSERT` returns affected row count | Database processed the statement in the current transaction context | Transaction has committed, especially when `autoCommit=false` |
| `COMMIT` acknowledged by the database | Transaction committed per the DBMS's mechanisms and configuration | All disk failures, zone outages, or accidental deletes are recoverable |
| Storage subsystem confirms durable write | Data passed volatile memory layers per storage contract | Hardware cannot fail, misconfigurations cannot happen, or whole site cannot be lost |
| Another replica receives the change | Another copy exists per the active replication mechanism | Replica is fully caught up or can restore accidentally deleted records |
| Backups exist and restores were drilled | Empirical basis for recoverability at the tested point in time | All latest writes are in the backup, or restoration is instantaneous |

These rows describe **distinct guarantee levels**, not a sequential checklist every system runs identically. For instance, in JDBC with `autoCommit=true`, a single statement may start and commit its own transaction; with `autoCommit=false`, a successful `executeUpdate()` says nothing about whether a later commit succeeds. You cannot guess what “success” means without knowing transaction boundaries, driver settings, DBMS behavior, and storage configuration.

**Durability** is the ability of committed changes to survive failure classes covered by the system's guarantees. Yet **data safety** is broader:

- **Integrity:** data obeys constraints—no orders missing line items or invalid balances.
- **Read consistency:** readers observe valid state per the designed consistency level; caches and replicas may lag behind the primary.
- **Availability and recoverability:** the app keeps serving or can be restored when a server, disk, or whole region fails.
- **Security and access control:** records cannot be read, altered, or deleted by unauthorized actors.
- **Auditability:** knowing who changed data, when, and having enough logs to investigate incidents.

A system can durably persist **wrong values** due to a pricing bug, or commit valid data only to lose it later because an operator ran a mistaken `DELETE`. Therefore, durability alone is never the whole answer.

## 2. Which Layers Does Data Cross Before Reaching “Disk”?

In a typical Java → database flow, data may pass through multiple layers:

```mermaid
flowchart TD
    A[HTTP request / Java task] --> B[Validation and business logic]
    B --> C[JDBC or persistence library]
    C --> D[Transaction and DB internal memory]
    D --> E[Transaction log, e.g., WAL]
    E --> F[OS / storage device cache layer]
    F --> G[Durable storage]
    D --> H[Return outcome to application]
    H --> I[HTTP 2xx to client]
```

*This diagram depicts only the components involved; exactly when the DB sends confirmation and flushes to hardware depends on the engine and configuration. Do not assume every arrow completes before the HTTP response returns.*

### 2.1. Application Memory and Write Calls

Mutating a Java object (`order.setStatus(PAID)`) only alters application memory. Even calling `repository.save(order)` requires checking whether the framework actually issued SQL or merely queued changes in a persistence context. With JPA/Hibernate, `flush()` synchronizes changes into SQL, yet **does not mean commit**; rolling back after `flush()` still discards those changes.

Similarly, `Files.writeString(path, text)` returning usually means the write call completed per the API and OS contract. It does not inherently guarantee data left the page cache or that directory metadata survives power loss. When specific durability is required, inspect file-open options, `FileChannel.force(...)`, atomic rename behavior, metadata sync, and filesystem/disk guarantees. Do not extrapolate database guarantees to arbitrary file writes.

### 2.2. Transactions, WAL, and Commit Confirmation

Many relational DBMSs use a **write-ahead log (WAL)** or equivalent journal: before considering changes durable, they write recovery records to the log per their protocol. Main data pages may reach disk later. After a crash, the DBMS uses the log to **redo** committed transactions and **undo** uncommitted changes.

Still, actual behavior depends on configuration. For example, a DBMS in asynchronous commit mode may return confirmation before the log is forced to durable media. On sudden power loss right then, transactions acknowledged to the app remain at risk. Even with sync enabled, final guarantees depend on the OS, storage controller, and whether hardware honors flush commands.

Never memorize a blanket rule like “if `commit()` returned, data cannot be lost”. Ask: **which DB, which version, which sync mode, on which storage medium, and protecting against which failure?**

### 2.3. Replicas and Backups Solve Different Problems

**Replicas** are typically used for high availability, primary failover, or read scaling. With asynchronous replication, the primary may confirm commits before replicas receive changes; if the primary fails right then, un-replicated changes can be lost upon failover. Synchronous or quorum replication raises guarantees, trading off latency and potential blocking when peers are missing.

**Backups** restore historical points in time—crucial against accidental deletions, software bugs, ransomware, or corruption replicated to every follower. Having replicas does not mean having backups: an erroneous `DELETE` very likely replicates to every replica. Merely having backup files is also not enough: verify file integrity, decryption key access, restore execution, and usability of restored data.

## 3. An Order Creation Request Can Fail at Multiple Points

Suppose an API creates an order, decrements stock, commits, and returns `201`. The table shows failure windows:

| Failure timing | Potential consequence | How the application should treat it |
| --- | --- | --- |
| Before emitting SQL | No durable change in DB | Can report failure clearly |
| After `INSERT`, before `COMMIT` | Transaction may roll back when connection dies | Do not report success based solely on affected row count |
| Connection drops while DB processes `COMMIT` | Commit may have succeeded **or** failed | Outcome is **unknown**; reconcile using a request key |
| `COMMIT` succeeded, before HTTP response returns | Record committed, yet client received no confirmation | Client may retry; deduplication is mandatory |
| API returned HTTP response, then power fails | Survival depends on configured durability guarantees | Verify DB and storage guarantees against this failure class |
| After durable save, someone deletes accidentally | Original write succeeded, yet data is now gone | Requires permissions, audit trails, and point-in-time recovery |

**Losing the connection during commit** is especially treacherous: receiving a `SQLException` in Java does not prove the transaction rolled back. The database may have committed and then lost the response packet. If the application blindly retries the entire operation without deduplication, an order or charge can occur twice.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Java API
    participant D as Database
    C->>A: Create order (request_key = R42)
    A->>D: BEGIN; INSERT; COMMIT
    D--xA: COMMIT response lost
    Note over A,D: Java does not know whether commit completed
    A-->>C: Timeout / unknown status
    C->>A: Retry with request_key = R42
    A->>D: Look up R42; create only if absent
    D-->>A: Same order result
    A-->>C: Consistent result for R42
```

Here, `request_key` is an **idempotency key** supplied by the client or issued by the system, kept identical across retries of *the same business request*. The database should enforce a unique constraint on this key. If the same key arrives with a different payload, the application must return a conflict error instead of treating it as the same request.

## 4. Java: Placing the Success Boundary at Commit and Handling Unknown Outcomes

The illustrative example uses JDBC and a PostgreSQL-style table; adjust types and syntax for other DBMSs.

```sql
CREATE TABLE orders (
    id           UUID PRIMARY KEY,
    request_key  VARCHAR(100) NOT NULL UNIQUE,
    customer_id  UUID NOT NULL,
    total_cents  BIGINT NOT NULL CHECK (total_cents >= 0),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

The code below returns success only after the commit call returns, separating pre-commit errors from **errors during commit**:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;

public final class OrderWriter {
    private final DataSource dataSource;

    public OrderWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void create(UUID id, String requestKey,
                       UUID customerId, long totalCents) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try (PreparedStatement statement = connection.prepareStatement(
                    "INSERT INTO orders " +
                    "(id, request_key, customer_id, total_cents) VALUES (?, ?, ?, ?)")) {
                statement.setObject(1, id);
                statement.setString(2, requestKey);
                statement.setObject(3, customerId);
                statement.setLong(4, totalCents);
                statement.executeUpdate();
            } catch (SQLException writeError) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    writeError.addSuppressed(rollbackError);
                }
                throw writeError;
            }

            try {
                connection.commit();
            } catch (SQLException commitError) {
                // Connection failure may mask an already succeeded COMMIT.
                throw new CommitOutcomeUnknownException(commitError);
            }
        }
    }

    public static final class CommitOutcomeUnknownException
            extends RuntimeException {
        public CommitOutcomeUnknownException(SQLException cause) {
            super("Cannot determine whether the transaction committed", cause);
        }
    }
}
```

This illustrates **transaction boundaries**, not a complete retry-handling API. A production service must also handle duplicate `request_key` conflicts, fetch existing results, compare request payloads, and define client status responses. `UNIQUE(request_key)` stops duplicate DB inserts, yet does not by itself reconstruct the business response or verify matching payloads.

A real retry workflow should follow these principles:

1. The client sends one stable `request_key` for one logical order intent.
2. The server persists that key **in the same transaction** as the business mutation with a DB unique constraint.
3. If the key already exists, the server checks the prior request's payload/semantics and returns the matching result, or signals a conflict.
4. If connection fails during commit, the server **reconciles by key** once the DB is reachable again. Missing records on a lagging read replica do not prove the transaction failed to commit.
5. Retry side-effecting operations only after designing idempotency or reliable state verification.

**Note on Spring `@Transactional`:** `repository.save(...)` typically executes **before** the interceptor commits the transaction. If a service returns an object and the proxy commits afterward, the controller must ensure an HTTP success response completes only once the transaction boundary finishes cleanly. `saveAndFlush()` does not replace commit either. On unknown commit outcomes, the key-reconciliation rule still applies.

## 5. “Safe” Must Be Tied to Failure Models and Recovery Targets

No single setting guarantees “data will never be lost”. Before choosing technologies or commit modes, define the **failure model**: must the system survive JVM crashes, machine reboots, power loss, disk failure, whole-region outages, accidental deletions, bad schema migrations, or unauthorized access?

| Failure to survive | Typically involved mechanisms | Meaningful verification test |
| --- | --- | --- |
| Java process killed | DB transactions and commits; no reliance on Java RAM | Kill the app right after commit; read back from a fresh session |
| DB process/OS crash or power loss | WAL, flush/fsync, sync settings, supportive storage | Inject crashes in an isolated lab; check data and recovery logs |
| Primary host or disk destroyed | Storage redundancy, replicas, properly configured failover | Simulate node loss and measure missing writes after failover |
| Accidental delete or bad migration | Independent backups, point-in-time recovery, rollback/migration procedures | Restore into a separate environment and reconcile records |
| Concurrent user writes | Transaction isolation, constraints, locking, or versioning | Run concurrent updates, double-submits, and lock contention tests |
| Unauthorized access or ransomware | Least privilege, auditing, encryption, and isolated backups | Test access boundaries and drill restoring from a clean source |

Two metrics turn requirements into concrete criteria:

- **RPO (Recovery Point Objective):** *maximum acceptable* data loss on recovery. For instance, a 5-minute RPO means the design aims to lose at most 5 minutes of updates, not a promise that the current setup already hits it.
- **RTO (Recovery Time Objective):** *maximum acceptable* time to restore service. A 30-minute RTO only holds if restore scripts, infrastructure dependencies, and real drills meet it.

Replicas can help RTO yet still have a non-zero RPO under async replication. Daily backups help recover from accidental deletes yet carry nearly a full day's RPO without continuous log archiving. Choose mechanisms around RPO/RTO and failure classes, not buzzwords like “HA enabled” or “backups turned on”.

## 6. Frequently Misunderstood Cases in Java Applications

### Case A: Write to DB Then Send Email

```text
BEGIN → INSERT order → COMMIT → call email service
```

If DB commits yet the email service fails, the order exists without a sent notification. Reversing the order risks sending the email while the order transaction rolls back. Two systems do not naturally share one ACID transaction. A common pattern is **transactional outbox**: persist the business row plus an `OrderCreated` event in an outbox table within the same transaction, then let a worker deliver events and record progress. Workers/consumers still need idempotency since events can be delivered more than once.

### Case B: Write Succeeds, Yet the Immediate Next Read Misses It

The app writes to the primary and then reads from an async replica or an uninvalidated cache. “Not found” may reflect **visibility lag**, not lost durability. Separate `read-after-write consistency` from durability. When users must immediately see newly created data, read from the primary, maintain session consistency, or synchronize caches appropriately.

### Case C: Partial Writes Leave the System Inconsistent

For instance, deducting wallet balance and inserting a transaction log in two separate transactions: the first commits while the second fails. Data is durable, yet business state is broken. When updates must succeed or fail together, group them in **one appropriate transaction** backed by constraints. Across multiple services, use controlled orchestration and compensation rather than assuming a shared transaction.

### Case D: One DB Node Survives, Yet an Entire Region Is Lost

A commit acknowledged on one durable storage node may still fail to survive host or region loss. Cross-region replication, replica placement, and off-region backup strategies answer that risk. Each option adds latency and cost; verify whether failover preserves acknowledged writes as expected.

### Case E: Writing Files to an Ephemeral Container Volume

The file write returns success and reads back immediately. Yet if the file resides on an ephemeral filesystem tied to container lifecycle, replacing the pod/container wipes the file. Distinguish **write API success** from **volume persistence policy**; select persistent volumes or object storage matching requirements and check each system's durability contract.

## 7. Designing a Verifiable “Save Succeeded” Contract

For any critical endpoint, the engineering team should explicitly answer:

1. **What does success mean?** Does `2xx` return after transaction commit or merely after enqueueing? If merely enqueued, name the state accurately (such as *accepted*) and provide status tracking.
2. **Is the storage target durable?** Check actual commit and flush settings, volume types, replica policies, and crash recovery traits of the running DB version.
3. **What does the transaction span?** Are all atomic changes inside one transaction? Which constraints uphold integrity under concurrency?
4. **What if the response drops?** Is there a unique `request_key`/business key, status lookup path, and retry rule avoiding duplicate side effects?
5. **What if data is lost or corrupted?** Are backups stored outside the shared failure domain, encrypted with access controls, paired with logs for point-in-time restore, and restore-tested?
6. **Where is the evidence?** Are there logs with correlation IDs, metrics for commit failures, replication lag, backup/restore timestamps, and drill records? Never log sensitive data or credentials for debugging convenience.

Turn answers into a **bounded, explicit contract**, for example:

> The API returns `201` only after the order-creation and idempotency-key transaction commits on the primary. The system targets approved RPO/RTO values; sync, replication, and restore processes are tested periodically. On commit-time connection loss, the API does not assume failure; clients reuse the same request key to query status or retry safely.

This statement still requires verification in the target environment; it does not automatically guarantee survival against every disaster.

## 8. Reasoning and Verification Exercises

**Exercise 1 — Classify conclusions.** A developer writes `entityManager.flush(); return "saved";` inside a transactional method. Can we conclude the data is durable?

**Hint:** No. `flush()` synchronizes SQL, yet the transaction can still roll back or fail to commit. Check when the transaction ends and what DB durability settings apply.

**Exercise 2 — Retry after timeout.** A client submits an order creation command, the DB commits, and the response drops. The client retries with the same `request_key`. Design uniqueness constraints and conflict handling so no duplicate order occurs; explain why reading solely from a lagging replica is insufficient.

**Hint:** Store the key in the same transaction, enforce a unique constraint, reconcile on a sufficiently fresh read source, and verify payload equality. Never infer “not written” solely because a replica has not seen it yet.

**Exercise 3 — Choosing a recovery strategy.** A system requires a 5-minute RPO, 30-minute RTO, and recovery if staff accidentally deleted data yesterday. Is a synchronous replica enough?

**Hint:** Not enough, because accidental deletes also replicate. Independent backups, point-in-time recovery, and drills measuring real RPO/RTO are required.

**Controlled lab exercise:** In a test environment, insert a record with a unique request key; simulate losing the response right after DB commit; resend the same key and verify only one record exists. Next, kill the application process and read back from a fresh DB connection; finally, restore a backup into a separate database and reconcile records. Each test proves a specific guarantee—no single test replaces all the others.

## Key Takeaways

“Save succeeded” has meaning only when you know **who confirmed it, when, and under what commitment**. `executeUpdate()`, `COMMIT`, HTTP `201`, replicas, and backups provide distinct forms of evidence. To conclude data is safe, tie every claim to a failure model, consistency level, security controls, RPO/RTO targets, and verified restore tests. That is the basis for designing trustworthy persistence boundaries in Java applications.
