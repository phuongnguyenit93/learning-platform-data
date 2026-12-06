# Handling Effects Outside the Database with Appropriate Consistency Designs

In a Java application using **JDBC**, `Connection.commit()` can confirm multiple SQL statements within **a single relational database transaction**. However, sending emails, calling payment gateways, pushing messages to a broker, writing files to object storage, or calling partner REST APIs usually fall **outside** the rollback scope of a JDBC connection. If the application inserts an order successfully yet fails to send the notification, or charges payment and then rolls back the order, data across systems becomes inconsistent.

This lesson belongs to the **Advanced Transactions** chapter of the **JDBC** module. The goal is to choose suitable coordination among SQL transactions, `DataSource`, `PreparedStatement`, `ResultSet`, error handling, and external side effects: identifying atomicity boundaries; using **transactional outbox**, idempotency, duplicate-message handling, intermediate states, reconciliation, and **sagas** when needed; and understanding each option's limits. There is no single `rollback()` command spanning every external service.

## 1. The True Boundary of a JDBC Transaction

Suppose the requirement "create an order and send a confirmation email" consists of two actions:

1. `INSERT INTO orders ...` on a JDBC connection.
2. Call an email service over HTTP.

`Connection`'s `commit()`/`rollback()` commands manage changes only within the transactional resource that connection participates in. They cannot recall a sent email, reverse a payment already captured by a partner, or delete a file in an external storage service.

Both naive coding approaches have failure windows:

```text
Option A: DB first, external afterward
BEGIN -> INSERT order -> COMMIT -> send email
                           |
                           +-- app stops here: order exists, no email sent

Option B: external first, DB afterward
send email -> BEGIN -> INSERT order -> COMMIT
        |
        +-- INSERT/COMMIT fails: email sent, uncertain if order exists
```

Keeping the DB transaction open while making the HTTP call does not solve the problem either: `rollback()` still cannot undo a sent email or a transaction in another system. That approach also holds locks and connections longer, increasing timeouts and deadlock risk.

### Atomicity Scope Table

| Side effect | Can an ordinary JDBC transaction roll back with SQL? | Notes |
| --- | --- | --- |
| Two `UPDATE`s on the same `Connection`/DB | Yes, when sharing a transaction | Must disable `autoCommit` and `commit`/`rollback` properly |
| Writing business table and outbox table in the same DB | Yes | Foundation of transactional outbox |
| Two independent connections to two different DBs | Not by default | Needs distributed coordination if cross-resource atomicity is required |
| Calling a payment API | No | Requires business states, idempotency, outcome verification |
| Sending email/SMS/webhook | No | Usually processed asynchronously with duplicate prevention if needed |
| Publishing directly to a message broker | Not by default | Publish and DB commit are two independent steps |
| Uploading or deleting an object in storage | No | Needs staging/cleanup and reconciliation |

Key questions to capture in design: **"Which changes must commit together or roll back together?"** and **"If an external effect occurred while the application lost the response, how do we detect and safely reprocess it?"**

## 2. Defining Consistency Level Before Writing Code

Not every feature needs the exact same level of consistency. Choose based on the consequences if data arrives late or gets duplicated.

| Need | Acceptable contract | Solution direction |
| --- | --- | --- |
| Create order and save event-publish intent | Must succeed together at DB level | Write `orders` and `outbox_events` in one JDBC transaction |
| Update reporting page / search index | Can lag by seconds yet must converge | Eventual consistency, retries, and reconciliation |
| Send confirmation email | Can send later; avoid duplicates if users are sensitive to repeats | Outbox + deduplicating consumer or email service with idempotency key |
| Capture payment | Cannot accidentally charge twice or lose track of a captured charge | Stable idempotency key, intermediate states, status lookup/reconciliation |
| Book tickets across multiple providers | Each system confirms at different times | Saga and conditional compensating actions |
| Save attached file then publish post | Temp file may remain on DB error, yet published post must reference a valid file | Temp upload, confirm/mark later, cleanup, and retries |

Concepts to distinguish:

