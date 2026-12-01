# Ensuring Results Are Not Duplicated When an Operation Is Re-Executed

In distributed systems, a request can be sent multiple times even if the user clicked a button only once. A client might time out when the server has already finished processing but the response never arrived; a worker might redeliver a message after losing connection; an application might retry a transaction after a deadlock or serialization error. If every execution produces a new effect, the system could charge money, create orders, or send notifications multiple times.

**Idempotency** is the ability to execute the same request multiple times such that the final business outcome is equivalent to executing it once. A common way to achieve this is to attach an **idempotency key** to the request, persist this key with a `UNIQUE` constraint, and record the processing result in the same transaction as the business state change.

## 1. Why Can an Operation Be Re-Executed?

Suppose an e-commerce application submits a payment request for 500,000 VND. The server processes the request and commits the transaction to the database, but the response is lost in transit. The client only sees a timeout.

The client cannot know for certain what happened:

- The request never reached the server.
- The server received the request but has not processed it yet.
- The server failed processing and rolled back.
- The server committed successfully, but the response was lost.

If the client sends a new request without the server recognizing it as the same operation, the system may create two payments.

```text
Client                         Server / Database
  │                                   │
  ├──── POST /payments ──────────────▶│
  │                                   ├── create payment
  │                                   ├── COMMIT
  │                                   │
  │          response lost            │
  ◀──────────── timeout ──────────────┤
  │                                   │
  ├──── resend request ──────────────▶│
  │                                   ├── without deduplication:
  │                                   │   may create a second payment
```

This is why retries cannot simply be treated as "resending the same statement". The application needs a way to recognize the same business intent across multiple transmissions or executions.

## 2. What Does Idempotency Mean?

An idempotent operation can be applied multiple times without changing the final state further after the first application.

Example:

```sql
UPDATE users
SET enabled = TRUE
WHERE id = 101;
```

Running this statement once or multiple times leaves `enabled` as `TRUE`. This is an idempotent operation provided there are no other side effects such as incrementing a counter, emitting an event, or writing an audit entry on each run.

Conversely:

```sql
UPDATE accounts
SET balance = balance - 100000
WHERE id = 101;
```

Every execution deducts money again. This is not an idempotent operation. If the client retries after a timeout and the server re-executes the statement, the balance could be deducted twice.

Comparison:

| Operation type | Example | Repeated execution |
|---|---|---|
| State assignment | `enabled = TRUE` | State remains TRUE |
| Delete by identifier | Delete resource with specific ID | Resource remains non-existent; response code may differ |
| Add/subtract | `balance = balance + amount` | Each execution adds another change |
| Create new record | `INSERT` an order | May create multiple orders without a deduplication key |
| Send email | Send same content multiple times | Recipient may receive multiple emails |

Idempotency refers to **business effects**, not requiring every call to return the exact same HTTP status code or response latency. For instance, the first call may return `201 Created`, while a resend returns the stored result with `200 OK`; both still represent the same business outcome.

## 3. Idempotency Keys Identify the Same Request

The client generates a unique key for one business intent and sends that key with the request. If retrying, the client must resend the **exact same key**.

Example:

```http
POST /payments
Idempotency-Key: 9f2c1a1e-7b6a-4d7c-a3c0-4d8f8a2e7c11
Content-Type: application/json

{
  "orderId": "ORD-2026-00125",
  "amount": 500000,
  "currency": "VND"
}
```

If the client times out, it resends the same request with the same `Idempotency-Key`. The server uses the key to recognize this as a re-execution of the same operation.

Never generate a new idempotency key for each retry. If every transmission carries a new key, the server treats them as independent requests and deduplication ceases to work.

### Key Scope

A key needs a well-defined scope. In practice, a combination is often used:

```text
tenant_id + operation_name + idempotency_key
```

For example, key `abc-123` from tenant A when creating a payment does not necessarily collide with key `abc-123` from tenant B or a different operation. The scope should align with the API contract and business boundaries.

Clients should generate keys with low collision probability, typically using random UUIDs or random identifiers of sufficient length. Never use emails, phone numbers, or personal data directly as keys, as they can leak sensitive information and be accidentally reused.

## 4. Persisting Idempotency Keys with a UNIQUE Constraint

