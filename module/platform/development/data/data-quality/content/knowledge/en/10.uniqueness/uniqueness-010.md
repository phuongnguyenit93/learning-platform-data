# Preventing Duplicates with Constraints and Idempotency

In **DATA_QUALITY**, detecting two duplicate rows after they enter the warehouse is necessary, yet **preventing the same operation from producing effects twice** is even more important. An order-creation request can be resent over an unstable network; a consumer may receive the same message again because it did not acknowledge in time; a batch may be rerun after a failure. If every attempt inserts another record, data violates **uniqueness**, total revenue can be double-counted, and downstream systems may execute duplicate actions.

Two defensive mechanisms must work together:

- **Unique constraints (`UNIQUE / PRIMARY KEY`)** enforce an **invariant on persisted data**: two rows cannot share the same key within the defined scope.
- **Idempotency** ensures **retrying the same logical operation** does not produce additional business effects, while returning a recognizable outcome to the caller.

This lesson in the **Uniqueness** chapter progresses from defining grain and keys, designing idempotency keys, and handling transaction races to **PostgreSQL/Java 17** practice, **inbox/outbox** patterns, retry monitoring, and investigation workflows. Across the **DATA_QUALITY** module, all six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—remain in scope: a sound anti-duplication solution preserves accurate data without dropping valid records or turning source errors into fake "successes."

## 1. Learning Objectives

After completing this lesson, learners can:

1. Distinguish **data duplicates**, **request retries**, **message replays**, and **valid updates to the same entity**.
2. Define **grain** and key scope, and choose among `PRIMARY KEY`, `UNIQUE`, conditional unique indexes, or composite keys.
3. Explain why **SELECT-to-check-existence followed by INSERT** is unsafe under concurrent requests.
4. Design an **idempotency contract** covering key scope, payload fingerprint, processing states, returned response, TTL, and key reuse rules.
5. Use **PostgreSQL** to protect data invariants via transactions and `INSERT ... ON CONFLICT`; implement retry-safe order creation using **Java 17 + JDBC**.
6. Handle replays in event consumers via **inbox** patterns, and coordinate data writes with event publishing via **transactional outbox**, understanding the boundaries of "exactly once" guarantees.
7. Measure **duplicate prevention**, replays, business-key conflicts, key coverage, and retry incidents without artificially beautifying metrics by silently deleting data.

## 2. At Which Layers Do Duplicates Occur?

Suppose a customer clicks "Place Order" once, and the app calls the order-creation API. The response is lost on the network, so the app resends that exact request.

~~~mermaid
sequenceDiagram
    participant C as Application
    participant A as Order Creation API
    participant D as PostgreSQL
    C->>A: POST /orders, key=K01
    A->>D: Claim key K01, create O101, commit
    D-->>A: Commit succeeded
    Note over A,C: First response lost on network
    C->>A: Retry POST /orders, key=K01
    A->>D: Lookup idempotency receipt K01
    D-->>A: Stored result: O101
    A-->>C: Return result O101, create no extra order
~~~

At least four kinds of "repetition" must be distinguished:

| Phenomenon | Repeated Unit | Example | Appropriate Safeguard |
|---|---|---|---|
| **Snapshot row duplicate** | Record in a table with one-order grain | Two rows `(tenant_id, order_id) = (T1, O101)` | DB unique key and historical data check |
| **Repeated API operation** | One order-creation intent sent multiple times | Retry with same `Idempotency-Key: K01` | Idempotency key + persisted processing outcome |
| **Event replay** | Same event processed multiple times by consumer | Broker redelivers `event_id=EV10` | Inbox/dedup per consumer and event identity |
| **Valid update** | One entity has multiple versions | O101 transitions CREATED → PAID | History/version model; do not ban multiple rows per `order_id` |

**Never label every business-key repetition an error.** In `order_events`, one order can have dozens of distinct events; the key is `event_id` or `(order_id, event_seq)`, not `order_id` alone. In `orders_current`, each order typically has one current row. **Grain determines the key**, and therefore determines the uniqueness rule.

## 3. Database Constraints Are the Last Line of Defense

A service may check for duplicates in the API layer, cache, or batch ETL, yet those layers do not replace **constraints at the authoritative data write point**. Two concurrent requests can both pass a "does not exist yet" check before either writes data.

### 3.1. How Do PRIMARY KEY and UNIQUE Differ?

| Mechanism | Guarantee | Example |
|---|---|---|
| `PRIMARY KEY` | Unique and **non-NULL** key; one primary key per table | `PRIMARY KEY (tenant_id, order_id)` |
| `UNIQUE` | Forbids two rows with equal key combinations under PostgreSQL semantics | `UNIQUE (source_system, event_id)` |
| **Partial unique index** | Forbids duplicates only within rows matching a predicate | One ACTIVE subscription per customer/plan pair |
| **Multi-column unique** | Separates identical IDs across two tenants/sources | `UNIQUE (tenant_id, external_order_id)` |
| `NOT NULL` and domain checks | Prevents missing, blank, or invalid keys per rule | `order_id TEXT NOT NULL` plus non-blank rule |

In PostgreSQL, a standard `UNIQUE` allows multiple `NULL` values because NULLs are treated as distinct when checking uniqueness; starting in **PostgreSQL 15**, `UNIQUE NULLS NOT DISTINCT` can require NULLs to be treated as indistinct in a constraint/index. However, if a business key is **mandatory**, you typically need **`NOT NULL`** rather than merely changing NULL comparison semantics.

### 3.2. Key Scope and Time Horizon

`order_id` is not always globally unique:

- For **multi-tenant**: `(tenant_id, order_id)` may be needed.
- For **vendor-issued IDs**: `(source_system, external_id)` may be needed.
- For **version history**: `(order_id, version)`; each `order_id` may have multiple versions.
- For **one current record**: only one `is_current = TRUE` row per `(tenant_id, order_id)`.
- For **event streaming**: use `event_id` with clear source scope; if IDs are unique only within a partition/source, include the namespace in the key.

**Matching key strings do not prove the same entity.** If order O101 in T1 and order O101 in T2 are two distinct orders, `UNIQUE(order_id)` will falsely reject a valid order.

## 4. PostgreSQL Practice: Protecting Business Keys

Suppose we must store **one current order per `(tenant_id, order_id)` pair**. This is an illustrative schema for a test database; do not run arbitrary DDL on production tables.

~~~sql
CREATE TABLE dq_demo_orders (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    amount_vnd BIGINT NOT NULL CHECK (amount_vnd >= 0),
    status TEXT NOT NULL DEFAULT 'CREATED',
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, order_id),
    CHECK (length(btrim(tenant_id)) > 0),
    CHECK (length(btrim(order_id)) > 0)
);

