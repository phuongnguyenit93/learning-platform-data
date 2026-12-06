# Simulating Connection Interruptions, Partial Writes, and Unknown Commit Outcomes

## Learning Objectives

After this lesson, learners can:

1. Pinpoint failure points along **acquire connection → execute SQL → COMMIT → send response** and distinguish known outcomes from unknown outcomes.
2. Explain why losing a connection **before sending COMMIT** differs from losing a response **after COMMIT may have reached the database**, and why calling `rollback()` does not prove data was never committed.
3. Design fault injection across JDBC, network, process, and API layers to reproduce failures in a **controlled, deterministic, and repeatable** manner.
4. Test transaction atomicity when partial SQL has run, the connection drops, and the database rolls back uncommitted changes.
5. Build idempotent write operations using unique request keys, conditional UPDATEs, transactions, and reconciliation on fresh connections.
6. Write Java 17/PostgreSQL integration tests with JUnit 5 and Testcontainers, distinguishing synthetic test faults from real wire-protocol failures.
7. Verify data invariants, external side effects, retry budgets, JDBC resources, metrics, and the limits of what any single test can prove.

This lesson belongs to the **Persistence Testing** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module focuses on durable data in Java: from modeling, schemas, queries, and indexes to transactions, isolation, concurrency, connection errors, schema evolution, security, backups, and performance tuning. The goal here is not “making tests throw exceptions”, but proving **the system handles writes accurately when callers cannot observe the commit result with certainty**.

## 1. Four Outcomes That Must Be Distinguished

Suppose a Java API receives a request to reserve a product. It needs to deduct stock and record a unique request.

| Situation | What Java Observes | What Can Be Concluded? |
| --- | --- | --- |
| SQL explicitly rejected by DB; no COMMIT yet | Constraint, serialization, or deadlock SQLSTATE | Transaction must roll back; error cause must be classified |
| Connection closed while transaction has UPDATEs yet **no COMMIT sent** | Connection error/session closed | Uncommitted changes must not become committed data; verify real DB |
| Client sent COMMIT yet received no response | Timeout, socket reset, SQL exception | **Uncertain** whether commit succeeded or failed |
| DB commit succeeded yet HTTP response failed to reach caller | Client HTTP timeout | DB may already hold the data; next request must use idempotency |

The last two rows are common traps: **a communication error does not equate to a failed business operation**.

### 1.1. Not all exceptions mean the same thing

With JDBC, `SQLException` can appear at multiple stages:

~~~text
HTTP client
    |
    v
Java service
    |
    +-- A: DataSource.getConnection()
    |
    +-- B: BEGIN / setAutoCommit(false)
    |
    +-- C: SELECT / UPDATE / INSERT
    |
    +-- D: COMMIT
    |
    +-- E: build result, return HTTP response
    |
    v
Client receives confirmation
~~~

Where the error happens directly governs whether retrying is safe:

- **A:** failed before acquiring a connection on this branch, so no SQL went over it. Safe to wait and retry if deadline permits.
- **B/C before COMMIT:** within a real transaction, rollback applies; inspect whether SQL was rejected, socket dropped, or transaction waited on locks.
- **D:** if COMMIT was sent and the response was lost, rollback cannot be inferred from the exception alone.
- **E:** DB outcome may be definitively committed on the server, yet the caller missed confirmation and may retry.

Also, in **autocommit** mode, a write statement ends its own transaction automatically. If the socket drops after sending the statement, the commit outcome can also be **unknown** even though Java never called `connection.commit()` separately.

## 2. Three Timelines to Know by Heart

### 2.1. Partial write followed by actual session termination

~~~text
Java                         PostgreSQL
  |                              |
  |---------- BEGIN ------------>|
  |---------- UPDATE ----------->|  changes inside transaction
  |---------- INSERT ----------->|  still uncommitted
  |                              |
  X  session closed / rolled back|
  |                              |  discards uncommitted tx
  |                              |
  |-- new connection: SELECT --->|  observes old state
~~~

In PostgreSQL under normal transactions, uncommitted changes never appear as committed data once the session ends and rolls back. Tests must **read via a fresh connection**, rather than concluding just from calling `close()`.

If the connection only lost contact and the DB has not yet noticed the dead peer, the session or transaction can linger briefly. Tests must establish real session termination rather than treating “client timed out” as proof of instant rollback.

### 2.2. COMMIT succeeded, response lost

~~~text
Java                         PostgreSQL
  |                              |
  |---------- UPDATE ----------->|
  |---------- COMMIT ----------->|
  |                              |  commit succeeds
  |                   response X |
  X  SQLException / timeout      |
  |                              |
  |-- new connection: SELECT --->|  data already exists
~~~

There is no way to deduce from a socket error that this execution schedule **definitely did not happen**. If Java catches the failure and calls `rollback()` on an untrusted connection, that rollback **does not undo a completed commit**.

### 2.3. Lost HTTP result after commit

~~~text
Client A                  Java service                 DB
   |                           |                       |
   |---- POST /reserve ------->|                       |
   |                           |---- transaction ----->|
   |                           |<--- COMMIT OK --------|
   |                  HTTP 201 X                       |
   |<------------------------- X                       |
   |                                                   |
   |---- retry POST with same request_key ------------>|
   |                   Service reconciles, no double write
~~~

In this timeline, the service **knows** COMMIT succeeded; only the HTTP caller does not. API-layer tests must ensure repeated requests **produce zero extra side effects**.

All three timelines look nearly identical to end users (“timeout”), yet require different assertions and recovery logic.

## 3. Phase-by-Phase Fault Injection Matrix