The database must enforce key uniqueness because two requests can arrive concurrently. An illustrative table:

```sql
CREATE TABLE idempotency_requests (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    operation_name VARCHAR(80) NOT NULL,
    idempotency_key VARCHAR(120) NOT NULL,
    request_hash VARCHAR(64) NOT NULL,
    status VARCHAR(30) NOT NULL,
    response_code INTEGER,
    response_body TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    CONSTRAINT uq_idempotency_scope_key
        UNIQUE (tenant_id, operation_name, idempotency_key)
);
```

Key fields:

- `tenant_id`: entity owning the request, such as a customer or organization.
- `operation_name`: protected operation type, e.g., `CREATE_PAYMENT`.
- `idempotency_key`: client-supplied identifier.
- `request_hash`: fingerprint of the canonicalized business payload.
- `status`: processing state, e.g., `PROCESSING`, `SUCCEEDED`, or `FAILED_FINAL`.
- `response_code`, `response_body`: outcome that can be replayed for retries.

The `UNIQUE` constraint is the decisive component ensuring two transactions cannot simultaneously claim the same key in the same scope. Checking with `SELECT` before `INSERT` cannot replace this constraint because two concurrent transactions can both read an empty result.

## 5. Saving the Result and Business Changes in the Same Transaction

For operations modifying data only within a single database, a simple and safe design is inserting the idempotency record, applying the business change, and saving the return result in **one atomic transaction**.

Execution flow:

1. Begin transaction.
2. Attempt to insert the idempotency key under the `UNIQUE` constraint.
3. If the insert succeeds, the current transaction owns this execution.
4. Apply the business changes.
5. Store the completion status and response result in the idempotency record.
6. Commit all changes together.
7. If the key already exists, read the existing record, compare the request hash, and replay the stored result.

PostgreSQL example:

```sql
BEGIN;

INSERT INTO idempotency_requests (
    tenant_id,
    operation_name,
    idempotency_key,
    request_hash,
    status
)
VALUES (
    7,
    'CREATE_PAYMENT',
    '9f2c1a1e-7b6a-4d7c-a3c0-4d8f8a2e7c11',
    'sha256-of-canonical-request',
    'PROCESSING'
)
ON CONFLICT (tenant_id, operation_name, idempotency_key)
DO NOTHING
RETURNING id;

-- If INSERT returns an id:
--   create the payment and store the result in the same transaction.
-- If no row is returned:
--   read the existing idempotency record, verify request_hash,
--   and return the stored result.

COMMIT;
```

This is an illustrative SQL skeleton; branching depends on the application and driver. Never commit a `PROCESSING` idempotency record first and then process the payment if using this single atomic transaction model. The `PROCESSING` state is inserted uncommitted, so other transactions do not observe it as a published outcome.

### Why Must the Record Be Saved in the Same Transaction?

Consider two separate writes:

**Save record first, commit, then create payment:** if the server crashes after committing the record but before creating the payment, a retry sees the key already exists yet no payment exists. The system might return an incorrect outcome or remain stuck in processing.

**Create payment first, commit, then save idempotency record:** if the server crashes after committing the payment but before saving the key, a retry fails to recognize the operation already ran and may create a second payment.

If the payment and idempotency record share the same transaction, the database commits both or rolls back both:

```text
BEGIN
  INSERT idempotency record
  INSERT payment / update business data
  UPDATE idempotency record with result
COMMIT

Outcome:
  all commit together, or all roll back together
```

Thus, if the server loses connection after commit, a retry can find the completed record and return the original result.

## 6. Two Requests with the Same Key Arriving Concurrently

Suppose `T1` and `T2` both send key `K` with the same request payload.

With a unique index, one transaction wins the right to insert the key first. The other transaction must wait for the outcome of the transaction holding the unique lock or be handled by the DBMS via its equivalent mechanism.

```text
T1                                      T2
-----------------------------------     -----------------------------------
BEGIN                                   BEGIN
INSERT idempotency key K                
                                        INSERT key K → waits on UNIQUE conflict
Create payment                          waiting
Store response                          waiting
COMMIT                                  waiting
                                        INSERT produces no row due to conflict
                                        SELECT committed record K
                                        Return stored response
```

