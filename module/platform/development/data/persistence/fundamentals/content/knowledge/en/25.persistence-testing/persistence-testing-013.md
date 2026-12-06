# Testing Incident Recovery and Post-Failure Reconciliation

In a Java system backed by a relational database, failures do not occur solely during SQL execution. Servers can reboot right at `COMMIT`, networks can sever after the database saved a transaction yet before the app received confirmation, or workers can publish an event to a broker and crash before marking it sent. Simply testing “can it reconnect?” does not prove **no data was lost, business effects did not duplicate, and systems returned to a trustworthy state**.

**Recovery testing** intentionally induces controlled failures, then verifies the system starts up, recovers, and resolves in-flight work. **Reconciliation** compares durable records—business rows, request keys, ledgers, outboxes, inboxes, and external service states—to detect gaps, duplicates, or drift, and remediates them per business rules.

Within the **Persistence Testing** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, this topic connects transactions, WAL/durability, replication, backups/PITR, Java persistence boundaries, idempotency, retries, and operational monitoring. The lesson teaches how to build a *failure matrix*, construct verifiable JUnit 5 + JDBC examples, plan fault injection, and write post-incident reconciliation runbooks.

**Overarching principle:** “Seeing no errors on retry” is insufficient. You must check **what committed, what remains unconfirmed, what can replay, and which invariants still hold**.

## 1. Distinguishing Technical Recovery from Business Recovery

A successful recovery spans multiple layers:

| Layer | Verification Question | Example Test |
| --- | --- | --- |
| **Process/availability** | Do JVM, pool, and database restart and serve within target time? | Kill test process, restart, and run health/query checks |
| **Storage/crash recovery** | Do committed transactions survive; do uncommitted transactions roll back? | Stop active writer session, compare state upon reopen |
| **Durability/RPO** | How many acknowledged transactions were lost relative to target? | Compare commit markers/IDs against recovery point |
| **Transactions/invariants** | Are balances, stock, unique keys, statuses, and multi-table data still right? | Inspect via SQL after all recovery workers finish |
| **Message integration** | Are committed events published; does redelivery avoid duplicate effects? | Sever connection after publish, re-run worker/consumer |
| **Cross-service reconciliation** | Do payment, order, and broker services agree on the same operation? | Cross-check operation IDs, outbox IDs, and ledgers |
| **Operational recovery** | Are RTO, alerts, runbooks, restore roles, and app startup proven? | Rehearse restore/PITR on isolated infrastructure |

**Crash recovery** differs from **backup restore**. Crash recovery uses the database's existing data files and logs to recover after an unexpected process/host stop. Backup restore rebuilds a system from saved copies; with PITR, it also replays logs to a chosen target. A backup lacking a consistent boundary or missing WAL cannot recover even if copied files look complete.

**Successful recovery does not undo external-world actions.** Sent emails, captured payments, or processed messages do not roll back automatically when restoring PostgreSQL to an earlier point.

## 2. Guarantees That Must Be Written as Invariants

You cannot test a vague goal like “recovers properly”. Define measurable outcomes:

1. **Atomicity:** mutations within one transaction commit or roll back together, e.g. updating `orders.status='PAID'` and inserting an outbox row.
2. **Configured durability:** transactions acknowledged as durably committed by the DB must survive failures within DB guarantees; for async replicas/failover, measure actual RPO.
3. **At-most-once business effect:** the same payment `request_id` must never charge or post to the ledger twice despite client retries.
4. **At-least-once integration intent:** every committed outbox event remains eligible for publisher delivery/retry unless valid processing evidence exists.
5. **Referential/business invariants:** zero orphan rows, no negative stock if forbidden, no double-booked seats, no duplicate business-key ledger entries.
6. **Recoverability:** the application connects to the restored DB with proper roles/schemas/versions without automatically triggering side effects against production.

Three-table order example:

```text
order_id=42, status=PENDING
       |
       v
Command PAY_ORDER, request_id=R
       |
       +-- TX: UPDATE orders.status='PAID'
       |       INSERT command_receipt(R)
       |       INSERT outbox_event(event_id=R)
       |       COMMIT
       |
       +-- Publisher sends event R -> broker
       |
       +-- Consumer updates ledger/projection and processed marker R
```

Key evidence includes **retry-stable IDs**, receipt rows, event IDs, order states, commit outcomes, and consumer state. An API returning `200 OK` is insufficient if the real record is missing; conversely, an HTTP timeout does not prove the DB rolled back.

### Test suites must distinguish valid outcomes

