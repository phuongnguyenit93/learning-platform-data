# Designing Idempotent Operations Before Enabling Automatic Retries

An order-creation request may have **committed successfully** in the database while the application or caller still sees a **timeout** because the response was lost. If the system automatically retries the operation without a mechanism to recognize already-processed requests, it can create two orders and deduct inventory twice. That is why you must **design idempotency before enabling automatic retries**.

This lesson belongs to the **Errors and Retries** chapter in the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module aims to build a durable storage foundation in Java applications: schema design, queries, indexes, transactions, isolation levels, concurrency control, connection errors, security, and performance optimization. This lesson focuses on **business contracts, transaction boundaries, and handling uncertain outcomes**; examples use PostgreSQL, JDBC, and Spring. When using a different DBMS or message broker, verify its locking, upsert, commit, and deduplication semantics.

## 1. Learning Objectives

After this lesson, learners can:

- Explain why **a timeout does not prove an operation failed**, especially when receiving a COMMIT result.
- Distinguish naturally idempotent operations from operations needing an **idempotency key** and stored outcome.
- Design **request-identifier scoping, payload validation, unique constraints, and transaction boundaries** to prevent duplicate effects.
- Handle two concurrent requests sharing a key, requests resent after network errors, and requests sharing a key with different content.
- Combine idempotency with **conditional retries, exponential backoff, jitter, deadlines**, and attempt limits.
- Identify the guarantee boundaries of a single database and integration steps requiring **outbox/inbox, deduplication, or reconciliation**.

## 2. Where Do Retries Create Risk?

Suppose a client sends a request to purchase a product. The service deducts inventory, creates an order, and commits:

~~~text
Client                    Java API                      Database
   | POST /orders             |                              |
   |------------------------->| BEGIN                        |
   |                          | UPDATE inventory             |
   |                          | INSERT orders                |
   |                          | COMMIT --------------------->|
   |                          |                    commit succeeded
   |          response lost   X<-----------------------------|
   |<------ timeout ----------|                              |
   |                          |                              |
   | POST /orders again       |                              |
   |------------------------->| ? Create new order or return old? |
~~~

From the client's perspective, the exact same **timeout** symptom can correspond to multiple states:

1. The request never reached the server; no effect occurred.
2. The server started, but the transaction rolled back.
3. The server committed, and the result response was lost.
4. The server is still processing while the client's wait timer expired.

A retry mechanism cannot reliably distinguish these states from a network exception alone. **Safe retries must rely on server-side business design**, because only the server and database hold the state needed to recognize completed operations.

## 3. What Is Idempotency?

An **idempotent** operation has the property that applying the same operation repeatedly to the same target state produces no additional effect beyond the first effective execution.

Briefly:

~~~text
f(f(state)) = f(state)
~~~

Examples:

| Operation | Naturally Idempotent? | Reason |
| --- | --- | --- |
| Setting **status = 'CLOSED'** | Usually yes, for the final status value | Calling repeatedly sets the exact same value |
| Setting **profile.name = 'An'** | Usually yes, for the name field | Repeating the assignment adds nothing |
| **DELETE** a resource | Usually idempotent regarding final state | Deleting again does not make it "more deleted" |
| **balance = balance - 100** | No | Repeating deducts another 100 |
| **counter = counter + 1** | No | Each call adds one unit |
| Uncontrolled **INSERT orders** | No | Can create an extra order every time |
| Sending an email | No natural guarantee | Resending usually sends another email |

**Idempotency of state does not mean every response is identical.** For instance, a DELETE might return 204 the first time and 404 subsequently while the final resource state remains the same. An API that wants to return the exact same result for the same request needs an explicit **response replay** contract.

**HTTP PUT or DELETE** are often defined as idempotent with respect to intended effect, yet implementations can still cause side effects like incrementing counters, sending emails, or writing audit logs each time. The HTTP method name does not automatically make business logic retry-safe.

## 4. Atomic Operations Do Not Equal Idempotency

The following SQL is an atomic way to increment a counter on a single row:

~~~sql
UPDATE counters
SET value = value + 1
WHERE id = 10;
~~~

Two concurrent requests running this statement increment it accurately twice without lost updates. Yet if **only one business event** is resent due to a timeout, this UPDATE can increment twice even though each execution was atomic.

Distinguish:

| Property | Question It Answers |
| --- | --- |
| **Atomicity** | Do all steps in a transaction commit or roll back together? |
| **Isolation** | How do concurrent transactions affect and see one another? |
| **Durability** | Under what guarantees is a confirmed commit preserved? |
| **Idempotency** | Does receiving the same request again create additional business effects? |