- **Local atomicity**: all changes belonging to **one** DB transaction commit or roll back together.
- **Eventual consistency**: systems may diverge temporarily yet are designed to converge once processing and recovery steps succeed.
- **Idempotency**: repeating the same request with the same key produces no unintended extra business effects.
- **At-least-once delivery**: messages may be delivered at least once when infrastructure recovers and retries; hence **duplicates can occur**.
- **Compensation**: a new business action to offset the effect of an already-completed action, such as a refund. It is not equivalent to a physical rollback.

A system can only uphold guarantees as strong as the actual capabilities of its DB, broker, partner APIs, and progress tracking.

## 3. Why "Write DB Then Publish Immediately" Is Still Unsafe

Consider these two lines:

```java
orderRepository.insert(order); // JDBC transaction has committed.
eventPublisher.publish("ORDER_CREATED", order.id());
```

If the Java process dies after the first line, the event can be lost forever. Reversing the order does not help either: the broker can receive the event while the order-creation transaction fails.

Even if you put `publish()` in a `try` block and call `rollback()` if it errors, the broker may **already have received** the event while Java merely timed out waiting for acknowledgment. You cannot infer exact external effects purely because an HTTP/broker client threw an error.

Therefore, for the requirement **"if the order exists, the intent to publish the event must be durably stored,"** write the publish intent into **the same DB** as the order. This is the core idea of the **transactional outbox**.

## 4. Transactional Outbox: Committing Data and Event Intent Together

An outbox is a table in the same transactional database as the business tables. On each successful operation, the application saves both the business record and an unpublished event record within **the same JDBC transaction**.

```mermaid
sequenceDiagram
    participant API as Java API
    participant DB as Database
    participant Relay as Outbox relay
    participant MQ as Broker
    participant Worker as Consumer
    API->>DB: BEGIN; INSERT orders; INSERT outbox
    API->>DB: COMMIT
    DB-->>API: COMMIT succeeded
    Relay->>DB: Read unpublished outbox rows
    Relay->>MQ: Send eventId + payload
    MQ-->>Relay: Ack durable receipt
    Relay->>DB: Mark as published
    MQ->>Worker: Deliver event (may repeat)
    Worker->>Worker: Deduplicate and process idempotently
```

**Meaning of the guarantee**:

- When the DB transaction rolls back, both the order **and the outbox record** vanish.
- When the DB transaction commits, the outbox record exists durably for the relay to send later, even if the API process stops.
- If the relay crashes after the broker acknowledges receipt yet before marking `published_at`, the event will be **re-sent**. Outbox solves the risk of losing events due to "commit then crash," yet **does not by itself guarantee exactly-once processing at the receiver**.

### Example Schema in PostgreSQL

```sql
CREATE TABLE orders (
    order_id UUID PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL CHECK (total_amount > 0),
    status VARCHAR(32) NOT NULL
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL REFERENCES orders(order_id),
    event_type VARCHAR(64) NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ NULL
);

CREATE INDEX idx_outbox_pending
    ON outbox_events (created_at, event_id)
    WHERE published_at IS NULL;
```

`orders` and `outbox_events` reside in **the same database** so the JDBC transaction covers both. The `event_id` key is the event identifier used consistently across sending and reprocessing. `aggregate_id` points to the business entity; `event_type` and `payload_json` describe the message content. When evolving event schemas, include a version in the payload/schema contract so consumers can upgrade smoothly.

`TIMESTAMPTZ`, `UUID`, and partial indexes in this sample are PostgreSQL features; other DBs have equivalent types/syntax and index designs, though not necessarily identical.

### One JDBC Transaction Writing Both Records

Java example using `DataSource` and `PreparedStatement`. `orderId` and `eventId` are generated and kept stable at the request boundary; `payloadJson` is produced by a JSON serializer at the calling layer and matches the order data semantically.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import java.util.UUID;
import javax.sql.DataSource;

public final class OrderWriter {
    private OrderWriter() {}

    public static void createPendingOrder(
            DataSource dataSource,
            UUID orderId,
            UUID eventId,
            long customerId,
            BigDecimal amount,
            String payloadJson) throws SQLException {

        Objects.requireNonNull(dataSource, "dataSource");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(payloadJson, "payloadJson");
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("total_amount must be positive");
        }

