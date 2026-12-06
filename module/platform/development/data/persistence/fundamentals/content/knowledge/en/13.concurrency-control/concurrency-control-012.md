# Handling Duplicate Requests with Operation Identifiers and Data Constraints

## 1. Why Can a Business Operation Be Submitted Multiple Times?

In applications with persistent data storage, the exact same order, payment, or profile creation request can reach the server **more than once**, even though the user intended **a single business operation**.

Common causes include:

- A user clicks "Place Order" twice or refreshes the page after submitting a form.
- A client or API gateway automatically retries upon timeout.
- The server executes `COMMIT` in the database but loses the connection before returning the response; the client does not know the transaction succeeded.
- A message is redelivered to a consumer after an error or consumer restart.
- Two application instances concurrently receive duplicate requests.

Suppose the system has only one unit of a product left. A client sends an order for 1 unit and times out. If it resends the command, the system must know whether **this is a retry of the same order** or **genuinely a new order**. Without an identification rule, the operation can double-charge, create two orders, or trigger external effects twice.

This topic belongs to the **Concurrency Control** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. When designing persistence boundaries in Java, combine **operation identifiers**, **unique data constraints**, **atomic transactions**, connection failure handling, and retry rules to protect business invariants.

> The goal is not to stop clients from sending multiple HTTP requests. The goal is that **multiple submissions of the same intent do not produce unintended extra business effects**, even when they arrive concurrently.

## 2. Distinguishing Requests, Business Operations, and Effects

| Concept | Example | Role |
| --- | --- | --- |
| **Request** | One HTTP `POST /orders` call | Can repeat due to network, user, or retries |
| **Business operation** (*logical operation*) | "Create order X for customer A" | Single intent needing a consistent ID across attempts |
| **Idempotency key** | `order-attempt-84c...` | Client-supplied or mutually agreed key identifying **the same operation** |
| **Business key** | `client_order_ref = cart-checkout-739` | Key identifying the business entity/event, usually unique-constrained |
| **Request fingerprint** | SHA-256 of canonicalized input fields | Detects reusing the same key for **different payloads** |
| **Resource ID** | Server-issued UUID `order_id` | Identifies the created order, used in queries/responses |
| **Event ID** | ID of `OrderCreated` event | Used by consumers to recognize redelivered messages |

**Idempotent** means repeating an operation with the same identifier does not alter the business outcome a second time. However, networks or brokers can still deliver messages repeatedly; deduplication must be enforced at **the authoritative writer**.

Do not label every mechanism "exactly once." In practice, we typically pair **at-least-once delivery** with **idempotent processing** to achieve a once-observable business effect within a defined boundary. A transaction in one database does not automatically make external APIs or third-party systems execute exactly once.

### Why Is Comparing Request Payloads Alone Insufficient?

Two independent orders can share the exact same `sku`, quantity, and shipping address. Deduplicating purely by payload hash risks **mistakenly merging two valid intents**. Conversely, a retried operation might arrive with reordered JSON fields, making raw string comparisons differ even when semantics are identical.

The solution is to **explicitly define operation identity**, then use a fingerprint to prevent reusing that identity with incompatible payloads.

## 3. Invariants and the Idempotency Contract

An order-creation API can define the following rules:

1. Within a given `tenant_id` and `idempotency_key`, only **one outcome is accepted** for the operation.
2. If the same key and matching canonical payload arrive again after completion, the API returns **the outcome of the first execution**—including status code and order ID—without deducting stock again.
3. If the same key arrives with a different payload, the API returns a conflict error such as **HTTP 409 Conflict**; it must never silently reassign the key to a new intent.
4. If multiple requests with the same key arrive concurrently, **only one request is allowed to execute the effect**; the others wait/read the outcome or receive a clear retry signal.
5. If an operation fails **before commit**, data must not remain half-applied. A retry can re-execute; if the outcome committed yet the response was lost, the retry must retrieve that outcome.
6. Order and stock invariants must still be protected **independently** of the idempotency key.

Two distinct constraints can express this:

```text
UNIQUE(tenant_id, idempotency_key)   -- one outcome per operation identifier
UNIQUE(tenant_id, client_order_ref) -- one order per business order reference
```

The first constraint blocks re-processing **the same operation key**. The second guards the uniqueness of **the order entity**, even if a client intentionally or accidentally switches idempotency keys between attempts.

**Key scope is part of the contract.** Keys should bind to the authenticated tenant/principal and operation type; if the same key is allowed across multiple endpoints, specify clearly whether endpoints share or isolate namespaces. Never rely on a client-supplied key to authenticate user identity.