In reliable systems, these properties **work together**. Use transactions to guard multi-step changes, unique constraints to detect duplicates, and idempotency keys to correlate retries.

## 5. Defining "The Same Request" Precisely

Idempotency is not just generating a random UUID. Before writing code, define the **logical identity** of an operation.

An order-creation API contract typically looks like:

~~~text
POST /orders
Idempotency-Key: 52d48a8c-08f0-4e63-9da2-f706b150a9db
Tenant: tenant-10 (derived from authenticated identity)

Payload:
{
  "productId": 1001,
  "quantity": 2
}
~~~

When the client retries after a transient error, it must **resend the exact idempotency key of the original operation**. If the user intentionally places another order, even for the same product and quantity, the new request must carry a **new key**.

### 5.1. Identifier Scope

Typically, the key should be unique within a clear business scope, for example:

~~~text
(tenant_id, request_id)
~~~

If the same key can be reused across multiple operation types, include **operation_type/endpoint or API version** in the scope. Conversely, relying on a global request ID without considering tenant and access permissions can cause collisions or cross-user data leaks.

**Tenant must come from server-side authenticated/authorized identity**, never trusting a self-declared tenant header from the client. When replaying an old result, the server must still verify the caller is authorized to view and perform the operation.

### 5.2. Same Key, Different Payload

If a request ID was already used for **product_id = 1001, quantity = 2**, a repeated request with the same key and **quantity = 5** is not a valid retry. The server must **report a conflict or reject**, and never:

- Silently execute a new transaction.
- Return the old order result as if the new payload had been processed.
- Overwrite the idempotency record's payload.

You can store normalized business fields or a **payload fingerprint** computed from a stable canonical representation. If using a fingerprint, standardize formatting of numbers, currencies, Unicode, defaults, field order, and contract version. A fingerprint/hash does not replace authentication, authorization, or business constraints; avoid storing sensitive data unnecessarily.

## 6. Basic Data Model in PostgreSQL

Suppose the business flow creates an order and deducts inventory. Minimal three-table example:

~~~sql
CREATE TABLE inventory (
    tenant_id  BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    available  BIGINT NOT NULL CHECK (available >= 0),
    PRIMARY KEY (tenant_id, product_id)
);

CREATE TABLE orders (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id  BIGINT NOT NULL,
    request_id UUID NOT NULL,
    product_id BIGINT NOT NULL,
    quantity   BIGINT NOT NULL CHECK (quantity > 0),
    UNIQUE (tenant_id, request_id)
);

CREATE TABLE processed_requests (
    tenant_id  BIGINT NOT NULL,
    request_id UUID NOT NULL,
    product_id BIGINT NOT NULL,
    quantity   BIGINT NOT NULL CHECK (quantity > 0),
    order_id   BIGINT REFERENCES orders(id),
    PRIMARY KEY (tenant_id, request_id)
);
~~~

Rationale of the design:

- **PRIMARY KEY (tenant_id, request_id)** in **processed_requests** is the database-enforced contention point for a single logical request.
- **product_id** and **quantity** provide comparison data on replays; real applications may also include price, currency, address, buyer, terms version, and any values determining business effects.
- **order_id** records the processed operation's outcome. This example stores only the order ID; if the contract requires replaying the full response, persist the outcome fields or a deterministic way to reconstruct the response without altering meaning.
- **UNIQUE (tenant_id, request_id)** on **orders** acts as an extra safeguard preventing two orders with the same request ID even if another code path bypasses `processed_requests`.
- The **inventory** primary key lets the stock deduction check the exact single row.

Most importantly: **never commit a processed_requests record indicating "processed" before the required business effects commit**. In this lesson's simple model, claiming the key, deducting inventory, creating the order, and saving `order_id` all reside in **one transaction**.

## 7. Claiming the Key and Completing in the Same Transaction

With PostgreSQL, a service can use **INSERT ... ON CONFLICT DO NOTHING RETURNING** to attempt claiming processing ownership for a request ID.

~~~sql
BEGIN;

INSERT INTO processed_requests
    (tenant_id, request_id, product_id, quantity)
VALUES
    (10, '52d48a8c-08f0-4e63-9da2-f706b150a9db', 1001, 2)
ON CONFLICT (tenant_id, request_id) DO NOTHING
RETURNING request_id;
~~~

If one row is returned, the current transaction has **claimed the key**. Continue:

~~~sql
UPDATE inventory
SET available = available - 2
WHERE tenant_id = 10
  AND product_id = 1001
  AND available >= 2;
