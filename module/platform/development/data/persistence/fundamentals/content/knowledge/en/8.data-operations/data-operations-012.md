# Determining Idempotency of Each Write Operation

## 1. Why might a write request be executed multiple times?

A user clicks "Confirm Payment." The Java application sends the request to the database and gets a timeout response. At timeout time, at least two possibilities exist:

- The transaction failed before commit: no change was confirmed.
- The transaction committed, but the success acknowledgment never reached Java or the browser.

If the client resends the same operation, will the system create a second order, charge twice, or send two notifications? To answer that, we must determine the **idempotency** of the write operation itself and of **all business side effects** it triggers.

This lesson belongs to the **Data Operations** chapter of the `DATA_PERSISTENCE_FUNDAMENTALS` module. It helps learners translate business requirements into durable write rules, choose schemas, queries, indexes, and Java persistence boundaries, and handle transactions, isolation, concurrency, connection errors, schema evolution, security, backups, and performance.

### Learning objectives

After this lesson, you can:

1. Classify whether an `INSERT`, `UPDATE`, `DELETE`, `UPSERT`, or multi-step operation is idempotent.
2. Distinguish final data state from HTTP responses and side effects such as emails, outbox events, audits, and payments.
3. Design `request_id`/idempotency keys, `UNIQUE` constraints, and durably persisted outcomes for safe retries.
4. Explain behavior after a timeout right at `COMMIT` without assuming the transaction failed.
5. Implement concurrency-controlled flows in PostgreSQL and Java/JDBC.
6. Write tests simulating duplicate requests, altered payloads, concurrent writes, and mid-step failures.

## 2. Exact definition: repeating an operation does not change state further

For an operation `f` applied to state `S`, the familiar mathematical formulation is:

\[
f(f(S)) = f(S)
\]

This means **reapplying the same operation with the same intent** produces no further change in the observed state compared to applying it once. In real applications, however, you must specify **which state** counts:

- Just one hot DB row?
- Business rows plus history, outbox, and balances?
- The whole system including external data stores, emails, and payment APIs?

An `UPDATE` might keep the main column's value identical on the second run yet still refresh `updated_at`, increment `version`, write an audit entry, or fire a trigger. Hence, **single-column idempotency does not imply business-level idempotency**.

### 2.1. Two easily confused operations

Suppose `quantity = 10`:

```sql
-- A: Assign an absolute value
UPDATE inventory SET quantity = 12 WHERE sku = 'BOOK-JAVA';

-- B: Apply a relative increment
UPDATE inventory SET quantity = quantity + 2
WHERE sku = 'BOOK-JAVA';
```

- Run A once: `quantity = 12`. Run A a second time: still `12`. **A is idempotent with respect to quantity**, assuming no other effects.
- Run B once: `quantity = 12`. Run B a second time: `14`. **B is not idempotent**.

The difference is between **"set target state"** and **"apply a new delta."** Even target-state operations still require examining preconditions, side effects, and how the system separates an old request from a new intent.

### 2.2. Idempotency does not require returning the same status code

Two `DELETE /tickets/42` calls might respond:

```text
First call:   204 No Content  -> record removed
Second call:  404 Not Found   -> record still absent
```

This can still be idempotent with respect to **resource state**. Differing HTTP status codes do not invalidate idempotency. If an API contract wants retries to return the exact same ID, body, and status code as the first call, you must add a response-persistence mechanism (*response replay*).

Likewise, an operation that is not naturally idempotent can become **safe to retry with the same request ID** via deduplication and replaying the stored outcome. Those are related yet distinct perspectives.

## 3. Classification table by write operation type

The table below assumes no extra triggers, audits, or side behaviors unless noted.

| Operation | Run twice with identical input | Idempotent on target state? | Points to verify |
| --- | --- | --- | --- |
| `INSERT` new row with DB-generated ID | Usually creates two distinct rows | No | Needs a business key or idempotency key |
| `INSERT` with same PK, DB rejects collision | Second attempt fails | Source state unchanged afterward | Handle error / reconcile; never treat every conflict as success |
| `INSERT ... ON CONFLICT DO NOTHING` | Duplicate skipped without adding row | Usually yes for target row | Could payload mismatch or other effects be ignored? |
| `UPDATE ... SET status = 'PAID'` | `status` stays `PAID` | Possibly at column level | Do triggers, `version`, `updated_at`, or outbox repeat? |
| `UPDATE ... SET quantity = quantity + 1` | Increments twice | No | Must identify same intent on retries |
| `UPDATE ... SET updated_at = CURRENT_TIMESTAMP` | Timestamp changes per run | No | Do not treat this as a no-op repeat |
| `UPDATE ... SET version = version + 1` | Version increments every time | No | CAS stops stale writes but does not replay outcomes |
| `DELETE FROM ... WHERE id = ?` | Second call finds no row to delete | Usually yes on final row set | Triggers, side effects, and HTTP policies may differ |
| Unconditional soft delete `SET deleted_at = CURRENT_TIMESTAMP` | Timestamp changes on retry | No | Add `WHERE deleted_at IS NULL` to write only once |
| `UPSERT` setting fixed values | Depends on conflict branch | Conditionally | Does `DO UPDATE` bump counters, timestamps, or triggers? |
| Posting money to a ledger as a new entry | Two runs create two transactions | No | Request key, unique constraint, and save outcome in transaction |
| Sending email or calling payment API | Can trigger two external effects | Not by default | Needs downstream idempotency or deduplication |