        String insertOrder = """
            INSERT INTO orders(order_id, customer_id, total_amount, status)
            VALUES (?, ?, ?, 'PENDING')
            """;
        String insertOutbox = """
            INSERT INTO outbox_events
                (event_id, aggregate_id, event_type, payload_json)
            VALUES (?, ?, 'ORDER_CREATED', ?)
            """;

        try (Connection con = dataSource.getConnection()) {
            boolean oldAutoCommit = con.getAutoCommit();
            boolean transactionStarted = false;
            boolean transactionEnded = false;
            Throwable primaryFailure = null;

            try {
                con.setAutoCommit(false);
                transactionStarted = true;

                try (PreparedStatement ps = con.prepareStatement(insertOrder)) {
                    ps.setObject(1, orderId); // PostgreSQL JDBC supports UUID.
                    ps.setLong(2, customerId);
                    ps.setBigDecimal(3, amount);
                    ps.executeUpdate();
                }

                try (PreparedStatement ps = con.prepareStatement(insertOutbox)) {
                    ps.setObject(1, eventId);
                    ps.setObject(2, orderId);
                    ps.setString(3, payloadJson);
                    ps.executeUpdate();
                }

                con.commit();
                transactionEnded = true;
            } catch (SQLException | RuntimeException | Error failure) {
                primaryFailure = failure;
                if (transactionStarted) {
                    try {
                        con.rollback();
                        transactionEnded = true;
                    } catch (SQLException | RuntimeException | Error rollbackFailure) {
                        if (rollbackFailure != failure) {
                            failure.addSuppressed(rollbackFailure);
                        }
                    }
                }
                throw failure;
            } finally {
                if (transactionStarted && transactionEnded) {
                    try {
                        con.setAutoCommit(oldAutoCommit);
                    } catch (SQLException | RuntimeException | Error resetFailure) {
                        if (primaryFailure != null) {
                            if (resetFailure != primaryFailure) {
                                primaryFailure.addSuppressed(resetFailure);
                            }
                        } else {
                            throw resetFailure;
                        }
                    }
                }
            }
        }
    }
}
```

Key points to understand:

- Both `INSERT`s and `commit()` execute on **a single `Connection`**. If the outbox insert fails before commit, the transaction rolls back so no orphan order exists without an event.
- `PreparedStatement` parameterizes values; `payloadJson` is passed via `setString()`, never concatenated directly into SQL. The payload-building layer must ensure the serializer and event structure match the contract.
- Closing resources with `try-with-resources` and attaching rollback/restore failures as `suppressed` preserves the original exception. Restore `autoCommit` only when commit/rollback returned successfully; a failed rollback requires the connection pool to handle an untrustworthy connection.
- If `commit()` throws due to a lost connection, **you cannot assert the transaction did not commit**. Query the DB by `orderId` or stable request key before retrying. Primary key constraints help detect duplicates, yet on conflict you must verify the request contents actually match.
- The example does not yet handle advancing from `PENDING` to subsequent states, validating JSON content, or full API-level deduplication. Those parts must be added per business needs.

Note: a `Connection` obtained from a pool must have an appropriate lifecycle; if rollback fails, do not assume `close()` causes **every** pool to evict broken connections. Production systems must verify pool/driver policies. Only transactional relational data sources participating in that same transaction receive the atomicity guarantee above.

## 5. Relay: Publishing After Commit and Accepting Possible Duplicates

A background process reads outbox events lacking `published_at`, sends them to the broker, awaits broker acknowledgment, and updates the DB:

```sql
-- Example query for pending events:
SELECT event_id, aggregate_id, event_type, payload_json
FROM outbox_events
WHERE published_at IS NULL
ORDER BY created_at, event_id
LIMIT 100;