-- First write.
INSERT INTO dq_demo_orders
    (tenant_id, order_id, customer_id, amount_vnd)
VALUES ('T1', 'O101', 'C01', 100000);

-- Same tenant + order_id: PostgreSQL rejects a plain INSERT.
-- INSERT INTO dq_demo_orders
--     (tenant_id, order_id, customer_id, amount_vnd)
-- VALUES ('T1', 'O101', 'C01', 100000);

-- Different tenant: permitted if the contract treats it as a distinct entity.
INSERT INTO dq_demo_orders
    (tenant_id, order_id, customer_id, amount_vnd)
VALUES ('T2', 'O101', 'C99', 150000);

SELECT tenant_id, order_id, amount_vnd
FROM dq_demo_orders
ORDER BY tenant_id, order_id;
~~~

Resulting two valid rows:

| tenant_id | order_id | amount_vnd |
|---|---|---:|
| T1 | O101 | 100000 |
| T2 | O101 | 150000 |

`PRIMARY KEY` prevents two `(T1, O101)` rows without forbidding `(T2, O101)`. This constraint guarantees **key uniqueness**, not **accurate amounts** or business-valid status transitions across all states. Separate accuracy, consistency, and timeliness checks are required.

### 4.1. Allowing Only One Current Version

When retaining change history, an order can have multiple records while only one is flagged `is_current=TRUE`:

~~~sql
CREATE TABLE dq_demo_order_versions (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    entity_version INTEGER NOT NULL CHECK (entity_version > 0),
    status TEXT NOT NULL,
    is_current BOOLEAN NOT NULL,
    effective_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, order_id, entity_version)
);

CREATE UNIQUE INDEX dq_demo_one_current_version
    ON dq_demo_order_versions (tenant_id, order_id)
    WHERE is_current = TRUE;
~~~

This index **does not forbid historical versions** sharing `order_id`; it forbids **two records simultaneously marked current**. When advancing versions, use a **transaction** to unmark the old version as current and insert the new version while guarding concurrency with locks/versions; if the transaction fails, roll back to avoid partial states.

### 4.2. Pitfalls of Partial Unique Indexes and NULLs

For example, only one ACTIVE subscription per `(tenant_id, customer_id, plan_id)`:

~~~sql
CREATE TABLE dq_demo_subscriptions (
    subscription_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    plan_id TEXT NOT NULL,
    status TEXT NOT NULL
);

CREATE UNIQUE INDEX dq_one_active_subscription
    ON dq_demo_subscriptions (tenant_id, customer_id, plan_id)
    WHERE status = 'ACTIVE';
~~~

This index permits multiple `CANCELLED` rows with the same key combination, preventing duplicates only among **ACTIVE** rows. If the system later adds a `TRIAL` status that also counts as "occupying a slot," the predicate must be updated **alongside the business rule version**. The old index does not automatically know about new policies.

**Technical note:** on daily-partitioned tables in PostgreSQL, enforcing **global** uniqueness restricts partition keys; you cannot assume per-partition unique indexes will block IDs repeating **across partitions**. If the business requires history-wide unique keys, use a global-key architecture or consistent key registry rather than relying solely on per-partition `UNIQUE` constraints.

## 5. Why SELECT-then-INSERT Fails Under Concurrency

An error-prone approach:

~~~sql
-- Illustrative logic unsafe under concurrent execution:
SELECT COUNT(*)
FROM dq_demo_orders
WHERE tenant_id = 'T1' AND order_id = 'O200';

-- If count = 0 then INSERT...
INSERT INTO dq_demo_orders
    (tenant_id, order_id, customer_id, amount_vnd)
VALUES ('T1', 'O200', 'C02', 200000);
~~~

Suppose two concurrent requests **A** and **B** run simultaneously:

| Time | A | B |
|---|---|---|
| t1 | SELECT returns 0 | — |
| t2 | — | SELECT returns 0 |
| t3 | INSERT O200 | — |
| t4 | — | INSERT O200 |
| t5 | One transaction succeeds | The other **violates unique key** |

Without a `UNIQUE` constraint, **both can commit successfully**, creating a duplicate. With `UNIQUE`, the DB protects data, yet the application still must **handle the error gracefully** instead of throwing a generic 500. Never try to "fix" races simply by adding `synchronized` in one Java process: systems run across multiple instances, workers, and DB connections.

A cleaner approach is `INSERT ... ON CONFLICT` **inside a transaction**, or appropriate locking/serialization. `ON CONFLICT DO NOTHING` avoids duplicate errors by skipping conflicting inserts; yet on its own it is **not enough** to properly handle a retryable API request, because the client still needs to know what the earlier operation created, with what payload, and what response to return.

## 6. Idempotency: Same Logical Operation, No Repeated Side Effects

For a state transformation `f`, idempotency is commonly expressed as:

\[
f(f(x)) = f(x)
\]

In retryable APIs, the practical goal is **processing the same logical request multiple times produces no new business side effects**. This does not necessarily mean all logs, metrics, or network calls stay identical: **request receipt counts** can rise, while orders created or money deducted must not increase simply due to retries.

| Operation | Naturally Idempotent? | Reason |
|---|---|---|
| `SET status = 'PAID'` | Possibly at final field level | Still must check workflows and side effects |
| `SET amount_vnd = 100000` | Possibly at field state level | Avoid unintended repeated notifications or version increments |
| `INCREMENT stock_sold BY 1` | **No** | Retries keep adding 1 |
| `INSERT new order` with random ID each time | **No** | Retries generate multiple orders |
| `INSERT order` with unique business key | Guards against duplicate records | Lacks a way to return prior outcome / validate retry payload |
| `POST /orders` with idempotency key and durable receipt | Can be designed idempotent per contract | Requires transactions, fingerprints, scope, and persisted results |

**An idempotency key does not automatically guarantee one business transaction system-wide.** It only identifies **the same request intent** within a defined scope. If two different keys both request creating **one business order ID**, a **business-key constraint** is still needed to prevent two orders sharing that key.

## 7. Designing an Idempotency Contract

An example API contract for `POST /orders`:

| Component | Illustrative Rule |
|---|---|
| **Key scope** | `(tenant_id, operation, idempotency_key)` |
| **Operation** | `CREATE_ORDER`; CANCEL/REFUND operations have separate scopes |
| **Key issuer** | Client or orchestration layer, **stable across all retries** of the same intent |
| **Fingerprint** | Hash of payload **canonicalized per rule version**, including `order_id`, `customer_id`, `amount_vnd`, and outcome-affecting attributes |
| **Valid replay** | Same key + same fingerprint → return **stored result**, do not re-run mutation |
| **Improper key reuse** | Same key yet different fingerprint → `409 KEY_REUSE_MISMATCH`, do not replace old receipt |
| **Business uniqueness** | `PRIMARY KEY (tenant_id, order_id)` on the orders table |
| **Key retention** | Aligned with retry window and business risk; for effects that must never repeat long-term, enforce another durable invariant |
| **Persisted state / result** | `CREATED`/business conflict, HTTP status, order ID, response version, and timestamp |
| **Transient failures** | If DB transaction rolls back, retries may attempt again; if a system commits PENDING separately, lease/recovery is required |
| **Owner / SLA** | API owner locks down rules, error levels, retention, and support policy |

### 7.1. Fingerprints Must Accurately Represent Intent

Do not hash **raw JSON text** directly if two equivalent JSON documents can differ in field order or whitespace:

~~~json
{"order_id":"O101","amount_vnd":100000}
~~~

and:

~~~json
{ "amount_vnd": 100000, "order_id": "O101" }
~~~

These two byte strings differ yet can represent **the exact same intent** under the contract. Conversely, two payloads must never be treated as equal if `amount_vnd` or `customer_id` changed. Canonicalize **by schema and version**, handling numeric types/units, NULLs, default fields, encoding, and business-significant fields, then compute the fingerprint over a deterministic byte sequence.

If the contract allows **non-effect-bearing** attributes (such as correlation IDs or tracing metadata), policy may exclude them from the fingerprint, provided this is stated explicitly. A strong cryptographic hash like SHA-256 detects changes with negligible collision probability; for high-assurance flows, store a reference to the canonical payload for re-verification. **A hash does not by itself verify the accuracy of the request.**

### 7.2. Lifecycle of an Idempotency Key

Common states include:

- **NEW / CLAIMED:** a handler has just claimed exclusive right to execute the request.
- **PROCESSING:** currently executing; if this state is committed separately, locking/leasing and recovery are required.
- **COMPLETED:** durable outcome exists; retries matching key/fingerprint return the stored result.
- **FAILED_TERMINAL:** failed for a deterministic business reason (e.g., business-key conflict); depending on contract, store and replay the exact error response.
- **EXPIRED:** key exceeded retention; do not assume a very late retry is a safe new operation if prior business effects still exist.

For operations **mutating only a single PostgreSQL database**, the simplest and safest pattern is **claiming the key, mutating data, and saving the receipt in one transaction**, committing once. If a crash happens **before COMMIT**, both claim and mutation roll back; if COMMIT succeeds yet the HTTP response is lost, retries read the receipt and **do not re-execute**.

For operations calling payment gateways, sending emails, or external services outside the DB, a DB transaction **cannot span external systems**. Complement with provider idempotency, outbox/inbox, or reconciliation; never promise "exactly once" solely from a receipt table.

## 8. Eight-Call API Scenario: Protecting Both Key Types

Suppose `CREATE_ORDER` accepts `tenant_id`, `order_id`, `customer_id`, `amount_vnd`, and an idempotency key. Initially the table has zero orders. Each row below is a call in **listed order**; `F1`… are illustrative fingerprint symbols:

| Call | Tenant | Idempotency Key | Fingerprint | Business Order ID | Expected Outcome |
|---|---|---|---|---|---|
| **A1** | T1 | K01 | F1 | O101 | **CREATED**: create order T1/O101 |
| **A2** | T1 | K01 | F1 | O101 | **REPLAY** A1's result, create nothing new |
| **A3** | T1 | K01 | F2 | O999 | **KEY_REUSE_MISMATCH**; must not change K01's intent |
| **A4** | T1 | K02 | F3 | O101 | **BUSINESS_KEY_CONFLICT**: new key yet T1/O101 already exists |
| **A5** | T1 | K03 | F4 | O102 | **CREATED**: new order |
| **A6** | T2 | K01 | F5 | O101 | **CREATED**: different tenant, different key scope |
| **A7** | T1 | K03 | F4 | O102 | **REPLAY** A5's result |
| **A8** | T1 | K04 | F6 | O103 | **CREATED**: new order |

Summary:

- **8** API calls; **2** valid intent replays (A2, A7).
- **1** attempt to reuse a key with a differing payload (A3), which must report a conflict.
- **1** request with a new key where the **business key already exists** (A4).
- **4** successful order creations (A1, A5, A6, A8): T1/O101, T1/O102, T2/O101, T1/O103.
- **5 new keys claimed** (A1, A4, A5, A6, A8); a newly claimed key can finish by persisting a business-conflict result.

**Two uniqueness layers do two distinct jobs.** The idempotency key recognizes A2 and A7 as the **same intent**; the business primary key prevents A4 from recreating T1/O101 even though A4 used a different idempotency key.

### 8.1. Computing Metrics Without Masking Errors

In the example set:

| Metric | Value | Interpretation |
|---|---|---|
| **Same-key replay rate** | 2/8 = **25.00%** | Share of requests served from stored results |
| **Key reuse mismatch rate** | 1/8 = **12.50%** | One request reused a key for a different payload |
| **Business-key conflict rate** | 1/8 = **12.50%** | One new intent collided with an existing business key |
| **Newly created business objects** | **4 orders** | Do not treat 8 requests as 8 orders |
| **Created object key uniqueness** | 4/4 = **100%** in finalized state | DB holds the invariant; does not mean all input requests were valid |

**Replays are not necessarily errors**: in at-least-once systems, retries can be normal behavior. Yet a sudden spike in replay rate can signal network packet loss, misconfigured client retries, or excessive broker redeliveries. Conversely, a business-key conflict may be a proper rejection, yet still warrants checking whether clients are double-submitting business operations or rotating keys improperly.

## 9. PostgreSQL: Data Table and Idempotency Receipt Table

For a runnable setup in a test database, pair the orders table from Section 4 with a receipt table. **This table is for learning; it is not production migration DDL.**

~~~sql
CREATE TABLE dq_demo_commands (
    tenant_id TEXT NOT NULL,
    operation TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    response_order_id TEXT NOT NULL,
    response_code INTEGER,
    result_code TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    completed_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, operation, idempotency_key),
    CHECK (length(btrim(idempotency_key)) > 0),
    CHECK (length(btrim(payload_fingerprint)) > 0),
    CHECK (
        (response_code IS NULL AND result_code IS NULL
            AND completed_at IS NULL)
        OR
        (response_code IS NOT NULL AND result_code IS NOT NULL
            AND completed_at IS NOT NULL)
    )
);

CREATE INDEX dq_demo_commands_created_idx
    ON dq_demo_commands (created_at);
~~~

Two DB invariants are enforced:

1. `dq_demo_orders`: each `(tenant_id, order_id)` has at most one current order.
2. `dq_demo_commands`: each `(tenant_id, operation, idempotency_key)` has at most one receipt.

In this illustrative design, the application **never commits a `PROCESSING` receipt**. Once a request claims a key, it must **insert the order or record a business-conflict result and update the receipt before COMMIT**. On mid-flight failure, the transaction rolls back and the key can be claimed again by a retry.

### 9.1. SQL Workflow Inside a Transaction

The workflow **must branch on the outcome of the claim step**; never blindly paste and run every INSERT unconditionally:

~~~sql
BEGIN;

-- Step 1: attempt to claim the idempotency key.
INSERT INTO dq_demo_commands
    (tenant_id, operation, idempotency_key,
     payload_fingerprint, response_order_id)
VALUES
    ('T1', 'CREATE_ORDER', 'K01', 'fingerprint-canonical-v1', 'O101')
ON CONFLICT (tenant_id, operation, idempotency_key)
DO NOTHING
RETURNING tenant_id, operation, idempotency_key;

-- If RETURNING yields a row:
--   This request claimed the key; ONLY IT proceeds to Step 2.
-- If RETURNING yields no row:
--   DO NOT write the order. Run a separate SELECT to read the COMMITted
--   receipt for this key, compare fingerprints, and replay or return 409.
--
-- PostgreSQL READ COMMITTED: while another request is claiming the same
-- key, the unique check waits for that request to COMMIT/ROLLBACK.
-- The subsequent SELECT runs as a new statement.

-- Step 2: execute ONLY if claim succeeded.
INSERT INTO dq_demo_orders
    (tenant_id, order_id, customer_id, amount_vnd)
VALUES ('T1', 'O101', 'C01', 100000)
ON CONFLICT (tenant_id, order_id)
DO NOTHING
RETURNING tenant_id, order_id;

-- If INSERT yields a row: CREATED / HTTP 201.
-- If no row returned: BUSINESS_KEY_CONFLICT / HTTP 409.
-- Step 3: persist the corresponding outcome into the receipt before COMMIT.
UPDATE dq_demo_commands
SET result_code = 'CREATED',
    response_code = 201,
    completed_at = clock_timestamp()
WHERE tenant_id = 'T1'
  AND operation = 'CREATE_ORDER'
  AND idempotency_key = 'K01';

COMMIT;
~~~

**Critical warning:** the snippet above shows the **successful order-creation branch** for a session where O101 does not yet exist. If claim fails or the business insert conflicts, the application must **skip the success-branch mutation/UPDATE** and execute the appropriate branch; never run those statements unconditionally. The Java example in Section 10 implements all branches completely.

When another request resends an already-claimed key, read the receipt **in a new query after `INSERT ... DO NOTHING`**, compare fingerprints, and return the stored **`response_code / result_code / order_id`**. Under default `READ COMMITTED` isolation, a new query after waiting on a unique conflict sees the committed result. With other isolation levels, verify snapshot semantics and design appropriate retries.

~~~sql
-- Example branch when claim fails, executed as a new statement.
SELECT payload_fingerprint, result_code, response_code,
       response_order_id
FROM dq_demo_commands
WHERE tenant_id = 'T1'
  AND operation = 'CREATE_ORDER'
  AND idempotency_key = 'K01';
~~~

If the fingerprint differs from the retry payload → HTTP 409 **KEY_REUSE_MISMATCH**, leaving the existing receipt **unchanged**. If identical → return the stored result. If a receipt is unfinished because you use a different **claim-then-commit** architecture than this lesson, define clear state/lease/timeout/recovery mechanics; never assume every PENDING finishes on its own.

### 9.2. Do Not Confuse UPSERT with Idempotency

PostgreSQL provides `INSERT ... ON CONFLICT DO UPDATE` (UPSERT), yet:

~~~sql
-- NOT a safe default idempotency policy:
-- INSERT ...
-- ON CONFLICT (tenant_id, order_id)
-- DO UPDATE SET amount_vnd = EXCLUDED.amount_vnd;
~~~

If a retry with the same key carries a new payload with a different amount, UPSERT can **overwrite 100,000 with 150,000**; that breaks the "same immutable intent" contract and can cause financial discrepancies. `DO NOTHING` alone is also insufficient because if a **new key shares an existing order**, you need to report **business conflict** rather than falsely reporting "created."

Separate clearly:

- **Uniqueness constraint:** protects persisted data keys.
- **Idempotency ledger:** protects receiving and reprocessing the same request.
- **Business update semantics:** allows changing values only via a dedicated UPDATE operation with authorization and version checks.

## 10. Java 17 + JDBC: Safe Request Retries at the Database Layer

The example below uses **standard Java 17 JDBC** and PostgreSQL. Running it in practice requires the **PostgreSQL JDBC driver**, creating `dq_demo_orders` and `dq_demo_commands` from Sections 4 and 9 in a test database, and supplying the connection URL via environment variable `DQ_JDBC_URL`.

Each `createOrder` call uses a **`READ COMMITTED` transaction**, claims the key via `ON CONFLICT DO NOTHING`, inserts the order **only if the claim succeeded**, persists the receipt, and commits. The example computes a SHA-256 fingerprint across fields using **length-prefixed encoding** to avoid string-concatenation ambiguities; in real services, normalize payloads under a unified schema/version.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HexFormat;
import java.util.List;

public final class IdempotentOrderService {
    record Result(
        String outcome, int httpStatus,
        String orderId, boolean replay
    ) {}