-- Application must verify exactly 1 row was updated.

INSERT INTO orders (tenant_id, request_id, product_id, quantity)
VALUES (10, '52d48a8c-08f0-4e63-9da2-f706b150a9db', 1001, 2)
RETURNING id;
-- Retrieve id of the newly created order, e.g., 5001.

UPDATE processed_requests
SET order_id = 5001
WHERE tenant_id = 10
  AND request_id = '52d48a8c-08f0-4e63-9da2-f706b150a9db';

COMMIT;
~~~

These are **two SQL snippets illustrating application orchestration flow**, not a script that handles branches automatically. If the first INSERT **returns no rows**, the application must **read the existing request record, compare the payload, and return the stored outcome** without deducting stock or creating an order. If stock deduction updates **0 rows**, roll back and return the corresponding business error.

### 7.1. What Happens When Two Requests With the Same Key Arrive Concurrently?

Suppose T1 and T2 both try to INSERT key **(10, request-123)**:

~~~text
T1                                        T2
BEGIN                                    BEGIN
INSERT request-123 --> claims key        INSERT request-123
                                            |
                                            +--> may wait on unique conflict
UPDATE inventory
INSERT orders
UPDATE processed_requests.order_id
COMMIT
                                          INSERT returns no rows
                                          SELECT processed_requests
                                          verify payload, read order_id
                                          COMMIT
~~~

In PostgreSQL, the unique constraint may make T2 **wait for the transaction inserting the duplicate key**. If T1 commits, T2 will not claim the key; under **READ COMMITTED**, T2's subsequent SELECT obtains a fresh snapshot and can read the committed result. If T1 rolls back, T2 can succeed with its INSERT and process the request itself.

Contrast this with the broken pattern:

~~~text
SELECT to check if request_id exists
If not -> INSERT and process
~~~

Two transactions can both see **no existing row**, making **SELECT-then-INSERT without a unique constraint** vulnerable to a race condition. Only a database-enforced constraint provides a reliable coordination point.

### 7.2. What If the Key Exists Without an order_id?

In this example, **all steps share one transaction**. If code follows the happy path and commits, readers in other transactions see the record already populated with **order_id**; if an error occurs before commit, the claim row rolls back too. Seeing a committed record with **NULL order_id** signals that data or another write path broke the contract; do not treat it as never processed and create another order.

For long-running asynchronous operations, you may **commit an IN_PROGRESS state** and finish later. That requires a dedicated state machine, leases, timeouts, and takeover rules; the single-transaction solution cannot simply be applied to multi-minute jobs.

## 8. Implementation With Spring JdbcTemplate and @Transactional

The following example implements **claim → execute → save outcome** inside one PostgreSQL **READ COMMITTED** transaction. It assumes the three tables from Section 6 exist and **JdbcTemplate** participates in the DataSource's transaction manager. Authorization, pricing, API responses, and HTTP error mapping are omitted to focus on write idempotency.

~~~java
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCommandService {
    private final JdbcTemplate jdbc;

    public OrderCommandService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record Result(long orderId, boolean replayed) {}
    private record Saved(long productId, long quantity, Long orderId) {}

    @Transactional(isolation = Isolation.READ_COMMITTED)
    public Result create(
            long tenantId, UUID requestId, long productId, long quantity
    ) {
        if (requestId == null || tenantId <= 0 ||
                productId <= 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid input");
        }

        List<UUID> claims = jdbc.query(
            """
            INSERT INTO processed_requests
                (tenant_id, request_id, product_id, quantity)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (tenant_id, request_id) DO NOTHING
            RETURNING request_id
            """,
            (rs, rowNum) -> (UUID) rs.getObject(1),
            tenantId, requestId, productId, quantity
        );

        if (claims.isEmpty()) {
            List<Saved> found = jdbc.query(
                """
                SELECT product_id, quantity, order_id
                FROM processed_requests
                WHERE tenant_id = ? AND request_id = ?
                """,
                (rs, rowNum) -> {
                    long savedProduct = rs.getLong("product_id");
                    long savedQuantity = rs.getLong("quantity");
                    long storedId = rs.getLong("order_id");
                    Long orderId = rs.wasNull() ? null : storedId;
                    return new Saved(savedProduct, savedQuantity, orderId);
                },
                tenantId, requestId
            );

            if (found.size() != 1) {
                throw new IllegalStateException(
                    "Could not find state of claimed request");
            }
            Saved saved = found.get(0);
            if (saved.productId() != productId ||
                    saved.quantity() != quantity) {
                throw new IllegalArgumentException(
                    "Same requestId with different payload");
            }
            if (saved.orderId() == null) {
                throw new IllegalStateException(
                    "Request committed without outcome");
            }
            return new Result(saved.orderId(), true);
        }

        int updated = jdbc.update(
            """
            UPDATE inventory
            SET available = available - ?
            WHERE tenant_id = ? AND product_id = ?
              AND available >= ?
            """,
            quantity, tenantId, productId, quantity
        );
        if (updated != 1) {
            throw new IllegalStateException("Insufficient stock");
        }

        List<Long> newIds = jdbc.query(
            """
            INSERT INTO orders
                (tenant_id, request_id, product_id, quantity)
            VALUES (?, ?, ?, ?)
            RETURNING id
            """,
            (rs, rowNum) -> rs.getLong(1),
            tenantId, requestId, productId, quantity
        );
        if (newIds.size() != 1) {
            throw new IllegalStateException("Failed to create order");
        }

        long orderId = newIds.get(0);
        int saved = jdbc.update(
            """
            UPDATE processed_requests
            SET order_id = ?
            WHERE tenant_id = ? AND request_id = ?
            """,
            orderId, tenantId, requestId
        );
        if (saved != 1) {
            throw new IllegalStateException("Failed to store outcome");
        }
        return new Result(orderId, false);
    }
}
~~~