**There is no rule that "DELETE is always idempotent" or "PUT is always safe" if you ignore business side effects.** The HTTP method expresses intended contract; actual code and external state determine the real outcome.

## 4. Separating "business intent" from "request attempt"

A user might genuinely want to increase stock twice by `+5` each time. Conversely, a single `+5` that timed out and gets retried by the client represents **the same intent** and must add only once.

If deduplication checks only `sku` and `delta`, the system cannot distinguish those two cases.

### 4.1. Three identifiers with distinct roles

| Identifier | Meaning | Example |
| --- | --- | --- |
| `aggregate_id` | Target business entity | `sku = BOOK-JAVA` |
| `request_id` / `idempotency_key` | One specific **logical write intent** | `f5a6...` |
| `event_id` | One event record for publishing/consuming | `event-873` |

Adding `+5` on Monday and `+5` on Tuesday must use **two distinct request IDs**. If Monday's request times out and retries, keep **the same request ID**.

Generate the idempotency key once per intent and keep it fixed across retries—never generate a fresh UUID inside each client retry attempt. Also **scope** keys by user, tenant, operation type, or endpoint so user A's key cannot collide with user B's namespace.

### 4.2. Payloads must be verified

Suppose request key `R1` first carries:

```json
{"sku":"BOOK-JAVA","delta":5}
```

A subsequent call reuses `R1` with payload:

```json
{"sku":"BOOK-JAVA","delta":50}
```

That is not the same intent. Return a conflict per contract and **never** silently replay the `+5` result as if `+50` had run. Store normalized business fields or a fingerprint of the canonicalized request. Hashing raw JSON bytes can vary with whitespace or key ordering despite identical meaning; conversely, flawed canonicalization can conflate genuinely different payloads.

Bound idempotency-key retention based on retry windows, reconciliation needs, and business lifecycles. **Purging keys too early lets a very late retry execute as a brand-new request**.

## 5. INSERT: creating records is non-idempotent by default

Support-ticket table example:

```sql
CREATE TABLE tickets (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    owner_id   BIGINT NOT NULL,
    request_id UUID NOT NULL,
    title      VARCHAR(200) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_ticket_request UNIQUE (owner_id, request_id),
    CONSTRAINT ck_ticket_owner CHECK (owner_id > 0),
    CONSTRAINT ck_ticket_title CHECK (length(btrim(title)) > 0)
);
```

Without `UNIQUE(owner_id, request_id)`, the same request can generate two IDs and two records. The unique constraint guards **the same intent** identified by the key; it still allows a user to intentionally create another ticket with the same title using a new key.

An insert pattern:

```sql
INSERT INTO tickets (owner_id, request_id, title)
VALUES (:owner_id, :request_id, :title)
ON CONFLICT (owner_id, request_id) DO NOTHING
RETURNING id, title, created_at;
```

`:...` are conceptual placeholders; plain JDBC uses `?`.

- On new creation, `RETURNING` gives the inserted row details.
- On conflict with `DO NOTHING`, **no rows return**; the service must fetch the existing row and verify owner and title/payload.
- Never use `SELECT MAX(id)` to guess old or new request IDs.
- Inside an uncommitted transaction, an ID from `RETURNING` does not mean the change is durably confirmed.

If storing creation keys in a separate idempotency table, ensure the ticket row and result record commit **atomically**. Committing the ticket first and recording the key later leaves a crash window that allows duplicates on retry.

## 6. UPDATE: separating absolute assignment, relative arithmetic, and preconditions

### 6.1. Assigning an absolute value

```sql
UPDATE tickets
SET title = 'Unable to log in'
WHERE id = :ticket_id AND owner_id = :owner_id;
```

Without triggers, version bumps, timestamp updates, or extra audits, repeating this keeps `title` at the same value. The following, however, **differs**:

```sql
UPDATE tickets
SET title = 'Unable to log in',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :ticket_id;
```

It keeps `title` the same while **changing `version` and `updated_at`** on every run. If each update emits `TicketUpdated`, consumers also see two distinct events. Inspect the entire state domain.

### 6.2. Relative increments/decrements

```sql
UPDATE inventory_items
SET quantity = quantity + :delta
WHERE sku = :sku;
```

Addition is **not idempotent** whenever `delta ≠ 0`. The SQL statement is atomic in the DB, yet single-execution atomicity does not prevent executing **twice**.

For money credits, loyalty points, or inventory deductions, identify each adjustment with a request ID or ledger entry ID and persist it in the same transaction as the value change.

### 6.3. Is optimistic locking enough?

```sql
UPDATE inventory_items
SET quantity = quantity + :delta,
    version = version + 1
WHERE sku = :sku
  AND version = :expected_version;
```