| Observed Outcome | Possible Meaning | Appropriate Response |
| --- | --- | --- |
| SQL failed pre-commit, rollback confirmed | Changes were not committed | Can retry **entire transaction** if safe and error is transient |
| Commit succeeded, full response returned | Changes committed per durability policy | Verify state/outbox and do not resend command with a new ID |
| Connection lost during commit/ACK | **Unknown outcome**: may or may not have committed | Reconcile by request ID against sufficiently consistent authority before acting |
| DB restarted, partial transaction gone | Crash recovery rolled back uncommitted work | Re-read DB, verify invariants, retry if business rules permit |
| Broker received message, publisher lost ACK | May be delivered yet unmarked SENT | Republish same event ID; consumer must be idempotent |
| Consumer committed then lost broker ACK | Message may be redelivered | Deduplication marker and local effects share one transaction |
| Restored to earlier point | Commits past target intentionally lost per RPO | Reconcile logs/operation IDs with external systems; do not assume full restoration |

## 3. Building a Failure Matrix: Where to Inject Faults and What to Expect

A *failure matrix* should be written **before** adding fault injection to CI or drills. Example:

| Fault Point | Simulation Method in Test Env | Post-Recovery Checks |
| --- | --- | --- |
| **F1: before write SQL** | Throw intentional exception in service | Zero changes, zero outbox |
| **F2: after UPDATE, before COMMIT** | Close/terminate DB session while tx is open | Whole transaction rolled back; zero half-baked state |
| **F3: right at COMMIT / ACK return** | Network proxy/fault injector drops connection in controlled window | Check if DB actually committed; retry same idempotency key, zero double effects |
| **F4: after commit, before HTTP response** | Inject transport exception after service returns success | Client retrying same ID gets executed result; version/outbox do not increment twice |
| **F5: publisher sent, not yet marked SENT** | Kill worker after broker ACK before outbox update | Safe to republish; consumer skips duplicate effect |
| **F6: consumer committed, before broker ACK** | Kill consumer after DB commit | Redelivery does not duplicate ledger/projection |
| **F7: DB primary failover** | Stop primary in test cluster with election/fencing | Old connections fail cleanly, single leader, RPO/read freshness measured |
| **F8: data volume loss or accidental write** | Restore from backup/PITR on isolated system | Schemas, WAL, permissions, data, and recovery target verified |
| **F9: slow/unavailable dependency** | Add delay/timeouts to DB, broker, or object store | Backoff, bounded queues, circuit breakers, no leaked connection holds |
| **F10: duplicate/out-of-order events** | Replay same ID, swap version ordering | Dedupe, version guards, or gap handling per contract |

**Never run these destructive tests on production or environments holding real data.** Use test PostgreSQL/containers, resettable test DBs, and mock brokers or isolated sandboxes, ensuring traffic and secrets never reach live services. Production failover drills require dedicated authorization and runbooks, never default unit-test execution.

## 4. PostgreSQL Schema Example with Recovery Evidence