    static String fingerprint(
            String tenant, String order,
            String customer, long amount) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            for (String field : List.of(
                    "v1", tenant, "CREATE_ORDER",
                    order, customer, Long.toString(amount))) {
                byte[] bytes = field.getBytes(StandardCharsets.UTF_8);
                digest.update(
                    ByteBuffer.allocate(4).putInt(bytes.length).array());
                digest.update(bytes);
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("Missing SHA-256", e);
        }
    }

    static Result createOrder(
            Connection c, String tenant, String requestKey,
            String orderId, String customerId, long amount)
            throws SQLException {
        if (!c.getAutoCommit()) {
            throw new IllegalStateException(
                "A dedicated auto-commit connection is required");
        }
        if (amount < 0) {
            return new Result(
                "INVALID_AMOUNT", 422, orderId, false);
        }
        String hash = fingerprint(
            tenant, orderId, customerId, amount);

        c.setTransactionIsolation(
            Connection.TRANSACTION_READ_COMMITTED);
        c.setAutoCommit(false);
        try {
            int claimed;
            try (PreparedStatement ps = c.prepareStatement("""
                INSERT INTO dq_demo_commands
                    (tenant_id, operation, idempotency_key,
                     payload_fingerprint, response_order_id)
                VALUES (?, 'CREATE_ORDER', ?, ?, ?)
                ON CONFLICT
                    (tenant_id, operation, idempotency_key)
                DO NOTHING
                """)) {
                ps.setString(1, tenant);
                ps.setString(2, requestKey);
                ps.setString(3, hash);
                ps.setString(4, orderId);
                claimed = ps.executeUpdate();
            }

            // Do not write the order if this request failed to claim the key.
            if (claimed == 0) {
                Result prior;
                try (PreparedStatement ps = c.prepareStatement("""
                    SELECT payload_fingerprint, result_code,
                           response_code, response_order_id
                    FROM dq_demo_commands
                    WHERE tenant_id = ?
                      AND operation = 'CREATE_ORDER'
                      AND idempotency_key = ?
                    """)) {
                    ps.setString(1, tenant);
                    ps.setString(2, requestKey);
                    try (ResultSet rs = ps.executeQuery()) {
                        if (!rs.next()) {
                            throw new SQLException(
                                "Claim lost: check isolation/retry");
                        }
                        if (!hash.equals(
                                rs.getString("payload_fingerprint"))) {
                            prior = new Result(
                                "KEY_REUSE_MISMATCH",
                                409, orderId, false);
                        } else {
                            String previousOutcome =
                                rs.getString("result_code");
                            int previousCode =
                                rs.getInt("response_code");
                            if (previousOutcome == null) {
                                throw new SQLException(
                                    "Unfinished receipt: needs recovery");
                            }
                            prior = new Result(
                                previousOutcome,
                                previousCode,
                                rs.getString("response_order_id"),
                                true);
                        }
                    }
                }
                c.commit();
                return prior;
            }

            int created;
            try (PreparedStatement ps = c.prepareStatement("""
                INSERT INTO dq_demo_orders
                    (tenant_id, order_id, customer_id, amount_vnd)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (tenant_id, order_id) DO NOTHING
                """)) {
                ps.setString(1, tenant);
                ps.setString(2, orderId);
                ps.setString(3, customerId);
                ps.setLong(4, amount);
                created = ps.executeUpdate();
            }

            String outcome = created == 1
                ? "CREATED" : "BUSINESS_KEY_CONFLICT";
            int responseCode = created == 1 ? 201 : 409;

            // Commit receipt and business mutation together.
            try (PreparedStatement ps = c.prepareStatement("""
                UPDATE dq_demo_commands
                SET result_code = ?, response_code = ?,
                    completed_at = clock_timestamp()
                WHERE tenant_id = ?
                  AND operation = 'CREATE_ORDER'
                  AND idempotency_key = ?
                """)) {
                ps.setString(1, outcome);
                ps.setInt(2, responseCode);
                ps.setString(3, tenant);
                ps.setString(4, requestKey);
                if (ps.executeUpdate() != 1) {
                    throw new SQLException(
                        "Receipt update mismatch");
                }
            }
            c.commit();
            return new Result(
                outcome, responseCode, orderId, false);
        } catch (SQLException | RuntimeException e) {
            c.rollback();
            throw e;
        } finally {
            c.setAutoCommit(true);
        }
    }

    public static void main(String[] args) throws SQLException {
        String url = System.getenv("DQ_JDBC_URL");
        if (url == null || url.isBlank()) {
            System.out.println(
                "Set DQ_JDBC_URL for a test PostgreSQL database.");
            return;
        }

        try (Connection c = DriverManager.getConnection(url)) {
            // Tables must already exist, and test data must be clean.
            var inputs = List.of(
                new String[]{"T1","K01","O101","C01","100000"},
                new String[]{"T1","K01","O101","C01","100000"},
                new String[]{"T1","K01","O999","C99","900000"},
                new String[]{"T1","K02","O101","C01","100000"},
                new String[]{"T1","K03","O102","C02","200000"},
                new String[]{"T2","K01","O101","C99","150000"},
                new String[]{"T1","K03","O102","C02","200000"},
                new String[]{"T1","K04","O103","C03","300000"}
            );
            int n = 0;
            for (String[] in : inputs) {
                Result result = createOrder(
                    c, in[0], in[1], in[2], in[3],
                    Long.parseLong(in[4]));
                System.out.printf(
                    "A%d %s http=%d replay=%s order=%s%n",
                    ++n, result.outcome(), result.httpStatus(),
                    result.replay(), result.orderId());
            }
        }
    }
}
~~~

Expected output on a **clean test database**:

~~~text
A1 CREATED http=201 replay=false order=O101
A2 CREATED http=201 replay=true order=O101
A3 KEY_REUSE_MISMATCH http=409 replay=false order=O999
A4 BUSINESS_KEY_CONFLICT http=409 replay=false order=O101
A5 CREATED http=201 replay=false order=O102
A6 CREATED http=201 replay=false order=O101
A7 CREATED http=201 replay=true order=O102
A8 CREATED http=201 replay=false order=O103
~~~

**Note on `replay=true`:** the API returns the **same HTTP code and stored business content** as the first attempt; `replay` is metadata/telemetry so the system can track how it was handled, not a new order creation. In real services, if **exact response body/headers** must be replayed, store the serialized response or a reference to an immutable resource along with serializer version in the receipt, rather than only `result_code` and `order_id`.

### 10.1. Limitations of the JDBC Example

- Each request runs on a **dedicated or isolated connection**; the sequential example reuses one connection for readability. Never share an active transactional `Connection` across threads.
- `READ COMMITTED` plus the unique index forces a concurrent request to **wait on the transaction currently claiming the same key**. Once that transaction commits, the subsequent `SELECT` sees the receipt; if it rolls back, the waiting request can claim.
- Transactions span **changes within the same PostgreSQL database only**. If the transaction also calls a payment gateway or email service, cross-system atomicity is **not** automatically achieved.
- The example omits **TTL, auth, rate limiting, lease/recovery, detailed audit logging**, JSON responses, and transaction timeouts—all required in production.
- The fingerprint uses `v1` and length-prefixed fields. If the contract changes normalization policies, manage **canonicalization versions** and a plan to read old receipts; never compare new-algorithm fingerprints against old ones.
- If a client changes its request key on every retry, idempotency protection **cannot recognize the same intent**; business keys or unique event identities remain a vital second line of defense.
- For operations returning results asynchronously, add a `PROCESSING` state with **lease/owner/generation** and safe completion mechanics; never copy this lesson's single-transaction claim-then-commit pattern to multi-step async systems while ignoring crash recovery.

## 11. Inbox: Preventing Duplicate Message Processing in Consumers