| Injection Point | Appropriate Simulation Method | Invariant to Check |
| --- | --- | --- |
| Before acquiring connection | Datasource/proxy refuses connections, pool timeout | Zero new writes from this request |
| Right after `BEGIN` | Close physical connection or roll back | Zero committed changes |
| After first UPDATE, before second INSERT | Transaction hook + close connection/rollback | Two tables never half-commit |
| Statement waiting on lock | Another connection holds lock; set timeout | Error classified, transaction rolled back |
| SQL rejected by DB | Intentional CHECK/UNIQUE/FK violation | Invalid data not saved; right SQLSTATE |
| Right before sending COMMIT | Hook halts/closes connection before COMMIT | Never announce “success” |
| COMMIT sent then ACK lost | Proxy/hook controls response | Client reports **unknown**, DB may have committed |
| After service receives COMMIT OK | Block HTTP response | Retry with same key returns same business outcome |
| After DB commit, before event publish | Stop process; use transactional outbox | Event never silently lost or reconciled |
| When replica lacks WAL | Controlled failover lab | RPO targets and commit history verified |

These simulations are not interchangeable. For instance, **throwing an exception after `commit()` returns** simulates *the caller losing visibility*, yet does not prove how the driver handles packet loss during the commit wire protocol. Always state each test's exact scope.

### 3.1. Test seams, network proxies, and real faults

There are three testing tiers:

1. **Application tier:** inject hooks at concrete spots, e.g. “actually COMMIT then throw to caller”. Fast, deterministic, and easy to assert, yet skips socket/driver behavior.
2. **Connection/network tier:** place a proxy between the JDBC driver and PostgreSQL (e.g. Toxiproxy environments) to sever or delay traffic at targeted stages. Verifies exception paths, timeouts, and reconnects.
3. **Database/process/failover tier:** crash or isolate PostgreSQL in a lab, promote standbys, inspect WAL, and reconcile data. Verifies real recovery and failure domains.

Critical flows benefit from tests across all three tiers. Never run destructive fault injection in production without formal approval.

## 4. Define Business Invariants Before “Breaking” Connections

Never assert only “exception was thrown”. For inventory reservations:

- Stock must never go negative.
- One `(tenant_id, request_key)` may produce **at most one** business outcome.
- If outcome is `RESERVED`, exact matching quantity was deducted.
- If outcome is `REJECTED` for insufficient stock, stock remains untouched.
- Request record and stock change must **commit or roll back together**.
- Two requests with differing payloads sharing a key must never be treated as the same request.
- Repeated HTTP calls must never duplicate payments, shipments, or external events.
- After an incident, the system can reconcile against an authoritative source without trusting caches/lagging replicas.

### 4.1. PostgreSQL lab schema

The schema focuses on **one write transaction**:

~~~sql
CREATE TABLE inventory (
    tenant_id    BIGINT NOT NULL,
    product_id   BIGINT NOT NULL,
    available    INTEGER NOT NULL CHECK (available >= 0),
    PRIMARY KEY (tenant_id, product_id)
);

CREATE TABLE reservation_requests (
    tenant_id    BIGINT NOT NULL,
    request_key  VARCHAR(120) NOT NULL,
    product_id   BIGINT NOT NULL,
    quantity     INTEGER NOT NULL CHECK (quantity > 0),
    status       TEXT NOT NULL
                 CHECK (status IN ('PENDING', 'RESERVED', 'REJECTED')),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, request_key),
    FOREIGN KEY (tenant_id, product_id)
        REFERENCES inventory (tenant_id, product_id)
);
~~~

Notes:

- `PRIMARY KEY (tenant_id, request_key)` is the primary idempotency barrier.
- `CHECK (available >= 0)` is the final defense; conditional UPDATE SQL still controls affected row counts.
- `PENDING` is used **within the active transaction**; the sample write path updates it to `RESERVED` or `REJECTED` before committing. If a committed `PENDING` row is ever observed, investigate or run a dedicated state protocol; never deduct inventory a second time automatically.
- Composite foreign keys keep tenant scope so requests cannot point to another tenant's product.
- This schema is a test example; production also needs privileges, RLS where appropriate, retention, event outboxes, and auditing.

Fixture:

~~~sql
INSERT INTO inventory (tenant_id, product_id, available)
VALUES (42, 101, 5), (77, 101, 10);
~~~

Tenants 42 and 77 both have product ID 101, yet stock must stay independent.

## 5. Atomic Writes: One Transaction Covering All Mutations

Initial request creation flow:

~~~text
BEGIN
   |
   +-- INSERT reservation_requests(key, payload, PENDING)
   |       ON CONFLICT DO NOTHING
   |
   +-- If new key:
   |      UPDATE inventory
   |      SET available = available - quantity
   |      WHERE available >= quantity
   |
   |      UPDATE reservation_requests
   |      SET status = RESERVED or REJECTED
   |
   +-- If existing key:
   |      SELECT old state and match payload
   |
COMMIT
   |
   +-- Only after COMMIT OK return definitive outcome
~~~

All mutations share **the same connection and transaction**. Never write:

~~~text
Connection A: deduct stock, autocommit
Connection B: create reservation, autocommit
~~~

because if the second step fails, stock was deducted without a corresponding reservation.

### 5.1. Conditional atomic SQL UPDATE

~~~sql
UPDATE inventory
SET available = available - ?
WHERE tenant_id = ?
  AND product_id = ?
  AND available >= ?;
~~~

If affected rows equals 1, the DB executed the reservation **within the active transaction**. If 0, stock is insufficient or the product is missing; distinguish the two via business rules if the API requires. Never rely solely on a prior SELECT followed by Java subtraction without concurrency protection.

### 5.2. Handling duplicate request keys safely

~~~sql
INSERT INTO reservation_requests (
    tenant_id, request_key, product_id, quantity, status
)
VALUES (?, ?, ?, ?, 'PENDING')
ON CONFLICT (tenant_id, request_key) DO NOTHING
RETURNING request_key;
~~~

When `RETURNING` yields a row, the current transaction created a new **uncommitted** record. When it yields nothing, the key already exists; the service must read that row, verify `product_id` and `quantity`, and return the prior outcome if inputs match.