**Key guarantees and assumptions:**

1. **@Transactional** defines the boundary containing the claim INSERT, stock UPDATE, order INSERT, and outcome UPDATE. The method must be invoked through an active Spring transaction proxy/manager. By default Spring rolls back on runtime exceptions; the example uses unchecked exceptions to protect the transaction.
2. The unique constraint on **(tenant_id, request_id)** is enforced by the DB. When two requests run concurrently, **ON CONFLICT** and locking prevent both from claiming. Under READ COMMITTED, after the claim statement finishes, the subsequent SELECT gets a fresh snapshot and can see the other request's committed record.
3. The **claims.isEmpty()** branch only **compares and returns the prior outcome**, never deducting stock again. Mismatched payloads must be rejected.
4. The successful claim branch performs a **conditional** inventory decrement and checks the row count, preventing overselling on a row. This UPDATE is atomic, yet commits only together with the whole transaction.
5. **order_id** is the business result persisted durably alongside the order. The **replayed** flag is only for illustration/observability and does not need to be exposed in the API response.
6. If out of stock, the example throws an exception and **rolls back the claim as well**. A later retry after stock replenishment can succeed. If the contract requires replaying **the same initial business failure outcome**, design an explicit rejected-state record and commit it consistently instead of rolling back the claim as shown here.

Additional note: an exception at **commit** due to connection loss can still leave the caller unsure whether the transaction committed. Using a request ID lets the next call **check the outcome rather than creating another order**. Never view **@Transactional** as an automatic exactly-once guarantee for the entire HTTP request.

## 9. When to Store Full Responses, Status, and Key Expiration?

The simple model storing **order_id** suffices to prevent duplicate order creation. Production APIs often also track:

| Field | Role |
| --- | --- |
| **scope / tenant_id / operation_type** | Distinguish request ID scope |
| **request_id** | Stable key across retries |
| **request_fingerprint** | Detect same key with different business content |
| **status** | E.g., PROCESSING, SUCCEEDED, REJECTED, FAILED_RETRYABLE per contract |
| **result_id / response_code / response_body** | Enable consistent response replay on duplicates |
| **created_at / completed_at** | Observe request age and apply retention policy |
| **expires_at** | Key retention window if business allows deletion |
| **lease_owner / fencing_token** | Needed only in async takeover workflows |

Not every field is mandatory. Choices depend on business requirements:

- **Financial/loyalty effects:** typically need long-term processing records, perhaps in a ledger with unique business references; deleting keys too soon can allow old transactions to re-execute.
- **Content/order creation:** can retain keys for a window documented in the API contract while keeping underlying business identifiers afterward.
- **Pure read requests:** many are naturally idempotent and may not need an idempotency table.
- **Long-running jobs:** need intermediate states readable via a status endpoint; APIs can return **202 Accepted** instead of holding HTTP connections open throughout execution.

**TTL is not merely a storage optimization.** If the server deletes a key after 10 minutes while clients or message brokers can retry after a day, the same request ID will look brand new and trigger a second effect. TTL policies must match retry windows, replay periods, legal requirements, and reconciliation capabilities.

## 10. Two In-Flight Requests: Error, Wait, or Report In-Progress?

Two patterns are common.

### 10.1. Synchronous Handling in One Transaction