In broker-based systems, a message already processed can be redelivered if the consumer fails to ACK in time. This is normal **at-least-once delivery** behavior, not necessarily corrupted source data.

To protect a **DB mutation** from executing multiple times:

1. Producer supplies a stable `event_id` for the same event.
2. Consumer identifies **`consumer_id / handler version`** per contract.
3. Consumer opens a transaction and attempts to insert `(consumer_id, event_id)` into an **inbox** table with a primary key.
4. **Only when the inbox claim succeeds** does it apply business mutations in the **same transaction**.
5. COMMIT, then ACK the message; if it crashes after COMMIT yet before ACK, redelivery is blocked by the inbox.

~~~sql
CREATE TABLE dq_demo_inbox (
    consumer_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (consumer_id, event_id)
);

-- Orchestration pseudocode: each message runs inside one transaction.
BEGIN;

INSERT INTO dq_demo_inbox (consumer_id, event_id)
VALUES ('inventory-reservation-v1', 'EV-1001')
ON CONFLICT (consumer_id, event_id) DO NOTHING
RETURNING event_id;

-- ONLY if INSERT returns a row:
--   Apply inventory, ledger, etc. changes in the same transaction.
-- If no row returned:
--   Do not repeat mutations; ACK after verifying receipt.

COMMIT;
~~~

**Key point:** inbox insertion and business-table updates must share **one DB transaction**; never commit the inbox first and run business mutations in a separate transaction without recovery. Committing the inbox early and crashing before the mutation marks the message processed when **no effect occurred**—a severe completeness/consistency bug.

**Inbox scope must also be right:** if two distinct consumers both validly need to process an event, keying a shared table solely by global `event_id` would wrongly block the second consumer. Hence the example uses **`(consumer_id, event_id)`**.

### 11.1. When One Event Has Multiple Side Effects

If a handler updates **two tables in the same database**, both can share one transaction. If the handler also sends an email or calls an external API, committing the DB **does not guarantee** the email sends only once. Options include:

- Using an **idempotency key on the external service** if supported.
- Writing an **outbox** to trigger commands after the DB commits.
- Retaining `business_operation_id` and applying reconciliation/compensation for effects that cannot be confirmed deterministically.

Never turn **"each DB effect commits at most once per inbox key"** into claiming **"every external effect executes exactly once."**

## 12. Transactional Outbox: Never Losing Events After Persisting Data

The opposite problem from duplication is **saving an order successfully yet failing to publish its event** because the service crashed between steps:

1. Write `orders` to the database and COMMIT.
2. Call broker to publish `OrderCreated`.
3. Service crashes before step 2 → downstream never learns about the new order.

Reversing the order (publish first, commit later) risks downstream seeing an event **with no corresponding order** if the transaction rolls back. **Transactional outbox** closes this atomicity gap by writing the **business row and outbox row in the same transaction**.

~~~sql
CREATE TABLE dq_demo_outbox (
    event_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    published_at TIMESTAMPTZ
);

-- Order-creation side: after the request claimed the idempotency key.
-- In the SAME transaction as INSERT orders and UPDATE receipt:
INSERT INTO dq_demo_outbox (
    event_id, tenant_id, aggregate_id,
    event_type, payload_json
)
VALUES (
    'EV-O101-CREATED-v1', 'T1', 'O101', 'OrderCreated',
    '{"order_id":"O101","tenant_id":"T1"}'::jsonb
)
ON CONFLICT (event_id) DO NOTHING;
~~~

An **outbox worker** reads unpublished rows, sends them to the broker, and marks `published_at`. If sending succeeds yet the worker crashes before marking, the same event may be published again. Therefore:

- **Outbox guarantees publish intent is not lost after transaction commit**, given proper relay/monitoring.
- **Outbox does not eliminate duplicate deliveries on its own**.
- Consumers should still use an **inbox** or idempotency by `event_id`.
- `event_id` must be **stable**, never generating a fresh UUID on every retry of the same business event.
- Systems must monitor backlog size, unpublished row age, send failures, and replay capability.

End-to-end diagram:

~~~mermaid
flowchart LR
    A["Client retry: idempotency key"] --> B["API: DB transaction"]
    B --> C["UNIQUE business key"]
    B --> D["Idempotency receipt"]
    B --> E["Outbox event"]
    E --> F["Relay (may resend)"]
    F --> G["Broker at-least-once"]
    G --> H["Consumer transaction"]
    H --> I["Inbox UNIQUE consumer + event"]
    H --> J["Downstream DB mutation"]
    C --> K["Uniqueness / conflict metrics"]
    D --> K
    I --> K
~~~

### 12.1. "Exactly Once" Must Be Stated with Exact Boundaries

Some platforms advertise *exactly-once processing* within one engine or one transaction boundary. Across **APIs, databases, brokers, and external services**, never extrapolate that into claiming **every physical side effect is guaranteed to occur once**.

Different layers achieve different guarantees:

| Mechanism | Achievable Guarantee | What It Does Not Automatically Guarantee |
|---|---|---|
| `UNIQUE/PRIMARY KEY` | No two rows with the same business key in the table/scope | That clients won't retry; that external non-DB effects won't repeat |
| Idempotency receipt + DB transaction | Retrying the same valid request key adds no extra DB mutation | That two different request keys aren't the same intent |
| Inbox + DB transaction | One consumer executes DB effects once per event identity | That external emails/APIs execute once |
| Outbox + relay | Business commit includes publish intent, enabling retries | That the broker delivers zero duplicates |
| Provider idempotency + reconciliation | Reduces external duplicate-effect risk and verifies state | Absolute guarantees if the provider lacks a matching contract |

Aim for **"business effects execute once per verified identity, with replayability and auditability"** and state the **exact boundaries** of every guarantee.

## 13. TTL, Retries, and Handling Ambiguous States

### 13.1. If the HTTP Response Is Lost After COMMIT

The client does not know whether the operation succeeded. The client should **retry using the same key and same payload** so the server returns the stored receipt. If the client generates a fresh key after every timeout, the system cannot recognize it as the same request; business uniqueness must handle the conflict or provide status verification by business ID.

### 13.2. If the Transaction Rolls Back

If claim, mutation, and receipt share one transaction that **has not committed**, everything rolls back. Retries with the same key can safely reclaim and execute. Never write "SUCCESS" into a cache while the DB transaction can still roll back; cache and ground-truth data will diverge.

### 13.3. If `PENDING` Committed Yet the Worker Died

Some architectures split `CLAIM` and `EXECUTE` across multiple transactions for long-running work. Those require:

- `lease_until`, `owner_id`, or fencing tokens/versions.
- A rule that **only one owner executes** at a time, even across lease expiration.
- A recovery workflow to determine whether side effects already occurred.
- Transactions or idempotency in downstream systems; never blindly retry irreversible effects.

**An expired lease does not prove prior effects did not happen.** For payment gateways, query transaction status via `payment_operation_id` before deciding whether to call again.

### 13.4. When Idempotency Key TTL Expires

If receipts are purged after 24 hours, a retry arriving after 48 hours may look like a **new request**. That is dangerous if the operation causes non-repeatable effects. Many systems must retain **business IDs, operation IDs, or long-lived reconciliation ledgers** to protect against post-expiry duplicates.

TTL should derive from:

- Maximum retry window of clients, queues, brokers, and workflows.
- Business impact risk of the operation.
- Ability to query transaction status at source/partner systems.
- Retention and security policies.

**Never set a tiny TTL just to save storage** and assume all late retries are safe new operations.

## 14. Integrating with Data Profiling and Pipeline Monitoring

Preventing duplicates successfully does not mean **overall data quality is spotless**. For example, a client resending the same key with a differing amount must be rejected; no duplicate row was written, yet it remains an **idempotency contract error** to measure.

Dashboard metrics to include:

| Metric | Formula / Unit | Meaning |
|---|---|---|
| **Replay rate** | Replayed requests matching fingerprint / applicable total requests | Frequency of safely handled retries |
| **Idempotency key mismatch rate** | Requests reusing a key with differing fingerprint / total requests | Client bug or anomalous behavior |
| **Business key conflict count** | New attempts hitting business `UNIQUE` | Potential accidental duplication or valid pre-existing operation |
| **Persisted key duplicate count** | Repeated business-key groups in snapshot | Expected to be **0** in properly constrained tables |
| **Receipt replay latency** | Latency retrieving stored results vs. SLA | Monitors API quality |
| **Inbox duplicate delivery count** | Events skipped by inbox as already processed / received events | Redelivery frequency at consumer |
| **Outbox pending age** | Age of unpublished outbox rows | Detects risk of events failing to reach downstream |
| **Unknown/in-flight operation count** | Operations still inconclusive past deadline | Measures recoverability and consistency |
| **Key evaluation coverage** | Rows with eligible business keys / in-scope rows | Connects uniqueness with completeness |

When presenting rates, record **window, timezone, cohort/tenant, operation, `evaluated_at`, snapshot, and rule/idempotency policy version**. For example, 2/8 replays = 25% in our sample dataset is **not a universal default rate or alert threshold**.

Sample alerts:

- **CRITICAL:** two settled transactions share `payment_operation_id` yet produced two independent debit entries.
- **HIGH:** key mismatches spike right after a new client release; unresolved business-key conflicts.
- **WARNING:** replay rate or inbox duplicate deliveries rise sharply relative to the same source's baseline.
- **UNKNOWN:** overdue PENDING receipts where external-system execution status is undetermined.

Never mark incidents "resolved" by **hiding or deleting duplicate logs**. Preserve **duplicate-prevention evidence** to investigate sources, retry health, and risks of lost or replayed business events.

## 15. Layered Fault Diagnosis

| Symptom | Primary Hypothesis | Action |
|---|---|---|
| `duplicate key value violates unique constraint` | Client used a new key for the same business entity, or two writers raced | Inspect grain, business ID, idempotency key, and prior outcome |
| Multiple calls with same key and same hash | Normal retry/redelivery | Replay receipt; monitor rate and retry root cause |
| Same key yet different hash | Client reused key for a new intent, or canonicalization changed | Return mismatch, do not overwrite; check schema/version |
| Receipt says COMPLETED yet business row missing | Claim/receipt and mutation were not atomic, or manual tampering | Consistency incident, audit, and recovery |
| Business row exists yet outbox event missing | Outbox written outside transaction, or legacy code path unmigrated | Reconcile and fix transaction boundary |
| Outbox delivers duplicates to broker | Relay retried after timeout/crash | Inbox/idempotent consumer; count duplicate deliveries |
| Inbox recorded yet downstream DB unchanged | Inbox and mutation split transactions, or handler swallowed error | Check rollback and recovery logic |
| Expired TTL caused re-execution of old effect | Missing durable business-ID guard | Extend protection policy or long-term reconciliation |
| `ON CONFLICT DO UPDATE` altered amount on retry | Conflated upsert with idempotency | Separate creation from versioned update operations |
| `SELECT` then `INSERT` occasionally creates 2 rows | Race condition, missing unique constraint | Protect with constraint/transaction |

**Crucial point:** a system with **0 duplicate rows in the final table** yet **many rejected requests or lost events** still has DATA_QUALITY issues. Healthy uniqueness must pair with **completeness of operations**, consistency between receipts and effects, accuracy of written values, and timeliness of processing.

## 16. Pre-Deployment Checklist for Duplicate Prevention

A production rollout plan should cover these steps:

1. **Survey grain and keys**: is there truly one row per entity? Which keys stay stable across retries?
2. **Data profiling**: measure NULL keys, duplicate groups, excess rows, and payload conflicts before adding constraints.
3. **Lock down key scope**: are tenant/source/operation/time part of identity?
4. **Define normalization**: numeric types, Unicode, whitespace, units, default fields; version the policy.
5. **Clean historical data with evidence**: never auto-delete conflicting records solely via `ROW_NUMBER()=1`.
6. **Create constraints/indexes**: assess lock risk, migration impact, and performance on large tables; pick a safe rollout strategy.
7. **Design idempotency receipts**: fingerprints, result replay, 409 mismatches, TTL, authorization, retention.
8. **Protect concurrency**: test two simultaneous requests with the same key; one claims successfully, the other replays or waits.
9. **Fault/crash testing**: crash before commit, after commit before response, after publish before ACK, two consumers on the same event.
10. **Integrate outbox/inbox** if brokers or external side effects exist; define atomicity boundaries.
11. **Measure metrics**: replays, mismatches, business conflicts, missing keys, inbox duplicates, outbox backlog.
12. **Rollback and incident plan**: owner, schema/operation version, audit, reconciliation of emitted effects.

Avoid forcing new constraints onto dirty production data without a migration plan; when a migration fails, know **which groups duplicate and why** before deciding to delete or merge.

## 17. Practice Exercise

A warehouse-receipt creation API has this contract:

- One current receipt has business key **`(warehouse_id, receipt_no)`**.
- Idempotency key scope is **`(tenant_id, operation, request_key)`**, operation = `CREATE_RECEIPT`.
- Fingerprint includes **warehouse_id, receipt_no, supplier_id, quantity** after canonicalization.
- Same key + fingerprint → replay stored result; same key yet different fingerprint → **409**.
- Two different request keys still must not create two receipts sharing the same business key.