Under PostgreSQL READ COMMITTED, a competing INSERT with the same unique key may **wait for the key-holding transaction to finish**. After `ON CONFLICT DO NOTHING`, a SELECT **in the following statement** can see the row just committed by the other transaction. Still, timeouts, deleted keys, isolation changes, or connection failures require dedicated error paths.

If the key repeats with a different payload, return a conflict error **without deducting stock**. A unique key cannot guarantee two requests carry the same business intent without checking payloads.

## 6. Java 17/JDBC: Service with Fault Injection Seam at COMMIT

The example below uses `ConnectionFactory` so tests can obtain real Testcontainers connections without bootstrapping an entire framework. Real apps can pass `dataSource::getConnection`.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ReservationService {

    @FunctionalInterface
    public interface ConnectionFactory {
        Connection open() throws SQLException;
    }

    @FunctionalInterface
    public interface CommitAction {
        void commit(Connection connection) throws SQLException;
    }

    public record Request(
            long tenantId,
            String requestKey,
            long productId,
            int quantity) {}

    public record Result(String requestKey, String status) {}

    public static final class CommitOutcomeUnknownException
            extends SQLException {
        public CommitOutcomeUnknownException(
                String requestKey, SQLException cause) {
            super("Cannot determine commit outcome for request key "
                    + requestKey, cause);
        }
    }

    private final ConnectionFactory connections;
    private final CommitAction commitAction;

    public ReservationService(ConnectionFactory connections) {
        this(connections, Connection::commit);
    }

    // This seam exists solely to make failure points reproducible in tests.
    public ReservationService(
            ConnectionFactory connections,
            CommitAction commitAction) {
        this.connections = connections;
        this.commitAction = commitAction;
    }

    public Result reserve(Request request) throws SQLException {
        if (request == null
                || request.tenantId() <= 0
                || request.productId() <= 0
                || request.quantity() <= 0
                || request.requestKey() == null
                || request.requestKey().isBlank()) {
            throw new IllegalArgumentException("Invalid request");
        }

        try (Connection connection = connections.open()) {
            connection.setTransactionIsolation(
                    Connection.TRANSACTION_READ_COMMITTED);
            connection.setAutoCommit(false);

            boolean commitAttempted = false;
            try {
                Result result;

                if (insertRequestIfAbsent(connection, request)) {
                    boolean reserved =
                            reserveStock(connection, request);
                    String status = reserved
                            ? "RESERVED" : "REJECTED";
                    completeRequest(connection, request, status);
                    result = new Result(request.requestKey(), status);
                } else {
                    result = findExisting(connection, request);
                }

                // From here, JDBC errors can leave the outcome unknown.
                commitAttempted = true;
                commitAction.commit(connection);
                return result;
            } catch (SQLException | RuntimeException failure) {
                // Rollback is only a best-effort cleanup of transaction/connection.
                // It does NOT prove a preceding COMMIT failed.
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }

                if (commitAttempted
                        && failure instanceof SQLException sqlError) {
                    throw new CommitOutcomeUnknownException(
                            request.requestKey(), sqlError);
                }
                throw failure;
            }
        }
    }

    private static boolean insertRequestIfAbsent(
            Connection connection, Request request)
            throws SQLException {
        String sql = """
            INSERT INTO reservation_requests (
                tenant_id, request_key, product_id, quantity, status
            )
            VALUES (?, ?, ?, ?, 'PENDING')
            ON CONFLICT (tenant_id, request_key) DO NOTHING
            RETURNING request_key
            """;

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setLong(1, request.tenantId());
            statement.setString(2, request.requestKey());
            statement.setLong(3, request.productId());
            statement.setInt(4, request.quantity());

            try (ResultSet rows = statement.executeQuery()) {
                return rows.next();
            }
        }
    }

    private static boolean reserveStock(
            Connection connection, Request request)
            throws SQLException {
        String sql = """
            UPDATE inventory
            SET available = available - ?
            WHERE tenant_id = ?
              AND product_id = ?
              AND available >= ?
            """;

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setInt(1, request.quantity());
            statement.setLong(2, request.tenantId());
            statement.setLong(3, request.productId());
            statement.setInt(4, request.quantity());
            return statement.executeUpdate() == 1;
        }
    }

    private static void completeRequest(
            Connection connection, Request request, String status)
            throws SQLException {
        String sql = """
            UPDATE reservation_requests
            SET status = ?
            WHERE tenant_id = ?
              AND request_key = ?
            """;

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, status);
            statement.setLong(2, request.tenantId());
            statement.setString(3, request.requestKey());

            if (statement.executeUpdate() != 1) {
                throw new SQLException(
                        "Request status update affected unexpected rows");
            }
        }
    }

    private static Result findExisting(
            Connection connection, Request request)
            throws SQLException {
        String sql = """
            SELECT product_id, quantity, status
            FROM reservation_requests
            WHERE tenant_id = ? AND request_key = ?
            """;

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setLong(1, request.tenantId());
            statement.setString(2, request.requestKey());

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    throw new SQLException(
                            "Request disappeared during reconciliation");
                }

                if (rows.getLong("product_id") != request.productId()
                        || rows.getInt("quantity") != request.quantity()) {
                    throw new IllegalArgumentException(
                            "Request key reused with different payload");
                }

                String status = rows.getString("status");
                if ("PENDING".equals(status)) {
                    throw new SQLException(
                            "Committed request still pending reconciliation");
                }
                return new Result(request.requestKey(), status);
            }
        }
    }
}
~~~

### 6.1. What the example deliberately does not promise

