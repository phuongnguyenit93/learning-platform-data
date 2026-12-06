# Simulating Write Timeouts and Designing Idempotent Retry Mechanisms

A Java API receives an order placement request, deducts inventory, and creates an order in PostgreSQL. At the end of the operation, the application sends `COMMIT`, yet the connection drops before receiving a response. The client observes a *timeout* and resends the request. **The first attempt may or may not have committed**. If the server creates a new order and deducts stock again, data is corrupted; if the server always ignores retries, orders are lost whenever the first attempt genuinely rolled back.

That is why **write timeouts** are not merely a timeout-configuration problem. They combine **transactions, uncertain state, idempotency, concurrency, connection error handling, and business-outcome observability**.

This lesson belongs to the **Integrated Persistence Practice** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners design a Java + JDBC + PostgreSQL lab ready to turn into automated tests: build a constrained schema, submit requests with an idempotency key, deliberately inject failures at different points, verify post-retry state, and derive recovery rules. These same principles apply when using Spring Data JPA/Hibernate, though SQL/JDBC examples are used to keep transaction boundaries transparent.

**Scope:** this is an isolated lab database for testing, not a playbook for breaking connections or injecting timeouts in production. The Java/SQL snippets illustrate real building blocks that belong inside a project with matching dependencies and configuration. Run fault-injection tests solely against resources you own and control.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish timeouts **acquiring a connection**, **establishing TCP/TLS**, **executing SQL**, **waiting on locks**, **reading responses**, and **around `COMMIT`**.
2. Explain why an `SQLException` or HTTP `504` **does not prove a write rolled back**.
3. State business invariants and response policies when a request is submitted multiple times.
4. Design a stable `request_id`/idempotency key, payload fingerprint, and unique constraint.
5. Execute key claiming and business updates **in one transaction**, persisting either a succeeded or deliberately rejected outcome.
6. Handle two concurrent requests with the same key without deducting inventory twice.
7. Distinguish safe retries from blindly “retrying every `SQLException`.”
8. Simulate failures *before commit*, *after commit with lost acknowledgment*, and across concurrent requests.
9. Use Testcontainers/JUnit to inspect real database state after failures rather than mocking repositories.
10. Extend the design to HTTP APIs, Spring `@Transactional`, outboxes, connection pools, logging, and operational runbooks.

## 2. Practice Scenario and Business Contract

Suppose a `checkout` service receives:

~~~json
{
  "requestId": "c6a7b947-68d1-4824-98b9-50b13b296951",
  "customerId": 42,
  "sku": "BOOK-01",
  "quantity": 2
}
~~~

`requestId` is a **sufficiently unpredictable random UUID v4 kept constant across every attempt of the same order intent**. It is never regenerated per HTTP retry. The caller must resend the original request ID even after dropped connections or app restarts.

In the lab example:

- `inventory(sku, available)` stores stock.
- `checkout_requests` records each intent and its terminal outcome.
- `orders` stores placed orders.
- `outbox_events` stores messages to be emitted after the DB commits.
- All writes happen inside **one PostgreSQL transaction**.

### 2.1. Invariants to Preserve

1. **Never deduct stock twice for one `requestId`.**
2. **One `requestId` has at most one terminal business outcome**: `SUCCEEDED` or `REJECTED`.
3. **Never reuse a key for a different payload**: if the same request ID arrives with a different customer, SKU, or quantity, return conflict.
4. For `SUCCEEDED`, a matching order and outbox event were stored in the same transaction.
5. Stock stays non-negative and order quantities are positive.
6. If a transaction rolls back, no “already processed” row may remain that causes retries to be skipped.
7. If the database committed while the response to the caller was lost, retrying with the same key returns the stored outcome without causing new side effects.

We are designing **at-most-once business effects per retained idempotency key** over a single database and controlled write path. This does **not** prove “exactly-once” across all external systems, all clients, or infinite time horizons.

### 2.2. Two Concepts of Idempotency

**State idempotency:** re-executing the operation with the same intent key does not alter final state a second time.

**Response idempotency:** a caller repeating the same key/payload receives the same stored outcome, such as the order ID or rejection code. This matters because clients need to know whether the initial attempt succeeded, not just “the system avoided deducting stock twice.”

Example:

~~~text
Attempt 1:
  requestId = R1, sku = BOOK-01, qty = 2
  -> SUCCEEDED(orderId=R1)
  -> COMMIT

Attempt 2:
  requestId = R1, same payload
  -> SUCCEEDED(orderId=R1) from ledger
  -> no further UPDATE inventory

Attempt 3:
  requestId = R1, qty = 5
  -> CONFLICT: idempotency key reused with different payload
  -> no UPDATE inventory
~~~

Using `orderId=R1` is a simplification for the lab. Real systems often generate a separate order ID and persist the `request_id → order_id` mapping; what matters is storing that mapping atomically with the effect.

## 3. Understanding Timeout Timing Before Choosing Retry Behavior

### 3.1. Not Every Timeout Leads to the Same Conclusion

| Timeout Point | What Is Known | What **Cannot** Be Assumed |
|---|---|---|
| Pool connection acquisition | No connection was obtained on this attempt | No other attempt with the same request ID is running |
| TCP/TLS connect to DB | New connection failed to establish | State of an earlier request already sent |
| Waiting on a row lock | SQL may not have updated the target row yet | Whether the entire transaction already rolled back |
| PostgreSQL `statement_timeout` | Statement canceled by DB; transaction may be aborted | External non-DB side effects were also undone |
| Driver socket/read timeout | Client missed the response deadline | Whether DB executed or committed |
| Network drop around `COMMIT` | Caller received no reliable ACK | That `COMMIT` definitely failed |
| HTTP gateway timeout | Gateway timed out waiting upstream | Whether backend finished the operation |

An HTTP `504` can happen after the DB committed because the web server failed to return the response. Conversely, a pre-commit SQL timeout can roll back the transaction. **HTTP statuses and exception classes are evidence about transport/responses, not oracles for committed database state.**

### 3.2. Timeline of an Uncertain Outcome

~~~text
Java Application          PostgreSQL
      |                       |
      | BEGIN                 |
      |---------------------->|
      | INSERT ledger         |
      | UPDATE stock          |
      | INSERT order/outbox   |
      |---------------------->|
      |                       | statements succeed in transaction
      | COMMIT                |
      |---------------------->|
      X connection lost       | COMMIT may have completed
      |                       |
      | SQLException/timeout  |
      |                       |
      v
Caller DOES NOT KNOW final outcome

Retry with same request ID on new connection
     -> DB unique key + ledger
     -> either sees committed outcome,
        or executes once if earlier attempt rolled back.
~~~

This ambiguous window is called an **ambiguous commit**. Even if Java catches an exception inside `commit()`, the catch block cannot infer the DB did not commit. A subsequent `rollback()` might fail to reach the server or cannot undo an already-committed transaction.

### 3.3. Timeouts, Cancellations, and Retries Differ

- **Timeout** signals a time budget was exceeded at some layer.
- **Cancellation** may ask the DB to abort an active statement, yet timing and transaction state depend on driver/DBMS behavior.
- **Retry** re-submits a request; if it mutates state, it requires an idempotency policy.
- **Reconciliation** reads from an authoritative source to confirm outcome when a response is missing.

Never collapse all four into a blind `catch(Exception) { executeAgain(); }` loop.

## 4. Classifying PostgreSQL/JDBC Errors for Retries

JDBC exposes `SQLException.getSQLState()`, `getErrorCode()`, `getNextException()` chains, and causes. These inform classification, yet must be paired with **failure timing and use-case idempotency**.

| Error Category | PostgreSQL/JDBC Example | Policy |
|---|---|---|
| Serialization failure | `SQLSTATE 40001` | Roll back and retry **entire transaction** if idempotent |
| Deadlock detected | `40P01` | Roll back; bounded retry with jittered backoff |
| Statement canceled | `57014`, e.g. from `statement_timeout` | Check transaction state; never blindly retry side effects |
| Unique violation | `23505` | Often business conflict; distinguish valid idempotency-key duplicates |
| Foreign key / check violation | `23503` / `23514` | Data/logic error; never retry same payload infinitely |
| Connection exception | `SQLSTATE` class `08` | Unknown progress; retry with **same key** |
| Lock not available / timeout | e.g., `55P03` in PostgreSQL | Roll back/retry within budget; monitor contention |
| SQL syntax / schema mismatch | e.g., `42xxx` | Fix code/migrations; do not keep retrying |
| Pool timeout | Pool exception | Inspect load/pool and deadlines; never assume request ID wasn't processed |

Never treat this table as an exhaustive lookup for every JDBC driver. Network errors may be wrapped in Spring/Hibernate exceptions or surface on connection close, and not every state is safely retryable. Preserve root causes, `SQLSTATE`, and safe metadata for diagnostics.

### 4.1. Retry Budgets

A practical retry policy bounds:

- Overall end-to-end request deadline.
- Maximum number of retry attempts.
- Exponential backoff with jitter to avoid retry storms.
- Concurrency and connection-pool limits.
- Per-exception + per-operation retry eligibility.
- Counters for first-time attempts, replays, conflicts, and rejections.

Never sleep long durations while holding a transaction, connection, or row lock. Retries should open a fresh transaction/connection after the prior attempt closed or after uncertain outcomes are handled via the idempotency key.

## 5. Designing the Lab Tables

Run these PostgreSQL statements on a **clean lab database**. They are not production migrations and should never be applied directly to live tables.

### 5.1. Inventory

~~~sql
CREATE TABLE inventory (
    sku       TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

INSERT INTO inventory (sku, available)
VALUES ('BOOK-01', 10), ('PEN-02', 3);
~~~

Non-negative stock is enforced by `CHECK` even if an external SQL path writes directly. However, the constraint does not replace concurrency control on deductions; the application still needs conditional updates.

### 5.2. Idempotency Ledger

~~~sql
CREATE TABLE checkout_requests (
    request_id   UUID PRIMARY KEY,
    payload_hash CHAR(64) NOT NULL,
    outcome      TEXT NOT NULL
                 CHECK (outcome IN ('STARTED', 'SUCCEEDED', 'REJECTED')),
    order_id     UUID,
    reject_code  TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at  TIMESTAMPTZ,
    CONSTRAINT checkout_outcome_shape CHECK (
        (outcome = 'STARTED'
            AND order_id IS NULL
            AND reject_code IS NULL
            AND finished_at IS NULL)
        OR
        (outcome = 'SUCCEEDED'
            AND order_id IS NOT NULL
            AND reject_code IS NULL
            AND finished_at IS NOT NULL)
        OR
        (outcome = 'REJECTED'
            AND order_id IS NULL
            AND reject_code IS NOT NULL
            AND finished_at IS NOT NULL)
    )
);
~~~

**Lab states:**

- `STARTED`: newly inserted ledger row inside the transaction, **not yet committed**.
- `SUCCEEDED`: operation completed, with order/outbox created in the same transaction.
- `REJECTED`: deliberate business rejection (e.g., insufficient stock), committed so retries preserve the same outcome.

The application only allows `COMMIT` once `outcome` transitions from `STARTED` to a terminal state. Thus, on the happy path, other transactions **never observe a committed `STARTED` row**. If one ever appears in committed data, treat it as an invariant anomaly requiring alerts and investigation—never assume “in progress, go ahead and deduct stock again.”

### 5.3. Orders and Outbox

~~~sql
CREATE TABLE orders (
    order_id    UUID PRIMARY KEY,
    request_id  UUID NOT NULL UNIQUE
                REFERENCES checkout_requests(request_id),
    customer_id BIGINT NOT NULL CHECK (customer_id > 0),
    sku         TEXT NOT NULL REFERENCES inventory(sku),
    quantity    INTEGER NOT NULL CHECK (quantity > 0),
    state       TEXT NOT NULL DEFAULT 'PENDING_PAYMENT'
                CHECK (state IN ('PENDING_PAYMENT', 'PAID', 'CANCELED')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE outbox_events (
    event_id    UUID PRIMARY KEY,
    request_id  UUID NOT NULL UNIQUE
                REFERENCES checkout_requests(request_id),
    event_type  TEXT NOT NULL,
    payload     JSONB NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ
);
~~~

This models a **single-SKU** checkout emitting one event per request. Production systems add tenant/authorization scopes, locked-in prices, reservations, stock movement ledgers, payment states, audits, and multi-line orders as needed.

Database-level guarantees:

- `request_id` unique in the ledger.
- At most one order per request.
- At most one outbox event per request (under this lab model).
- Foreign keys linking outcomes back to the request.
- Validated domains for states and quantities.

### 5.4. Never Conflate Request IDs with Authentication

An unguessable UUID **is not an authorization credential**. APIs must still authenticate and authorize the customer/tenant. Scope idempotency keys to the authenticated principal/tenant. In this demo, request UUIDs are globally unique; in multi-tenant systems, use `PRIMARY KEY (tenant_id, request_id)` and scope every query by tenant.

If two customers submit the same ID with different payloads, never return the other customer's order as if authorized. Fingerprints catch payload conflicts; **authorization must still be checked separately**.

## 6. Choosing the Transaction Boundary Before Writing Retry Loops

All steps for an order placement request belong in one transaction:

~~~mermaid
flowchart TD
    A["Receive requestId + payload"] --> B["BEGIN transaction"]
    B --> C{"Claim idempotency key via unique INSERT"}
    C -->|"Already exists"| D["Read outcome + compare fingerprint"]
    D --> E["COMMIT / close tx; return stored result"]
    C -->|"New"| F["Conditional stock UPDATE"]
    F --> G{"Enough stock?"}
    G -->|"No"| H["Write REJECTED to ledger"]
    G -->|"Yes"| I["INSERT order + outbox"]
    I --> J["Write SUCCEEDED to ledger"]
    H --> K["COMMIT"]
    J --> K
    K --> L["Return outcome"]
~~~

**Core insight:** claiming the key, deducting stock, inserting the order, writing the outbox, and storing the terminal outcome all belong in **one DB transaction**. Never commit `STARTED` in one transaction and run business logic in another without an explicit lease and recovery protocol.

If the transaction rolls back, the new ledger entry rolls back too. If commit succeeds, both the ledger and business effects appear together. This is the foundation enabling safe retries when a client misses a response.

### 6.1. Why `INSERT ... ON CONFLICT DO NOTHING` Coordinates Same-Key Contention

PostgreSQL:

~~~sql
INSERT INTO checkout_requests (
    request_id, payload_hash, outcome
)
VALUES (?, ?, 'STARTED')
ON CONFLICT (request_id) DO NOTHING;
~~~

The application inspects `executeUpdate()`:

- `1`: no committed row conflicted; this transaction claimed the key and owns processing the new intent.
- `0`: a row with the same request ID already exists/committed from another transaction; **read the ledger and compare fingerprints**.

If two transactions insert the same request ID simultaneously, the unique constraint causes one to **wait** until the other commits or rolls back. If the first commits, the second inserts 0 rows and reads the committed outcome; if the first rolls back, the second inserts 1 row and processes the intent.

Test this behavior on PostgreSQL under your intended isolation level, e.g. `READ COMMITTED`. Under PostgreSQL `READ COMMITTED`, the subsequent `SELECT` obtains a fresh snapshot and sees the committed row once the conflict wait ends. Never assume identical behavior on every DBMS or isolation level.

### 6.2. Never Use `SELECT exists` as the Primary Lock Mechanism

An easy mistake:

~~~text
T1: SELECT request_id -> absent
T2: SELECT request_id -> absent
T1: create order
T2: create order
T1: insert ledger
T2: insert ledger -> unique error, yet other side effects may have committed
~~~

Pre-checks can improve UX, but never replace **unique constraints and atomic claiming**. Especially if steps span separate transactions, side effects may already be emitted before duplicate detection fires.

### 6.3. Deducting Stock Conditionally Inside the DB

~~~sql
UPDATE inventory
SET available = available - ?
WHERE sku = ?
  AND available >= ?;
~~~

Bind quantity twice and SKU once. If affected rows = 1, stock was deducted inside the transaction. If affected rows = 0, the SKU is missing or lacks stock; this simplified lab records `REJECTED/OUT_OF_STOCK` and commits that outcome to the ledger.

Two requests with **different** IDs still contend properly on the inventory condition; per-request-ID idempotency does not replace oversell protection across distinct customers.

### 6.4. Committed Business Rejections vs. Infrastructure Rollbacks

For out-of-stock, a system may want retries with the same key to keep returning `REJECTED` even after restocking. That requires **committing the `REJECTED` outcome**.

For connection errors or DB timeouts, **never write a synthetic `REJECTED` outcome**—you do not know whether the operation committed. Roll back if possible, or treat the outcome as uncertain and retry/reconcile with the same key against a fresh DB connection.

If the product allows “try again once restocked,” the client must submit a **new intent with a new request ID**. Whether to persist rejection outcomes long-term is an explicit API contract decision.

## 7. Implementing the Lab in JDBC: One Idempotent Execution

In this lab, the application uses raw JDBC to keep database transaction boundaries clearly separated from Java calls. Java 17+ example using `record`, `HexFormat`, the PostgreSQL JDBC driver, and a `DataSource`.

### 7.1. Payload Fingerprints Must Be Deterministic

Checking `requestId` alone is not enough. A client might accidentally reuse a key while altering `sku`, `quantity`, or `customerId`. Returning the stored outcome without checking the payload would mislead callers or risk abuse.

Compute fingerprints from **all semantically significant fields** using deterministic encoding. Never use `Object.toString()`, unstable JSON key orders, or delimiter-concatenated strings prone to ambiguity.

In the lab:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class CheckoutFingerprint {
    private CheckoutFingerprint() {}

    public static String of(long customerId, String sku, int quantity) {
        byte[] skuBytes = sku.getBytes(StandardCharsets.UTF_8);
        ByteBuffer encoded = ByteBuffer.allocate(
            Long.BYTES + Integer.BYTES + skuBytes.length + Integer.BYTES
        );
        encoded.putLong(customerId);
        encoded.putInt(skuBytes.length);
        encoded.put(skuBytes);
        encoded.putInt(quantity);

        try {
            MessageDigest sha256 = MessageDigest.getInstance("SHA-256");
            sha256.update("checkout:v1:".getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(
                sha256.digest(encoded.array())
            );
        } catch (NoSuchAlgorithmException error) {
            throw new IllegalStateException(
                "JVM does not provide SHA-256", error
            );
        }
    }
}
~~~

This helper preconditions `sku != null` and valid quantities checked during request validation. In multi-tenant systems, include the principal/tenant, currency, locked-in prices, and other business-significant fields per published rules.

**Hashes are neither authorization nor anonymization.** A deterministic fingerprint detects mismatched payloads, yet never grants anyone holding a request ID permission to read an order; enforce authorization separately. When input fields have small value domains, hashes can be dictionary-probed; never treat hashes or payloads as non-sensitive in logs.

### 7.2. Service API and Fault-Injection Seam

We define `CommitAction` strictly to **inject simulated behavior** at commit time in unit/integration tests. Production passes `Connection::commit`.

~~~java
import java.sql.Connection;
import java.sql.SQLException;

@FunctionalInterface
public interface CommitAction {
    void commit(Connection connection) throws SQLException;
}
~~~

In real Java source, this interface can be top-level or nested inside the service. A test implementation **actually commits and then throws an exception** to simulate server commit succeeding while the ACK is lost.

This does not emulate low-level TCP or driver socket internals; it tests the **business-level recovery path** under ambiguous commits. Testing actual driver/pool behavior on dropped sockets requires a network proxy or dedicated fault harness.

### 7.3. Transactional Service Execution

Complete lab-level structure; SQL helpers follow in the next subsection:

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class CheckoutJdbcService {
    public record Request(
        UUID requestId, long customerId, String sku, int quantity
    ) {}

    public record Outcome(
        String status, UUID orderId, String rejectCode
    ) {}

    @FunctionalInterface
    public interface CommitAction {
        void commit(Connection connection) throws SQLException;
    }

    private final DataSource source;
    private final CommitAction commitAction;

    public CheckoutJdbcService(DataSource source) {
        this(source, Connection::commit);
    }

    public CheckoutJdbcService(
        DataSource source,
        CommitAction commitAction
    ) {
        this.source = source;
        this.commitAction = commitAction;
    }

    public Outcome place(Request req) throws SQLException {
        validate(req);
        String hash = CheckoutFingerprint.of(
            req.customerId(), req.sku(), req.quantity()
        );

        try (Connection connection = source.getConnection()) {
            // Lab relies on READ COMMITTED snapshots on the claim path.
            if (connection.getTransactionIsolation()
                    != Connection.TRANSACTION_READ_COMMITTED) {
                throw new SQLException(
                    "This lab requires READ COMMITTED"
                );
            }

            connection.setAutoCommit(false);
            try {
                Outcome result;
                int claimed = claim(connection, req.requestId(), hash);

                if (claimed == 0) {
                    result = readPrevious(
                        connection, req.requestId(), hash
                    );
                } else if (claimed == 1) {
                    int changed = decrementStock(
                        connection, req.sku(), req.quantity()
                    );

                    if (changed == 0) {
                        finishRejected(connection, req.requestId());
                        result = new Outcome(
                            "REJECTED", null, "OUT_OF_STOCK"
                        );
                    } else if (changed == 1) {
                        UUID orderId = req.requestId();
                        createOrder(connection, req, orderId);
                        createOutbox(connection, req, orderId);
                        finishSucceeded(
                            connection, req.requestId(), orderId
                        );
                        result = new Outcome(
                            "SUCCEEDED", orderId, null
                        );
                    } else {
                        throw new SQLException(
                            "Inventory UPDATE affected " + changed + " rows"
                        );
                    }
                } else {
                    throw new SQLException(
                        "Unexpected idempotency claim count: " + claimed
                    );
                }

                // May commit successfully and then lose the response.
                commitAction.commit(connection);
                return result;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                // Rolling back after a COMMIT error does not prove
                // the prior COMMIT failed to complete.
                throw failure;
            }
        }
        // try-with-resources closes/returns connection to pool.
        // DataSource/pool must properly reset connection state.
    }

    private static void validate(Request req) {
        if (req == null
                || req.requestId() == null
                || req.customerId() <= 0
                || req.sku() == null
                || req.sku().isBlank()
                || req.sku().length() > 128
                || req.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Invalid checkout request"
            );
        }
    }

    // claim/readPrevious/decrementStock/createOrder/
    // createOutbox/finishRejected/finishSucceeded below
    // belong inside this same class when implemented.
}
~~~

**Important details:**

- In JDBC, `setAutoCommit(false)` starts explicit transaction mode as statements execute; no separate SQL `BEGIN` string is needed when the driver manages transactions as shown.
- Every helper receives the **same `Connection`**. Never open a fresh connection inside a repository helper, or atomicity breaks.
- The code asserts `READ COMMITTED` so post-conflict ledger reads behave as expected. In real systems, configure isolation on the `DataSource`/transaction manager and verify against your actual DBMS.
- On error, calling `rollback()` cleans up uncommitted transactions, yet **never treat rollback execution as proof that a prior `COMMIT` did not succeed**.
- Even if closing/returning a connection throws after commit succeeded, retries with the same key remain safe.
- Retries never reuse a failed `EntityManager`/session inside a broken transaction.
- `CommitAction` is strictly a test seam; production services should never expose a “drop ACK” endpoint.

### 7.4. Helpers for Claiming and Reading Stored Outcomes

These methods belong inside `CheckoutJdbcService`.

~~~java
private static int claim(
        Connection c, UUID requestId, String hash
) throws SQLException {
    try (PreparedStatement ps = c.prepareStatement(
        """
        INSERT INTO checkout_requests (
            request_id, payload_hash, outcome
        )
        VALUES (?, ?, 'STARTED')
        ON CONFLICT (request_id) DO NOTHING
        """)) {
        ps.setObject(1, requestId);
        ps.setString(2, hash);
        return ps.executeUpdate();
    }
}

private static Outcome readPrevious(
        Connection c, UUID requestId, String expectedHash
) throws SQLException {
    try (PreparedStatement ps = c.prepareStatement(
        """
        SELECT payload_hash, outcome, order_id, reject_code
        FROM checkout_requests
        WHERE request_id = ?
        """)) {
        ps.setObject(1, requestId);
        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                // Possible under improper snapshot/isolation settings
                // or unexpected DB/driver anomalies.
                throw new SQLException(
                    "Conflict observed without visible ledger row"
                );
            }
            String storedHash = rs.getString("payload_hash");
            if (!expectedHash.equals(storedHash)) {
                throw new IllegalArgumentException(
                    "IDEMPOTENCY_KEY_PAYLOAD_CONFLICT"
                );
            }

            String status = rs.getString("outcome");
            UUID orderId =
                (UUID) rs.getObject("order_id");
            String reason = rs.getString("reject_code");

            if (!status.equals("SUCCEEDED")
                    && !status.equals("REJECTED")) {
                throw new IllegalStateException(
                    "Committed non-terminal checkout request"
                );
            }
            return new Outcome(status, orderId, reason);
        }
    }
}
~~~

In a complete Java file, import `java.sql.PreparedStatement` and `java.sql.ResultSet` alongside the other types.

When `readPrevious` throws `IDEMPOTENCY_KEY_PAYLOAD_CONFLICT`, callers should map it to HTTP `409 Conflict` or the contract's error code without inventing a new request. Observing a committed `STARTED` row signals an invariant violation: stop and investigate rather than deducting stock as if new.

In PostgreSQL, a unique conflict can block the insert waiting on a concurrent transaction. If `lock_timeout` or a deadline fires before completion, the service **lacks a reliable outcome**; roll back/close the current transaction and retry with the same key within budget.

### 7.5. Helpers for Deducting Stock and Recording Orders

~~~java
private static int decrementStock(
        Connection c, String sku, int quantity
) throws SQLException {
    try (PreparedStatement ps = c.prepareStatement(
        """
        UPDATE inventory
        SET available = available - ?
        WHERE sku = ?
          AND available >= ?
        """)) {
        ps.setInt(1, quantity);
        ps.setString(2, sku);
        ps.setInt(3, quantity);
        return ps.executeUpdate();
    }
}

private static void createOrder(
        Connection c, Request req, UUID orderId
) throws SQLException {
    try (PreparedStatement ps = c.prepareStatement(
        """
        INSERT INTO orders (
            order_id, request_id, customer_id,
            sku, quantity, state
        ) VALUES (?, ?, ?, ?, ?, 'PENDING_PAYMENT')
        """)) {
        ps.setObject(1, orderId);
        ps.setObject(2, req.requestId());
        ps.setLong(3, req.customerId());
        ps.setString(4, req.sku());
        ps.setInt(5, req.quantity());
        requireOne(ps.executeUpdate(), "create order");
    }
}

private static void createOutbox(
        Connection c, Request req, UUID orderId
) throws SQLException {
    try (PreparedStatement ps = c.prepareStatement(
        """
        INSERT INTO outbox_events (
            event_id, request_id, event_type, payload
        )
        VALUES (
            ?, ?, 'OrderPlaced',
            jsonb_build_object(
                'orderId', CAST(? AS TEXT),
                'sku', CAST(? AS TEXT),
                'quantity', CAST(? AS INTEGER)
            )
        )
        """)) {
        // Lab: one unique event per checkout request.
        ps.setObject(1, req.requestId());
        ps.setObject(2, req.requestId());
        ps.setString(3, orderId.toString());
        ps.setString(4, req.sku());
        ps.setInt(5, req.quantity());
        requireOne(ps.executeUpdate(), "create outbox event");
    }
}

private static void requireOne(
        int affected, String action
) throws SQLException {
    if (affected != 1) {
        throw new SQLException(
            action + " affected " + affected + " rows"
        );
    }
}
~~~

Outbox payloads deliberately **omit emails, payment tokens, and personal data**. If business events require sensitive fields, add dedicated field-level security and retention policies. A committed outbox row does not guarantee delivery; relays must still handle at-least-once publishing and deduplication.

### 7.6. Helpers for Finalizing Outcomes

~~~java
private static void finishSucceeded(
        Connection c, UUID requestId, UUID orderId
) throws SQLException {
    try (PreparedStatement ps = c.prepareStatement(
        """
        UPDATE checkout_requests
        SET outcome = 'SUCCEEDED',
            order_id = ?,
            finished_at = CURRENT_TIMESTAMP
        WHERE request_id = ?
          AND outcome = 'STARTED'
        """)) {
        ps.setObject(1, orderId);
        ps.setObject(2, requestId);
        requireOne(ps.executeUpdate(), "finish success");
    }
}

private static void finishRejected(
        Connection c, UUID requestId
) throws SQLException {
    try (PreparedStatement ps = c.prepareStatement(
        """
        UPDATE checkout_requests
        SET outcome = 'REJECTED',
            reject_code = 'OUT_OF_STOCK',
            finished_at = CURRENT_TIMESTAMP
        WHERE request_id = ?
          AND outcome = 'STARTED'
        """)) {
        ps.setObject(1, requestId);
        requireOne(ps.executeUpdate(), "finish rejection");
    }
}
~~~

When `finishSucceeded`/`finishRejected` sees an unexpected row count, the service throws and rolls back the running transaction. Never commit while the ledger row remains non-terminal.

### 7.7. Real Workflow When a Connection Drops

Call example:

~~~java
CheckoutJdbcService store = new CheckoutJdbcService(dataSource);

CheckoutJdbcService.Request request =
    new CheckoutJdbcService.Request(
        UUID.fromString(
            "c6a7b947-68d1-4824-98b9-50b13b296951"
        ),
        42L,
        "BOOK-01",
        2
    );

CheckoutJdbcService.Outcome result = store.place(request);
~~~

If `store.place` throws a connection error at commit or an unknown point, never call `UUID.randomUUID()` on retry. Keep `request.requestId()` and payload fields unchanged on the next attempt. The retry uses the unique ledger and DB state to determine whether the work already happened.

## 8. Counter-Examples: Non-Idempotent Retry Designs

### 8.1. Generating a New Order ID on Every Retry

~~~java
public UUID wrongPlaceOrder(String sku, int quantity) {
    UUID orderId = UUID.randomUUID();

    // Assume UPDATE and INSERT below execute against the DB.
    inventoryDao.decrement(sku, quantity);
    orderDao.insert(orderId, sku, quantity);

    return orderId;
}
~~~

If the first attempt commits while the response is lost, the second attempt generates a different `orderId` and can deduct stock twice.

An outer retry loop:

~~~java
for (int attempt = 0; attempt < 3; attempt++) {
    try {
        return wrongPlaceOrder(sku, quantity);
    } catch (SQLException timeout) {
        // Wrong: generates a new order ID on the next iteration.
    }
}
~~~

Aside from being pseudocode (not compiling verbatim due to exception declarations), the fundamental flaw is that **every attempt becomes a brand-new business intent**. Adding backoff alone never fixes that.

### 8.2. Writing the Ledger in a Separate Transaction

~~~text
TX1: INSERT checkout_requests(R1, STARTED); COMMIT
TX2: deduct stock + create order; process crashes before COMMIT
Retry R1: sees STARTED, doesn't know whether to redo or what to return
~~~

This design is not inherently wrong in all architectures; a committed `PROCESSING` row can form a valid **job lease/workflow**. Yet doing so requires owner/lease expirations, fencing tokens, a recovery state machine, and side-effect reconciliation. For this simple transactional checkout lab, placing the ledger and effects inside one transaction avoids that complexity.

### 8.3. Unique Orders Only, Forgetting Stock Deduction

If `orders.request_id` is unique while Java deducts stock in an earlier transaction before inserting the order, a retry can deduct stock a second time before hitting the unique violation on `INSERT`. Unique constraints protect only operations residing inside the **properly ordered single transaction**.

Similarly, writing to an outbox on a separate auto-commit connection can emit events for rolled-back orders or lose events for committed orders. “A unique constraint on one table” never replaces an atomic boundary.

## 9. Do Not Treat All Retries Alike

### 9.1. Retrying Inside the Same Transaction Is Wrong

Once a PostgreSQL transaction hits a statement error, it enters an aborted state; subsequent SQL fails until rolled back (or properly rolled back to a savepoint). Never do:

~~~text
BEGIN
  statement timeout / deadlock
  catch exception
  continue UPDATE/INSERT in the same failed transaction
  COMMIT as if nothing happened
~~~

After a deadlock or serialization failure, the DB has aborted one transaction. You must open a **fresh transaction** to re-run the entire business operation when permitted.

### 9.2. Retry by `SQLSTATE` Without Treating `SQLSTATE` as the Whole Answer

A conceptual policy:

~~~text
40001 / 40P01:
  roll back, retry fresh transaction (idempotent), with backoff.

08xxx / connection lost around commit:
  uncertain outcome, retry with same requestId
  on a new connection or reconcile against ledger.

23505:
  inspect which unique constraint failed—valid idempotency replay
  or invalid data conflict; never retry blindly.

57014 / statement canceled:
  check which statement canceled and transaction state;
  roll back and retry only within deadline/budget.

Schema/validation errors:
  report failure or fix data; never retry endlessly.
~~~

An exception may carry nested causes via `getCause()` and `getNextException()`. Never classify by substring-matching `"timeout"` in driver error messages; messages are weak signals that vary by locale and driver version.

### 9.3. Never Stack Unbounded Retries Across HTTP and DB Layers

If an API gateway, HTTP client, and repository layer each retry 3 times, attempts multiply—up to 27 attempts under failure conditions.

Assign clear retry ownership:

- Clients retry with the same `requestId` within the user's deadline.
- Servers retry selected transaction errors within a narrow budget.
- Gateways respect budgets and never alter payloads or idempotency keys.
- All layers track attempt counts and prevent retry storms.
- Terminal `REJECTED` outcomes stay stable rather than flipping to success on same-key retries.

### 9.4. Jittered Backoff

A numerical example **illustrating** backoff—not a universal production prescription:

~~~text
Attempt 1: immediate
Attempt 2: after ~100-250 ms
Attempt 3: after ~200-500 ms
Attempt 4: after ~400-1000 ms
Stop when max attempts or deadline is exceeded.
~~~

Jitter spreads out clients hitting a shared failure simultaneously. Yet adding delays never makes non-idempotent writes safe. **Idempotency is the prerequisite; backoff is load control.**

## 10. Mandatory Test Matrix: Verifying Data After Timeouts

Suppose the lab DB was just reset with `BOOK-01 = 10`. Run each scenario independently so prior test state never leaks into later tests.

| Test | First Attempt | Subsequent Attempt | Expected Result |
|---|---|---|---|
| T1 – normal | R1 orders 2, commits | None | Stock 8, 1 order, 1 event, ledger `SUCCEEDED` |
| T2 – replay | R1 orders 2, commits | R1 orders 2 | Stock stays 8, no extra rows |
| T3 – payload conflict | R1 orders 2 | R1 orders 3 | Conflict, no new side effects |
| T4 – out of stock | R2 orders 99 | R2 orders 99 | Stable `REJECTED`, stock 10 |
| T5 – pre-COMMIT failure | R3 orders 2 then rolls back | R3 orders 2 | First leaves no rows; second succeeds once |
| T6 – lost ACK after COMMIT | R4 commits, caller gets exception | R4 orders 2 | Returns stored `SUCCEEDED`, no extra stock deduction |
| T7 – concurrent same key | Two threads send R5 | Run in parallel | One effect, shared outcome |
| T8 – two different keys | R6 and R7 both order 4, stock is 5 | Run in parallel | One succeeds, one rejected, stock 1 |
| T9 – SQL statement timeout | Server cancels statement | Fresh transaction if allowed | Never continue inside failed transaction |
| T10 – lock timeout | Session B waits on Session A's lock | Retry budget | Never hang locks or pool infinitely |

**Proper evidence:** inspect DB state from a **new connection**, rather than only checking an exception was thrown or a mock was called once. For multi-key tests, verify stock, ledger, order count, and outbox invariants together.

### 10.1. Reconciliation Queries

~~~sql
SELECT sku, available
FROM inventory WHERE sku = 'BOOK-01';

SELECT request_id, outcome, order_id, reject_code
FROM checkout_requests
WHERE request_id = 'c6a7b947-68d1-4824-98b9-50b13b296951';

SELECT COUNT(*) AS orders_for_request
FROM orders
WHERE request_id = 'c6a7b947-68d1-4824-98b9-50b13b296951';

SELECT COUNT(*) AS events_for_request
FROM outbox_events
WHERE request_id = 'c6a7b947-68d1-4824-98b9-50b13b296951';
~~~

After placing an order of 2 from stock 10 and retrying with the same key: `available=8`, ledger `SUCCEEDED`, order count and event count both 1. For thorough verification, also check `orders.quantity=2` and outbox payload contents matching the stored `order_id`.

### 10.2. Preparing a Clean Test Database

In a resettable lab database:

~~~sql
TRUNCATE TABLE outbox_events, orders, checkout_requests;

UPDATE inventory
SET available = 10
WHERE sku = 'BOOK-01';
~~~

Never put reset statements in production code or run with accounts authorized on live tables. In CI, give each test an isolated container, database, or schema; when sharing a test DB, serialize runs and clean up explicitly.

## 11. Fault Injection A: Failure Before `COMMIT`

### 11.1. Injecting Failure at the Commit Seam

Using `CommitAction` from section 7, throw an exception **before** calling `Connection.commit()`:

~~~java
CheckoutJdbcService.CommitAction failBeforeCommit =
    connection -> {
        throw new java.sql.SQLTransientConnectionException(
            "LAB: failed before COMMIT",
            "08006"
        );
    };

CheckoutJdbcService service =
    new CheckoutJdbcService(dataSource, failBeforeCommit);
~~~

Because the transaction never committed, the service catches the error and rolls back. With a healthy PostgreSQL connection in the lab, rollback completes.

Verify from a **different** connection after the failure:

- No ledger row for `R3`.
- No order row for `R3`.
- No outbox event for `R3`.
- Inventory remains 10.

Then call the normal service with **the same `R3`**. Expect exactly one order, one event, and stock down to 8. This verifies that **uncommitted ledger rows also roll back** instead of leaving fake “already processed” entries.

### 11.2. PostgreSQL `statement_timeout`

To observe a real DB timeout:

~~~sql
BEGIN;
SET LOCAL statement_timeout = '150ms';
SELECT pg_sleep(1);
-- Expect statement canceled due to timeout.
ROLLBACK;
~~~

`SET LOCAL` applies only to the current transaction. After a statement error in PostgreSQL, the transaction normally enters an aborted state requiring rollback. `pg_sleep` simulates a slow **non-mutating** statement—not an ambiguous commit.

Java example:

~~~java
try (Connection c = dataSource.getConnection()) {
    c.setAutoCommit(false);

    try (Statement st = c.createStatement()) {
        st.execute("SET LOCAL statement_timeout = '150ms'");
        st.executeQuery("SELECT pg_sleep(1)");

        throw new AssertionError("Expected statement timeout");
    } catch (SQLException error) {
        if (!"57014".equals(error.getSQLState())) {
            throw error;
        }
        c.rollback();
    }
}
~~~

Supply `java.sql.Connection`, `Statement`, `SQLException`, and `dataSource` in your test harness. Statement timeout proves DB cancellation and the rollback path; **it does not prove** driver/HTTP safety on lost `COMMIT` ACKs.

### 11.3. Two Connections and `lock_timeout`

Open two sessions:

~~~sql
-- Session A:
BEGIN;
UPDATE inventory SET available = available
WHERE sku = 'BOOK-01';
-- Keep transaction open to hold the row lock.

-- Session B:
BEGIN;
SET LOCAL lock_timeout = '200ms';
UPDATE inventory
SET available = available - 1
WHERE sku = 'BOOK-01' AND available >= 1;
-- Expect lock timeout while Session A holds lock.
ROLLBACK;

-- Session A:
ROLLBACK;
~~~

These must run on two separate connections, never sequentially on one connection. When injecting real lock faults in tests, release locks in `finally` and enforce test timeouts so the suite never hangs.

`lock_timeout` and `statement_timeout` are not interchangeable: waiting for a lock differs from total SQL execution limits. In both cases, write retries must go through idempotency keys and fresh transactions per policy.

## 12. Fault Injection B: `COMMIT` Succeeded but Caller Sees Failure

This is the most critical test proving **idempotency under uncertain commit outcomes**.

### 12.1. Simulating the Business Semantics Accurately

~~~java
CheckoutJdbcService.CommitAction commitThenLoseAck =
    connection -> {
        connection.commit();  // Server committed.

        throw new java.sql.SQLTransientConnectionException(
            "LAB: COMMIT succeeded but ACK was lost",
            "08006"
        );
    };

CheckoutJdbcService firstAttempt =
    new CheckoutJdbcService(dataSource, commitThenLoseAck);
~~~

In the lab, `Connection.commit()` genuinely succeeds before throwing. The service enters catch/rollback cleanup, yet **that rollback cannot erase the already-committed transaction**.

This is *application-level fault injection*: it does not simulate byte-level TCP packets or driver socket behavior. For real network testing you can use a fault proxy like Toxiproxy, though socket cuts rarely guarantee hitting the exact instant after DB commit; hence the post-commit seam gives **deterministic reproducibility** for this key business branch.

### 12.2. Execution Schedule and Expected DB State

~~~text
Attempt 1, requestId=R4:
  BEGIN
  claim R4
  inventory 10 -> 8
  INSERT order(R4)
  INSERT outbox(R4)
  ledger R4 -> SUCCEEDED
  COMMIT genuinely succeeds
  Inject SQLException before returning response

Caller sees failure, does not know true outcome.

Attempt 2, same requestId=R4 and payload:
  BEGIN
  INSERT ledger ON CONFLICT DO NOTHING -> 0
  SELECT existing R4 -> SUCCEEDED
  Compare fingerprint -> matches
  COMMIT read-only/replay transaction
  Return orderId=R4

Final state:
  inventory=8
  checkout_requests R4 = SUCCEEDED
  COUNT(orders WHERE request_id=R4)=1
  COUNT(outbox WHERE request_id=R4)=1
~~~

If the retry generated a fresh `UUID.randomUUID()` instead of keeping `R4`, the test would catch double stock deduction and duplicate orders. If the ledger committed in a separate transaction, tests would expose mismatched or missing outcomes.

### 12.3. JUnit Test Seam Simulating Lost ACK

Assumes `dataSource` targets test PostgreSQL with section 5's schema/seed and a DB verification helper:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.sql.SQLTransientConnectionException;
import java.util.UUID;
import org.junit.jupiter.api.Test;

@Test
void retryAfterLostCommitAckWritesOnlyOnce()
        throws Exception {
    UUID id = UUID.randomUUID();
    var request = new CheckoutJdbcService.Request(
        id, 42L, "BOOK-01", 2
    );

    var first = new CheckoutJdbcService(
        dataSource,
        c -> {
            c.commit();
            throw new SQLTransientConnectionException(
                "Simulated lost ACK", "08006"
            );
        }
    );

    assertThrows(
        SQLTransientConnectionException.class,
        () -> first.place(request)
    );

    // Caller has no certainty about the first COMMIT.
    var replay = new CheckoutJdbcService(dataSource);
    var result = replay.place(request);

    assertEquals("SUCCEEDED", result.status());
    assertEquals(id, result.orderId());
    assertNull(result.rejectCode());

    // assertDbState implemented by test harness using JDBC
    // reading from a separate connection, never an entity cache.
    assertDbState(dataSource, "BOOK-01", 8, id, 1, 1);
}
~~~

This is an **illustrative JUnit method** requiring `@BeforeEach`, `dataSource`, and `assertDbState` in your project. Crucially, the test **does not inspect the DB between the two calls** to decide whether to retry; the system must remain safe even when the caller cannot tell what happened.

### 12.4. Helper to Count Rows by Request ID

~~~java
private static long countByRequest(
        Connection c, String table, UUID id
) throws SQLException {
    String sql = switch (table) {
        case "checkout_requests" ->
            "SELECT COUNT(*) FROM checkout_requests WHERE request_id = ?";
        case "orders" ->
            "SELECT COUNT(*) FROM orders WHERE request_id = ?";
        case "outbox_events" ->
            "SELECT COUNT(*) FROM outbox_events WHERE request_id = ?";
        default ->
            throw new IllegalArgumentException("Unknown test table");
    };

    try (PreparedStatement ps = c.prepareStatement(sql)) {
        ps.setObject(1, id);
        try (ResultSet rows = ps.executeQuery()) {
            rows.next();
            return rows.getLong(1);
        }
    }
}
~~~

`table` comes strictly from a test allowlist, never arbitrary user input. Import `Connection`, `PreparedStatement`, `ResultSet`, and `SQLException` when assembling the test class.

Do not check only row counts: on critical tests, also verify amounts/quantities/states, fingerprints, remaining stock, and outbox payloads so wrong values with matching row counts never slip through.

## 13. Two Requests Contending on the Same Key or Same Inventory

### 13.1. Same Key, Two Threads

A realistic case: a client retries while the first request is still running, or two HTTP requests hit different nodes. A JVM-local `synchronized` block cannot coordinate across nodes.

Expected PostgreSQL schedule:

~~~text
T1: BEGIN; INSERT ledger R5 -> 1
T2: BEGIN; INSERT ledger R5 -> blocks on unique conflict
T1: UPDATE inventory, INSERT order/outbox, SUCCEEDED, COMMIT
T2: INSERT ... DO NOTHING -> 0
T2: SELECT ledger R5 -> SUCCEEDED
T2: COMMIT; returns T1's outcome
~~~

If `T1` rolls back, `T2` can claim and process `R5` instead. If `T2` hits lock timeout before `T1` finishes, retry with `R5` within budget. **Never generate a different request ID** merely to avoid waiting on the unique key.

A JUnit test using a barrier:

~~~java
@Test
void concurrentSameKeyDoesNotDoubleApply() throws Exception {
    UUID id = UUID.randomUUID();
    var request = new CheckoutJdbcService.Request(
        id, 42L, "BOOK-01", 2
    );
    var service = new CheckoutJdbcService(dataSource);

    var workers = Executors.newFixedThreadPool(2);
    var start = new CountDownLatch(1);

    Callable<CheckoutJdbcService.Outcome> call = () -> {
        start.await();
        return service.place(request);
    };

    try {
        Future<CheckoutJdbcService.Outcome> first =
            workers.submit(call);
        Future<CheckoutJdbcService.Outcome> second =
            workers.submit(call);

        start.countDown();

        var a = first.get(15, TimeUnit.SECONDS);
        var b = second.get(15, TimeUnit.SECONDS);

        assertEquals("SUCCEEDED", a.status());
        assertEquals(a, b);
        assertDbState(dataSource, "BOOK-01", 8, id, 1, 1);
    } finally {
        workers.shutdownNow();
    }
}
~~~

Import `java.util.UUID` and `java.util.concurrent.*`; run against a clean database with at least two independent connections. `CountDownLatch` starts workers closely together without forcing statement-level interleaving; add test-only barriers after claim or row lock to force exact schedules.

### 13.2. Different Keys Still Require Stock Conditionals

Suppose inventory has 5 units, and two **distinct intents** `R6` and `R7` concurrently try to buy 4:

~~~text
R6: requestId=R6, qty=4
R7: requestId=R7, qty=4
~~~

Both requests are valid with distinct idempotency keys. A naive `SELECT available` followed by `SET available = old - qty` causes lost updates and overselling. With:

~~~sql
UPDATE inventory
SET available = available - 4
WHERE sku = 'BOOK-01'
  AND available >= 4;
~~~

and proper transactions, the expected lab result is **one `SUCCEEDED`, one `REJECTED`**, stock 1. That is **concurrency control across distinct intents**, which unique ledger keys alone cannot provide.

### 13.3. What If a Rejected Request Is Followed by Restocking?

`R8` is rejected because only 1 unit remained when asking for 4. Later, new stock arrives. If `R8` retries, this lab design returns the **stored `REJECTED`**, rather than flipping the outcome to `SUCCEEDED`.

If the customer wants to try purchasing again after restock, that is a **new intent with a new request ID**. Document this policy in the API contract, since some systems choose not to cache transient failures—which then requires careful design to avoid duplicate side effects.

## 14. Safe Java and PostgreSQL Test Setup

### 14.1. Testcontainers

Use Java 17+, JUnit Jupiter, Testcontainers PostgreSQL, the PostgreSQL JDBC driver, and the service classes above. Example test DB creation:

~~~java
import org.postgresql.ds.PGSimpleDataSource;
import org.testcontainers.containers.PostgreSQLContainer;

PostgreSQLContainer<?> pg =
    new PostgreSQLContainer<>("postgres:16-alpine");
pg.start();

PGSimpleDataSource source = new PGSimpleDataSource();
source.setURL(pg.getJdbcUrl());
source.setUser(pg.getUsername());
source.setPassword(pg.getPassword());

// Create section 5 schema inside the fresh container.
// Stop the container after suite/test finishes.
~~~

`postgres:16-alpine` is illustrative for the lab and may not match your production version. Configure dependencies and container runtimes in your project. This lesson does not instruct running Gradle/Maven automatically or touching external infrastructure outside scope.

### 14.2. Tests Must Not Be Wrapped in Uncommitted Transactions

Some Spring tests place `@Transactional` on the test method and roll back at test end. When the service joins that outer test transaction, the test **never observes a real `COMMIT`**, hiding ambiguous-commit bugs.

In this JDBC lab, each `place()` acquires and commits its own connection, while assertions query from a separate connection. In real Spring JPA tests, choose transaction scopes that do not mask the commit boundary under test.

### 14.3. Fault Proxies and Real Network Failures

The post-`COMMIT` seam verifies business idempotency. A test network can additionally use Toxiproxy or a similar fault proxy to:

- Sever the network before SQL arrives.
- Inject latency or stall responses.
- Drop connections mid-query.
- Force the pool to evict broken connections.
- Validate retry budgets and connection cleanup.

Still, **you cannot guarantee every TCP cut by a proxy lands right after DB commit**. Use deterministic seam tests for exact failure points; network proxy tests verify driver/pool resilience rather than replacing DB-state seam tests.

## 15. PASS Criteria for This Practice

| Criterion | Required Evidence |
|---|---|
| Prevent double-writes | Same key sent 2+ times: stock deducted once, one order, one event |
| Prevent payload conflicts | Same key with different payload: conflict, DB unchanged |
| Stable `REJECTED` | Same-key retry returns same rejection, never “suddenly succeeds” |
| Pre-commit rollback | No ledger/order/outbox rows left, stock unchanged |
| Lost `COMMIT` ACK | Caller sees exception; replay returns stored outcome accurately |
| Same-key concurrency | One business effect; both callers receive identical outcome |
| Different-key concurrency | No overselling, `available >= 0` |
| Statement/lock timeout | Failed transaction rolls back/closes cleanly without leaving hanging locks |
| Connection cleanup | Active/pending pool connections return to baseline |
| Outbox | Event written with order; relay handles duplicates via event ID |
| Test isolation | Dedicated reset/schema, independent of test execution order |
| No data leaks | Synthetic data only; no secrets/PII in logs |

**Never mark the ACK-loss test PASS if you only mocked `repository.save()` to throw.** You must prove the branch where *the database actually committed, the caller lost confirmation, and retrying still produces exactly one business effect*.

## 16. HTTP Contract for Retryable Requests

Database idempotency works only when API callers **generate, retain, and resend the same request ID**. Publish the contract clearly so clients do not turn retries into duplicate orders.

### 16.1. Illustrative API

~~~http
POST /api/checkouts
Idempotency-Key: c6a7b947-68d1-4824-98b9-50b13b296951
Content-Type: application/json

{
  "customerId": 42,
  "sku": "BOOK-01",
  "quantity": 2
}
~~~

**Illustrative** status codes:

| Situation | Possible Response |
|---|---|
| New request succeeds | `201 Created` with order ID and outcome |
| Replay with same key/payload that succeeded | `200 OK` or equivalent stored response |
| New request rejected due to low stock | `409 Conflict` or appropriate domain code with stable outcome |
| Replay of rejected request | Same stored rejection outcome |
| Same key with different payload | `409 Conflict`, no order created |
| Uncertain outcome due to timeout | `503` or `202` instructing retry/poll with **same key**, per API design |
| Structurally invalid request | `400`/`422` per contract; do not treat as a processed business record by default |

No single HTTP mapping is mandatory across all products; align gateway, client, and service. Crucially, a missing response or `504 Gateway Timeout` **must never cause the client to mint a new key** to “try again.”

### 16.2. Polling Status with Access Control

You can expose:

~~~http
GET /api/checkouts/requests/c6a7b947-68d1-4824-98b9-50b13b296951
Authorization: Bearer ...
~~~

Authenticate and scope this endpoint to the customer/tenant; knowing someone else's UUID must never grant access to their order.

A subtle edge case: while the first transaction **has not committed yet**, the `STARTED` ledger row is invisible to other transactions, so a normal `SELECT` returns “not found” even while work is active. Hence “row not found” **does not prove** the request was never processed or that it is safe to generate a new key. Clients must still retry with **the same key** within contract deadlines.

If you need a `PROCESSING` status visible to polling, you must add a separately committed coordinator row, lease, and recovery protocol—more complex than this lab's single-transaction pattern.

### 16.3. Key Lifetime and Scope

Idempotency keys require a retention policy:

- Retain long enough to cover all valid client/gateway/offline mobile retry windows.
- Never purge ledger rows and let an old request replay and execute a second time.
- If pruning is needed, retain tombstones, unique business references, or long-term outcome records as appropriate.
- Ensure cleanup never orphans ledger entries from orders/events still needing reconciliation.
- Design archiving and tracing around data/retention obligations without storing PII indefinitely.

An application guaranteeing idempotency **only for 24 hours** must state that boundary explicitly; past expiration, resending an old key may act as a new request or be rejected per contract. Never call it eternal exactly-once.

## 17. Bringing the Design to Spring/JPA Without Losing Boundaries

This lab uses JDBC to keep SQL transparent. When moving to Spring Boot/JPA, keep the boundary at the **use case** and ensure all writes share the same DB transaction.

### 17.1. Application Service Preserves the Atomic Boundary

A clean structure:

~~~text
HTTP handler (auth + stable Idempotency-Key)
    |
    v
Retry orchestrator (deadline/attempt budget)
    |
    v
Transactional checkout executor
    |
    +-> Idempotency repository (claim + fingerprint)
    +-> Inventory repository (conditional UPDATE)
    +-> Order repository
    +-> Outbox repository
    |
    v
COMMIT by Spring transaction manager
    |
    v
Return outcome / handle ACK loss
~~~

Never wrap the retry loop itself in `@Transactional`, reusing a failed transaction across attempts. Each attempt needs a **fresh transaction** from the framework—either by calling a transactional bean through its proxy from an outer orchestrator, or by using `TransactionTemplate` per attempt.

### 17.2. Proxies and Exception Rollbacks

A common mistake with Spring proxies:

~~~java
@Service
class RetryAndWriteService {
    public void retry() {
        this.executeOnce();
    }

    @Transactional
    public void executeOnce() {
        // Self-invocation can bypass transaction advice.
    }
}
~~~

Under standard Spring proxies, calling `this.executeOnce()` bypasses the proxy so transaction advice does not run as expected. Separate beans or use `TransactionTemplate` to manage transaction scopes explicitly.

By default in Spring, `RuntimeException`/`Error` trigger rollback while checked exceptions may commit unless configured. Ensure checked exceptions or catch-and-ignore blocks never accidentally commit partial writes. Repositories must share the same `DataSource`/transaction manager; calling `DriverManager.getConnection` manually commits independently.

### 17.3. Failures Happening After the Method Body

A `@Transactional` method can finish its logic and return an outcome, **only for the interceptor to call commit afterward**. If commit throws, the proxy caller receives an error despite the method having computed its result. That is why layers outside the transaction must still support retrying with the same idempotency key.

Never log “HTTP 201 sent” or actually send emails before database commit is confirmed; outbox/event relays should run post-commit with safe redelivery.

### 17.4. JPA Persistence Context After Errors

If a transaction hits a deadlock or serialization failure, never reuse the same `EntityManager` or stale managed entities on retry. Re-read data in a fresh context/transaction; avoid `merge` overwriting concurrent updates. Native SQL and bulk JPQL also bypass `@Version` and cache synchronization; test against real PostgreSQL.

### 17.5. The Unique Constraint Is the Real Synchronization Point

Repository methods like `existsByRequestId` are mere reads and do not stop two concurrent transactions. Use a DB unique key, atomic claim, and concurrency tests. If an ORM makes `INSERT ... ON CONFLICT DO NOTHING` awkward, use JDBC/`JdbcTemplate` for the claim step inside the same Spring-managed transaction.

Do not hesitate to mix JPA and direct SQL when DBMS-specific semantics are needed, provided they share **the same transaction, error policy, and data contract**.

## 18. Outbox, External Duplicates, and the Limits of “Exactly-Once”

### 18.1. Order and Outbox Share the DB Transaction

In this lab, success writes one `orders` row and one `outbox_events` row in the same transaction. On commit, both exist; on rollback, neither exists.

However, an outbox relay can still:

~~~text
Read event E1 -> publish to broker -> broker accepts
Relay disconnects before updating published_at
Relay restarts -> publishes E1 again
~~~

This is **at-least-once delivery**, meaning duplicates can occur. Consumers must use `event_id`/operation IDs paired with a processed-message inbox ledger or version checks so effects apply at most once.

### 18.2. Payment Providers Do Not Join PostgreSQL Transactions

Never write:

~~~java
@Transactional
public void checkout(...) {
    orderRepository.save(order);
    paymentGateway.charge(card, amount);
    outboxRepository.save(event);
}
~~~

expecting a DB rollback to refund a succeeded charge. Payment gateways, email, SMS, object storage, and brokers are external systems. A timeout from a payment provider also yields an **uncertain outcome**.

Design explicit state workflows, provider idempotency keys (where supported), status reconciliation, bounded retries, and compensation flows. Outboxes durably record publishing intent; they do not magically create distributed exactly-once transactions.

### 18.3. Do Not Mistake “One DB Event Row” for “One Email Sent”

A unique outbox row prevents duplicate rows in the DB, yet relays/consumers can still fire side effects multiple times. If crashing workers can send two emails, consumer deduplication or domain rules must define the required guarantee. For payment charges, querying provider state before resending matters far more than counting DB event rows.

## 19. Observability and Handling Timeout Incidents

Even an idempotent retry design can overload a system if timeouts spawn excess attempts, hold transactions open too long, or exhaust connection pools.

### 19.1. Recommended Metrics

| Metric | Why Track It |
|---|---|
| `checkout_attempts_total` | Total attempts, split by new vs. replay |
| `checkout_idempotency_replays_total` | Rate of requests served from the ledger |
| `checkout_key_conflicts_total` | Mismatched payloads on same key—bugs or abuse |
| `checkout_unknown_commit_total` | Callers losing confirmation at commit/network |
| `checkout_rejected_total` | Business rejections, broken down cleanly |
| `checkout_retry_attempts_total` | Detects retry storms and budget pressure |
| Transaction duration p95/p99 | Catches slow transactions or long lock holds |
| DB lock waits / deadlocks | Contention on shared SKUs/keys |
| JDBC pool active/pending | Exhausted pools under retries or long transactions |
| Outbox pending / oldest age | Relay falling behind or stuck |
| Business invariant checks | Consistency across orders, ledgers, and outboxes |

Never put `request_id` into metric labels due to high cardinality. Put request IDs in access-controlled traces/logs with retention policies. Log operation type, `SQLSTATE`, and attempt counts, never payment tokens, passwords, or PII.

### 19.2. Useful Log Sequence

~~~text
traceId=T1 requestId=R4 attempt=1 checkout.begin
traceId=T1 requestId=R4 attempt=1 claim=new
traceId=T1 requestId=R4 attempt=1 database.commit.unknown
traceId=T2 requestId=R4 attempt=2 checkout.begin
traceId=T2 requestId=R4 attempt=2 claim=replay
traceId=T2 requestId=R4 attempt=2 checkout.outcome=SUCCEEDED
~~~

This is an example log; **never deduce** that the first commit definitely succeeded purely from `commit.unknown`. Confirm by checking the ledger over a trusted DB connection and verifying business state.

### 19.3. Runbook When Timeout Rates Spike

1. Pinpoint whether timeouts hit the pool, connect, SQL, lock wait, `COMMIT`, or gateway—never lump everything into `database timeout`.
2. Record `SQLSTATE`, vendor code, statement ID, and transaction duration using safe metadata.
3. Bound retries, throttle concurrency, and check DB load before amplifying traffic.
4. For unknown outcomes, **never generate a new request ID**; retry or query the ledger with the same ID per contract.
5. If the ledger shows `SUCCEEDED`, verify order/outbox and return the stored result after authorization.
6. If the ledger shows `REJECTED`, return the stored rejection.
7. If no ledger row is visible, check for blocked/in-flight transactions; retry with the same ID rather than concluding it never ran from a single `SELECT`.
8. If you find a committed `STARTED` row or an order without a terminal ledger row, raise an invariant alert, pause auto-retries for that case, and investigate.
9. If the outbox backs up, fix relay/reconciliation directly rather than re-creating orders just to trigger events.
10. Afterward, run fault-injection regressions and review end-to-end timeout/retry budgets.

### 19.4. Aligning Deadlines End-to-End

Design timeouts from the outside in:

~~~text
Client request deadline
  ├─ connection pool acquisition timeout
  ├─ connect/TLS timeout
  ├─ PostgreSQL statement_timeout
  ├─ lock_timeout
  ├─ JDBC socket/read timeout
  └─ HTTP gateway/server timeout
~~~

If the gateway times out before the service can finish, clients start retrying while the first transaction is still running. Proper idempotency keeps that safe, yet adds contention and cost. Size timeouts deliberately from SLAs, transaction durations, network headroom, and retry behavior—never copy arbitrary numbers across environments.

## 20. Common Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Treating timeouts as rollbacks | Retries double-create orders / double-deduct stock | Treat `COMMIT` outcomes as ambiguous; use a ledger |
| Generating a new UUID on every retry | Every attempt becomes a new intent | Preserve the idempotency key |
| Only running `SELECT exists` before `INSERT` | Race between concurrent transactions | Unique constraint + atomic claim |
| Claiming ledger and committing separately | Crash leaves ledger and effects out of sync | Commit in one transaction, or use lease/recovery protocols |
| Committing `STARTED` without leases | Requests can stay stuck indefinitely | State machine/leases/fencing, or avoid committing `STARTED` |
| Skipping payload fingerprint checks | Reusing keys with different payloads returns wrong results | Canonical fingerprint and conflict error |
| Unique order only, deducting stock in another tx | Stock deducted twice before unique violation | One transaction for all effects |
| Retrying inside an aborted PostgreSQL tx | Subsequent SQL keeps failing | Roll back and start a fresh transaction |
| Retrying every DB error | Load storms and pointless retries on static constraint errors | Classify `SQLSTATE` and enforce deadlines |
| Deleting stored `REJECTED` rows prematurely | Outcome flips after retention expires | Proper retention/tombstones/explicit contract |
| Returning HTTP `201` before `COMMIT` | Client believes order succeeded when DB rolls back | Respond post-commit and support replays |
| Calling payment/email inside DB tx | External side effects do not roll back | Outbox/workflows and idempotent consumers |
| Assuming outbox gives global exactly-once | Relays can redeliver events | Event IDs + consumer dedup/reconciliation |
| Using `pg_sleep` to “simulate lost COMMIT ACK” | Only cancels statement pre-commit | Post-commit fault seam or observed proxy cuts |
| Believing mock repository tests are enough | Misses real commits, locks, and races | PostgreSQL integration tests |
| Wrapping test methods in auto-rollback tx | Hides commit-boundary bugs | Verify real commits from separate connections |
| Logging full sensitive payloads/hashes | Leaks data during debugging | Log safe metadata under tight access control |
| Increasing retries infinitely “for reliability” | Worsens DB/pool saturation | Bounded retries, jitter, backpressure |

## 21. Practice Exercises and Self-Check

### Exercise 1. Distinguishing Timeouts

A JDBC query throws a socket read timeout. What can you conclude about `COMMIT`, and what can you not?

**Hint:** You only know the caller missed the response deadline. The DB may or may not have executed or committed; inspect timing and the ledger.

### Exercise 2. New Key on Retry

A client sends `R1`, gets HTTP `504`, then sends `R2` with the exact same payload. Why is this flawed?

**Hint:** The system cannot tell `R2` is a retry of `R1`; if `R1` committed, double effects occur. Preserve `R1`.

### Exercise 3. Payload Conflict

`R3` orders 2 items, and the client resends `R3` ordering 5. Should the server return the old result without checking?

**Hint:** No. Compare fingerprints within tenant/principal scope; reject reusing a key for a different payload.

### Exercise 4. Unique Keys and Transactions

Why does `checkout_requests.request_id PRIMARY KEY` suffice only when claiming, deducting stock, creating the order, and writing the outbox share one transaction?

**Hint:** Deducting stock or emitting events in another transaction could commit before duplicate detection fires.

### Exercise 5. Pre-`COMMIT` Rollback

In the lab, a fault occurs before commit and rollback succeeds. What state must the new request's ledger and order be in?

**Hint:** Zero committed rows; retrying with the same key claims fresh and executes once.

### Exercise 6. Lost ACK After `COMMIT`

Inject `connection.commit(); throw new SQLException(...)`. The caller sees an error. Why must a retry still succeed per contract?

**Hint:** The first attempt committed; same-key replay reads the terminal outcome without re-deducting stock or re-inserting the order.

### Exercise 7. Out-of-Stock Rejection

`R4` is `REJECTED` due to zero stock. Later, inventory is replenished. Under the lab design, what should retrying `R4` return?

**Hint:** `REJECTED` just like the first attempt. Buying after restock is a new intent requiring a new key.

### Exercise 8. Same-Key Concurrency

Two transactions concurrently try to insert `request_id=R5`. Why isn't a preceding `SELECT exists` enough?

**Hint:** Both transactions can read absent simultaneously; only unique conflicts / atomic inserts coordinate contention.

### Exercise 9. Different-Key Concurrency

Stock is 5, and `R6` and `R7` each buy 4. Do unique request IDs prevent overselling?

**Hint:** No. Conditional `UPDATE`s, locking, or isolation on the shared SKU are required.

### Exercise 10. `statement_timeout`

A `SELECT pg_sleep(1)` is canceled due to `statement_timeout=150ms`. Is that evidence the server committed and lost the ACK?

**Hint:** No. That is pre-commit statement cancellation; the aborted transaction must roll back.

### Exercise 11. Commit Errors and Rollbacks

After `Connection.commit()` succeeded, a catch block calls `rollback()` without throwing. Can you conclude the data rolled back?

**Hint:** No. A completed `COMMIT` is never undone by a subsequent rollback call.

### Exercise 12. Spring Transactions

A service calls `this.executeOnce()` annotated `@Transactional` inside a retry loop in the same bean. What is the risk?

**Hint:** Self-invocation can bypass the proxy, breaking expected transaction boundaries across retries. Separate beans or use `TransactionTemplate`.

### Exercise 13. Data Retention

Why is purging the ledger after 1 hour dangerous when clients can retry up to 24 hours?

**Hint:** Keys vanish; old requests can execute a second time. Align TTL with retry windows or retain tombstones.

### Exercise 14. Outbox

Why doesn't having a single outbox event row guarantee the consumer won't send two emails?

**Hint:** Relays can republish when broker ACKs drop; consumers need deduplication/idempotency.

### Exercise 15. Error Classification

Compare `SQLSTATE` `40P01`, `23505`, and class `08` when handling retries.

**Hint:** Deadlock: roll back and retry transaction; unique: resolve business conflict; connection failure: possibly ambiguous, retry with same idempotency key.

### Exercise 16. Test Evidence

A test asserts `verify(orderRepository, times(1)).save(...)` and concludes timeouts cannot double-create orders. What is missing?

**Hint:** Real commits, DB uniqueness, races, and reading state back from fresh connections; use Testcontainers and fault injection.

## 22. Key Takeaways

- **Write timeouts do not mean rollbacks.** When responses drop, callers cannot tell if transactions committed.
- **Keep one stable idempotency key per intent.** Never mint a new request ID simply due to HTTP or JDBC timeouts.
- **Bind keys to payloads.** Verify fingerprints and tenant/principal scope; mismatched payloads on the same key are conflicts.
- **Unique constraints and transactions are the foundation.** Ledger claims, stock updates, order creation, outbox writes, and terminal outcomes must commit or roll back together.
- **Never commit `STARTED` accidentally.** Supporting independent processing states requires leases, fencing, and recovery protocols.
- **Retries after errors must open fresh transactions.** Classify `SQLSTATE`, bound attempts, apply backoff and deadlines, and never reuse an aborted PostgreSQL session.
- **Rejections may also need persistence.** Same-key replays must return stable outcomes per contract.
- **Simulate each failure point accurately.** `statement_timeout` tests cancellation; post-`commit()` seams test ambiguous ACKs; network proxies test drivers and pools.
- **Test real concurrency and invariants.** Same-key handles duplicates; different-key still needs conditional inventory updates to stop overselling.
- **Never mistake the DB for the whole distributed system.** Outboxes can publish duplicates; payments and emails require separate idempotency and reconciliation.
- **Observe DB state post-commit.** A test passes when stock, ledger, orders, outboxes, and retry outcomes all match—not merely because mocks threw no exceptions.

The essence of this lab is replacing *“Should we retry on timeout?”* with two sharper questions: **“Which business effects might the previous attempt have already applied?”** and **“If we retry the same intent, do the database and connected systems guarantee no unintended extra effects occur?”** When transactions combine idempotency keys, unique constraints, outcome ledgers, and targeted fault injection, Java applications can handle lost responses while keeping data durable and sound.