-- Mark only after the broker confirms durable receipt:
UPDATE outbox_events
SET published_at = CURRENT_TIMESTAMP
WHERE event_id = ? AND published_at IS NULL;
```

The relay must send **the same `event_id` on retries**, and send payloads conforming to the agreed schema/version. "The publisher finished calling send" does not mean the broker durably stored it: depending on the client, wait for proper publisher confirms/acks.

Order matters:

1. Read unpublished event records.
2. Publish the message and wait for confirmation per broker contract.
3. Open a JDBC operation to update `published_at`.

If you mark before sending, the relay may crash and leave the event **never** sent. If you send before marking, the relay may crash between the two steps and cause **duplicate sending**: that is the right trade-off for an at-least-once strategy.

With multiple concurrent relays, the simple query above **does not partition work**: two workers can read the same row. You need a work-claiming mechanism via short transactions, row locking, or time-bounded leases—for example `FOR UPDATE SKIP LOCKED` in PostgreSQL—along with retry and lease-recovery rules when a worker dies. Never hold DB row locks while waiting on HTTP/broker calls; a practical pattern is to claim quickly, commit the lease state, publish outside the transaction, and then mark completion.

Expired leases or interrupted workers can still cause two duplicate sends. Thus **claiming jobs does not replace consumer-side deduplication**. If business rules require events for the same order to arrive in strict order, design per-aggregate sequences, message partitioning/keys, and relay ordering accordingly; `ORDER BY created_at` alone does not guarantee final ordering across multiple workers and retries.

For persistent failures, the relay should store attempt counts, next retry time, last error, and attention-needed status; use backoff, alerting, and controlled replay capabilities. Outbox tables can be archived/purged per retention policy **after** publication is confirmed and past the reconciliation window.

## 6. Consumers Must Also Be Safe When Receiving Duplicate Events

Suppose a consumer updates a reporting table and commits, yet crashes before acknowledging the message to the broker. The broker may redeliver the same event. If the consumer blindly increments order counts on every delivery, reports will double-count.

For a consumer updating **its own DB**, you can use an **inbox/dedup table** inside the same transaction as the business work:

```sql
-- PostgreSQL, in the consumer's DB:
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);

-- Consumer handler code executes inside ONE JDBC transaction:
INSERT INTO processed_events (consumer_name, event_id)
VALUES (?, ?)
ON CONFLICT DO NOTHING;

-- Execute business SQL only when executeUpdate() == 1.
-- If executeUpdate() == 0, event was already processed: skip business updates.
-- COMMIT everything, then ACK the broker.
```

Worker sequence:

1. Receive `event_id` and payload; validate event type, version, and required fields.
2. Within **one JDBC transaction**, insert `(consumer_name, event_id)` into `processed_events`.
3. If the insert succeeds, execute business updates in **the same transaction**; if the key already exists, do not re-execute.
4. Only after `commit()` succeeds, ACK the broker; on error, roll back and let the broker redeliver per retry policy.

Recording the processed marker **before** business updates yet **inside the same transaction** is safe: if business updates fail, the dedup marker rolls back too. If the marker and business updates lived in separate transactions, the consumer could mark "processed" without actually updating data.

Consumers must define a stable `consumer_name` per logical processor; using globally unique `event_id` values prevents duplicates. If an event arrives with the same ID yet a different payload, that is a contract violation to detect, never silently treat as normal.

**Crucial limitation:** an inbox only provides atomicity guarantees for **SQL changes inside that same consumer DB**. If the consumer calls an external SMS or payment API, the inbox cannot roll back that API. You still need the target service's idempotency key, progress tracking, retry/reconciliation, or a subsequent outbox.

## 7. External APIs: Idempotency Keys and Unknown States

Payment example:

```text
App sends charge(orderId, amount, key=paymentRequestId)
     |
     +-- Payment gateway captures funds successfully
     |
     +-- Network drops before returning response