- The service assumes `tenantId` is already authenticated and authorized for that tenant. Production needs authorization checks and/or RLS.
- `CommitAction` is a test seam; production uses `Connection::commit`. Never drop ACKs in production with a test hook.
- `CommitOutcomeUnknownException` is an **application-side classification**, not a PostgreSQL SQLSTATE code.
- Once COMMIT is sent or attempted, an SQLException is cautiously treated as **unknown** until reconciled; not every error guarantees COMMIT succeeded.
- Calling `connection.rollback()` after COMMIT completed does not undo the commit.
- Under READ COMMITTED, duplicate-key requests can normally read the committed row after the conflict statement. Timeouts or unstable states still require bounded retry procedures.
- This code protects only two tables inside one PostgreSQL transaction. External payment gateways, emails, or events do not roll back automatically.
- When failover **loses an ACKed commit** due to missing WAL on replicas/backups, a primary unique constraint alone cannot recover lost history; independent RPO reconciliation is required.

## 7. Java Integration Test: Rollback When Connection Closes Before COMMIT

To prove “partial writes are not durable”, run a transaction executing **at least one UPDATE**, close the session without committing, and inspect via another connection.

Sample JUnit 5/Testcontainers class:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLTransientConnectionException;
import java.sql.Statement;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class PersistenceFailureIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine");

    static Connection open() throws SQLException {
        return DriverManager.getConnection(
                POSTGRES.getJdbcUrl(),
                POSTGRES.getUsername(),
                POSTGRES.getPassword());
    }

    static ReservationService service() {
        return new ReservationService(
                PersistenceFailureIntegrationTest::open);
    }

    @BeforeAll
    static void createSchema() throws SQLException {
        try (Connection c = open();
             Statement s = c.createStatement()) {
            s.executeUpdate("""
                CREATE TABLE inventory (
                    tenant_id BIGINT NOT NULL,
                    product_id BIGINT NOT NULL,
                    available INTEGER NOT NULL CHECK (available >= 0),
                    PRIMARY KEY (tenant_id, product_id)
                )
                """);
            s.executeUpdate("""
                CREATE TABLE reservation_requests (
                    tenant_id BIGINT NOT NULL,
                    request_key VARCHAR(120) NOT NULL,
                    product_id BIGINT NOT NULL,
                    quantity INTEGER NOT NULL CHECK (quantity > 0),
                    status TEXT NOT NULL CHECK (
                        status IN ('PENDING', 'RESERVED', 'REJECTED')
                    ),
                    PRIMARY KEY (tenant_id, request_key),
                    FOREIGN KEY (tenant_id, product_id)
                        REFERENCES inventory(tenant_id, product_id)
                )
                """);
        }
    }

    @BeforeEach
    void reset() throws SQLException {
        try (Connection c = open();
             Statement s = c.createStatement()) {
            s.executeUpdate("""
                TRUNCATE TABLE reservation_requests, inventory
                """);
            s.executeUpdate("""
                INSERT INTO inventory (tenant_id, product_id, available)
                VALUES (42, 101, 5), (77, 101, 10)
                """);
        }
    }

    static int stock(long tenantId) throws SQLException {
        try (Connection c = open();
             PreparedStatement p = c.prepareStatement("""
                 SELECT available FROM inventory
                 WHERE tenant_id = ? AND product_id = 101
                 """)) {
            p.setLong(1, tenantId);
            try (ResultSet rows = p.executeQuery()) {
                assertTrue(rows.next());
                return rows.getInt(1);
            }
        }
    }

    static long countRequests(long tenantId) throws SQLException {
        try (Connection c = open();
             PreparedStatement p = c.prepareStatement("""
                 SELECT count(*) FROM reservation_requests
                 WHERE tenant_id = ?
                 """)) {
            p.setLong(1, tenantId);
            try (ResultSet rows = p.executeQuery()) {
                assertTrue(rows.next());
                return rows.getLong(1);
            }
        }
    }

    @Test
    void uncommittedUpdateIsRolledBackWhenSessionCloses()
            throws SQLException {
        try (Connection c = open()) {
            c.setAutoCommit(false);
            try (PreparedStatement p = c.prepareStatement("""
                    UPDATE inventory
                    SET available = available - 2
                    WHERE tenant_id = 42 AND product_id = 101
                    """)) {
                assertEquals(1, p.executeUpdate());
            }

            // Do not call commit(): close physical JDBC connection.
            // On PostgreSQL, the uncommitted transaction rolls back.
        }

        assertEquals(5, stock(42));
        assertEquals(10, stock(77));
    }

    @Test
    void errorBeforeCommitDoesNotLeavePartialBusinessState()
            throws SQLException {
        try (Connection c = open()) {
            c.setAutoCommit(false);

            try (Statement s = c.createStatement()) {
                assertEquals(1, s.executeUpdate("""
                    UPDATE inventory
                    SET available = available - 2
                    WHERE tenant_id = 42 AND product_id = 101
                    """));
            }

            // Simulate next statement rejected by DB.
            try (Statement s = c.createStatement()) {
                SQLException error = assertThrows(
                    SQLException.class,
                    () -> s.executeUpdate("""
                        INSERT INTO reservation_requests
                            (tenant_id, request_key, product_id,
                             quantity, status)
                        VALUES (42, 'bad', 101, -1, 'PENDING')
                        """));
                assertEquals("23514", error.getSQLState());
            }

            c.rollback();
        }

        assertEquals(5, stock(42));
        assertEquals(0, countRequests(42));
    }

    @Test
    void lostCommitResponseMayHideSuccessfulCommit()
            throws SQLException {
        ReservationService.ConnectionFactory connections =
                PersistenceFailureIntegrationTest::open;

        // Test-only: real COMMIT, then simulate a lost ACK.
        ReservationService withLostAck =
                new ReservationService(connections, connection -> {
                    connection.commit();
                    throw new SQLTransientConnectionException(
                            "Synthetic lost COMMIT response", "08006");
                });

        var request = new ReservationService.Request(
                42, "checkout-001", 101, 2);

        assertThrows(
                ReservationService.CommitOutcomeUnknownException.class,
                () -> withLostAck.reserve(request));

        // COMMIT truly succeeded: never assume error equals rollback.
        assertEquals(3, stock(42));
        assertEquals(1, countRequests(42));

        // Client resends SAME key: must return old result, no extra deduction.
        var recovered = service().reserve(request);
        assertEquals("RESERVED", recovered.status());
        assertEquals(3, stock(42));
        assertEquals(1, countRequests(42));
    }

    @Test
    void sameKeyDifferentPayloadMustNotReserveAgain()
            throws SQLException {
        service().reserve(new ReservationService.Request(
                42, "checkout-002", 101, 2));

        assertThrows(IllegalArgumentException.class,
                () -> service().reserve(new ReservationService.Request(
                        42, "checkout-002", 101, 3)));

        assertEquals(3, stock(42));
        assertEquals(1, countRequests(42));
    }

    @Test
    void otherTenantHasIndependentStockAndRequestKey()
            throws SQLException {
        var a = service().reserve(new ReservationService.Request(
                42, "same-key", 101, 2));
        var b = service().reserve(new ReservationService.Request(
                77, "same-key", 101, 3));

        assertEquals("RESERVED", a.status());
        assertEquals("RESERVED", b.status());
        assertEquals(3, stock(42));
        assertEquals(7, stock(77));
        assertEquals(1, countRequests(42));
        assertEquals(1, countRequests(77));
    }
}
~~~