A simple design using `request_receipts` and `outbox_events` as reconciliation anchors. The example assumes **one successful request emits one unique event**, with `event_id = request_id`:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL
           CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE request_receipts (
    request_id UUID PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    operation VARCHAR(40) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE
               REFERENCES request_receipts(request_id),
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    event_type VARCHAR(60) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Consumer-side local table when processing events (in consumer DB).
CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

Inside the source transaction, maintain order:

1. Insert receipt with unique `request_id` and check whether the same ID was previously used with different inputs.
2. If not yet processed, update `orders` under business conditions; roll back if invalid.
3. Insert `outbox_events` with the designated ID.
4. Commit **everything** on one connection/transaction.

On pre-commit errors, never leave a receipt behind without corresponding order state/outbox. On commit-time errors, receipts anchor reconciliation **once connectivity to a trustworthy source recovers**. Never use a lagging asynchronous replica to conclude a receipt does not exist.

**Note:** A receipt only records what the implementation persisted for that command. If commands have failure outcomes or must return saved responses for idempotency, schemas should also store `request_hash`, outcome type, version/response token, and retention TTL; the example below stores receipts solely for **truly successful** commands.

## 5. Java/JDBC Example: Reconfirming a Request After Lost Response

Suppose a client invokes `PAY_ORDER(orderId=42, requestId=R)`. The server committed yet dropped the HTTP connection before returning the response. Unsure whether it succeeded, the client resends **the same request ID**.

The JUnit 5 + Testcontainers + PostgreSQL JDBC example below proves **losing the post-commit response** does not create a second business transaction. It **does not simulate losing the TCP-level ACK of the `COMMIT` command itself**; that network test is designed separately later.

### 5.1. Fixture and minimal command service

Code uses Java 17+, a PostgreSQL test container, and test dependencies JUnit Jupiter, Testcontainers PostgreSQL/JUnit Jupiter, and PostgreSQL JDBC driver. Each service call opens a fresh connection via `DriverManager`; production should use a `DataSource`/pool configured with proper transaction boundaries.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.io.IOException;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class RecoveryAndReconciliationIT {
    @Container
    static final PostgreSQLContainer<?> DB =
            new PostgreSQLContainer<>("postgres:16-alpine");

    enum CommandResult { APPLIED, ALREADY_APPLIED }

    private Connection open() throws SQLException {
        return DriverManager.getConnection(
                DB.getJdbcUrl(), DB.getUsername(), DB.getPassword());
    }

    @BeforeEach
    void resetFixture() throws SQLException {
        try (Connection c = open(); Statement s = c.createStatement()) {
            s.execute("""
                CREATE TABLE IF NOT EXISTS orders (
                    order_id BIGINT PRIMARY KEY,
                    status VARCHAR(20) NOT NULL,
                    version BIGINT NOT NULL DEFAULT 0)
                """);
            s.execute("""
                CREATE TABLE IF NOT EXISTS request_receipts (
                    request_id UUID PRIMARY KEY,
                    order_id BIGINT NOT NULL REFERENCES orders(order_id),
                    operation VARCHAR(40) NOT NULL)
                """);
            s.execute("""
                CREATE TABLE IF NOT EXISTS outbox_events (
                    event_id UUID PRIMARY KEY,
                    request_id UUID UNIQUE NOT NULL
                        REFERENCES request_receipts(request_id),
                    order_id BIGINT NOT NULL REFERENCES orders(order_id),
                    event_type VARCHAR(60) NOT NULL)
                """);
            s.execute(
                    "TRUNCATE outbox_events, request_receipts, orders");
            s.execute("""
                INSERT INTO orders(order_id, status, version)
                VALUES (42, 'PENDING', 0)
                """);
        }
    }

    private CommandResult pay(long orderId, UUID requestId)
            throws SQLException {
        if (requestId == null) {
            throw new IllegalArgumentException("Missing requestId");
        }
        try (Connection c = open()) {
            c.setAutoCommit(false);
            try {
                int inserted;
                try (PreparedStatement ps = c.prepareStatement("""
                    INSERT INTO request_receipts(
                        request_id, order_id, operation)
                    VALUES (?, ?, 'PAY_ORDER')
                    ON CONFLICT (request_id) DO NOTHING
                    """)) {
                    ps.setObject(1, requestId);
                    ps.setLong(2, orderId);
                    inserted = ps.executeUpdate();
                }

                if (inserted == 0) {
                    // Already processed requestId: do not execute again.
                    verifyExistingReceipt(c, orderId, requestId);
                    c.rollback();
                    return CommandResult.ALREADY_APPLIED;
                }

                int changed;
                try (PreparedStatement ps = c.prepareStatement("""
                    UPDATE orders
                    SET status='PAID', version=version+1
                    WHERE order_id=? AND status='PENDING'
                    """)) {
                    ps.setLong(1, orderId);
                    changed = ps.executeUpdate();
                }
                if (changed != 1) {
                    throw new IllegalStateException(
                            "Cannot pay non-PENDING order");
                }

                try (PreparedStatement ps = c.prepareStatement("""
                    INSERT INTO outbox_events(
                        event_id, request_id, order_id, event_type)
                    VALUES (?, ?, ?, 'ORDER_PAID')
                    """)) {
                    ps.setObject(1, requestId);  // one event per command
                    ps.setObject(2, requestId);
                    ps.setLong(3, orderId);
                    ps.executeUpdate();
                }
                c.commit();
                return CommandResult.APPLIED;
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }

    private void verifyExistingReceipt(
            Connection c, long orderId, UUID requestId)
            throws SQLException {
        try (PreparedStatement ps = c.prepareStatement("""
                SELECT order_id, operation
                FROM request_receipts WHERE request_id=?
                """)) {
            ps.setObject(1, requestId);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next() || rs.getLong("order_id") != orderId
                        || !"PAY_ORDER".equals(rs.getString("operation"))) {
                    throw new IllegalArgumentException(
                            "requestId already used with different parameters");
                }
            }
        }
    }

    private long scalarLong(String query) throws SQLException {
        try (Connection c = open();
             Statement s = c.createStatement();
             ResultSet rs = s.executeQuery(query)) {
            assertTrue(rs.next());
            return rs.getLong(1);
        }
    }

    @Test
    void lostResponseAfterCommitDoesNotDuplicateWrite()
            throws Exception {
        UUID requestId = UUID.randomUUID();
        assertEquals(CommandResult.APPLIED, pay(42, requestId));

        // Simulate HTTP layer failing to return response AFTER DB commit.
        IOException responseLost = assertThrows(IOException.class,
                () -> simulateLostHttpResponse());
        assertEquals("response lost", responseLost.getMessage());

        // Client retries exact same requestId, never minting a new UUID.
        assertEquals(CommandResult.ALREADY_APPLIED,
                pay(42, requestId));

        assertEquals(1, scalarLong(
                "SELECT version FROM orders WHERE order_id=42"));
        assertEquals(1, scalarLong(
                "SELECT COUNT(*) FROM request_receipts"));
        assertEquals(1, scalarLong(
                "SELECT COUNT(*) FROM outbox_events"));
    }

    private void simulateLostHttpResponse() throws IOException {
        throw new IOException("response lost");
    }

    @Test
    void sameIdWithDifferentOrderIsRejected() throws Exception {
        UUID requestId = UUID.randomUUID();
        assertEquals(CommandResult.APPLIED, pay(42, requestId));
        assertThrows(IllegalArgumentException.class,
                () -> pay(99, requestId));
        assertEquals(1, scalarLong(
                "SELECT COUNT(*) FROM outbox_events"));
    }
}
```

**What to read properly from the result:** the first call updates status and outbox in **one transaction**; the repeated call with the same ID detects the committed receipt and emits zero new UPDATEs/events. Reusing the same ID with differing inputs is rejected rather than silently validating a different request.

The test shares tables and runs `TRUNCATE` in `@BeforeEach`; **never run these tests in parallel against the same database/fixture**. When expanding the suite, isolate schemas/databases per test or disable JUnit parallel execution on shared fixtures. Examples were not executed while authoring; integrating into a project requires matching dependencies, versions, and CI setup.

### 5.2. Unknown COMMIT window must not be mis-simulated

In the test above, we **know for sure** `c.commit()` returned normally before throwing the HTTP error. That tests **lost response after commit** for client retries; it does not prove how the app handles `commit()` itself throwing `SQLException` due to a severed socket.

Testing **commit-result-unknown** requires fault injection at a real network boundary:

```text
Java/JDBC -> fault-injecting proxy -> test PostgreSQL

Case A: cut before COMMIT is sent
    => expect transaction did not commit (verify DB)

Case B: send COMMIT to DB, block/drop ACK on return path
    => Java may receive error; DB may have committed
    => only reconciling request ID distinguishes outcome

Case C: disconnect after commit ACK returns
    => serves as control for guaranteed post-commit failure
```

Pick a proxy/fault injector able to drop or delay **the exact connection under test**; record proof of the fault location since arbitrary timer cuts do not guarantee hitting the ACK window. Never write a test that merely does `throw new SQLException()` right before `commit()` and label it “unknown commit”: commit never even had a chance to happen. Test outcomes must rely on **committed state read back from the DB**, not guessed from exception types.

In practice, **JDBC errors and valid DB states** can coincide. On unknown outcomes, the API must not automatically re-execute side-effecting commands under a new request ID. Prefer reconnecting, checking the receipt by stable key against the primary/consistent read source, and deciding whether to return the prior success or safely re-execute.

## 6. Testing Rollback of In-Flight Transactions

An easier fault to control than ACK loss is terminating a session **before commit** to verify atomicity. On test PostgreSQL, open an independent connection, start a transaction writing both tables without committing:

```sql
-- Session T1 on TEST DB; uncommitted.
BEGIN;
UPDATE orders SET status='PAID', version=version+1
WHERE order_id=42;
INSERT INTO request_receipts(request_id, order_id, operation)
VALUES ('00000000-0000-4000-8000-000000000042',
        42, 'PAY_ORDER');
SELECT pg_backend_pid(); -- capture this test session's exact PID

-- Session T2 of test suite:
-- Only once certain PID belongs to the test session just created:
SELECT pg_terminate_backend(<pid_of_T1>);

-- New Session T3: verify zero half-committed transaction.
SELECT status, version FROM orders WHERE order_id=42;
SELECT COUNT(*) FROM request_receipts
WHERE request_id='00000000-0000-4000-8000-000000000042';
```

In real PostgreSQL, calling `pg_terminate_backend` requires appropriate privileges and `<pid_of_T1>` must be replaced with the integer PID captured from **the test's own session**. Never pass literal placeholder syntax `<pid_of_T1>` into SQL. Never terminate sessions in production or someone else's session.

**Expected result:** the uncommitted transaction rolls back, `orders` stays `PENDING`/old version, and no receipt exists. If writes were split across **two separate auto-commit connections** instead of one transaction, the test exposes half-committed state — a bug to fix at the persistence boundary.

**Limitation:** terminating a backend tests **session/transaction** loss, not recovery after the entire PostgreSQL process or host loses power. Testing WAL crash recovery requires a dedicated test halting the test DB ungracefully while preserving the data volume, restarting, and checking committed vs. uncommitted transactions.

## 7. Testing Crash Recovery, Restarts, and Failover

### 7.1. Crash recovery on the same database

Scenario on an isolated container/VM:

1. Seed orders and record IDs/versions of transactions that **received commit ACKs**.
2. Open another write transaction with a distinct marker and leave it uncommitted.
3. Force an **ungraceful stop** of the DB process in the test env, preserving data volume and WAL.
4. Restart the DB, wait for healthy status with a deadline, without wiping/reinitializing a fresh volume.
5. Verify all acknowledged transactions remain intact per durability config; the uncommitted marker is absent.
6. Verify constraints, outbox, app state, and execute a new write to confirm the DB serves normally.

If the test harness spins up a **brand-new container with an empty volume** on restart, it is not testing recovery of existing data. Confirm volume and WAL persistence actually happen as designed.

PostgreSQL needs intact WAL and metadata for recovery. Never equate graceful `docker stop` with power loss, or `kill -9` on an app connection with a DB crash. Name the exact fault level injected in reports.

### 7.2. Primary–replica failover

With asynchronous replicas, a commit ACKed on primary **may not have reached the replica** before primary fails. Identify synchronous/ACK modes and permissible RPO; never assume every failover means zero data loss.

```text
Primary P: commit event E1 --ACK--> Java client
                       \
                        \  replication lag
                         X  P fails
                          \
Promoted Replica R --------> May lack E1
```

Checks:

- Test cluster has election/fencing preventing **two primaries accepting writes simultaneously**.
- App handles stale broken connections; DNS/proxy/pool configs reroute to the new leader.
- Measure exact commit IDs present/missing on the new primary rather than total row counts.
- If policy permits RPO > 0, report the count/scope of lost transactions and how clients/consumers reconcile.
- Check read-your-writes: reading a lagging replica can miss a just-committed receipt; concluding “not executed” from a lagging replica triggers erroneous retries.

Failover and crash recovery are not the same. Crash recovery recovers **one DB from its own logs**; failover also involves replica selection, replication state, fencing, and traffic routing.

## 8. Testing Restore/PITR: Valid Backups Must Be Usable

A backup job reporting success does not prove the copy can restore the application. With PostgreSQL, test logical restores via `pg_dump/pg_restore` or physical restores from base backups plus WAL; PITR replays to a chosen target.

### Isolated restore drill procedure

1. **Fix a recovery target:** backup ID, timestamp/LSN, or supported restore target; save a manifest with DB version, schema, roles, extensions, WAL range, and needed keys/secrets.
2. **Isolate all side effects:** network, brokers, email, payment gateways, object stores, and background jobs must point to sandboxes or stay disabled. Never let restored workers emit live events.
3. **Restore with official tools:** matching version/config, complete backup components, verify manifest/checksums, then restore.
4. **Run recovery and wait for ready:** confirm DB finished replaying to target and is not stuck in an unexpected state (read-only, wrong timeline, missing tablespaces).
5. **Verify privileges and schema:** database roles, migration version, indexes, constraints, sequences, extensions, and Java connectivity.
6. **Verify business invariants:** multi-table data, request receipts, outbox, ledgers, foreign keys, order totals at target, and uniqueness.
7. **Reconcile external systems:** check what already exists past the target in brokers/payments and choose safe replay or compensation.
8. **Measure real RPO/RTO:** measure recoverable commit gap and elapsed time from incident until the service handles critical use cases.

Example running logical restore into a prepared test database:

```bash
# RESTORE LAB only, never overwrite real DBs.
# Credentials supplied securely, never passed inline on CLI.
pg_restore \
  --host=restore-db.internal.example \
  --username=restore_operator \
  --dbname=restore_lab \
  --no-owner \
  --no-acl \
  --exit-on-error \
  /secure/backups/orders_001.dump
```

Flags `--no-owner --no-acl` help rehearse data/schema in a lab lacking source roles, yet **must not count as testing production privilege recovery**. Full drills require plans to restore roles/ACLs, extensions, encryption keys, sequences, and dependencies.

For PITR, you need **base backup + continuous WAL chain up to target**; having only a base backup does not prove point-in-time recovery works later. Verify timeline/recovery target and data readability/decryption. Never run restore drills destructively against an active serving primary.

## 9. Post-Restore Reconciliation: Comparing What Against What?

Effective reconciliation requires a **source of truth, timestamp/version anchor, and matching keys**. Never compare `COUNT(*)` from source DB at 14:00 against a 13:00 restore and assume differences mean corruption; the two sources intentionally reflect different times.

A verification manifest might contain:

```text
backup_id:      backup-2026-11-22-001     (illustrative)
source_db:      orders-primary
schema_version: 27
snapshot_marker: <LSN or ID recorded by backup system>
restore_target: <chosen recovery target>
checked_orders: 1,000,000              (illustrative value)
checks:
  - receipts link to valid orders
  - every successful receipt has one outbox event per contract
  - zero duplicate event IDs
  - each ledger operation ID applied at most once
  - constraints and migrations sufficient for recovered app
```

**Never pass sample manifest numbers as real measured reports.** With production data, use privacy-safe snapshots/histograms and record the exact origin of each anchor.

### 9.1. Internal reconciliation within the same database

Under the section 4 schema, every successful command receipt must have a matching outbox row:

```sql
SELECT r.request_id, r.order_id
FROM request_receipts r
LEFT JOIN outbox_events e
  ON e.request_id = r.request_id
WHERE r.operation = 'PAY_ORDER'
  AND e.event_id IS NULL;
```

Expected output is **zero rows** when the contract states “every successful receipt creates exactly one event”. If rows appear, investigate why a transaction wrote a receipt without an event, or whether migration/cleanup pruned old events. Never blindly emit new events before confirming source state and consumer status.

Verify referential keys and versions:

```sql
SELECT o.order_id, o.status, o.version
FROM orders o
WHERE o.version < 0
   OR o.status NOT IN ('PENDING', 'PAID', 'CANCELLED');

SELECT e.event_id, e.order_id
FROM outbox_events e
LEFT JOIN orders o ON o.order_id = e.order_id
WHERE o.order_id IS NULL;
```

In schemas with checks and FKs, queries return empty thanks to DB guards; they still document **invariants to verify**. Never require current `orders.status = 'PAID'` for every historical `ORDER_PAID` event, since orders legitimately transition onward later. For historical data, reconcile **sequences/events at matching milestones**, not mechanically against final state.

### 9.2. Reconciling across two systems

If `orders` lives in DB A and payments in DB B, direct SQL JOINs may not exist or reflect the same instant. A sound workflow:

1. Export **committed operation IDs** from A up to a confirmed watermark.
2. Export **processed payment/ledger operation IDs** from B up to the matching point, including status and amount.
3. Diff both key sets by tenant and operation type, tagging: `missing-in-A`, `missing-in-B`, `mismatch-amount`, `duplicate`, `pending-within-lag-window`.
4. **Allow the defined eventual consistency window** before classifying true gaps; in-flight events are not always errors.
5. For each discrepancy, identify **the authoritative source**, action (replay, compensate, manual review), and audit trail.

Never use equal `COUNT(*)` to prove two datasets match: each side can miss different IDs while matching in count. Never patch ledgers directly with UPDATE without an audited adjustment workflow.

### 9.3. Reconciling outbox and inbox on replay

If the source DB restores to before a publisher sent event E, the outbox row may return to `PENDING` even though the broker/consumer **already received E**. The next publish is a **legitimate redelivery** of the same event ID.

- Consumers need a unique marker like `(consumer_name, event_id)`, committed **in the same transaction as local effects**.
- Event payloads need stable version/operation IDs; handle out-of-order arrivals per contract (apply only newer snapshots or buffer deltas).
- If the consumer DB also restored to before processing E, the marker may vanish while external emails/charges already happened. Then internal markers **are insufficient**; external idempotency keys and external-effect reconciliation are required.
- Restored backups can hold emitted or unemitted events out of sync with the broker, so record offsets/watermarks/correlation IDs where supported.

## 10. Idempotent Consumer Testing Scenario

Suppose service B handles `ORDER_PAID` and writes a local ledger entry. Events carry stable `event_id`s; `processed_events` detects redelivery.

```sql
CREATE TABLE payment_ledger (
    ledger_id UUID PRIMARY KEY,
    order_id BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL
);

CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Local transaction pattern:

```sql
BEGIN;

INSERT INTO processed_events(consumer_name, event_id)
VALUES ('payment-ledger', :event_id)
ON CONFLICT DO NOTHING;
-- Proceed to INSERT ledger ONLY when affected rows == 1.

INSERT INTO payment_ledger(ledger_id, order_id, amount)
VALUES (:event_id, :order_id, :amount);

COMMIT;
-- ACK broker only after successful commit.
```

The snippet is **conditional pseudocode**: JDBC must check the marker insert's affected row count and **skip the ledger INSERT if the marker already existed**. Never blindly execute both INSERTs regardless of outcome, because duplicate events will throw unique errors or duplicate rows in unconstrained tables. `:event_id` placeholders are explanatory, not raw `PreparedStatement` syntax.

Test steps:

1. Deliver event E to the consumer first time; verify marker and ledger commit.
2. Intentionally **omit broker ACK** after DB commit so the broker redelivers E.
3. Redeliver exact event ID and payload; verify ledger holds one record and marker holds one record.
4. Send the same ID with a differing payload; **never silently accept as a valid duplicate**. Check payload hashes/business keys per contract and alert on forged events or schema mismatches.
5. Induce a failure before commit; both marker and ledger must roll back so subsequent redelivery processes cleanly.

A consumer making HTTP/SMS calls or external payments outside its local transaction needs its own strategy (consumer-side outbox, provider idempotency, reconciliation); `processed_events` **does not make external DB-independent calls atomic**.

## 11. RPO, RTO, and Recovery Targets Must Be Measured

| Metric | Test Definition | How to Collect Evidence |
| --- | --- | --- |
| **RPO** (*Recovery Point Objective*) | Maximum tolerable confirmed data loss for a failure class | Diff ACKed transaction/operation IDs against restored set at target |
| **RTO** (*Recovery Time Objective*) | Target duration from incident until critical service resumes | Log timestamps for fault, restore, schema validation, health, and test tx |
| **Recovery duration** | Duration of each restore/replay step | Logs for backup fetch, decryption, restore, WAL replay, startup |
| **Consistency error rate** | Internal invariant violations and unexplained drifts | SQL checks, reconciliation reports, audits |
| **Outbox lag/backlog** | Age and count of incomplete events | Pending/leased/retry counts, publish and ACK times |
| **Duplicate business effects** | Count of operation IDs causing unintended duplicate real effects | Unique ledger keys, provider idempotency, reconciliation |
| **Failover data gap** | Commits on old leader absent on new leader | Compare commit receipts or logs/LSNs as supported by DB |

An illustrative formula for a fault at `T_fault` and newest recoverable committed transaction at `T_recoverable`:

\[
\text{Actual recovery gap} \approx T_{\text{fault}} - T_{\text{recoverable}}
\]

This is only a time approximation when clocks are reliable and well-defined. Under clock skew, high throughput, or cross-region transactions, **lists of operation IDs/commit markers** are far more reliable than timestamps alone. Distinguish **target RPO** from **observed loss**; losing zero data once does not prove every failover loses zero data.

RTO must include **application verification and traffic switchover time**, not just the database opening its TCP port. A “healthy” DB with a Java service failing to start due to schema/role/certificate issues is not business recovery.

## 12. Phase-by-Phase Recovery Testing Runbook

| Phase | Actions | Passing Criteria |
| --- | --- | --- |
| **1. Preparation** | Pick F1–F10 scenario, define SLO/RPO/RTO, test DB/workers, roles, and owners | Manifest, rollback, and isolated env ready |
| **2. Seed** | Create reconcilable data and operation IDs; record snapshot/LSN as needed | Exact initial state and invariants known |
| **3. Drive to test point** | Open transaction, pause at scheduled UPDATE/COMMIT/publish milestone | Evidence injection point reached |
| **4. Inject fault** | Drop connection, stop container, failover, or block ACK per script | Fault hits only authorized test resources |
| **5. Recover** | Reconnect, restart/replay WAL, promote replica, or restore backup; restart components safely | DB and app reach serving state within deadline |
| **6. Verify local** | Check commit/rollback, receipts, versions, FKs, uniques, outbox | Zero half-transactions or broken invariants |
| **7. Reconcile external** | Diff event IDs, inboxes, ledgers, payment ops, lag watermarks | Discrepancies classified with safe actions |
| **8. Report** | Record measured RPO/RTO, errors, traces, and steps taken; capture improvements | Reproducible results with tracking owner |

**Stop thresholds** must be set upfront: test exceeds time budget, storage runs low, fault injector loses control, or connections accidentally target outside the sandbox—halt immediately and protect data. Never keep breaking things just for a clean chart.

### Signs test results are untrustworthy

- Workers wrote SQL against a different database than the test inspected afterward.
- “Restart” spun up an empty volume instead of recovering existing data.
- Reconciliation read from a lagging replica without checking replay watermarks.
- Checked only row counts without IDs, ledger sums, versions, or outboxes.
- Fault injector threw pre-commit yet claimed to have tested lost ACK **post-commit**.
- Restored workers sent live emails or charged real cards during drills.
- Tests lacked timeouts/cleanup, or swallowed exceptions and still passed.
- RPO/RTO measured DB startup only, omitting schema migrations, secrets, and app readiness.

## 13. Designing Post-Incident Observability and Evidence

A record sufficient for analysis should contain **non-secret IDs** and processing milestones:

```text
test_run_id=it-recovery-0042
fault_case=F4_AFTER_COMMIT_BEFORE_HTTP_REPLY
request_id=8e2a...          (illustrative/truncated ID)
order_id=42
db_commit_ack_observed=true
http_reply_delivered=false
retry_same_request_id=true
receipt_rows=1
outbox_rows=1
order_version=1
result=PASS
```

This is a report-format example only, **not an executed test log**. In real environments, store full UUIDs in controlled logs for reconciliation, never logging passwords, tokens, card numbers, customer PII, or JDBC URLs carrying credentials.

Also collect:

- JDBC/connection pool: SQLSTATE errors, active/waiting connection counts, connection timeouts, transaction durations.
- Database: WAL/replay progress, restart recovery logs, leader/replica roles, lock waits, time to healthy.
- Publisher/consumer: pending, leased, retrying, sent, processed, failed event counts; oldest event age and redelivery counts.
- Application: HTTP errors/timeouts, retry counts, circuit breakers, queue depths, idempotency conflicts, post-recovery p95/p99.
- Ops: backup manifests, checksums, snapshot/LSN markers, restore roles, schema versions, RPO/RTO, and validation outputs.

To avoid “passing because zero traffic ran”, tests must prove **sufficient workload ran**, target components actually experienced the fault, and all results or timeouts were classified. Track `attempted`, `completed`, `failed`, and `unknown` counts separately.

## 14. Reconciliation Patterns and Remediation Actions

Not every mismatch may be “equalized” with an UPDATE. Classify first:

| Discrepancy | Example | Possible Valid Action |
| --- | --- | --- |
| **Pending yet valid** | Outbox queued after restart | Retry publish with same event ID, bounded backoff/deadline |
| **Duplicate delivery** | Broker delivered E twice | Dedupe at consumer; do not post ledger twice |
| **Missing event due to source bug** | Receipt succeeded yet missing outbox | Fix transaction boundary; regenerate via verified audited process |
| **Lost commit after async failover** | Client saw ACK, new leader lacks receipt | Reconcile RPO, check old source if intact, reprocess by ID per policy |
| **Old restored source, newer external target** | Orders DB lacks captured payment | Reconcile provider and ledger; replay or issue audited compensation |
| **Same ID, mismatched payload** | Event E carries two differing amounts | Quarantine/alert; never treat as valid idempotent match |
| **Lag-window discrepancy** | Read model behind watermark | Wait within bounds; do not create duplicate writes |
| **Historical invariant violation** | Ledger fails to balance despite all IDs present | Investigate business logic, match ledgers/receipts, fix via adjusting entry |

Operators must know **who holds authority** to trigger replays, compensations, cancellations, or manual adjustments. Especially for payments, compensation is a **new** business operation with its own ID and audit trail, never deleting history to make reports balance.

## 15. Practice Exercises

### Exercise 1: lost response after commit

An API confirms an order committed with receipt/outbox; before sending the HTTP reply, the process crashes. The client retries with a newly generated UUID. What is the risk?

**Answer:** the app cannot recognize it as the same operation, causing duplicate processing or hard reconciliation. Clients/services must use a **stable idempotency key**; retries must check receipts with **the same ID and matching inputs**, returning the appropriate outcome. Never infer failure from a lost response.

### Exercise 2: pre-COMMIT vs. mid-COMMIT failures

A test throws `SQLException` right before calling `commit()` and claims to simulate “unknown commit”. Where is this claim wrong?

**Answer:** no COMMIT was sent, so the test only proves **pre-commit** errors. Unknown outcomes require the DB possibly receiving/processing commit without the client getting the ACK; use real-connection proxies/fault injection and query the DB by request ID to distinguish.

### Exercise 3: crash recovery and volumes

A test stops the PostgreSQL container, then starts a fresh container with an empty database; all queries run fine. Can we conclude WAL recovery succeeded?

**Answer:** no. The test initialized a new DB instead of restarting **the same data directory/WAL**. Preserve the volume, distinguish ACKed vs. uncommitted transactions, restart, and verify markers.

### Exercise 4: two systems restored to different timestamps

Orders DB A restores to 10:00; payments DB B holds data up to 10:10. B has payment ID P while A lacks the matching order record. Should we delete payment P from B?

**Answer:** never automatically. Check whether P captured real funds, identify authoritative sources, and check if A can replay. If a refund is needed, issue an **audited compensating transaction**, never delete history to force row counts to match.

### Exercise 5: replayed outbox

Before a backup, event E was processed by a consumer. Restoring the source DB before E was marked SENT causes the publisher to resend E. Does this violate the outbox model?

**Answer:** not necessarily; at-least-once permits redelivery. Consumers need a unique marker by `event_id` in the same transaction as local effects, or downstream idempotency for external effects. If inbox markers were also lost in a restore, reconcile with external systems.

### Exercise 6: measuring RTO accurately

The database recovers in 90 seconds, yet the Java app must update truststores/migrations and only resumes serving after 7 minutes. What observed RTO should be reported for critical business operations?

**Answer:** roughly **7 minutes**, measured from incident start until business service is verified restored. 90 seconds is just one step of DB recovery, not full service RTO.

### Checklist before accepting a recovery test

- Are **pre-commit failures, unknown commits, and post-commit failures** distinguished with fault injection placed at the exact milestones?
- Does the test use isolated DBs/volumes, deterministic seeds/IDs, clear transaction boundaries, and atomicity expectations?
- Are both ACKed and uncommitted transactions checked on the DB post-crash/restart, not only service health?
- For failover, are single leader, replication lag, RPO commit loss, and new pool connections checked?
- For restore/PITR, are backup/WAL, manifests, schemas/roles/secrets verified, with live external side effects suppressed?
- Does reconciliation check **operation/event IDs**, versions, ledgers, and invariants — instead of `COUNT(*)` alone?
- Do retries reuse the same idempotency key, consumers dedupe transactionally, and payload mismatches reject cleanly?
- Are deadlines, backoff, cleanup, SQLSTATE logs, unknown counts, and injected-fault evidence captured?
- Are RPO/RTO and DB recovery vs. business recovery measured and reported clearly?
- When drift is found, do replay/compensation runbooks exist with authorization, audits, and rollback/forward-fix paths?

**Conclusion:** Incident recovery and post-failure reconciliation testing must span **from transactions and WAL to messages, requests, and business effects**. A reliable system does not assume errors vanish: it classifies commit outcomes, retries using stable keys, restores from backups/logs within defined bounds, and reconciles against durable evidence. Only when invariants, RPO/RTO, cross-service states, and discrepancy remediation are verified can we rightly say the Java application **recovered properly**, not merely “restarted”.