App sees timeout, does not know whether funds were captured
```

If you retry with a **new** request, the customer risks being charged twice. A better design usually includes:

- Generate a stable `paymentRequestId`/idempotency key **before the first call**, persist it with the order, and pass the same key across all retries.
- Use an idempotency mechanism **genuinely supported** by the payment gateway; verify scope, key retention window, request-matching rules, and response-replay behavior. Do not assume every API supports this.
- Persist meaningful states such as `PENDING_PAYMENT`, `PAYMENT_UNKNOWN`, `PAID`, `PAYMENT_FAILED`; state transitions must be conditional, audited, and duplicate-safe.
- On timeout or response-path errors, query status by key at the provider if supported; reconcile webhooks/events and transaction ledgers before deciding to retry, cancel, or refund.
- Verify webhook signatures, handle late, out-of-order, or duplicate webhooks; use event IDs or payment IDs for DB-level deduplication.

Without reliable external idempotency/status lookup or reconciliation, the application **cannot promise exactly-once execution for that operation**. Whenever unknown states impact money, orders, or user entitlements, include exception paths or manual operational intervention.

An important rule: **the idempotency key must represent the same business intent**—never generate a new UUID on each retry. Also guard against the same key arriving with different amount/currency/customer parameters: validate the parameter contract and reject incompatible requests.

## 8. Sagas When Workflows Span Multiple Services

Outbox reliably communicates changes from a single DB. Yet a workflow like "book ticket, capture payment, reserve stock, send confirmation" is a **sequence of business decisions** where each service owns its own transaction. A **Saga** models a sequence of local steps and compensating steps when part of the flow fails.

Example order workflow:

```mermaid
flowchart TD
    A[Create order: PENDING] --> B[Reserve stock]
    B -->|Success| C[Charge payment]
    B -->|Failure| X[Reject order]
    C -->|Success| D[Confirm order]
    C -->|Failure known| E[Release reserved stock]
    E --> X
    C -->|Timeout / unknown| F[Query and reconcile payment]
    F -->|Charged| D
    F -->|Not charged| E