**Implementation requirements:** the project must include compatible JUnit Jupiter, Testcontainers PostgreSQL/JUnit integration, and PostgreSQL JDBC driver. The example targets a dedicated PostgreSQL Testcontainers instance, never a production datasource. Avoid running tests in parallel on the same `TRUNCATE` fixture without test isolation.

### 7.1. What is the lost-ACK test above actually simulating?

In `lostCommitResponseMayHideSuccessfulCommit`, `connection.commit()` **returned normally in the JVM** before the hook threw a synthetic exception. It proves the application rule:

> If a caller observes an error classified as an unknown commit outcome, the application must not assume rollback and retry with a different request key.

It **does not** prove how the driver handles TCP packets being severed mid-COMMIT. Verifying driver/network handling requires proxy tests and/or real PostgreSQL process tests with clearly logged failure conditions.

## 8. Reproducing with a Network Proxy: Picking the Exact Failure Point

To exercise the real JDBC stack, place a **controllable TCP proxy** between the PostgreSQL JDBC driver and the database in a lab environment. Fault-injection tools can create:

- Disconnection before sending SQL.
- Latency or timeout while reading return data.
- Connection reset while waiting for COMMIT.
- Severing all traffic between service instance and DB.
- Network recovery forcing the client to establish new connections.

However, **merely “cutting the proxy after 500 ms” does not deterministically hit COMMIT**. Coordinate events explicitly:

1. Attach a unique request key per scenario.
2. Use query markers/hooks to confirm the request reached the target phase.
3. Trigger the proxy as close to the protocol boundary as possible; capture timelines and logs.
4. Let Java receive the failure, yet **do not infer the DB outcome**.
5. Restore connectivity or use an authorized administrative path.
6. Open a fresh connection and query the authoritative DB by request key.
7. Retry with the same key and verify final invariants.
8. Repeat multiple times to observe both “committed” and “uncommitted” outcomes when real faults produce both.

To distinguish **DB finished COMMIT yet ACK lost** from **COMMIT never reached DB**, a proxy able to inspect/block responses helps; nonetheless, PostgreSQL wire protocol, TLS, and driver buffering make byte-exact faults harder than a test seam. Never claim you simulated “lost ACK after COMMIT” solely from seeing an `08006` error.

### 8.1. Timeouts are not a transaction off-switch

Different timeouts have distinct meanings:

| Limit | Location | What Can Be Observed |
| --- | --- | --- |
| Pool acquisition timeout | Waiting for connection in Java | No SQL sent over unacquired connection |
| TCP connect timeout | Establishing connection | No usable JDBC session yet |
| Socket read timeout | Waiting for DB response | DB may still be processing or already finished |
| JDBC statement timeout | Waiting on one statement | DB/driver may cancel statement; check tx state |
| PostgreSQL `statement_timeout` | DB side | Usually cancels statement, can abort transaction |
| PostgreSQL `lock_timeout` | Waiting on DB lock | Lock not acquired in time; roll back or handle per logic |
| HTTP request timeout | Client/gateway | Service may still be processing or already committed |
| Transaction timeout | Transaction manager | May mark rollback-only or cancel depending on framework |

An HTTP client disconnecting does not immediately halt PostgreSQL's work. When configuring timeouts, define an **overall deadline** rather than letting every layer retry independently without coordination.

## 9. Connection Interruptions Mid-Transaction and the JDBC Lifecycle

### 9.1. Closing a connection does not mean SQL never ran

An UPDATE may already have executed on the server, locking and modifying rows within the transaction. Before COMMIT, however, those changes are not **committed state**. Once the session actually ends and rolls back, the changes vanish.

If a test merely calls `connection.close()` on a **pooled** connection, verify what the pool does: `close()` usually returns the handle to the pool rather than tearing down TCP immediately. In the JUnit example above, `DriverManager.getConnection()` opens a direct connection, making session termination easier to verify.

In a pooled lab, test:

- Transaction fails and rolls back explicitly.
- Handle returns to pool; verify the pool resets/rolls back transaction state.
- Physical connection is severed via proxy or network.
- New borrows from the pool do not inherit uncommitted transactions or tenant session state.
- Pool evicts broken connections instead of handing them to subsequent requests.

### 9.2. Aborted PostgreSQL transactions

When a statement inside a transaction triggers an SQL error, PostgreSQL puts the transaction in an **aborted** state. Later statements fail with SQLSTATE `25P02` until rollback or rollback to an appropriate savepoint.

Therefore, retrying a statement in the same transaction after `23505`, `40001`, or `40P01` is rarely the answer. For retryable errors, open a **fresh transaction** and recompute business decisions.