If `T1` commits, `T2` detects the key already exists and replays the result. If `T1` rolls back, `T2` can win the insert and execute the operation. Therefore, a retry does not automatically fail simply because the first request started earlier.

In PostgreSQL under `READ COMMITTED`, `INSERT ... ON CONFLICT DO NOTHING` may skip inserting because another transaction just committed a conflicting key unseen by the statement's snapshot. On the next statement, a fresh snapshot can read the committed record. Under other isolation levels or DBMSs, the application may receive a serialization error or need to retry the transaction; rely on the exact DBMS semantics.

## 7. Same Key with Different Request Content

One key represents one business intent. Therefore, if the same key is resent with a different amount or order, the server must not silently return the old result or execute the new request.

Example:

```text
First call:
  key = K
  orderId = ORD-1
  amount = 500000

Subsequent call:
  key = K
  orderId = ORD-2
  amount = 900000
```

Two requests share the same key but differ in content. The server should detect the mismatch and return an appropriate conflict error, typically HTTP `409 Conflict` per API contract.

`request_hash` helps compare payloads. The hash should be computed from a canonical representation of business-significant fields, for example:

```text
canonical_request = {
  tenantId,
  operationName,
  orderId,
  amount,
  currency
}

request_hash = SHA-256(canonical_request)
```

Do not hash raw JSON if property ordering, whitespace, number formatting, or Unicode representation can vary without changing request semantics. Canonicalize data before hashing and include only fields determining business intent in the fingerprint.

## 8. Replaying the Result for Retries

If the key already exists and the request hash matches, the server can return the stored result. Depending on the API, the record may store:

- HTTP status code or business result code.
- Created payment/order ID.
- Canonicalized response body.
- Completion timestamp.
- Headers needed to reconstruct the response, if required by the API contract.

Example initial response:

```json
{
  "paymentId": "PAY-90125",
  "status": "SUCCEEDED",
  "amount": 500000,
  "currency": "VND"
}
```

When the client resends the same key and content, the server returns `PAY-90125` instead of creating `PAY-90126`.

Not every header needs to be stored. Never store secrets such as full payment card numbers, access tokens, or authentication credentials in the response cache. Store only data needed to reconstruct the outcome per API contract and apply appropriate data protection policies.

## 9. The PROCESSING State and Handling In-Flight Requests

There are two common designs.

### Single-Transaction Atomic Design

The `PROCESSING` record, business changes, and completion outcome all reside inside one transaction. Duplicate-key requests block waiting for the unique conflict to resolve. Once the first transaction commits, the subsequent request reads the completed result; if the first rolls back, the subsequent request can proceed.

The advantage is never leaving behind a committed `PROCESSING` record without an owning process. This design fits when database processing is short and can finish inside one transaction.

### Multi-Step Durable State Design

For long-running work or calls to external services, the application can commit the `PROCESSING` state first, then a worker processes it and transitions it to `SUCCEEDED` or `FAILED_FINAL`.

This design requires extra coordination mechanisms:

- `owner_token` or lease to identify the worker currently owning the job.
- `lease_expires_at` to detect when a worker died or held work too long.
- Atomic claim/renew lease mechanism.
- Recovery workflow for expired leases while preventing two workers from triggering side effects simultaneously.
- Retryable error states versus terminal non-retryable failure states.

If a duplicate-key request arrives while the committed status is `PROCESSING`, the API can return `202 Accepted`, status info for polling, or an "in progress" error per contract. Never blindly treat every `PROCESSING` state as failed and restart the operation.

These two designs solve different needs. Do not mix them without clear rules for transactions, ownership, and recovery.

## 10. Idempotency with Side Effects Outside the Database

A database transaction only guarantees atomicity for changes within that database. It cannot roll back funds already captured by a payment gateway, an email already sent, or a message already accepted by a broker.

Example:

```text
BEGIN DATABASE TRANSACTION
  create payment record
  call payment gateway
COMMIT
```

If the payment gateway succeeds yet the database transaction rolls back, the two systems fall out of sync. If the server times out and calls the payment gateway again, the customer may be charged twice.

### Using Idempotency Keys at External Providers

If the payment gateway supports idempotency, pass a stable key for the same payment intent. When retrying, resend the same key so the provider recognizes the same operation. Internal keys and external keys should have a clear mapping for investigation and reconciliation.