Ordered request sequence:

| Call | Tenant | `request_key` | `warehouse_id` | `receipt_no` | `supplier_id` | qty | Notes |
|---|---|---|---|---|---|---:|---|
| B1 | T1 | K1 | W1 | N001 | S01 | 10 | Initial create |
| B2 | T1 | K1 | W1 | N001 | S01 | 10 | Retry |
| B3 | T1 | K1 | W1 | N001 | S01 | 12 | Modified quantity while keeping key |
| B4 | T1 | K2 | W1 | N001 | S01 | 10 | New key, same business receipt |
| B5 | T1 | K3 | W2 | N001 | S01 | 10 | Different warehouse |
| B6 | T2 | K1 | W1 | N001 | S02 | 7 | Different tenant |
| B7 | T1 | K3 | W2 | N001 | S01 | 10 | Retry of B5 |
| B8 | T1 | K4 | W1 | N002 | S01 | 15 | New receipt |

Assume `warehouse_id` is **globally managed**, so `(warehouse_id, receipt_no)` may be created **only once system-wide**, independent of tenant. If a real contract treats T1's W1 and T2's W1 as two distinct warehouses, update the business key to include namespace/tenant before scoring.

**Requirements**

1. Assign each call B1–B8 an outcome: `CREATED`, `REPLAY`, `KEY_REUSE_MISMATCH`, or `BUSINESS_KEY_CONFLICT`.
2. After eight requests, how many **distinct warehouse receipts** exist? Compute replay rate and business-conflict rate.
3. Why must B3 not be treated as a **valid update** to B1?
4. B4 has a fresh idempotency key; why does the system still need a business `UNIQUE` constraint?
5. Write PostgreSQL DDL for the business-key table and idempotency-key table at the stated scopes.
6. Two concurrent B1 requests both observe `SELECT COUNT(*) = 0`. What can happen **without** `UNIQUE`? **With** `UNIQUE`, what must the API still handle?
7. Consumer `inventory-v1` receives `event_id=EV55` twice, and consumer `reporting-v1` also receives EV55. What key should the inbox use so it does not wrongly block `reporting-v1`?
8. When an API commits an order/receipt yet crashes before emitting the event, which pattern prevents losing publish intent?
9. If the API receives a retry with the **same key** after the receipt's TTL expired, can it safely treat it as a brand-new operation by default?
10. List at least **eight metadata fields** to store for investigating and reproducing duplicate prevention.

### Suggested Answers

1. **B1 CREATED; B2 REPLAY; B3 KEY_REUSE_MISMATCH; B4 BUSINESS_KEY_CONFLICT; B5 CREATED; B6 BUSINESS_KEY_CONFLICT; B7 REPLAY; B8 CREATED.** B6 has a different tenant so idempotency key K1 does not collide at the request layer, yet global business key `(W1,N001)` already exists from B1.
2. **3 receipts** were created: `W1/N001`, `W2/N001`, `W1/N002`. Replay rate = **2/8 = 25%**; business conflict rate = **2/8 = 25%**.
3. Because the same idempotency key must represent the same **immutable intent**; changing quantity from 10 to 12 alters the fingerprint. To adjust quantity, use a separate **`UPDATE_RECEIPT` operation** with authorization and version checks.
4. Idempotency keys only detect retries of the same request key; B4 is a **new request** with key K2 targeting the same receipt N001 at W1. Business `UNIQUE` protects entity invariants.
5. Example:

~~~sql
CREATE TABLE warehouse_receipts (
    warehouse_id TEXT NOT NULL,
    receipt_no TEXT NOT NULL,
    supplier_id TEXT NOT NULL,
    quantity BIGINT NOT NULL CHECK (quantity >= 0),
    PRIMARY KEY (warehouse_id, receipt_no)
);

CREATE TABLE receipt_commands (
    tenant_id TEXT NOT NULL,
    operation TEXT NOT NULL,
    request_key TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    result_code TEXT,
    response_code INTEGER,
    PRIMARY KEY (tenant_id, operation, request_key)
);
~~~

Real deployments also require `NOT NULL`, access controls, timestamps, versions, receipt results, transaction boundaries, and TTL policies.

6. **Without UNIQUE:** both transactions can INSERT and commit, creating duplicates. **With UNIQUE:** one INSERT succeeds while the other encounters conflict or `DO NOTHING`; the API must distinguish **same intent vs. different intent**, returning the stored receipt or reporting a business conflict per rules.
7. The inbox key is **`(consumer_id, event_id)`**: `inventory-v1/EV55` and `reporting-v1/EV55` are two valid independent effects, each consumer executing its own effect once.
8. Write an **outbox event in the same transaction as the business mutation**, then have a relay read and publish; consumers still need an inbox because the relay may resend after crashes.
9. **No.** The old operation may have already produced side effects; check business IDs/operation IDs, retention/reconciliation, and TTL contracts rather than relying solely on receipt deletion.
10. Examples: `tenant_id`, `operation`, `idempotency_key`, `payload_fingerprint`, `canonicalization_version`, `business_key`, `source_system`, `request_at`, `evaluated_at`, `result_code`, `response_code`, `receipt_version`, `attempt_id`, `retry_count`, `event_id`, `transaction_id`, `owner`, `reason_code`, `retention_expires_at`.

## 18. Key Takeaways

- **UNIQUE/PRIMARY KEY** protects **persisted data** by grain and key scope; **idempotency keys** protect **the same processing intent** from triggering side effects multiple times.
- Use **business keys** and **request keys** together: same request key with a differing payload is a **mismatch**, while a different request key colliding on an existing business key is a **business conflict**.
- **SELECT-then-INSERT is unsafe** against race conditions; use constraints, transactions, and explicit conflict handling.
- For single-DB operations, **claim + mutation + receipt in one transaction** lets post-COMMIT retries read the stored result and post-ROLLBACK retries execute safely.
- **Inbox** prevents duplicate consumer DB effects; **outbox** avoids losing publish intent after commit. Both require stable identities, retries, and monitoring.
- **Never promise end-to-end exactly-once across all systems** without proof of transaction boundaries and idempotency on every external effect.
- Measure **replays, key mismatches, business conflicts, key coverage, outbox backlog, and inbox duplicates** with clear numerators, denominators, snapshots, and policy versions.

In **DATA_QUALITY**, effective duplicate prevention is more than rejecting a second row. It is about **identifying the right entity and intent**, protecting invariants at write time, storing replayable outcomes, handling retries/crashes/concurrency deterministically, and keeping audit trails to verify completeness, validity, accuracy, consistency, uniqueness, and timeliness across the entire pipeline.