### 9.3. Reference SQLSTATE errors

| SQLSTATE | Meaning | Testing Approach |
| --- | --- | --- |
| `08xxx` | Connection exception | Identify phase; for writes, consider unknown outcome |
| `08006` | Connection failure | Connection lost; do not assume commit failed |
| `08007` | Transaction resolution unknown | If returned by driver/DB, reconcile; do not assume all drivers emit it |
| `40001` | Serialization failure | Can retry **entire transaction** when idempotent |
| `40P01` | Deadlock detected | Roll back and retry entire transaction with budget |
| `55P03` | Lock not available | Check locking policy, lock timeout, and retry rules |
| `57014` | Query canceled | Do not auto-retry if intentionally canceled |
| `25P02` | In failed SQL transaction | Roll back and address root cause |
| `23505` | Unique violation | Check request key/payload or report conflict |
| `23514` | Check violation | Invalid data; fix input rather than retrying |

Never rely solely on English driver error strings as your assertion criterion. Messages and exception wrappers change; preserve SQLSTATE and **operation phase** in test logs.

## 10. Reconciling Unknown Commits Using Unique Keys

A minimal protocol:

~~~text
Client calls reserve with requestKey = "checkout-001"
                   |
                   v
          DB transaction starts
                   |
              ... writes ...
                   |
                   v
           Attempt to send COMMIT
              /          \
          ACK OK       Lost ACK/error
             |              |
             v              v
       Return result    Mark UNKNOWN
                            |
                            v
                 Open new connection to
                 authoritative source (usually primary)
                            |
               +------------+-------------+
               |            |             |
          Row matches   Row key has   Row not found
          key/payload   diff payload      |
               |            |             |
         Return saved  Report conflict Do not assume
          outcome                       rollback
                                          |
                                          v
                           Retry with SAME key +
                           UNIQUE + transaction,
                           deadline & reconciliation
~~~

**Never change the request key on retry.** Using a new key prevents the database from recognizing it as the same request, causing double stock deduction or double charges.

### 10.1. Why does “row not found” not guarantee uncommitted?

Several possibilities exist:

- The old transaction is still running and has not yet committed/rolled back.
- The reader hit a lagging replica that has not yet replayed the primary commit.
- A connection/failover glitch caused the queried node to miss recently ACKed history.
- Tenant partitioning, RLS, or buggy read paths hid the row.
- The transaction truly rolled back and the row never persisted.

Therefore, select an **authoritative read source** and a conflict-resolution protocol. If an old writer might still commit, retrying with the same key under UNIQUE against **the same authority** prevents two writes from both committing. If failover dropped prior commit history, reconcile with external systems per RPO; a constraint on the new primary cannot recreate vanished evidence.

### 10.2. Outbox for external side effects

If reserving stock must emit an event, write to an outbox inside the same transaction as the request/stock:

~~~sql
CREATE TABLE reservation_outbox (
    event_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id   BIGINT NOT NULL,
    request_key VARCHAR(120) NOT NULL,
    event_type  TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (tenant_id, request_key, event_type)
);
~~~

On the successful reservation branch:

~~~sql
INSERT INTO reservation_outbox (
    tenant_id, request_key, event_type
)
VALUES (?, ?, 'StockReserved')
ON CONFLICT (tenant_id, request_key, event_type) DO NOTHING;
~~~

Condition: outbox insertion must run **in the same transaction** as stock and request status updates. On rollback, zero events commit from that transaction. If a worker publishes and crashes before marking completion, it may redeliver; consumers need idempotency by event ID or business key.

Never call payment gateways or send emails directly between two UPDATEs in a transaction assuming DB rollback reverses external side effects.

## 11. Concurrency Tests: Connection Failures Combined with Retries

Rare connection errors often appear **while multiple requests contend**, requiring barriers and independent connections.

### 11.1. Two callers using the same key

~~~text
A: BEGIN -> INSERT key=K -> UPDATE stock -> uncommitted
B: BEGIN -> INSERT key=K (may wait on UNIQUE)
A: COMMITs yet A loses ACK
B: ON CONFLICT handles existing key
B: SELECTs committed outcome of K -> returns it
~~~

Assertions:

- **Exactly one** `reservation_requests` row for `(tenant_id, K)`.
- Stock deducted only once.
- If payloads differ, B receives a conflict and never gets A's outcome.
- Zero duplicate outbox/events/charges.
- Zero leaked connections or dangling transactions.
- Wait timeouts bounded; test never hangs forever on unique locks.

### 11.2. Another caller using a different key

When two requests with distinct keys contend for stock, conditional UPDATE SQL must protect `available >= 0`. For example, with 1 item remaining, two distinct-key requests each ordering 1 unit yield one `RESERVED` and one `REJECTED`.

This concurrency problem differs from idempotency. **Request keys protect against repeating one request; conditional UPDATEs protect stock invariants across distinct requests.** Test both.

### 11.3. Deterministic test schedule

Use `CountDownLatch` or repository/proxy hooks:

1. A writes `PENDING` and prepares to COMMIT.
2. Hold A at a known checkpoint via hook/coordination.
3. B starts with the same key.
4. Release A to COMMIT; drop A's confirmation signal.
5. Let B complete after the DB resolves contention.
6. Read authoritative state and verify row counts/stock.
7. Repeat with the branch where A rolls back before COMMIT.
8. Ensure both paths yield valid outcomes and zero duplicate writes.

Never rely solely on `Thread.sleep(20)` hoping the scheduler hits the right timing. **A concurrency test that fails to force critical interleavings does not prove the race case.**

## 12. Database-Side Failures: Crashes, WAL, and Failover

### 12.1. A PostgreSQL process crash differs from total storage loss

Suppose a transaction COMMITs and WAL flushes per local durability settings. If the PostgreSQL process crashes and restarts on intact storage, WAL recovery preserves acknowledged commits.