Never assume a provider retains keys indefinitely or applies the same key scope. Review documentation regarding retention windows, handling of mismatched payloads, and status during request timeouts.

### Transactional Outbox

For events that must be published after database updates, write the event to an outbox in the same transaction:

```sql
BEGIN;

INSERT INTO orders (order_id, status)
VALUES ('ORD-125', 'CONFIRMED');

INSERT INTO outbox_events (event_id, event_type, payload)
VALUES ('EVT-9001', 'OrderConfirmed', '{...}');

COMMIT;
```

A worker reads the outbox and sends events to the broker. If the worker publishes successfully but crashes before marking the event sent, it may resend. Thus, the outbox ensures the event is saved atomically with the business transaction and can be replayed, while the consumer still needs deduplication or idempotent handling.

## 11. Idempotent Consumers and Inbox Tables

Message brokers typically provide at-least-once delivery in many configurations. A consumer may receive the same event multiple times due to retries, redeliveries, or crashing after processing but before ACKing.

One deduplication approach is storing processed `event_id` values in an inbox table with a unique constraint:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_processed_event
        UNIQUE (consumer_name, event_id)
);
```

The consumer processes the message within the same transaction:

```text
BEGIN

INSERT processed_events(consumer_name, event_id)
  -- if it already exists, do not process business logic again

If insert succeeds:
  update business data