## 4. Why Does Checking with `SELECT` Before `INSERT` Still Duplicate?

An error-prone implementation:

```java
if (!requestRepository.existsByIdempotencyKey(key)) {
    orderRepository.insertOrder(order);
    requestRepository.markCompleted(key);
}
```

Two instances can execute along this schedule:

| Time | Instance A | Instance B |
| --- | --- | --- |
| T1 | `SELECT key` → not found | — |
| T2 | — | `SELECT key` → not found |
| T3 | `INSERT order A` | — |
| T4 | — | `INSERT order B` |
| T5 | `COMMIT` | `COMMIT` |

Without a database constraint, **both orders can be created**. Since check and write are two separate actions, "not found" at T1 is no longer guaranteed truth at T4.

This is a **time-of-check to time-of-use (TOCTOU)** bug. `synchronized` or an in-memory map works only within one JVM; it neither coordinates across instances nor survives restarts.

**The right decision point** sits at the data constraint: the database must arbitrate contention when two transactions claim the same key. One transaction may wait, be rejected by the unique constraint, or be directed to the existing outcome.

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: INSERT claim(tenant,key)
    Note over DB: A's claim is uncommitted
    B->>DB: INSERT claim(tenant,key)
    Note over DB: B waits on unique conflict resolution
    A->>DB: Deduct stock + create order + save result
    A->>DB: COMMIT
    DB-->>A: Committed order #O1
    DB-->>B: Key already exists
    B->>DB: SELECT outcome for tenant,key
    DB-->>B: Order #O1 (without deducting stock again)