An uncommitted claim can make a second request with the same key **wait on the unique constraint**. If the first transaction is short and finishes, the second reads the committed outcome and returns it to the client. Bound waiting with suitable **lock timeout, statement timeout, transaction deadline, and HTTP deadline** settings.

If the second request times out waiting, it can signal **in-progress / try again later** to the client, but must never start a new operation with a different key.

### 10.2. Asynchronous Handling With Durable State

When a task takes many seconds or minutes, an initial short transaction can write an **IN_PROGRESS** request and commit. Background workers process through managed steps. This pattern needs:

- Explicit state transitions: **IN_PROGRESS → SUCCEEDED / REJECTED / RETRYABLE_ERROR**.
- **Leases** and **fencing tokens** if a worker may be presumed dead and taken over by another worker, preventing the old worker from overwriting the new one.
- Final business mutations must check state/owner and carry constraints preventing duplicate effects.
- Clients sending the same key inspect status or receive **202** with an ID, rather than spawning parallel jobs.
- Plans for stuck requests, deadlines, alerts, and crash recovery.

Never write an **IN_PROGRESS** column and assume every request in that state will finish on its own. If a process dies, you need pre-designed recovery or takeover mechanisms.

## 11. Conditional Retries: Classify Errors First

Even with idempotency in place, **not every error should be retried**. Some errors are terminal; retrying only increases load and delays clear feedback.

| Error or Situation | Should Auto-Retry? | Reason and Conditions |
| --- | --- | --- |
| Unable to get connection from pool | Possibly, bounded | New operation not executed yet; check pool overload and deadline |
| Unable to establish DB connection | Possibly, bounded | Check transient nature; avoid piling retries onto an impaired DB |
| PostgreSQL **40001** (serialization failure) | Usually yes | **Retry the entire transaction** and read/decision steps on a fresh snapshot |
| PostgreSQL **40P01** (deadlock) | Usually yes | DB aborted one transaction; retry with backoff when business allows |
| **lock_timeout** | Possibly | Investigate lock cause; retry with jitter if within deadline |
| **statement_timeout** | Depends | Query may be too expensive or waiting; must determine whether transaction rolled back and is safe |
| **23505** (unique violation) | Never blindly | Could be duplicate key or another business constraint; re-read and classify |
| Invalid input / insufficient stock | Usually no | Retrying in the same state will likely fail again; depends on error outcome contract |
| Connection lost at **COMMIT** | Only after reconciliation | Outcome uncertain; same key lets you read status before deciding |
| HTTP **429 / 503 / 502 / 504** from external service | Possibly | Respect **Retry-After**, deadlines, and external operation idempotency |

In PostgreSQL, **SQLSTATE 57014** typically relates to query cancellation (such as statement timeout or explicit cancel); **55P03** relates to lock not available. Class codes alone are insufficient for retry decisions: examine context, transaction state, error messages, and business contracts.

If a transaction errors in PostgreSQL, it normally enters a state requiring **ROLLBACK** before continuing. Never catch SQLException and retry only the last UPDATE on **the same aborted transaction**.

## 12. Retry the Right Unit of Work With the Right Key

Suppose the business flow must read current state, deduct stock, and create an order inside a transaction. When a serialization failure happens, **do not** retry only the final INSERT based on stale data read from the old snapshot.

~~~text
Wrong:
  BEGIN
    SELECT state
    UPDATE inventory
    INSERT orders --> serialization error
    retry INSERT right on the old transaction

Right:
  ROLLBACK / let transaction manager roll back
  BEGIN new transaction, still using same request_id
    claim or reconcile request_id
    re-read business conditions
    perform all required mutations
  COMMIT
~~~

In Spring applications, an orchestration layer **outside** the transaction can retry the entire **@Transactional** service call. Retries must trigger a **fresh transactional invocation**; putting the retry loop inside the transactional method can reuse the broken transaction and never recover cleanly.

For an HTTP request, the caller keeps the **same request ID** across every attempt. Generating a fresh UUID inside each attempt defeats deduplication.

## 13. Exponential Backoff, Jitter, and Retry Budgets

Immediate consecutive retries can worsen incidents. For example, if 2,000 requests get connection refusals and all retry after exactly 100 ms, the database gets hit with another synchronized wave.

A common strategy:

~~~text
base_delay = 100 ms
max_delay  = 2 000 ms
attempt    = 1, 2, 3, ...

backoff_cap = min(max_delay, base_delay * 2^(attempt - 1))
sleep_delay = random(0, backoff_cap)  // full jitter
~~~

This is an illustrative formula, not advice to use one parameter set everywhere. When implementing:

- **Bound attempts and total elapsed time**, including pool waits, SQL, backoff, and HTTP deadlines.
- If outer layers already retry requests, avoid having every inner layer retry multiple times and multiply load exponentially.
- For HTTP **429** or services providing **Retry-After**, honor the receiver's guidance within business deadlines.
- Use **jitter** to spread retry times, alongside **backpressure/circuit breakers** when dependencies are overloaded.
- Never hold a transaction or DB connection open while sleeping during backoff. Each new attempt needs a fresh transaction.
- Never let automatic retries hide business errors, hold API requests indefinitely, or obscure error observability.

Hypothetical budget example:

~~~text
Request deadline = 5 seconds
Attempt 1: acquire connection + transaction     1.4 seconds
Jittered backoff                                0.1 seconds
Attempt 2: new transaction                      1.2 seconds
Jittered backoff                                0.3 seconds
Remaining time for attempt 3                    at most 2.0 seconds
~~~

Total retry duration must fit within the request deadline, or work must move to an **asynchronous stateful workflow**. Never hold an HTTP request forever just trying to "guarantee success".

## 14. When the COMMIT Outcome Is Ambiguous

The hardest case: the API sent **COMMIT**, then the connection dropped before a response arrived.

~~~text
Case A:
  SQL ran but DB rolled back --> no committed outcome

Case B:
  COMMIT persisted durably --> response lost --> client sees error
~~~

A connection exception **does not reliably distinguish A from B**. Even if the application calls rollback after the error, rollback cannot undo a transaction that already committed on the server.

Safe recovery procedure:

1. Do not immediately generate a different request ID to re-run the operation.
2. Use a healthy connection or a **new connection** once the DB is available to query the status of **request_id**.
3. If a committed outcome exists and the payload matches, return that result.
4. If proven unprocessed, re-run with the **same request_id** in a transaction guarded by a unique constraint; still guard against races with any old in-flight process.
5. If the DB cannot be checked yet or the result remains inconclusive, keep **UNKNOWN/PENDING** state and provide lookup guidance or async handling; never assert rollback occurred.

Not every system can prove "unprocessed" merely because no row appears at the moment. The request could still be executing or uncommitted. **Unique constraints and atomic claiming** remain the defensive line if the system decides to retry.

## 15. External Side Effects Outside the Database: Sending Emails and Messages

Consider the business flow:

~~~text
BEGIN DB transaction
  INSERT order
  Send confirmation email --> email already sent
  UPDATE inventory        --> error
ROLLBACK
~~~

The database rolls back the order, yet the email cannot be unsent. Idempotency in the orders table will not fix emails already dispatched.

A standard design is a **transactional outbox**:

~~~text
DB Transaction:
  INSERT order
  INSERT processed_requests
  INSERT outbox_event(event_id, order_id, event_type, payload)
  COMMIT
          |
          v
Outbox publisher --> Message broker --> Consumer
   may send duplicates                checks event_id
~~~

The outbox ensures **business data and the intent to emit an event** are saved in the same DB transaction. The publisher can crash after sending and before marking sent, so events may be redelivered. **Consumers must deduplicate/be idempotent.**

On the consumer side, use a **processed_events(consumer_name, event_id)** table with a unique constraint and record processing in the same transaction as target DB mutations. If the consumer also calls an external API, the local DB transaction does not cover that API: you need an API-supported idempotency key or a saga/reconciliation design.

## 16. Does This Achieve "Exactly Once"?

Do not interpret idempotency keys to mean "the network will deliver once" or "code will execute strictly once."

A system may:

- **Receive the same request multiple times.**
- **Run validation logic multiple times** due to retries or contention.
- **Publish events multiple times** because the publisher does not know whether the broker received them.
- Yet still guarantee **one committed business effect per valid request ID** within the defined DB and contract scope.

That is a more realistic phrasing of **effectively-once business effect** within a managed boundary. The guarantee holds only when every write path obeys the same unique-key rules, no unguarded bypass paths exist, keys are retained long enough, and external side effects are coordinated properly.

If a consumer writes to a target database while recording processed status in a separate independent database, the two operations do not share a transaction. Idempotency must be designed at the **boundary that can genuinely commit atomically**, or backed by compensation/reconciliation.

## 17. Error Cases and Expected Behavior