COMMIT
ACK message
```

If the inbox insert and business update share the same transaction, crashing before commit rolls back both; the broker can redeliver and the consumer reprocesses. If the transaction commits but the ACK is lost, the message may be redelivered; the unique event ID lets the consumer recognize it was already processed and skip business execution.

If updating business data and recording the inbox entry happen in separate transactions, a gap remains that can cause duplicate processing or missed work. The transaction boundary must cover both the deduplication marker and the database effects it protects.

## 12. Exactly-Once and Practical Limits

"Exactly-once" is often used to describe the desire for a business operation to produce an effect only once, even though messages or requests may be delivered multiple times. Over a network, however, a sender usually cannot know for certain whether a receiver committed when the response is lost.

Many real-world systems combine at-least-once delivery with idempotency/deduplication to achieve an effect close to exactly-once within a defined boundary.

State the boundary of guarantees explicitly:

- A key is unique only within the internal idempotency table.
- An event is applied only once by the consumer to its business database.
- A payment intent is processed only once by the payment provider per their key policy.
- An email could still be sent twice if the email service lacks deduplication and the worker loses the response after sending.

No single database `UNIQUE` constraint can automatically guarantee exactly-once across all side effects spanning independent systems. You must combine transactions, outbox/inbox patterns, deduplication keys at each boundary, and reconciliation processes when state is ambiguous.

## 13. Idempotency Key Retention Period

Do not delete idempotency records too early. If a record is deleted while clients or messages still retry with the old key, the server may treat the request as new and execute it again.

Retention duration should reflect:

- How long clients may retry.
- How long brokers may redeliver messages.
- Retry windows of gateways or external services.
- Business reconciliation and investigation requirements.
- Data retention policies and system storage capacity.

For payments or financial operations, maintain a durable business constraint such as `UNIQUE(order_id, payment_attempt)` or a ledger that rejects duplicate writes by transaction identifier. Idempotency records may expire, yet critical financial invariants should not depend solely on a short-lived key cache.

Upon expiration, the system needs explicit behavior: whether keys can be reused, permanently rejected, or purged only after another durable business trail exists. Never let deduplication cleanup accidentally reopen the door to duplicate effects.

## 14. Safe Retries After Timeouts, Deadlocks, and Transient Errors

Retries only make sense when errors are classified and request identity is preserved.

| Error type | Typically appropriate handling |
|---|---|
| Timeout, unknown whether server committed | Resend same idempotency key; read back stored result |
| Deadlock victim | Roll back and retry entire transaction with same key if same business intent |
| Serialization failure | Start new transaction, re-read and re-check; do not re-run only final write |
| Connection lost before server received request | Can resend with same key |
| Validation error or unmet business condition | Do not retry indefinitely; return business error or ask user to modify request |
| Duplicate-key due to same idempotency key | Read request record, compare hash, and replay result or report in-progress |
| Same key with different payload | Reject because one key must not represent two different intents |

For transient errors, exponential backoff and jitter can be used:

```text
delay = min(max_delay, base_delay * 2^attempt)
wait(random(0, delay))
```

Cap retry attempts and total retry duration. If many clients retry simultaneously on a fixed schedule, load can surge in waves; jitter disperses attempts.

If a client receives no response after a period, it can query a status lookup endpoint using the same key instead of repeatedly sending creation requests.

## 15. Practical Design Principles

- Define a business intent and generate one idempotency key for that intent.
- Keep the same key across all retries of the same request.
- Scope keys by tenant, operation, and necessary fields.
- Enforce `UNIQUE` constraints/indexes in the database; never rely on pre-check `SELECT`s.
- Generate fingerprints from canonicalized payloads and reject same-key differing-content requests.
- For database effects, store the idempotency record and business outcome in the same transaction.
- For external side effects, use provider keys where supported, transactional outboxes, and consumer deduplication.
- Store enough output to replay meaningful responses; avoid storing unnecessary sensitive data.
- Define `PROCESSING` state, lease duration, and recovery procedures if using multi-step processing.
- Retain deduplication records long enough and protect long-term business invariants with appropriate constraints/ledgers.
- Only retry transient errors; use backoff, jitter, and attempt limits.

## 16. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| If the client sends the same JSON again, the server automatically knows it's the same request. | The server needs a stable identifier such as an idempotency key or business key to recognize the same intent. |
| Generating a new key on every retry is safe. | A new key causes the server to treat each attempt as an independent operation. |
| Saving the key only after processing finishes is enough. | If business changes commit first and the key isn't saved yet, retries can duplicate effects. Write in the same transaction when possible. |
| A UNIQUE key can roll back an already-sent email or payment. | Constraints only protect the database; external side effects need separate deduplication mechanisms. |
| Two requests with the same key always receive the same HTTP status code. | Different codes may be returned for the same business outcome; the API contract must specify this clearly. |
| Idempotency keys replace all business constraints. | They deduplicate the same request; invariants like one payment per order still require separate constraints if business rules demand it. |
| Exactly-once means a message is never delivered twice. | Messages can still be redelivered; consumers must deduplicate so effects are not applied twice. |
| Deleting old keys is just routine data cleanup. | Deleting too early can allow old retries to execute as brand-new requests. |

## 17. Self-Check

**Scenario 1:** The server committed a payment, but the client timed out before receiving the response. What should the client do when retrying?

**Answer:** Resend the exact same idempotency key and payload. The server finds the completed record and returns the original payment/result instead of creating a new payment.

**Scenario 2:** Two requests with the same key and payload arrive concurrently. Which component guarantees only one transaction produces the business effect?

**Answer:** The `UNIQUE` constraint/index on the key scope forces the two transactions to contend. The winning transaction writes the business outcome and idempotency record in the same transaction; the other reads the committed outcome or proceeds if the first rolls back.

**Scenario 3:** The same key is resent with a different amount. How should the server respond?

**Answer:** Compare the request hash/fingerprint and reject the request, because one key must not represent two different business payloads.

**Scenario 4:** The database committed an order and outbox event, but the worker died after publishing the event and before marking it sent. What can happen?

**Answer:** The worker may publish the same event again. The consumer must record the processed event ID and update business data in the same transaction so redelivery does not create a duplicate effect.

**Scenario 5:** Can you guarantee an email is sent strictly once solely via a database idempotency key?

**Answer:** No. The database cannot roll back or definitively verify side effects in an email service. You need idempotency/deduplication at the receiving service if supported, an outbox, and reconciliation; if the provider lacks deduplication, duplicate sends can still occur when responses are lost.

**Scenario 6:** When can an idempotency record be deleted?

**Answer:** After the defined retry/redelivery window and while the system still maintains a sufficiently durable business constraint or trail to prevent critical financial operations from being recreated. Retention must follow the API contract and storage policies, not arbitrary deletion.

When designing retries, start with the question: if the server finishes processing but the response is lost, will the next transmission recognize the same business intent? A stable idempotency key, a `UNIQUE` constraint, and results stored atomically alongside database changes form the foundation of that answer. For external side effects, deduplication mechanisms must extend across every system boundary.