Yet if the client missed the ACK due to a crash right at commit, it cannot conclude status from `SQLException` alone. Tests must re-read after DB recovery.

### 12.2. Failover to standby can lose ACKed history

With asynchronous replication:

~~~text
Primary: COMMIT OK sent to client
         |
         +-- WAL not yet on standby
         |
         X primary or entire zone lost

Promoted standby may lack the ACKed commit
~~~

This is an **RPO/failover** risk, not an isolated idempotency bug. If the new primary lacks the old request key, retrying on the new primary can trigger a second business operation while external systems already processed the first.

To test:

- Check `synchronous_commit` and standby acknowledgement policies.
- Generate probes/keys with independently recorded ACKs.
- Induce failover in a lab with defined WAL/replica states.
- Compare ACKed requests against post-promotion state.
- Inspect outbox and external partners.
- Never promise “zero data loss” simply because a standby exists.

### 12.3. Avoid turning fault tests into destructive tests

- Never kill production databases or sever production networks to test.
- Run failover tests in isolated environments with backups and formal approval.
- Never use production credentials in tests.
- Never equate container stop with every kind of power loss or storage corruption.
- Record timelines, DB versions, replication modes, images, and configs per scenario.
- Post-test, clean up proxies/containers/temp data; verify no live service/queue received side effects.

## 13. Retry Policies Must Not Mask Root Causes

A retry mechanism should define:

| Component | Recommended Rule |
| --- | --- |
| Error classification | SQLSTATE, COMMIT phase, and operation safety |
| Scope | Retry whole transaction on `40001`/`40P01`, not just last UPDATE |
| Attempt cap | Bound total attempts including initial attempt |
| Deadline | Halt when remaining time cannot cover retry + reconciliation |
| Backoff | Exponential backoff with jitter to avoid retry storms |
| Cancellation | Honor thread interrupts, HTTP cancellation, and job shutdowns |
| Idempotency | Keep tenant, request key, and payload unchanged |
| Observability | Log attempt counts and `UNKNOWN`/`RESOLVED` states |
| When uncertain | Return lookup-capable status, never fabricate success/failure |

For instance, immediately retrying three times when the DB is out of connections worsens overload. With connection pools, track pending/active slots, wait times, open transactions, and connection re-issuance.

### 13.1. Do not blindly retry every `SQLException`

- `23514` or `23502`: invalid data; retrying will not fix it.
- `23505`: possible idempotency conflict; match payloads.
- `40001` or `40P01`: usually retry **entire transaction** after rollback, when safe.
- `08xxx`: connection may recover, yet write state may be unknown.
- `57014`: query canceled possibly by intentional client cancel; do not auto-retry.
- Lost COMMIT response: **reconcile first**, retry only with same key and deduplication protocol.

Good retry tests assert **DB execution counts** and **committed business outcomes**, not merely HTTP success rates.

## 14. Post-Incident Monitoring and Evidence

When investigating a write failure, reconstruct timelines across sources:

| Field / Info | Purpose |
| --- | --- |
| `request_key` / correlation ID | Correlate attempts for the same operation |
| Tenant and operation | Prevent cross-tenant reconciliation mistakes |
| Failure phase: acquire/execute/commit/respond | Separate known outcomes from unknown |
| SQLSTATE, exception chain | Pinpoint technical root cause |
| Connection pool stats | Catch saturation, leaks, or broken connections |
| Transaction start/commit attempt | Locate lifecycle failure point |
| Database request row/status | Reconcile committed outcomes |
| Inventory/ledger state | Verify invariants |
| Outbox/event delivery ID | Detect duplicate or missing side effects |
| Replication lag/WAL position | Assess failover risk |
| Retry count, deadline, backoff | Detect retry storms and ignored deadlines |
| Unknown resolution latency | Measure business recovery quality |

**Never treat “executed SQL UPDATE” logs as proof a transaction committed.** Statements can succeed before the transaction rolls back. Conversely, “SQLException on commit” logs do not prove commit failed.

Restrict logging of sensitive parameters, passwords, tokens, payment details, or other tenants' data. Request keys need retention/handling policies rather than assuming all keys are public.

### 14.1. Useful states for write APIs

A write API can distinguish:

- `CONFIRMED`: business state confirmed per contract.
- `REJECTED`: operation processed, rejection committed.
- `PENDING`: request accepted, final outcome not yet ready.
- `UNKNOWN`: insufficient evidence whether transaction committed or not.
- `CONFLICT`: same key with differing payload.

`HTTP 202 Accepted` generally fits “accepted for processing” better than “committed successfully”. When returning technical errors for `UNKNOWN`, include a status-lookup path; never tell clients to generate a new request key on timeout.

## 15. Consolidated Test Matrix

| Scenario | Fault Injected | Observed Expectation | Post-Reconciliation Invariant |
| --- | --- | --- | --- |
| No faults | None | `RESERVED` or `REJECTED` | One request key, accurate stock |
| Connection acquisition failure | Datasource rejects | No transaction opened | Zero new rows |
| Error after UPDATE before COMMIT | DB reports constraint error | Rollback | Stock and request never half-commit |
| Physical session closed pre-COMMIT | Close/cut connection with confirmed termination | SQL exception/rollback | Zero new committed writes |
| COMMIT succeeded yet ACK simulated lost | Hook commits then throws | `UNKNOWN` in Java | Row committed; retry same key does not re-deduct |
| HTTP response lost | HTTP proxy drops reply | Client timeout | DB holds exact single outcome |
| Same key, same payload | Retry post-timeout | Returns prior outcome | Row count/deductions unchanged |
| Same key, different payload | Invalid request | Conflict | Stock untouched |
| Two distinct keys racing on one item | Two concurrent transactions | One RESERVED, one REJECTED | Non-negative stock |
| Stale cache/replica | Reconcile on lagging replica | Row may appear missing | Never falsely conclude rollback |
| Deadlock/serialization | Two contending transactions | Right SQLSTATE | Safe full-transaction retry |
| Pool receives broken connection back | TCP lost then re-borrowed | Pool replaces/evicts bad conn | Tenant/transaction state never leaks |
| Post-commit crash pre-event | Stop after COMMIT | Worker may not have published | Outbox retains record or reconciled |
| Async failover missing commit | Promote lagging standby in lab | ACKed row may be missing | RPO and external side effects reconciled |
| Retry storm | Many callers lose connection | Backoff/deadlines enforced | DB load bounded |