```

Principles:

1. Each step persists state **in that service's own DB** using a local transaction.
2. Each request to another service carries an idempotency key and can be safely retried per contract.
3. Success/failure results are durably stored and trigger the next step, typically via outbox/events or a stateful orchestrator.
4. When a step completed yet the overall workflow fails, execute **compensation** such as refunding or releasing inventory; compensating steps can also fail and need retry/reconciliation.
5. Every step must handle **unknown** outcomes, out-of-order events, and duplicate state transitions.

Sagas have two common coordination styles:

| Approach | How it operates | Best suited for |
| --- | --- | --- |
| **Orchestration** | A coordinator stores state and instructs each service to execute/compensate | Multi-step workflows with complex branching and timeouts |
| **Choreography** | Services react to each other's events without a central coordinator | Simpler flows with clear service boundaries and low cross-dependencies |

Compensation is not a perfect reversal like a DB rollback. For instance, a refund may incur fees, settle slowly, or take extra time; a sent email cannot be "unsent." Thus decide beforehand which intermediate business states may become visible, recovery paths, and acceptable latency.

## 9. Files and Object Storage: Situations Without Rollback

Suppose a user uploads an image and the application saves its URL in the DB:

- **Upload first, commit DB later:** commit may fail, leaving an orphan file.
- **Commit DB first, upload later:** users may see a record pointing to a file that does not yet exist.

A sound design typically uses states:

1. Upload the file to a **temporary/staging** area, assign a stable `upload_id`, and record an expiration time.
2. Inside the JDBC transaction, create the business record in `PENDING_FILE` status referencing `upload_id`; optionally write a finalization job to an outbox.
3. A post-commit worker verifies/promotes the file to its final location using a retryable operation; once successful, updates the DB to `READY`.
4. Display completed records only when status is `READY`; purge expired staging files and reconcile missing or unreferenced objects.

Do not expect `DELETE` on a remote object inside a `catch` block to suffice: the delete call can fail, the upload request might succeed despite a lost response, and retries can duplicate work. You need stateful, repeatable cleanup jobs.

If the storage service supports deterministic object keys and conditional writes, use them to make retries safe. For sensitive data, cleanup jobs and temporary access permissions must also adhere to the system's security requirements.

## 10. When to Consider Distributed Transactions (XA/2PC)?

Some systems use JTA/XA with supporting resources to coordinate **two-phase commit (2PC)**. In principle, the coordinator asks participants to prepare before deciding to commit or roll back. However:

- Ordinary JDBC `DataSource` and `Connection` **do not automatically turn** arbitrary systems into an XA transaction. You need XA-capable resources, a transaction manager, and specific configuration.
- Participants can hold locks for extended periods during prepare; on network errors or coordinator crashes, recovery is complex and can delay releasing resources.
- Email, SMS, ordinary HTTP APIs, many object stores, and many external services **do not support** XA/2PC protocols.
- Even when supported, evaluate operational cost, failure modes, latency, and recovery capabilities using vendor documentation.

Do not choose 2PC merely because business rules "want all or nothing." When external side effects lack a shared distributed commit protocol, progress states, idempotency, outbox, and compensation are usually more viable choices.

## 11. Design Decision Matrix

| Problem to solve | Foundational solution | What still must be handled |
| --- | --- | --- |
| Updating multiple tables in one DB | JDBC transaction, `setAutoCommit(false)`, `commit/rollback` | SQL exceptions, isolation, deadlocks, connections |
| Writing business data and guaranteeing events aren't lost after commit | Transactional outbox | Relay, retries, duplicate delivery, retention |
| Processing the same event multiple times in consumer DB | Inbox/dedup in the same business transaction | Schema/versioning, ordering, concurrency |
| Calling a payment API that might timeout | Idempotency key + states + query/reconciliation | Whether provider truly supports it, key expiration, ambiguous states |
| Multi-step flow across services | Saga/orchestration or choreography | Compensation, failed compensation, idempotency |
| DB combined with file/object storage | Staging + `READY` status + cleanup | Orphan objects, missing files, retries, access control |
| Multiple genuinely XA-capable resources | JTA/XA/2PC after careful evaluation | Coordinator recovery, locks, performance, complexity |
| Non-critical notifications that may be dropped | Documented best-effort | Do not claim guaranteed delivery; monitor acceptable loss rate |

No single pattern is right by default for every situation: selection criteria are **the consequences of delay, loss, duplication, or partial completion**, target service capabilities, and the operational cost of recovery mechanisms.

## 12. Preserving State Across Difficult Failure Modes

| Timing of failure | Possible outcome | Handling approach |
| --- | --- | --- |
| Error writing business table before `commit` | Transaction rolls back; neither order nor outbox exists | Report error, preserve cause; retry per DB policy |
| Business write succeeds yet outbox write fails | Both roll back in one transaction | Do not publish event independently |
| `commit()` times out / loses response | May have committed or not | Look up by stable request/order key; do not immediately recreate with a new ID |
| DB commit succeeds, API dies before relay | Outbox record remains in DB | Relay picks it up upon restart |
| Broker received message, relay dies before `published_at` | Event is re-sent | Reuse same `event_id`; consumer deduplicates |
| Consumer committed yet died before ack | Broker may redeliver | Inbox/dedup in the same processing transaction |
| External API executed yet returned timeout | External state is uncertain | Query/reconcile by idempotency key |
| Compensation also fails | Business operation may remain in an intermediate state | Controlled retries, alerts, and manual resolution when needed |
| Two workers process the same outbox row | May publish duplicates | Claim/lease plus downstream deduplication |

In all failure cases, **preserve the original exception** from JDBC/driver and attach rollback/cleanup errors as suppressed where appropriate. Never return a fake `SUCCESS` if a primary step failed; likewise, never claim "everything rolled back" when external side effects exist or `commit()` lost its response.

## 13. Observability and Reconciliation to Ensure Convergence

Eventual consistency is meaningful only if you have ways to detect and repair stuck operations. Monitor at minimum:

- **Outbox lag**: age of oldest unpublished event, queue backlog size, retry counts, and last error.
- **Consumer lag**: events published but not yet processed successfully by consumers; rate of duplicates skipped.
- **Intermediate states**: number of orders stuck in `PENDING_PAYMENT`, `PAYMENT_UNKNOWN`, `PENDING_FILE` past threshold.
- **Reconciliation**: periodically compare internal DB state against ledgers/payment providers, inventory, or object storage; output discrepancies for repair.
- **Tracing correlation**: `request_id`, `order_id`, `event_id`, `payment_request_id` appearing across logs/traces and state tables.

Do not log only `SQLException.getMessage()`: keep `SQLState`, vendor error codes, cause, `getNextException()`, and suppressed exceptions when diagnosing. Never log access secrets, card details, or unnecessary private content in logs/payloads.

Set alert thresholds for pending durations and repeated failures; maintain a safe replay procedure (retaining old IDs), route exceeded-retry items to a manual resolution queue, and verify that compensating steps do not trigger unintended side effects.

## 14. Testing Failure Modes Instead of Only the Happy Path

An important test suite should run against a **real DB and driver** for the JDBC portion, paired with fake brokers/APIs to deliberately inject faults at boundaries. Tests should assert persisted data states and event identities/IDs, not just error messages.

| Deliberately induced scenario | Expected outcome |
| --- | --- |
| `INSERT orders` succeeds, `INSERT outbox_events` throws | Neither table has new data after rollback |
| Both `INSERT`s succeed and commit | Order + exactly one unpublished event coexist |
| API dies after commit, before publish | Relay recovers and publishes event from outbox |
| Relay sends successfully yet dies before marking | Consumer sees the same `event_id` again and does not re-apply business logic |
| Consumer receives same event multiple times, even concurrently | SQL effect happens once thanks to unique key and transaction |
| Consumer rolls back after inbox write yet before business write | Inbox marker rolls back too; event can be retried |
| Payment API times out after charging | Idempotency key stays unchanged; query/reconcile rather than charging again |
| Two-step saga: payment declined | Inventory released, order moves to rejected state |
| Compensation fails | Pending-repair state exists, retried/monitored instead of lost |
| Two relays run concurrently and lease expires | No lost events; duplicates may occur yet consumer tolerates them |
| File uploaded, DB commit fails | Temp file is cleaned up later |
| JDBC commit returns timeout | Code enters state-verification branch rather than arbitrarily creating a new request |

Test boundaries both **before and after one side confirms success**. For instance, kill the worker right after broker ack yet before the DB update to demonstrate why an outbox cannot prevent duplicate messages by itself. If the feature captures real payments, use the provider's sandbox and verify idempotency per their documentation.

## 15. Design Exercises

**Exercise 1 — Orders and emails.** Design a JDBC schema for `orders` and `outbox_events`, write the `INSERT` statements using `PreparedStatement`, and explain why they must commit together. Describe at least two relay crash points.

**Exercise 2 — Receiving duplicate events.** Build a consumer storing `processed_events` and updating `daily_order_summary`. Create a test sending the same `event_id` three times; verify the summary increments only once. Clarify why the dedup marker must share a transaction with the summary update.

**Exercise 3 — Ambiguous payment.** The payment gateway received a request with `paymentRequestId=P123` and captured funds, yet the application only received a timeout. Describe the retry/lookup flow and DB states to persist. What happens if the application generates a new key on every attempt?

**Exercise 4 — Writing files.** A user profile includes a file uploaded to object storage. Choose a staging approach, visibility status, and cleanup job. List cases of orphan files and cases where the DB points to an unready file.

**Exercise 5 — Saga.** An order requires reserving inventory, payment, issuing a ticket, and sending an email. Design the states, events, compensating steps, and unknown-outcome handling. State clearly which actions can be compensated via business tasks and which cannot truly be undone.

### Solution Evaluation Hints

A satisfactory solution clearly describes: **transaction boundaries** at each step, stable **idempotency keys**, **crash scenarios between two systems**, **side-effect-free retry** capability, states requiring reconciliation, and completion/compensation rules. If an answer merely says "wrap everything in `try/catch` and roll back on error," it has not solved external side effects.

## 16. Production Readiness Checklist

1. Have all side effects been classified: inside the SQL transaction or external to the DB?
2. For mandatory post-commit effects, is the processing intent durably stored in the same transaction (outbox or equivalent)?
3. Does the relay mark completion only after target acknowledgment per contract, and reuse the same `event_id` on retries?
4. Can consumers receive the same message multiple times, including concurrently and across restarts?
5. Do external APIs have stable idempotency keys, ambiguous-outcome lookup mechanisms, and reconciliation plans?
6. Are intermediate business states and compensating steps observable, retryable, and resolvable when stuck?
7. Do concurrent workers use claims/leases and a strategy for out-of-order events if needed?
8. Is a `commit()` timeout treated as a state needing verification rather than assuming rollback succeeded?
9. Are logs/traces correlated by request ID and event ID; are alerts set for outbox/consumer lag and overdue states?
10. Have failures before commit, after commit, after publish, before ack, and during compensation been tested on a real DB?

In **JDBC**, transactions are the foundation for protecting data within a single database. When a business operation creates side effects in other systems, consistency must be **designed as a stateful workflow with stable identifying keys and recovery paths**, rather than relying solely on `Connection.rollback()`. Transactional outboxes, idempotent consumers, reconciliation, and sagas help systems survive network errors, restarts, and duplicate messages while still knowing what happened and what remains to be processed.