Version preconditions detect edits against stale state. After the first attempt succeeds, retrying with the old version updates 0 rows. However, 0 rows can mean **our earlier request already succeeded** or **someone else modified the row**. You cannot tell which solely from 0 affected rows.

**Optimistic locking solves version conflicts; idempotency keys solve repeating the same intent.** They complement rather than replace each other.

### 6.4. Setting business status

```sql
UPDATE orders
SET status = 'PAID'
WHERE id = :order_id AND status = 'DRAFT';
```

Repeating after the first run affects 0 rows; `status` remains `PAID`. Still, an app must not see `PAID` and blindly assume a specific payment request succeeded: the order might have been paid by a different transaction, amount, or method. To reconcile a specific payment attempt, store `payment_request_id` or equivalent tied to that transaction and guard side effects.

## 7. DELETE: physical deletion, soft deletion, and repeated deletes

### 7.1. Hard delete

```sql
DELETE FROM tickets
WHERE id = :ticket_id AND owner_id = :owner_id;
```

After the first delete succeeds, the row is gone. A second run typically deletes 0 rows, leaving **the final table state unchanged**. Yet check:

- Did `ON DELETE CASCADE` delete child records on the first call?
- Did a delete trigger send notifications, write audits, or invoke external logic?
- Should the client know whether the record previously existed?
- Does the record linger in caches, search indexes, or backups after DB deletion?

For end-to-end delete idempotency, you may need a command ID and coordinated cleanup across external systems. **Deleting from one DB does not erase all copies.**

### 7.2. Soft delete

This statement mutates the timestamp on every repeat:

```sql
UPDATE tickets
SET deleted_at = CURRENT_TIMESTAMP
WHERE id = :ticket_id;
```

Guarding the first deletion:

```sql
UPDATE tickets
SET deleted_at = CURRENT_TIMESTAMP
WHERE id = :ticket_id
  AND deleted_at IS NULL;
```

Subsequent runs affect 0 rows, leaving `deleted_at` untouched. That is idempotent **with respect to row data** assuming no extra side effects. If the API must return the original deletion timestamp, read current state or store the key-scoped response.

### 7.3. Delete then recreate with the same ID/business key

Idempotency does not make an unconditional `DELETE` safe across arbitrary interleaved operations:

```text
A: DELETE /resources/42 -> deletes old record
B: CREATE resource 42 -> new record with same business ID
A: retry DELETE /resources/42 -> accidentally deletes the new record
```

If key reuse is allowed, add a version/generation ID, `If-Match`/ETag preconditions, or idempotency records to identify the exact target generation. Idempotency usually holds for **reapplying the same operation against matching state**, not arbitrary interleaved histories.

## 8. UPSERT: behavior depends on the update branch

`INSERT ... ON CONFLICT DO UPDATE` fits when the goal is "set catalog data to desired state":

```sql
INSERT INTO product_catalog (external_id, name, price)
VALUES (:id, :name, :price)
ON CONFLICT (external_id) DO UPDATE
SET name = EXCLUDED.name,
    price = EXCLUDED.price;
```

Repeating the same input keeps `name` and `price` steady. Yet if you add:

```sql
SET stock = product_catalog.stock + EXCLUDED.stock
```

retrying adds stock multiple times. Likewise, if the conflict branch unconditionally bumps `updated_at`, increments `revision`, or fires triggers, total state is not idempotent.

With `DO NOTHING`, the statement skips a second write yet still needs **comparison against existing content**. Matching key with differing values is a conflict error, not success.

### 8.1. Idempotent "set" differs from "merge"

A catalog sync API might receive updates carrying `catalog_version`. If v3 and v2 arrive out of order, overwriting blindly without version checks can **regress data from v3 back to v2**. Add source-ordering rules, monotonic versions, or sequence checks to block stale replays.

Idempotency on resending **the exact same request** differs from monotonicity across **different requests** arriving out of order.

## 9. Designing deduplication keys and stored outcomes

A general design can use an `idempotency_requests` table storing identity, scope, operation, payload fingerprint, and result.

```sql
CREATE TABLE idempotency_requests (
    tenant_id    BIGINT NOT NULL,
    operation    VARCHAR(80) NOT NULL,
    request_key  UUID NOT NULL,
    payload_hash BYTEA NOT NULL,
    http_status  INTEGER,
    response_body JSONB,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at   TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, operation, request_key),
    CONSTRAINT ck_idempotency_response
        CHECK (
            (http_status IS NULL AND response_body IS NULL)
            OR
            (http_status IS NOT NULL)
        )
);
```

Key design considerations:

- `tenant_id`, `operation`, and `request_key` form the namespace. Adjust scoping when per-user or per-endpoint isolation is required.
- `payload_hash` must hash a **canonically normalized request**, never omitting business-significant fields. Avoid hashing raw tokens/secrets if logging could expose inputs.
- `http_status` and `response_body` allow replaying confirmed responses. Not all APIs need full HTTP bodies saved; storing `resource_id` and minimal result fields often suffices.
- `expires_at` sets key retention. Purge records only once late retries cannot cause unintended duplicates, or when an independent business unique key protects against them.
- This schema permits a new row to have `NULL` outcomes **inside an uncommitted transaction**; valid execution populates the outcome before committing. Never commit a "processing" row without an explicit lease/recovery protocol.