| Situation | Expected Behavior |
| --- | --- |
| First request valid, sufficient stock | Single transaction creates order, deducts stock, saves request ID and outcome |
| Retry with same key and matching payload after commit | Does not deduct stock/create order again; returns saved order |
| Two requests with same key arrive concurrently | Only one transaction claims successfully; the other waits or reads the outcome |
| Same key with different payload | Reports conflict; produces no new effect |
| Key claimed, then stock UPDATE fails; whole transaction rolls back | No committed processed record falsely claiming success exists |
| Order INSERT fails after decrementing stock before commit | Whole transaction rolls back; stock is not permanently reduced |
| Client loses response after COMMIT | Reuse same key to reconcile; do not create a second order |
| SERIALIZABLE hits 40001 | Retry whole new transaction if budget remains, keeping the key |
| Key expired past TTL and client resends | Risk of recreating the effect; retention policy must cover retry window |
| Publisher sends outbox event twice | Consumer deduplicates by event ID and handles target effect safely |
| Retried request canceled by user | Must have clear cancel contract; HTTP cancel does not guarantee canceling a committed DB transaction |

**Whether error states are cached** is a business decision. For example, if rejected due to insufficient stock, the system can return the same rejection on every retry with that key, or allow the same request to process after restocking. Document this rule explicitly rather than letting behavior vary randomly with timeout timing.

## 18. How to Test Idempotency and Retries

A simple "send twice and expect one order" test is necessary but insufficient. Test the boundaries where real bugs occur:

1. **Sequential replay:** send two requests with identical key/payload. Verify identical business result, order count = 1, and stock deducted once.
2. **Concurrent duplicates:** have multiple threads send the same key across separate connections. Verify unique constraint handling, no prolonged deadlocks, and no duplicate effects.
3. **Different payload:** send the same key with changed quantity/product. Verify rejection without mutating data.
4. **Mid-transaction failure:** inject an error after deducting stock and before creating the order; verify both stock and claim roll back.
5. **Lost response after commit:** simulate server committing while client times out. Retrying with the same key must return the original result.
6. **Serialization/deadlock failures:** ensure each attempt opens a fresh transaction and retries the entire unit of work without reusing stale snapshots or broken connections.
7. **Worker crash after sending message:** restarting publisher may resend; consumer must not apply the effect twice.
8. **TTL and stale data:** if keys expire by schedule, verify policy prevents unwanted replay side effects.

In tests, assert **data invariants**, not only HTTP status codes:

~~~text
Number of orders with (tenant_id, request_id) = 1
Number of inventory deductions for one request = 1
Replay results point to the same order_id
No "processed" record points to a non-existent order
~~~

When testing concurrency, use independent connections/transactions and synchronization points to genuinely overlap two flows. Calling the same method sequentially on one thread does not test races between concurrent claims.

## 19. Observability and Operations

When deploying safe retries, add these signals:

- **idempotency_new_total:** new requests successfully claiming a key.
- **idempotency_replay_total:** times a saved result was returned.
- **idempotency_payload_conflict_total:** same key with mismatched payload.
- **idempotency_inflight_wait_duration:** wait time to claim while the same key is processing.
- **retry_attempts / retry_exhausted:** attempt counts and budget exhaustion cases.
- **commit_unknown_total:** times the client could not determine commit state.
- **transaction_rollback / deadlock / serialization_failure:** DB error breakdowns.
- **outbox_backlog / duplicate_event_total:** event publish/consume status for integrations.

Logs should contain **correlation ID, authenticated tenant ID, request ID, operation type, attempt state, and SQLSTATE**. Do not log unnecessary sensitive data such as card numbers, tokens, or raw payloads. When storing fingerprints, choose encryption/protection suited to the data and access policies.

A sharp rise in replay rates can indicate abnormal client retries, flaky connections, or applications re-issuing requests excessively. Rising conflict rates can signal buggy client key reuse, payload canonicalization bugs, or anomalous behavior. Use metrics to diagnose before altering retry policies.

## 20. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Generating a new UUID per attempt | Server cannot recognize duplicate requests | Create key once per business intent, preserve across retries |
| Only **SELECT** to check key then **INSERT** | Two transactions both see it absent | Use unique constraint and atomic claim |
| Marking SUCCESS before business logic commits | Record says succeeded while order is missing | Save outcome and business effects in the same transaction |
| Treating **23505** as always a successful retry | Could be a different unique constraint or mismatched payload | Distinguish constraints, verify payload and outcome |
| Letting same key with new payload execute again | Can produce unintended effects | Store/compare fingerprint or business fields |
| Auto-retrying after commit timeout with a new key | Easily charges or creates orders twice | Keep key, reconcile state, handle unknown outcomes |
| Retrying only last statement in failed transaction | Snapshot/transaction may be aborted | Roll back and retry entire unit of work in new transaction |
| Holding transaction open during backoff | Holds locks and pool slots, amplifying load | Close transaction before waiting to retry |
| Purging keys too early | Late retry gets treated as a new request | Align TTL with contracts and replay windows |
| Deduplicating only on producer, forgetting consumer | Duplicate events can duplicate effects | Use inbox/event ID and unique constraint at consumer |
| Mixing external emails/APIs inside DB transaction | DB rollback cannot undo external effects | Outbox/idempotent external API or coordination pattern |
| Treating all timeouts as retryable | Causes retry storms and hides business bugs | Classify errors, use backoff, jitter, deadlines, circuit breakers |