Every test suite must cover both **success paths** and **failure paths**, because a service rejecting every request “writes zero bad data” yet fails functionality.

## 16. Practice Exercises

**Exercise 1 — classifying failures by phase.** Using A–E from section 1, identify which errors tell Java the transaction failed, succeeded, or **cannot be concluded**. Explain why a timeout at `COMMIT` differs from a pool acquisition timeout.

**Exercise 2 — partial writes.** Using `inventory`, open a transaction, deduct stock, and close the physical connection before commit. Use a fresh connection to check the old value. Repeat with a pooled connection and compare closing handles vs. cutting TCP.

**Exercise 3 — lost COMMIT ACK.** Use `CommitAction` injection: real COMMIT, then throw `SQLTransientConnectionException`. Verify the service reports `UNKNOWN`, the database holds the row, and retrying the same key does not deduct stock twice.

**Exercise 4 — distinguishing HTTP response loss.** Let the service commit successfully yet block the HTTP reply before the client. Client retries with the same key. Why shouldn't the service wait to confirm “client received response” before committing?

**Exercise 5 — duplicate key with different payload.** First call uses `quantity=2`; second call with the same key uses `quantity=3`. Prove UNIQUE alone is insufficient without payload matching, and define a valid conflict response.

**Exercise 6 — stock contention.** Initial stock is 1; two distinct request keys each request 1. Use a latch and two connections; verify only one `RESERVED` and final stock equals 0.

**Exercise 7 — commit-time errors from deferred constraints.** Create a `DEFERRABLE INITIALLY DEFERRED` foreign key, allow a temporarily valid mid-transaction INSERT missing its parent until COMMIT. Distinguish DB-rejected COMMITs from lost COMMIT responses.

**Exercise 8 — network proxy.** Design an experiment placing a proxy between JDBC and PostgreSQL, severing traffic before statements, mid-statement, and while waiting for commit. List evidence needed to avoid confusing lost ACKs with transaction rollbacks.

**Exercise 9 — outbox and payments.** In one transaction create order and outbox; post-COMMIT a worker calls a payment gateway then dies before marking the event processed. Design consumer/gateway idempotency; verify replay never double-charges.

**Exercise 10 — failover and RPO.** Primary ACKed a request yet async standby missed the WAL. After standby promotion, the request row may be absent. Why is retrying the same key on the new primary insufficient to prove no earlier external side effect happened? Propose an independent-record reconciliation plan.

**Exercise 11 — deadlock and transaction state.** Have two transactions lock two rows in opposite orders; observe `40P01`. Why roll back and retry from scratch? Test that a transaction never half-commits.

**Exercise 12 — test runbook.** Create a table listing injection point, tool, DB version, timeout config, evidence, assertions, cleanup, and environment privileges. Define pass criteria for safety, liveness, and recovered data.

## 17. Misconceptions to Avoid

**“If Java catches an `SQLException`, the transaction definitely rolled back.”** False when COMMIT may have reached the DB and the response was lost.

**“Calling `rollback()` after a COMMIT error undoes the commit.”** A completed commit cannot be undone by a subsequent rollback.

**“Losing the socket after UPDATE proves UPDATE never ran.”** UPDATE may have executed inside the transaction; separate SQL execution from commit.

**“Closing a pooled connection always matches severing the physical connection.”** Pools normally just reclaim handles; verify pool cleanup semantics.

**“Increasing retries solves interruptions.”** For non-idempotent writes, retries duplicate effects and amplify load.

**“A unique request key covers every scenario.”** Payload matching, transactions, authority, external side effects, and failover policies are also needed.

**“Not seeing the row on a replica means commit failed.”** Replicas lag and are not the strongest reconciliation authority.

**“Throwing an exception after COMMIT in a test proves TCP packets were lost.”** It proves application-boundary logic; dedicated proxy tests are needed for network behavior.

**“Rollback tests are enough for COMMIT errors.”** Closing pre-COMMIT never exercises the “DB committed yet ACK lost” path.

**“Synchronous replication eliminates all RPO risks.”** Still depends on ACK modes, failure domains, promotion, and fencing.

**“Writing an outbox means events deliver exactly once.”** Workers/consumers can re-run; idempotent delivery is still needed.

**“A conditional stock UPDATE SQL replaces idempotency.”** Conditional SQL protects non-negative stock across distinct requests, yet cannot stop the same request from deducting twice at different times without a key.

**“Single-threaded tests are enough.”** Races across requests, backoffs, pools, and transactions need coordinated parallel tests.

**“HTTP timeout proves the server stopped.”** Services can finish processing after clients time out.

## Key Takeaways

**In persistence, connection errors are an observation problem, not always a conclusion about data state.** Uncommitted transactions must roll back when sessions end; yet losing responses at COMMIT leaves clients unsure whether the database committed. HTTP response loss is another case: the DB may have finished even though users saw no confirmation.

For reliable testing, **inject faults stage-by-stage**, capture SQLSTATEs and timelines, verify final data on fresh connections, protect invariants with transactions and conditional UPDATEs, enforce unique `(tenant_id, request_key)` with payload checks, and reconcile all `UNKNOWN` outcomes. Combine deterministic test hooks, PostgreSQL Testcontainers, network proxies, and failover labs matched to risk. In Java applications, the key question is not only “can we retry?” but **“does repeating this request preserve exactly one business outcome across every examined schedule?”**