For multi-minute workflows spanning systems, use states like `PROCESSING/COMPLETED/FAILED` with leases. That requires *fencing tokens*, timeouts, lease renewals, and dead-worker recovery; a bare `PROCESSING` column cannot prevent two workers from running side effects simultaneously.

## 10. Claim → execute → save result → commit protocol

For operations confined strictly to **the same database**, a reliable pattern is:

```mermaid
flowchart TD
    A[Receive request with stable key] --> B[Begin transaction]
    B --> C[INSERT claim with UNIQUE key]
    C --> D{Claim succeeded?}
    D -- Yes --> E[Execute business mutation]
    E --> F[Save result for key]
    F --> G[COMMIT]
    G --> H[Return result]
    D -- No --> I[Read committed result]
    I --> J{Payload matches?}
    J -- No --> K[Return conflict]
    J -- Yes --> L[Return stored result]
```

Crucial point: **claim, business mutation, and stored result must commit atomically**. In PostgreSQL, a unique conflict with an in-flight transaction makes the second attempt wait for the first transaction's outcome. Once the first commits, the second queries the committed row via a fresh SQL statement at an appropriate isolation level such as `READ COMMITTED`.

If the first transaction rolls back, its claim vanishes too; another attempt can claim the key and execute once. If commit succeeded while the response dropped, key and result persist for retries to read.

### 10.1. Three cases when contending on the same key

| Situation | Safe outcome |
| --- | --- |
| Attempt A in flight, B arrives with same key | Wait/serialize on unique constraint or report in-progress per protocol |
| A rolls back before commit | Claim and changes vanish; B can execute |
| A commits but response times out | B reads saved outcome and replays it without re-applying changes |

When using `ON CONFLICT DO NOTHING`, under PostgreSQL `READ COMMITTED`, conflict checks and statement snapshots can diverge under concurrency. Therefore, once you detect the key exists, **read the result in a subsequent statement** rather than folding everything into one complex statement assuming the conflicting row is visible in the initial snapshot.

### 10.2. "Claiming the key" and "committing the outcome" must not drift apart

Dangerous design:

```text
Transaction 1:
    INSERT idempotency_key
    COMMIT

Call business service:
    credit balance or create order

Transaction 2:
    save result
    COMMIT
```

A crash after Transaction 1 leaves a key with no result. Retries see the key and cannot tell whether to execute, wait, or fail. Without clear lease/recovery mechanics, requests get stuck.

Conversely, **executing business work and recording the key in a later transaction** leaves a crash window allowing a retry to run twice. Keep them in the same DB transaction, or use a **distributed workflow** with explicit states, reconciliation, and downstream idempotency.

## 11. PostgreSQL example: safely incrementing stock by request ID

Scenario: inventory holds `quantity = 10`; each request sends `tenant_id`, `request_key`, `sku`, and `delta`. A retried `+5` must add only once; a distinct `+5` request must add once more.

### 11.1. Resource and command-log schema

```sql
CREATE TABLE inventory_items (
    tenant_id BIGINT NOT NULL,
    sku       VARCHAR(80) NOT NULL,
    quantity  BIGINT NOT NULL CHECK (quantity >= 0),
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE stock_commands (
    tenant_id       BIGINT NOT NULL,
    request_key     UUID NOT NULL,
    sku             VARCHAR(80) NOT NULL,
    delta           BIGINT NOT NULL CHECK (delta <> 0),
    quantity_after  BIGINT CHECK (
        quantity_after IS NULL OR quantity_after >= 0
    ),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, request_key),
    FOREIGN KEY (tenant_id, sku)
        REFERENCES inventory_items (tenant_id, sku)
);

INSERT INTO inventory_items (tenant_id, sku, quantity)
VALUES (7, 'BOOK-JAVA', 10);
```

Recording `sku` and `delta` in the command table catches key reuse with different payloads. `quantity_after` records the outcome of **the first execution**, which differs from current stock once later commands run.

Here `quantity_after` may temporarily be `NULL` inside the claiming transaction; the service **must populate it before committing**. If multiple components can write to this table directly, tighten protection with stored procedures, DB grants, or completion checks to forbid committing rows with null results.

### 11.2. Claiming via the unique constraint

```sql
INSERT INTO stock_commands (tenant_id, request_key, sku, delta)
VALUES (:tenant_id, :request_key, :sku, :delta)
ON CONFLICT (tenant_id, request_key) DO NOTHING
RETURNING request_key;
```

- Returns one row: this request claimed the key and **is authorized** to apply the change in the same transaction.
- Returns no rows: another request already claimed the key; **do not modify stock**. Query the committed row and verify payload.
- Never open a second transaction to update stock after committing the claim; that breaks atomicity.

After a successful claim:

```sql
UPDATE inventory_items
SET quantity = quantity + :delta
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND quantity + :delta >= 0
RETURNING quantity;
```

If zero rows return, the command cannot complete (missing SKU or negative stock); roll back **including the claim**. `BIGINT` arithmetic overflow raises a DB error and must also roll back.