## 21. Practice Exercises

### Exercise 1. Clicking Place Order Twice

A user clicks "Place Order", gets a timeout, and clicks again. Both requests carry the same key, yet the second changes **quantity from 2 to 3**. What should the server do?

**Hint:** Reject the second request because the same key has a different business payload. If the user wants another order or to modify an order, use the proper flow and operation identifier rather than reusing an old key for a new request.

### Exercise 2. Atomic UPDATE and Retry

An API increments points via:

~~~sql
UPDATE rewards
SET points = points + 10
WHERE user_id = 501;
~~~

The UPDATE is atomic on the row, so can it be retried automatically whenever the client loses connection?

**Hint:** No. If the first committed, the next adds another 10. You need a unique point-event identifier, a unique constraint, and a transaction guarding both ledger recording and balance updates.

### Exercise 3. Two Transactions Claiming Together

T1 inserted an idempotency key and has not committed yet. T2 uses the same key and runs **INSERT ... ON CONFLICT DO NOTHING** in PostgreSQL. Is T2 guaranteed to return immediately?

**Hint:** No. T2 may wait for T1 to decide commit/rollback due to the unique constraint. After T1 commits, T2 fails to claim and must read the outcome; if T1 rolls back, T2 can claim it.

### Exercise 4. Out of Stock Mid-Transaction

The service successfully claims a key, then stock deduction affects 0 rows. Per the code example in Section 8, what state is the request record in after the exception?

**Hint:** The method throws a runtime exception, the transaction rolls back, so the uncommitted claim disappears as well. If you want to cache the "insufficient stock" result for that key, design an explicit rejected-state record and commit consistently.

### Exercise 5. Serialization Failure

A SERIALIZABLE transaction reads a limit, decides payment is allowed, and updates two rows. The final statement hits **SQLSTATE 40001**. Is re-running just the last statement correct?

**Hint:** No. Retry the entire transaction in a fresh transaction, re-reading limits and business conditions. Keep the original request ID to prevent duplicate effects.

### Exercise 6. Outbox and Duplicate Events

A publisher sends **OrderCreated(eventId=E10)** to the broker; the broker receives it, yet the publisher crashes before marking it done. Upon restart, the publisher sends E10 again. How does the consumer avoid creating two invoices?

**Hint:** The consumer uses event ID scoped per consumer, a unique constraint, and a transaction combining processed tracking with invoice creation; on receiving E10 again, it reads/reconciles the prior outcome.

### Exercise 7. Short TTL

A service retains idempotency keys for 15 minutes, whereas a queue can redeliver messages after 24 hours. What risk does this design carry?

**Hint:** Once the key expires, an old message can be treated as brand new. Align key retention with the replay window, or maintain a longer-lived unique business key to prevent duplicates.

### Exercise 8. Uncertain Commit Outcome

A client sends COMMIT and receives SQLException due to network loss. The server may have committed without the client knowing. Outline the processing sequence before resending the operation.

**Hint:** Keep the request ID, reconnect and query state, verify payload/outcome; if an outcome exists, return it; if still inconclusive, maintain waiting/reconciling state without issuing a new key. Any subsequent attempt must still be guarded by a unique constraint and transaction.

## 22. Key Takeaways When Designing the Persistence Layer

**Idempotency design must precede retries.** Before letting a system automatically retry, define what identifies "one business operation", what scope stores keys, how duplicate keys or mismatched payloads are handled, and what outcome must be returned. Use a **unique constraint in the database** as the coordination point and **one transaction** to record the key, business effect, and completed outcome together.

Only then should you select **errors genuinely worth retrying**, re-run the **entire transaction** when needed, cap attempts and deadlines, apply **backoff with jitter**, and monitor failures. For connection drops during COMMIT or external DB side effects, add **reconciliation, outbox/inbox, and idempotency at the receiving system**. That enables Java applications to tolerate repeated messages or requests while preserving data invariants and preventing unintended business side effects.