```

If A rolls back before commit, B can win the claim and execute the request. This guarantees no orphaned claim row remains simply because an earlier attempt aborted, provided the claim and all business changes share **the same transaction**.

## 5. PostgreSQL Schema: Constraints That Both Identify and Guard Business Rules

The example below uses **PostgreSQL**. `ON CONFLICT`, `RETURNING`, and SQLSTATE codes illustrated are PostgreSQL-specific; when using MySQL, SQL Server, or another database, adapt the mechanisms and verify semantics.

```sql
CREATE TABLE inventory (
    tenant_id UUID NOT NULL,
    sku TEXT NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE orders (
    order_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    client_order_ref TEXT NOT NULL,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    UNIQUE (tenant_id, client_order_ref),
    FOREIGN KEY (tenant_id, sku) REFERENCES inventory (tenant_id, sku)
);

CREATE TABLE idempotency_requests (
    tenant_id UUID NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    request_fingerprint CHAR(64) NOT NULL,
    state TEXT NOT NULL DEFAULT 'PROCESSING',
    http_status INTEGER,
    order_id UUID REFERENCES orders(order_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, idempotency_key),
    CHECK (state IN ('PROCESSING', 'CREATED', 'OUT_OF_STOCK')),
    CHECK (
        (state = 'PROCESSING' AND http_status IS NULL AND order_id IS NULL)
        OR
        (state = 'CREATED' AND http_status = 201 AND order_id IS NOT NULL)
        OR
        (state = 'OUT_OF_STOCK' AND http_status = 409 AND order_id IS NULL)
    )
);
```

Each constraint serves a distinct purpose:

- `PRIMARY KEY (tenant_id, idempotency_key)`: limits one row per operation key **within each tenant**.
- `UNIQUE (tenant_id, client_order_ref)`: stops two orders from sharing a business reference even if a client sends **two different idempotency keys**.
- `CHECK (available >= 0)` plus conditional updates: guards stock invariants at write time.
- `FOREIGN KEY`: ensures orders reference an existing product within the tenant.
- `state`, `http_status`, and `order_id`: store the **confirmed outcome** to replay on retries instead of creating another order.

In this design, `PROCESSING` exists only inside an **uncommitted** transaction; code transitions it to `CREATED` or `OUT_OF_STOCK` before committing. If the transaction aborts, the uncommitted claim row rolls back too. A system committing `PROCESSING` in a **separate committed transaction** needs leases, timeouts, takeover, and crash recovery; never apply this lesson's logic directly to that pattern without adding recovery workflows.

### Fingerprint Requirements

Compute the fingerprint from business-meaningful fields: e.g., operation name/API version, `tenant_id`, `client_order_ref`, `sku`, and `quantity`. Standardize text normalization, field order, Unicode, case sensitivity, and numeric formatting. **Do not** hash raw incoming JSON directly if property order or number formatting can vary while remaining equivalent.

Fingerprints **detect incompatible payloads**, not authentication. SHA-256 has negligible theoretical collision risk, yet does not turn a hash into identity proof or replace authorization. For sensitive data, avoid logging raw payloads; log minimal identifiers and metadata.

## 6. Transaction Algorithm: Claim, Execute, Store Result

Processing flow for `POST /orders`:

```mermaid
flowchart TD
    A["Receive request, authenticate tenant, validate payload"] --> B["Compute fingerprint and begin transaction"]
    B --> C["INSERT claim ON CONFLICT DO NOTHING"]
    C --> D{"Claim created?"}
    D -->|No| E["Read record by tenant/key"]
    E --> F{"Fingerprint matches?"}
    F -->|No| G["409: key used for different payload"]
    F -->|Yes| H["Return saved result"]
    D -->|Yes| I["Conditional UPDATE inventory"]
    I --> J{"Stock deducted?"}
    J -->|No| K["Save OUT_OF_STOCK"]
    J -->|Yes| L["INSERT order, with UNIQUE business key"]
    L --> M["Save CREATED and order_id"]
    K --> N["COMMIT"]
    M --> N
    N --> O["Return result"]
```

Writing **the claim**, **stock deduction**, **order creation**, and **stored outcome** must share **one transaction** on the same connection to the authoritative database. If order creation fails, rolling back reverts both stock deduction and claim.

In PostgreSQL under `READ COMMITTED`, claim ownership via:

```sql
INSERT INTO idempotency_requests
    (tenant_id, idempotency_key, request_fingerprint)
VALUES (:tenant_id, :key, :fingerprint)
ON CONFLICT (tenant_id, idempotency_key) DO NOTHING
RETURNING idempotency_key;
```

- One row returned → this transaction owns the claim and may execute the effect.
- No row returned → a row with the same key already exists after PostgreSQL resolved contention; read the outcome in **a new statement**, compare fingerprints, and return the stored result.
- If the competing transaction has not finished, the command may wait. Configure timeouts and retry policies properly.
- If the transaction holding the claim rolls back, another request can succeed in inserting the claim; never infer "key already used" solely from a timeout error.

**Important MVCC detail:** with `INSERT ... ON CONFLICT DO NOTHING` in PostgreSQL `READ COMMITTED`, a unique conflict can involve a row invisible to the statement's initial snapshot. Therefore, the duplicate branch needs a **fresh `SELECT` after the `INSERT` finishes**—never assume "nothing returned by `RETURNING`" means the row is already readable inside the same statement. If using another isolation level or longer multi-statement transactions, verify snapshot rules carefully.

After winning the claim, deduct stock **atomically**:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND available >= :quantity;
```

`executeUpdate()` returning **1** means deduction succeeded; **0** means missing row or insufficient stock. API design should distinguish "SKU not found" from "out of stock" if business contracts require it, yet must **never** create an order when affected rows equal 0.

## 7. Java/JDBC Example: Multiple Requests Returning One Outcome

The code below targets PostgreSQL, Java 17+, and the schema above. It illustrates full **transaction boundaries**. The HTTP controller maps `KeyConflict` to HTTP 409, and `OrderResult` to the stored response. The example omits authentication; `tenantId` must come from the authentication layer, never trusted directly from client-supplied claims.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HexFormat;
import java.util.UUID;
import javax.sql.DataSource;

public final class OrderService {
    private final DataSource dataSource;

    public record Command(
            UUID tenantId,
            String idempotencyKey,
            String clientOrderRef,
            String sku,
            int quantity) {}

    public record OrderResult(int httpStatus, String state, UUID orderId) {}

    public static final class KeyConflict extends RuntimeException {
        public KeyConflict() {
            super("Idempotency key reused with a different request");
        }
    }

    public OrderService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public OrderResult place(Command command) throws SQLException {
        validate(command);
        String fingerprint = fingerprint(command);

        try (Connection connection = dataSource.getConnection()) {
            connection.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
            connection.setAutoCommit(false);

            try {
                if (!claim(connection, command, fingerprint)) {
                    OrderResult previous = loadExisting(connection, command, fingerprint);
                    connection.commit();
                    return previous;
                }

                OrderResult result;
                if (!decrementStock(connection, command)) {
                    result = new OrderResult(409, "OUT_OF_STOCK", null);
                } else {
                    UUID orderId = UUID.randomUUID();
                    createOrder(connection, command, orderId);
                    result = new OrderResult(201, "CREATED", orderId);
                }

                saveResult(connection, command, result);
                connection.commit();
                return result;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static void validate(Command c) {
        if (c == null || c.tenantId() == null
                || c.idempotencyKey() == null
                || c.idempotencyKey().isBlank()
                || c.idempotencyKey().length() > 128
                || c.clientOrderRef() == null
                || c.clientOrderRef().isBlank()
                || c.sku() == null || c.sku().isBlank()
                || c.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid order command");
        }
    }

    // Fixed field order, length-prefixed encoding: avoid joining with '|'.
    private static String fingerprint(Command c) {
        try {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            try (DataOutputStream data = new DataOutputStream(bytes)) {
                data.writeUTF("place-order/v1");
                data.writeUTF(c.tenantId().toString());
                data.writeUTF(c.clientOrderRef());
                data.writeUTF(c.sku());
                data.writeInt(c.quantity());
            }
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            return HexFormat.of().formatHex(digest.digest(bytes.toByteArray()));
        } catch (IOException | NoSuchAlgorithmException e) {
            throw new IllegalStateException("Cannot calculate fingerprint", e);
        }
    }

    private static boolean claim(
            Connection c, Command command, String fingerprint) throws SQLException {
        String sql = """
            INSERT INTO idempotency_requests
                (tenant_id, idempotency_key, request_fingerprint)
            VALUES (?, ?, ?)
            ON CONFLICT (tenant_id, idempotency_key) DO NOTHING
            RETURNING idempotency_key
            """;
        try (PreparedStatement statement = c.prepareStatement(sql)) {
            statement.setObject(1, command.tenantId());
            statement.setString(2, command.idempotencyKey());
            statement.setString(3, fingerprint);
            try (ResultSet rows = statement.executeQuery()) {
                return rows.next();
            }
        }
    }

    private static OrderResult loadExisting(
            Connection c, Command command, String fingerprint) throws SQLException {
        String sql = """
            SELECT request_fingerprint, state, http_status, order_id
            FROM idempotency_requests
            WHERE tenant_id = ? AND idempotency_key = ?
            """;
        try (PreparedStatement statement = c.prepareStatement(sql)) {
            statement.setObject(1, command.tenantId());
            statement.setString(2, command.idempotencyKey());
            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    throw new SQLException("Idempotency result not visible");
                }
                if (!fingerprint.equals(rows.getString("request_fingerprint"))) {
                    throw new KeyConflict();
                }
                String state = rows.getString("state");
                if ("PROCESSING".equals(state)) {
                    throw new SQLException("Unexpected committed PROCESSING result");
                }
                return new OrderResult(
                        rows.getInt("http_status"),
                        state,
                        (UUID) rows.getObject("order_id"));
            }
        }
    }

    private static boolean decrementStock(Connection c, Command command)
            throws SQLException {
        String sql = """
            UPDATE inventory SET available = available - ?
            WHERE tenant_id = ? AND sku = ? AND available >= ?
            """;
        try (PreparedStatement statement = c.prepareStatement(sql)) {
            statement.setInt(1, command.quantity());
            statement.setObject(2, command.tenantId());
            statement.setString(3, command.sku());
            statement.setInt(4, command.quantity());
            return statement.executeUpdate() == 1;
        }
    }

    private static void createOrder(
            Connection c, Command command, UUID orderId) throws SQLException {
        String sql = """
            INSERT INTO orders
                (order_id, tenant_id, client_order_ref, sku, quantity)
            VALUES (?, ?, ?, ?, ?)
            """;
        try (PreparedStatement statement = c.prepareStatement(sql)) {
            statement.setObject(1, orderId);
            statement.setObject(2, command.tenantId());
            statement.setString(3, command.clientOrderRef());
            statement.setString(4, command.sku());
            statement.setInt(5, command.quantity());
            statement.executeUpdate();
        }
    }

    private static void saveResult(
            Connection c, Command command, OrderResult result) throws SQLException {
        String sql = """
            UPDATE idempotency_requests
            SET state = ?, http_status = ?, order_id = ?
            WHERE tenant_id = ? AND idempotency_key = ?
              AND state = 'PROCESSING'
            """;
        try (PreparedStatement statement = c.prepareStatement(sql)) {
            statement.setString(1, result.state());
            statement.setInt(2, result.httpStatus());
            statement.setObject(3, result.orderId());
            statement.setObject(4, command.tenantId());
            statement.setString(5, command.idempotencyKey());
            if (statement.executeUpdate() != 1) {
                throw new SQLException("Cannot finalize idempotency result");
            }
        }
    }
}
```

**Success path:** claim created → stock deducted → order inserted → `CREATED` and `order_id` saved → commit. Retrying with the same key hits `loadExisting(...)` and returns the stored outcome without running `decrementStock(...)` again.

**Out-of-stock path:** the system stores `OUT_OF_STOCK` and `http_status = 409` and commits. Resending the same key returns the stored out-of-stock outcome even if stock is replenished later. To **place a new order attempt**, the client needs a new intent and a new key per the API contract.

**Duplicate business key with a different idempotency key:** `UNIQUE (tenant_id, client_order_ref)` on `orders` rejects the second creation. Because `createOrder(...)` shares a transaction with `decrementStock(...)`, rollback restores the deducted quantity. The service above throws `SQLException`; a real API must map errors from **the exact constraint** to a business result (usually 409) rather than treating every SQLSTATE `23505` as identical.

**Limitations of the example:** this is a single write path on PostgreSQL with short transactions. The API layer must still handle authentication, length limits, error mapping, timeouts, telemetry, and retry policies. If responses carry immutable snapshots like price, tax, address, or fee schedules, persist an appropriate **response snapshot** in the outcome record instead of reconstructing old responses from mutable tables.

## 8. Analyzing Concurrent Schedules

### Schedule A: Two Requests with the Same Key and Same Payload

```text
T1: BEGIN
T1: INSERT claim(K, hash=P)       -- succeeds, uncommitted
T2: BEGIN
T2: INSERT claim(K, hash=P)       -- waits on unique conflict
T1: UPDATE inventory (-1)
T1: INSERT order(O1)
T1: UPDATE claim(K) = CREATED/O1
T1: COMMIT
T2: INSERT ... ON CONFLICT DO NOTHING -> 0 rows
T2: SELECT claim(K) -> CREATED/O1
T2: COMMIT
```

Expected outcome: **one** order and **one** stock deduction. Responses for T1 and T2 both reference `O1`. If T2 timed out waiting, a later retry with the same key also receives `O1`.

### Schedule B: Two Requests with the Same Key and Different Payloads

```text
T1: claim(K, fingerprint=P1) -> create order O1 -> COMMIT
T2: claim(K, fingerprint=P2) -> key collision
T2: SELECT fingerprint=P1
T2: P2 != P1 -> 409 Conflict; no order created
```

Never apply "last write wins" to overwrite T1's fingerprint or outcome. Payload mismatch must be detected **before applying any side effects** from T2.

### Schedule C: First Request Rolls Back

```text
T1: INSERT claim(K)      -- uncommitted
T2: INSERT claim(K)      -- waits
T1: UPDATE inventory
T1: INSERT order -> error, ROLLBACK
T2: finishes INSERT claim(K) after T1 rolls back
T2: deducts stock and creates order O2 -> COMMIT
```

No committed order `O1` exists from T1. T2's transaction is permitted to become the first successful execution—provided all of T1's changes rolled back **inside the same database transaction**.

### Schedule D: Commit Succeeds Yet Response Is Lost

```mermaid
sequenceDiagram
    participant C as Client
    participant S as API
    participant DB as PostgreSQL
    C->>S: POST /orders, key=K
    S->>DB: Claim + deduct stock + create O1
    DB-->>S: COMMIT succeeds
    Note over C,S: Connection drops before reply
    C->>S: Retry POST /orders, key=K
    S->>DB: Claim K already exists, read outcome
    DB-->>S: CREATED / O1
    S-->>C: 201 / order_id=O1
```

When a client sees a timeout, it **cannot infer the transaction failed**. If the server also drops its connection right when calling `commit()`, the commit outcome may be **indeterminate from the server's perspective**, even if the driver throws an exception. Recovery relies on looking up via the durable key and retrying with **the same idempotency key**, rather than generating a new key to "try again quickly."

## 9. Same Idempotency Key vs. Same Business Key Solves Different Bugs

Why keep both?

**Same operation key, two competing requests:** `idempotency_requests` prevents double execution. This covers retries of a single submission.

**Different operation keys, same business order code:** `orders` stops the same `client_order_ref` from creating two orders. This covers cases where a client drops its old key while keeping the order ref, or two separate flows try to create the same entity.

**Different keys and different order codes, same product:** these can be **two completely valid orders**. Business uniqueness must not block legitimate repeat purchases of the same item. `UPDATE inventory ... WHERE available >= quantity` protects stock at write time, while order uniqueness is governed by the order key.

Choosing **a genuine business key** matters. Never enforce `UNIQUE (user_id, sku)` if one user may buy the same product multiple times. Conversely, monthly membership billing may need `UNIQUE (user_id, billing_period, fee_type)` to prevent double-billing the same charge.

### Identifier Examples by Business Domain

| Business Flow | Operation Identifier | Suitable Business Constraint |
| --- | --- | --- |
| Order placement | Checkout attempt key | `UNIQUE(tenant_id, client_order_ref)` |
| Recurring billing | Billing run execution key | `UNIQUE(customer_id, period, fee_type)` |
| Payment webhook | Provider's `event_id` | `UNIQUE(provider, event_id)`; plus payment state rules |
| External-ref profile creation | Creation request key | `UNIQUE(tenant_id, external_ref)` |
| Transfer recording | Stable `transfer_id` | `UNIQUE(tenant_id, transfer_id)`; atomic ledger & entries |

With events or webhooks, **the same event ID** can be redelivered multiple times. Yet sometimes **two different event IDs** represent the same business state transition. Therefore, combine event deduplication with state-transition rules and business unique keys.

## 10. Handling In-Progress States and Response Policies

Not every API can keep a DB transaction open until the whole workflow completes. Distinguish two designs:

| Design | How Processing Rights Are Held | Behavior on Crash | Extra Requirements |
| --- | --- | --- | --- |
| **Claim and outcome in same transaction** (this lesson) | Unique constraint and uncommitted row | Rollback releases claim; committed outcomes replay | Short transactions; no long HTTP calls inside transaction |
| **Commit `PROCESSING` first, process later** | Durable state/lease in work table | `PROCESSING` may linger if worker dies | Lease expiration, takeover rights, ownership checks, recovery, and execution idempotency |

With short transactions, competing same-key requests either wait for the outcome or receive a retryable error on lock timeout. If an API returns **HTTP 202 Accepted** for async work, expose a status or polling endpoint so the client learns when it finishes. Never return `CREATED` before the order-creation transaction has committed.

For long workflows, you need an expiring "processing claim" and **fencing tokens / versions** or equivalent control: a stale worker losing its lease must never overwrite a new worker's result. Merely having `status='PROCESSING'` does not solve crashes or two workers waking concurrently.

## 11. Propagating Effects to External Systems Safely

A DB transaction cannot automatically roll back a sent email or an already-called payment API. Broken example:

```text
BEGIN DB transaction
  Deduct stock
  Call payment API and hit timeout
  Save order
COMMIT or ROLLBACK ?
```

After a timeout, the payment provider may have captured funds despite the app missing the response. If the server retries with **a new payment key**, the customer risks being charged twice. Design idempotency at **the payment provider boundary**, using a stable payment operation ID and following the provider's contract.

For internal event publishing, the **transactional outbox** pattern stores event-publish requests inside the same transaction creating the order:

```sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Inside the same transaction as INSERT orders and idempotency update:
INSERT INTO outbox_events
    (event_id, tenant_id, aggregate_id, event_type, payload)
VALUES
    (:event_id, :tenant_id, :order_id, 'OrderCreated', :payload::jsonb);
```

A publisher reads the outbox post-commit and can republish on failure. Consumers should use `event_id` or a business key for idempotent handling:

```sql
INSERT INTO processed_events (consumer_name, event_id)
VALUES (:consumer_name, :event_id)
ON CONFLICT (consumer_name, event_id) DO NOTHING;
```

Marking an event processed **must share the same transaction** as the consumer's data mutation; marking first and crashing before acting drops the event. The SQL above only illustrates deduplication and assumes `processed_events` has `UNIQUE(consumer_name, event_id)`. Production systems must also address parallelism, errors, dead-lettering, and outcome logs.

An outbox solves **reliably enqueuing events** after source commit; it does not turn disparate systems into one distributed transaction. Calling external services still requires stable operation identifiers, state orchestration, and handling indeterminate replies from each party.

## 12. Key Lifecycle, Access Control, and Security

### How Long Should Keys Live?

Keeping every idempotency key forever can grow tables unboundedly. Deleting keys too early creates a window where a late retry **re-executes the effect**. Define:

- **Retry window**: how long clients may retry; gateway timeouts, offline mobile apps, and broker replays all shape retention needs.
- **Retention**: keep stored outcomes and fingerprints long enough to serve retries throughout the published window.
- **After expiration**: is the same key treated as a fresh operation, rejected, or resolved via a persistent business key? Make this contract explicit to clients.
- **Durable data rules**: critical flows like billing may need permanent business IDs and non-expiring uniqueness constraints.

In the order example, even if old idempotency rows are purged, `UNIQUE(tenant_id, client_order_ref)` still prevents recreating the same order reference. However, clients may no longer receive the exact cached response once the outcome record is pruned; provide order lookup by business ID.

### Never Let Keys Become a Cross-Tenant Access Path

An unguessable random ID **does not replace authentication/authorization**. Every deduplication query must filter by authenticated `tenant_id`; never look up another tenant's outcome by `idempotency_key` alone. Enforce key length/format limits, and consider rate limiting so clients cannot flood tables with endless new keys.

Do not place sensitive data in keys or logs. When storing response snapshots, enforce access controls, encryption/storage policies, and appropriate retention. Comparing fingerprints will not block forged requests if authentication was bypassed.

## 13. Handling Errors and Retrying Without Duplicate Effects

| Situation | Possible State | Handling Approach |
| --- | --- | --- |
| Client times out **before** server processes | No claim exists | Resend **same key**, same payload |
| Server rolls back due to transient DB error | Claim and changes in same tx canceled | Retry same key after bounded backoff |
| Server commits yet drops response | Outcome durably persisted | Retry/lookup with same key to retrieve prior outcome |
| Two concurrent requests share a key | One owns claim; other may wait | Wait for outcome, return in-progress status, or instruct retry |
| Same key with different payload | Fingerprint mismatch | Return 409, apply no new effect |
| Different keys with same business ref | Business unique key contended | Roll back second operation; return conflict or existing entity per API rules |
| Unique constraint error | Must identify **exact constraint** | Translate recognized constraints only; never swallow unrelated data errors |
| DB errors right at commit | Outcome unknown to caller | Do not assume "uncommitted"; verify by key after reconnecting |
| Calling payment provider | Effect outside DB transaction | Stable payment key, state tracking, and reconciliation |

In PostgreSQL, error `23505` only states that *a* unique constraint was violated; business meaning depends on **constraint name**. Errors `40001` (serialization failure), `40P01` (deadlock), and timeouts often warrant transaction retries, yet only when operations and external effects are safely designed. Avoid infinite retries or minting a new key on every attempt.

Practical rule of thumb: **if you do not know whether a commit succeeded, never invent a new operation identifier.** Use the existing identifier to query or replay, then act on the observed state.

## 14. Concurrency Testing and Post-Commit Verification

To prove the design works, tests must create **real concurrency** across multiple connections or instances and assert **final invariants**, not just HTTP status codes.

### Minimum Test Suite

1. **Sequential retry:** send `K` with payload `P` twice; verify identical `order_id` and stock deducted only once.
2. **Same-key contention:** launch two concurrent requests with `K/P`; only one creates the claim; the other receives the same outcome or retry signal per contract.
3. **Same key, different payload:** send `K/P1` then `K/P2`; the second is rejected without altering stock.
4. **Different keys, same business ref:** send `K1/P` and `K2/P` with the same `client_order_ref`; only one order commits. Verify the losing transaction's rollback restored any stock changes.
5. **Rollback after stock deduction:** inject a controlled error at `INSERT orders`; transaction must roll back claim and stock edits; a subsequent retry with the same key can succeed.
6. **Lost response after commit:** let transaction commit then simulate dropped response; retry with the same key retrieves the exact previous outcome.
7. **Out of stock:** return `OUT_OF_STOCK`, then replenish stock; retrying **the same key** still returns the stored outcome, whereas a new intent with a new key can place an order.
8. **Redelivered event:** deliver the same `event_id` repeatedly to a consumer; consumer business data mutates only once within the designed boundary.

### Assertions to Check

```sql
-- One operation per key K has only one outcome row.
SELECT COUNT(*) FROM idempotency_requests
WHERE tenant_id = :tenant_id AND idempotency_key = :key;

-- One business order ref produces at most one order.
SELECT COUNT(*) FROM orders
WHERE tenant_id = :tenant_id AND client_order_ref = :client_order_ref;

-- Non-negative stock, verified after all transactions finish.
SELECT available FROM inventory
WHERE tenant_id = :tenant_id AND sku = :sku;
```

With initial stock of 1 and two requests sharing `K/P`, expect **one** outcome row, **one** order, and **`0`** remaining stock—never negative or two orders. With two distinct keys sharing one business ref, also expect one order and one stock deduction.

Use `CountDownLatch` or `CyclicBarrier` to create synchronization points in test requests with explicit timeouts; `Thread.sleep(...)` does not guarantee desired execution order. Collect logs by `tenant_id`, key, request correlation ID, and transaction outcome without logging sensitive payloads. If timeouts occur under unique contention, distinguish them from "already deduplicated" and re-verify state.

### When Is `SERIALIZABLE` Needed?

With a unique claim and conditional stock update inside **the same PostgreSQL transaction**, `READ COMMITTED` is usually sufficient for the two specific invariants designed here. Higher isolation does not replace unique constraints or business keys.

If rules span **multiple rows or entities** unprotected by atomic updates, analyze write skew, locks, constraints, or `SERIALIZABLE` with full-transaction retries. Distributed multi-database designs add further coordination challenges; an idempotency key in one database does not automatically guard writes elsewhere.

## 15. Common Mistakes

- **Relying on a disabled UI button:** users can still retry, gateways resend, or two instances receive requests concurrently.
- **Only `SELECT` before `INSERT`:** two requests can both read "not found"; lacking a unique constraint produces duplicates.
- **Using in-JVM memory locks:** fails across multiple pods, restarts, or external consumers.
- **Generating a fresh UUID per HTTP request as idempotency key:** retries look like brand-new operations and run again.
- **Hashing only the payload:** risks merging two distinct independent orders with identical contents.
- **Skipping fingerprint comparison:** reusing a key for a different payload wrongly returns stale results or applies the wrong effect.
- **Committing claim first, executing later without leases/recovery:** crashes can leave `PROCESSING` stuck forever.
- **Splitting claim and business data into two transactions:** can create an order without its idempotency record, or leave a record without performing the business work.
- **Calling external APIs inside a transaction expecting rollback to undo them:** the DB cannot reverse payment/email calls.
- **Swallowing every unique error as "already processed":** can mask unrelated constraint violations and drop data.
- **Pruning keys too early:** late retries can re-execute if no business constraint remains to protect them.
- **Forgetting tenant scope:** identical keys across two tenants can collide or leak outcome data.

## 16. Self-Check Exercises

**Scenario 1.** An API checks `SELECT COUNT(*)` by key and inserts an order, with no `UNIQUE` constraint on the table. Two instances process the same key simultaneously. Why is pre-checking insufficient and what must be added?

**Scenario 2.** A client submits an order with key `K`; the server creates the order and commits, yet the response drops. Should the client retry with `K` or generate another key?

**Scenario 3.** A user wants to place two completely independent orders, both buying 1 laptop to the same address. Should you hash the request body as a system-wide deduplication key?

**Scenario 4.** Two requests carry **different idempotency keys** yet the same `client_order_ref`. Which constraint stops creating two orders, and what must happen to the stock deducted in the losing transaction?

**Scenario 5.** A worker publishes `OrderCreated` and crashes before broker acknowledgment. Upon restart, the event may be published again. What protection is needed at the consumer?

**Scenario 6.** A server sends a charge request to a payment provider and times out. The DB transaction rolls back. Is calling the payment provider with a different key safe?

**Answer Hints:**

1. Two check–insert steps leave a race window. Add a database unique constraint, claim inside a transaction, and handle conflict outcomes.
2. Retry with **the exact key `K`** and matching payload; the server looks up and replays the committed result.
3. No. Payload hashes cannot distinguish two separate intents; each order needs its own operation key.
4. `UNIQUE(tenant_id, client_order_ref)` guards the order entity. The losing transaction must roll back its prior stock deduction as well.
5. Consumers need a stable event ID and a unique/dedup table sharing a transaction with business updates. Redelivery must not apply the effect twice.
6. Not safely; the payment may have succeeded despite the timeout. Use a stable payment key, lookup/reconciliation, and the provider's idempotency contract.

## Conclusion

**Operation identifiers** recognize retries of the same intent; **request fingerprints** block reusing a key with different payloads; **unique data constraints** let the database arbitrate races across concurrent requests; **atomic transactions** keep claims, effects, and outcomes consistent across commits and rollbacks. Combined with business keys and conditional updates, they protect Java applications against unintentionally duplicating orders, stock deductions, or business records.

To design this well, explicitly define key scope, retention window, replayed responses, retryable errors, and effects outside the database. Test under concurrent requests and dropped post-commit responses; those uncertain edge cases determine whether a deduplication design is truly reliable in production.