Finally, record the outcome:

```sql
UPDATE stock_commands
SET quantity_after = :actual_quantity_after
WHERE tenant_id = :tenant_id
  AND request_key = :request_key
  AND quantity_after IS NULL;
```

Commit only when exactly one row updates. All steps must share one transaction and connection.

### 11.3. Read path when the key already exists

```sql
SELECT sku, delta, quantity_after
FROM stock_commands
WHERE tenant_id = :tenant_id
  AND request_key = :request_key;
```

The service compares `sku` and `delta` against the incoming payload. On mismatch, return conflict. On match with populated `quantity_after`, return the saved outcome **without adding again**.

`stock_commands` also acts as a command ledger here. It will not capture every inventory mutation if another write path bypasses the keyed flow. Production systems should restrict write privileges and funnel inventory changes through one consistent boundary.

## 12. Java 17/JDBC: processing each key exactly once in the DB

The code below assumes PostgreSQL, the Section 11 DDL, `READ COMMITTED` isolation, and a single `Connection` across all statements. It demonstrates **atomicity between command logging and inventory mutation**. Because `quantity` is `BIGINT`, overflow is caught by the DB and rolled back.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.UUID;
import javax.sql.DataSource;

public final class IdempotentInventoryService {
    private final DataSource dataSource;

    public IdempotentInventoryService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public long adjust(
            long tenantId, UUID requestKey, String sku, long delta)
            throws SQLException {

        if (tenantId <= 0 || requestKey == null
                || sku == null || sku.isBlank() || delta == 0) {
            throw new IllegalArgumentException("Invalid request");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setTransactionIsolation(
                    Connection.TRANSACTION_READ_COMMITTED);
            connection.setAutoCommit(false);

            try {
                boolean claimed;
                try (PreparedStatement statement =
                        connection.prepareStatement("""
                            INSERT INTO stock_commands
                                (tenant_id, request_key, sku, delta)
                            VALUES (?, ?, ?, ?)
                            ON CONFLICT (tenant_id, request_key) DO NOTHING
                            RETURNING request_key
                            """)) {
                    statement.setLong(1, tenantId);
                    statement.setObject(2, requestKey);
                    statement.setString(3, sku);
                    statement.setLong(4, delta);

                    try (ResultSet rows = statement.executeQuery()) {
                        claimed = rows.next();
                    }
                }

                if (!claimed) {
                    long previousQuantity;
                    try (PreparedStatement statement =
                            connection.prepareStatement("""
                                SELECT sku, delta, quantity_after
                                FROM stock_commands
                                WHERE tenant_id = ? AND request_key = ?
                                """)) {
                        statement.setLong(1, tenantId);
                        statement.setObject(2, requestKey);

                        try (ResultSet row = statement.executeQuery()) {
                            if (!row.next()) {
                                throw new SQLException(
                                    "Unable to read existing command");
                            }
                            String originalSku = row.getString("sku");
                            long originalDelta = row.getLong("delta");
                            long quantity = row.getLong("quantity_after");
                            if (row.wasNull()) {
                                throw new SQLException(
                                    "Command has no confirmed result");
                            }
                            if (!sku.equals(originalSku)
                                    || delta != originalDelta) {
                                throw new IllegalStateException(
                                    "Idempotency key reused with different payload");
                            }
                            previousQuantity = quantity;
                        }
                    }
                    connection.commit();
                    return previousQuantity;
                }

                long updatedQuantity;
                try (PreparedStatement statement =
                        connection.prepareStatement("""
                            UPDATE inventory_items
                            SET quantity = quantity + ?
                            WHERE tenant_id = ? AND sku = ?
                              AND quantity + ? >= 0
                            RETURNING quantity
                            """)) {
                    statement.setLong(1, delta);
                    statement.setLong(2, tenantId);
                    statement.setString(3, sku);
                    statement.setLong(4, delta);

                    try (ResultSet row = statement.executeQuery()) {
                        if (!row.next()) {
                            throw new IllegalStateException(
                                "Missing SKU or insufficient stock");
                        }
                        updatedQuantity = row.getLong("quantity");
                        if (row.next()) {
                            throw new SQLException(
                                "Updated more than one SKU");
                        }
                    }
                }

                try (PreparedStatement statement =
                        connection.prepareStatement("""
                            UPDATE stock_commands
                            SET quantity_after = ?
                            WHERE tenant_id = ? AND request_key = ?
                              AND quantity_after IS NULL
                            """)) {
                    statement.setLong(1, updatedQuantity);
                    statement.setLong(2, tenantId);
                    statement.setObject(3, requestKey);
                    if (statement.executeUpdate() != 1) {
                        throw new SQLException(
                            "Unable to store idempotent result");
                    }
                }

                connection.commit();
                return updatedQuantity;

            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }
}
```

### 12.1. Why does this prevent duplicates?

When two requests share the same key concurrently:

1. PostgreSQL enforces the unique constraint on `(tenant_id, request_key)`. At most one transaction commits a claim.
2. The winner writes both the inventory change and `quantity_after` before committing.
3. The second transaction hits conflict/`DO NOTHING`, runs **a fresh SELECT** under `READ COMMITTED`, and observes the committed row.
4. It verifies `sku`/`delta` and returns the stored `quantity_after`. No second stock change runs.

If the winner rolls back before commit, no committed command row exists, so another attempt can claim the key and execute.

### 12.2. Limitations of this example

- Omits mapping `SQLException` to HTTP/error codes, lock timeouts, retry budgets, and telemetry logs.
- Verifying which `tenantId` the caller may act on must happen in the service/API; **never trust client-supplied `tenantId`**.
- Does not handle multi-DB workflows or external side effects. To publish events, write an outbox record in the same transaction and make consumers idempotent.
- `quantity_after` reflects the outcome of the first execution. If callers need **current live stock**, call a dedicated read API; never confuse a replayed historical outcome with a live snapshot.
- If other unkeyed write paths mutate inventory, `adjust` remains deduplicated for its own requests while overall history becomes harder to reconcile.
- Command rows need a retention policy and testing for late retries. Deleting a command row while clients can still retry allows re-execution.
- `READ COMMITTED` works here due to the unique constraint and atomic conditional update; **do not generalize** that it suffices for all multi-row or multi-stream invariants.

### 12.3. Lost commit acknowledgment

If `connection.commit()` succeeded in the DB and the network dropped before Java received the reply, execution enters `catch` and calls `rollback`. **That `rollback` call does not prove commit failed**.

Callers must preserve the request key on retry. If the DB committed, looking up the key returns the first outcome. If it did not commit, the next attempt can claim and run. If the DB is unreachable for reconciliation, return an **unknown outcome** per contract instead of creating a new key and re-running.

## 13. Side effects: DB once does not mean system-wide once

Creating an order might involve:

```text
1. INSERT orders
2. Send confirmation email
3. Call payment gateway
4. Update search index
5. Return HTTP 201
```

Even with `orders` protected by a unique request ID, retrying can send two emails or double-charge if the payment provider lacks matching idempotency.

### 13.1. Transactional outbox

When writing source data, persist an outbox event in **the same transaction**:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Java API
    participant D as DB
    participant W as Outbox Worker
    participant E as Email/Service
    C->>A: POST + request key
    A->>D: BEGIN + claim key + business write + outbox
    D-->>A: COMMIT succeeded
    A-->>C: Committed outcome
    W->>D: Read unpublished outbox
    W->>E: Send event E1
    E-->>W: ACK
    W->>D: Record progress
    Note over W,E: If ACK is lost, E1 may be resent
```

Outbox eliminates the gap where "DB committed but event was never recorded." It **does not automatically provide end-to-end exactly-once delivery**. A worker can deliver successfully and crash before marking the row published.

Consumers should store processed `event_id`s in the same transaction as projection updates, skipping duplicates. When events arrive out of order, also check `aggregate_version`/checkpoints and implement reconciliation.

### 13.2. External payment APIs

When calling a payment gateway, check the provider's contract: whether they support idempotency keys, their scope and retention, timeout/retry rules, and status-lookup APIs by payment ID. A JDBC rollback cannot undo a completed external charge.

A sound pattern records a `payment_intent` in `PENDING` in the DB, coordinates the external call with a stable key, and updates to `SUCCEEDED` or `FAILED` from provider evidence. Webhooks can arrive twice or out of order; handlers need unique keys, conditional state transitions, and reconciliation. In long workflows, intermediate states are part of the contract, not transient bugs to hide.

## 14. Safe retries: only when operations and errors permit

Not every failure should be retried. Sound systems apply **retry policies classified by error type and idempotency**.

| Situation | Suggested behavior |
| --- | --- |
| Missing or invalid input | Return error; do not retry invalid payload |
| Duplicate key, matching payload, committed result exists | Return stored result; do not re-execute |
| Duplicate key, differing payload | Return conflict; do not execute |
| DB raises `UNIQUE` violation not on idempotency key | Handle specific business conflict |
| Deadlock / serialization failure | Roll back and consider bounded retry of **the entire transaction** if safe |
| Timeout before request confirmed sent | Retry with same key per policy |
| Timeout at `COMMIT` | Outcome unknown; reconcile key against authoritative store |
| Broker redelivers event | Consumer checks `event_id` and skips reapplying |
| Payment gateway drops response | Query status / keep key per provider contract |
| DB or downstream overloaded | Bounded retries, backoff with jitter, and circuit breakers where suited |

Unbounded retries crush overloaded systems, increase contention, and amplify outages. Enforce deadlines, attempt caps, and return "processing/outcome unknown" cleanly so clients know how to behave.

### 14.1. Isolation and locking

When concurrent requests share a key, `UNIQUE` is essential. When business invariants **span multiple rows**, you may need pessimistic locks, conditional writes on an invariant-owning row, or `SERIALIZABLE` isolation with transaction retries. An idempotency key alone does not enforce "never oversell," "debits = credits," or "at most one active order per customer"; those require matching constraints and transactions.

### 14.2. Avoiding stale responses

Replaying the initial result helps retries. Yet if a request succeeded at 10:00 and the resource was edited at 10:05, a stale replay at 10:10 must never revert state back to 10:00. Store the old response to **confirm the completed intent**, while current-state read endpoints always serve latest state per contract.

## 15. Idempotency across HTTP, messaging, and background jobs

Three common contexts:

**HTTP APIs.** By HTTP semantics, `PUT` and `DELETE` are designed to be idempotent, while `POST` is not by default. Yet a `PUT` that unconditionally increments `version = version + 1` or emails on every request breaks broader idempotency. For creating `POST`s, use idempotency keys per API contract.

**Message consumers.** Brokers commonly deliver at-least-once. Consumers must never assume an event arrives once; store processed IDs, verify ordering, and update data/markers **atomically** when in the same DB. Deduplicating IDs alone does not solve out-of-order events.

**Scheduled jobs / batches.** A job setting "due status" can be idempotent when each row transitions once conditionally, whereas a job adding "bonus credits to wallets" is not idempotent unless each bonus has a unique ledger ID. Batch checkpoints need an explicit transaction contract: saving a checkpoint before committing data risks skipping rows, while saving after commit risks re-running unless deduplicated.

## 16. Schema evolution, historical data, and key retention

When adding a field to an idempotent API payload, decide whether retries from older clients still represent **the same intent**.

Example:

```json
{"sku":"BOOK-JAVA","delta":5}
```

After schema v2 adds `reason`:

```json
{"sku":"BOOK-JAVA","delta":5,"reason":"RESTOCK"}
```

If `reason` carries business impact, do not silently omit it from payload comparisons. If it is optional metadata with a defined default, canonicalization can normalize by version so old and new requests compare cleanly. Store `schema_version`/operation version or matching comparison rules when needed.

### 16.1. Retention for idempotency keys

Keeping keys forever grows tables and indexes; purging too early risks double-writes on late retries. Balance:

- How long clients or intermediaries might retry requests.
- Maximum duration for multi-step workflows to finish.
- Audit, financial reconciliation, and result-lookup windows.
- Whether **business unique keys** or immutable ledgers protect after idempotency records expire.
- Privacy/retention policies for personal data inside payload hashes and cached responses.

If a payment system must block duplicate financial transactions **permanently by business key**, do not rely solely on a short-lived idempotency cache. Use stable transaction identifiers and ledger/DB constraints per policy.

### 16.2. Backups and recovery

Suppose the business DB restores to `T1` while an external idempotency table or queue restores to `T2`. Skew between stores can cause the system to "forget" keys of existing mutations or hold keys for lost operations. For distributed workflows, plan backup/restore and reconciliation together with explicit RPO/RTO alignment.

Never restore and immediately invite all clients to retry with fresh keys before reconciling. Recovery drills must verify **business commands + deduplication keys + events/outbox/ledgers**, not only primary tables.

## 17. Security and operations

Idempotency introduces sensitive data and contention points; keep in mind:

- **Authorize keys per principal:** prevent user A from guessing a key and reading user B's response. Namespace keys by tenant/user/operation and enforce authorization on replay.
- **Never trust client-supplied `tenant_id`** for security boundaries; take tenant from authenticated context.
- **Limit stored responses:** response bodies may hold personal data or tokens. Prefer storing only replay-needed resource IDs/status codes, and encrypt if required.
- **Abuse controls:** cap request sizes, key lengths, key creation rates, concurrent transactions per key, lock waits, and command-table growth.
- **DB locks and boundaries:** all services must share the boundary; forbid admin/scripts from bypassing unique/ledger rules without dedicated procedures.
- **Monitoring:** measure duplicate keys, payload conflicts, unique-lock wait times, deadlocks, commit timeouts, retry rates, duplicate events, and duplicate side effects.
- **No data leaks in errors:** return safe error codes; never leak raw SQL, stack traces, or secrets from idempotency tables.
- **Reconciliation:** compare confirmed commands against ledgers/target records, especially after incidents or restores.

Idempotency is no excuse to skip authorization on retries: permissions can be revoked between the first attempt and a retry. Define an explicit policy for **replaying prior results** when a caller loses access; never treat possession of a key as sufficient authorization.

## 18. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Generating a new request ID on each retry | System treats retries as new intents | Keep one key per logical intent |
| Relying only on generated `PRIMARY KEY` | Two inserts create two distinct PKs | Add unique business key / idempotency key |
| `SELECT` key check then `INSERT` without unique | Concurrent requests both see absent and both run | Unique constraint + transaction |
| Commit business write first, save key later | Mid-step crash allows double-write | Atomic commit or reconciled workflow |
| Commit `PROCESSING` key without recovery | Retries hang indefinitely | Leases/fencing, timeouts, explicit states, monitoring |
| Treating `version` CAS as idempotency | Retries cannot tell if first attempt succeeded | Persist request ID and outcome |
| `UPDATE SET value = x` bumping version/triggers every run | Repeated side effects | Check full state; update only on actual change |
| `ON CONFLICT DO NOTHING` ignoring payload | Conflicting request gets false success | Compare payload and permissions |
| Sending emails/payments inside DB transaction expecting rollback | External side effects do not roll back | Outbox, downstream idempotency, sagas |
| Conflating replayed response with live current state | Clients mistake historical output for live state | Document both contracts clearly |
| Purging keys too early | Late retries execute a second time | Business-aligned retention + durable ledger keys |
| Treating timestamps as event order | Out-of-order events revert state | Per-aggregate versions/sequences |
| Replaying idempotent response without authz | Leaks another principal's data | Namespace and authorize on replay |

## 19. Hands-on exercise: determining idempotency for an inventory API

Use test PostgreSQL and a Java 17/JDBC app. Never run against production data.

### Step 1 — Classify operations

For each operation below, state whether it is idempotent at the **column**, **DB**, and **business** levels:

1. `INSERT` new ticket with DB-generated ID.
2. `UPDATE stock SET quantity = 25`.
3. `UPDATE stock SET quantity = quantity + 5`.
4. `UPDATE tickets SET deleted_at = now() WHERE deleted_at IS NULL`.
5. `DELETE FROM tickets WHERE id = ?`.
6. `UPDATE orders SET status='PAID', version=version+1`.
7. `UPSERT catalog` where conflict branch sets new price.
8. `UPSERT catalog` where conflict branch increments quantity.
9. Publishing `OrderCreated` to a broker.
10. Calling a charge API with or without a provider idempotency key.

For each, list side effects and behavior when retried after a timeout.

### Step 2 — Build tables and deduplicating service

1. Create `inventory_items` and `stock_commands` per the example.
2. Write an endpoint taking `tenantId` from authenticated context, `sku`, `delta`, and request key.
3. Execute inside one transaction, backed by the DB unique constraint.
4. Call `adjust(7,R1,BOOK-JAVA,+5)` starting from 10: result 15.
5. Call `R1` again with matching payload: returns 15, stock **remains 15**.
6. Call `R2` with `+5`: result 20, as it is a new intent.
7. Call `R1` with `delta = 50`: must return conflict, stock remains 20.
8. Call a deduction exceeding stock: roll back both command claim and inventory change.

### Step 3 — Test contention and failures

- Launch 20 concurrent requests sharing **the same R3**: only one applies; valid peers read the stored outcome.
- Launch 20 requests with **20 distinct keys** adding `+1`: all apply once absent infra/business errors; measure lock waits and commit duration.
- Simulate failure after claim but before updating `inventory_items`: rolls back with no dangling committed command.
- Simulate failure after stock update but before saving `quantity_after`: both roll back.
- Simulate timeout at `COMMIT`: resend the same key and reconcile against DB.
- Stop the outbox worker after publishing an event before marking it sent: verify consumer deduplication.
- Probe another tenant's key: no response or data leaks across tenants.

### Step 4 — Verify schema, backups, and latency

1. Add `reason` to commands with explicit versioning/canonicalization; test v1 requests after deploying v2.
2. Simulate key expiration cleanup; state safety conditions preventing old intents from re-running.
3. Restore from a backup containing consistent `inventory_items` and `stock_commands`.
4. If reads hit lagging replicas, ensure request reconciliation reads from a sufficiently fresh source.
5. Measure `p95/p99` latency for creates and retries, duplicate rate, payload conflicts, and lock wait times.

### Acceptance checklist

| Requirement to prove | Evidence |
| --- | --- |
| Same key + same payload applies once | Query stock quantity and command row |
| Same key + different payload never applies silently | Conflict error and unchanged DB state |
| All related changes commit atomically | Failpoint tests at each step |
| Failures right at commit never double-write | Retry/lookup using same key |
| Concurrent requests cannot create two commands for one key | Unique constraint + parallel tests |
| No completed command lacks an outcome | Check committed rows and crash recovery |
| External side effects do not repeat uncontrollably | Outbox and idempotent consumers/providers |
| Proper authorization | Cross-tenant/user tests including response replay |

### Self-assessment questions

1. Why is `quantity = quantity + 1` non-idempotent even though a single `UPDATE` executes atomically in the DB?
2. When can `SET status = 'PAID'` become non-idempotent?
3. How does an idempotent state transition differ from replaying the exact HTTP response?
4. Why does a created row's ID not replace a deduplication request ID?
5. When a retry reuses a key with a different payload, what must happen?
6. What does `ON CONFLICT DO NOTHING RETURNING id` return when a conflict occurs?
7. Why must the claim, stock mutation, and stored outcome commit together?
8. After a timeout right at commit, how do you decide whether execution can proceed?
9. Why does optimistic locking not answer "did the prior request already succeed"?
10. Which failure mode does an outbox solve, and why must consumers still be idempotent?
11. Why might deleting keys after one day be insufficient for long-term financial reconciliation?
12. Under what scenario can a repeated `DELETE` accidentally erase a newly created resource?
13. How do out-of-order events and duplicate requests differ as problems?
14. After restoring a DB to an older backup, what must be reconciled before accepting retries?

Idempotency is not a blanket label for every `INSERT` or `DELETE`. It is **a contract defining what must not happen again when the same intent is resent**. Fulfilling that contract requires examining SQL statements, conditional writes, unique keys, transactions, external effects, commit reconciliation, and access control. When all of those align, Java applications can retry after failures without silently duplicating business changes.
