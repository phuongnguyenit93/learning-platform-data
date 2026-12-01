# Commit, Rollback, and Unknown Outcomes on Connection Loss

A Java application sends a **room booking** request to a NoSQL database. The database receives the operation, writes the data, and may have committed. Immediately afterward, the network connection drops before the response reaches the application. Java sees only a **timeout**.

The hard question is not “was there a network error?”, but: **did the transaction commit or not?** If the application treats a timeout as a failure and issues a brand-new request, it may book the room twice or charge the customer twice. If it treats a timeout as a success, it may tell the customer the room is booked even though the database actually wrote nothing.

This is the **unknown/ambiguous outcome** problem: from the client's perspective, after losing the connection, multiple distinct execution histories can lead to **the exact same timeout error**. You cannot deduce the commit result from a network exception alone.

Within the **Transactions and Atomicity** chapter of **Database NoSQL**, this lesson explains commit, rollback, atomicity, durability, and replication boundaries; how to handle timeouts, retries, and idempotency; key differences across MongoDB, DynamoDB, Cassandra, and Redis; and a Java architecture for recovering outcomes instead of creating duplicate side effects.

> **Guiding principle:** “I did not receive an ACK” **does not mean** “the database did not commit.” “I got a timeout” also **does not prove** “the database committed.” Keep state as **UNKNOWN**, use durable operation identifiers to look up or retry safely, and report business success or failure only with solid evidence.

## 1. Distinguishing Transactions, Commits, Rollbacks, and Network Responses

Commonly confused concepts:

| Concept | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| **Transaction** | Unit of change managed by the engine under a specific atomicity/isolation/durability contract | Every NoSQL database supports multi-document transactions identically |
| **Atomicity** | Within the guaranteed scope, a transaction's changes apply as one unit or not at all | Single-item atomicity covers email, HTTP, and payment services |
| **Commit** | Transitions the transaction to an accepted/durable state per engine contract | The client definitely received the commit confirmation |
| **Abort / rollback** | Cancels uncommitted changes, per supported mechanisms | External side effects after commit can be automatically undone |
| **Write acknowledgment (ACK)** | Message informing the client the database reached a specific confirmation level | ACK always means data exists on every replica in every region |
| **Timeout / connection loss** | Client did not receive a result in time or lost the connection | The transaction definitely failed |
| **Durability** | Committed data survives covered classes of failures | Every default configuration survives power loss and all disasters |
| **Isolation** | Governs how concurrent transactions observe and affect each other | Atomicity alone prevents lost updates, write skew, or overselling |

Example of an internal transfer between two wallets in a single store supporting transactions:

~~~~text
Account A: 1,000
Account B:   200

Transaction:
  A -= 100
  B += 100

After successful commit:
  A = 900
  B = 300

If aborted before commit:
  A = 1,000
  B =   200
~~~~

This is an **invariant within a single transaction boundary**. If the two accounts belong to two independent services, a transaction in database A does not automatically modify database B all-or-nothing.

### 1.1. The Commit Point Happens on the Server, Not at the Client's “Send” Call

A simple flow:

~~~~mermaid
sequenceDiagram
    participant Client as Java client
    participant DB as NoSQL database
    Client->>DB: Write / commit request
    DB->>DB: Check constraints and apply transaction
    DB->>DB: Reach commit decision
    DB-->>Client: Success acknowledgment
~~~~

**Commit** occurs according to the database's protocol. **ACK** is a network message sent after or around the steps defined by that protocol.

If the response is lost, the transaction may remain **committed**. Closing the socket on the client is not a rollback command.

### 1.2. Where Data Is “Written” Is Not Always Where It Is “Durable”

An engine may pass through stages:

~~~~text
request received
  -> validated
  -> in-memory / WAL / replica steps
  -> commit decision
  -> durability threshold satisfied
  -> response sent
  -> response received by client
~~~~

Exact ordering and guarantees depend on the product as well as write concern, fsync, replication, and transaction settings.

For instance, an ACK reflecting only leader receipt can be weaker than an ACK requiring **quorum/majority** or policy-defined durability. Never stop at “the database returned success” without specifying **success at what guarantee level**.

## 2. Classic Scenario: Commit Succeeds, ACK Is Lost

Suppose an API creates a booking via:

~~~~text
createBooking(
    roomId = "R-08",
    checkIn = "2026-12-01",
    checkOut = "2026-12-03"
)
~~~~

Timeline:

~~~~mermaid
sequenceDiagram
    participant User
    participant API as Booking API
    participant DB as Booking Store
    User->>API: POST /bookings
    API->>DB: Insert booking + commit
    DB->>DB: Commit succeeds
    DB--xAPI: Response lost due to network fault
    API-->>User: Timeout / outcome unknown
    Note over User,DB: Booking may already exist even though client sees only an error
~~~~

From the API's side, there is no response and thus **no direct proof** the operation committed. Yet the data may already exist.

If a retry creates a new booking with a new ID:

~~~~text
Attempt 1:
  DB committed booking B-901
  Response lost

Attempt 2:
  API creates booking B-902
  DB committed booking B-902

Result:
  Two bookings for the same customer intent.
~~~~

**Retrying without idempotency** is a common root cause of duplicate orders, double charges, duplicate confirmation emails, and double loyalty-point credits.

### 2.1. Different Failure Points Produce the Exact Same Timeout

| Failure Point | What May Actually Have Happened | What the Client Typically Sees |
| --- | --- | --- |
| Before request is sent | DB never received it | Timeout, connection error |
| Request arrived, rejected before execution | No committed changes | Error if response arrives; timeout otherwise |
| Server executing / undecided | May proceed to commit or abort | Timeout |
| Server aborted | Did not commit | Error or timeout |
| Server committed, ACK lost | **Already committed** | Timeout |
| Server returned ACK, proxy/API dropped connection | Likely committed | 502/504/connection error at upper layer |
| Client received success, then process crashed before persisting local state | Committed, but client lost its memory | On restart, may assume it never happened |

**The same observed symptom can correspond to multiple real states.** Therefore, design state resolution **by operation identifier**, not by guessing based on when the timeout fired.

## 3. Three-State Model from the Client's Perspective

From the application's viewpoint, outcomes can be modeled as:

- **COMMITTED:** Reliable evidence exists that the transaction committed under the requested contract.
- **NOT_COMMITTED / REJECTED:** Definitive evidence exists that the operation did not commit and can no longer commit under that identifier.
- **UNKNOWN:** Insufficient evidence to conclude either of the above.

**UNKNOWN is a state of client knowledge**, not necessarily a persisted state inside the transaction engine. The server may already know committed or aborted while the client does not.

~~~~mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> COMMITTED: Verified commit
    SUBMITTED --> REJECTED: Verified non-commit / final rejection
    SUBMITTED --> UNKNOWN: Timeout / connection loss
    UNKNOWN --> COMMITTED: Reconcile / same-operation retry
    UNKNOWN --> REJECTED: Authoritative final result
    UNKNOWN --> UNKNOWN: Still unresolved
    COMMITTED --> [*]
    REJECTED --> [*]
~~~~

**Never automatically flip `UNKNOWN -> REJECTED` just because 30 seconds elapsed.** Client wait expiration does not undo a committed transaction or an in-flight request still being processed by the server.

### 3.1. “Failed” Is Too Ambiguous

Distinguish clearly:

~~~~text
NETWORK_FAILED    -> Business outcome unknown.
VALIDATION_FAILED -> Server rejected request per rules.
CONFLICT          -> Write condition unmet; outcome of that attempt is known.
ABORTED           -> Transaction aborted and did not commit.
COMMITTED         -> Transaction committed per contract.
~~~~

An endpoint should return errors with **clear codes and semantics**, rather than returning a generic **500 Internal Server Error** and forcing callers to guess whether retrying is safe.

### 3.2. Strong vs. Weak Evidence

**Stronger evidence:**

- Valid commit ACK at the required durability level.
- An **`operationId`** result record in the authoritative source, written atomically with the business change.
- A reconciled final state read via an appropriate read path and consistency level.
- A replayed response from a durable idempotency ledger matching the payload fingerprint.

**Weak or insufficient evidence:**

- HTTP timeout.
- Client log stating “send succeeded.”
- Record not found in an asynchronously updated cache, GSI, or search index.
- An event appearing on a message broker whose source commit is unproven.
- A consumer receiving a message once.
- Missing commit record in rotated or incomplete logs.

**“Not found” may not prove “not committed”** when read paths are eventual, commits are still in flight, lookups use the wrong key, or ledgers lack reliability.

## 4. Commit, Rollback, and Why Committed History Cannot Simply “Roll Back”

### 4.1. Rollback / Abort Before Commit

In transactions supporting rollback, if a step is invalid before commit, the engine can discard all changes within the transaction boundary:

~~~~text
BEGIN
  Reserve room R-08 for slot S
  Insert booking B-901
  Insert operation result OP-101
COMMIT
~~~~

If the transaction aborts due to contention or validation before commit, updates within **that atomic transaction** are never exposed as a partial success.

However, outcomes still depend on boundaries: if code already **sent an email** or **called a payment provider** mid-way, those external side effects **are not rolled back automatically by the database**.

### 4.2. Once Committed, You Need Compensation, Not Time-Travel Rollback

Suppose the Booking Store committed `B-901`. The customer changes their mind; the API must cancel the booking:

~~~~text
BookingConfirmed(B-901)  -> already committed
BookingCancelled(B-901)  -> a new business change
~~~~

Cancellation may:
- Transition booking status from `CONFIRMED` to `CANCELLED`.
- Restore inventory/slot per policy.
- Emit a cancellation event.
- If funds were captured, issue a **refund** through the payment provider.

This is **compensation**, not undoing a transaction as though it never occurred. Audit trails often must preserve both **confirmed** and **cancelled** entries.

### 4.3. Even a Rollback Command Can Time Out

If a client sends **`abortTransaction()`** and loses its connection, never assume the abort succeeded. Under some protocols, the server may have already committed before the abort arrived, or the transaction may already have ended. Verify state via engine/operation IDs rather than assuming socket closure rolled anything back.

### 4.4. Atomicity Does Not Replace Isolation

Two independent transactions can each be atomic and still cause a business error when both rely on an unprotected read:

~~~~text
Stock = 1
T1 reads stock = 1
T2 reads stock = 1
T1 creates order
T2 creates order
~~~~

Without **conditional updates, optimistic concurrency, serializable transactions**, or an appropriate hold mechanism, the system can oversell even though every individual write is atomic.

Therefore, when designing booking/payment flows, ask two distinct questions:

1. **After a network error, how do we determine whether the transaction committed?**
2. **Even when a transaction commits cleanly, does it preserve invariants under concurrent transactions?**

## 5. Error Categories: Which Ones Are Safe to Retry?

Not every exception calls for the same strategy.

| Outcome Type | Example | Action |
| --- | --- | --- |
| **Known validation rejection** | Check-out date before check-in | Do not retry request verbatim; fix data |
| **Known conditional conflict** | Room slot already claimed by someone else | Handle business conflict; do not create duplicate order |
| **Known transaction abort** | Transaction clearly aborted before commit | May retry whole transaction after re-checking conditions |
| **Unknown commit result** | Timeout after sending COMMIT | Retry **commit of the same transaction** if driver/protocol supports; or reconcile `operationId` |
| **Unknown request result** | Connection lost after sending Put/`TransactWrite` | Retry with **the same idempotency key**; read state from source |
| **Transient resource failure** | Throttling, leader failover, brief network drop | Bounded retry, backoff, jitter, keeping `operationId` |
| **Permanent incompatibility** | Bad schema, wrong data type, permission denied | Do not retry infinitely; fix root cause |
| **External provider timeout** | Payment capture timeout | Query provider by merchant request ID / idempotency key; never create a new charge with a different ID |

### 5.1. Retrying Commit Differs from Retrying the Entire Transaction

After **sending COMMIT with an unknown outcome**, it is crucial not to automatically **start a brand-new transaction** for the same action without idempotency.

Distinguish:

~~~~text
Retry commit:
  Resend the COMMIT decision for the existing transaction identity,
  if the engine/driver supports recognizing the same transaction.

Retry entire transaction:
  Re-run the business logic inside a new transaction,
  potentially re-executing inserts, decrements, event writes, etc.
~~~~

**Retrying commit** is designed by some protocols to be safe under unknown-commit errors; **retrying the entire transaction** can duplicate side effects if the first attempt actually committed.

At the application layer, even if the full request must be retried, ensure **`operationId` stays unchanged** and is enforced atomically/idempotently on the server.

### 5.2. Backoff and Deadlines Do Not Replace Idempotency

Retries can use exponential backoff with jitter:

~~~~text
Attempt 1: request timeout
Attempt 2: after 100-200 ms
Attempt 3: after 200-400 ms
Attempt 4: after 400-800 ms
...
Stop after total retry budget / deadline
~~~~

Wait intervals must fit your SLO, throttling limits, and real load. Backoff reduces retry storms, yet **does not prevent duplicate commits**. Stopping retries after a deadline merely means the client **stopped trying**, not that the transaction rolled back.

## 6. Idempotency: One Intent Yields One Business Outcome

**Idempotency** in an order/booking API means resending **the same business intent** with the same key produces **the same final outcome** or returns that outcome's state, rather than executing fresh side effects every time.

Example:

~~~~http
POST /bookings
Idempotency-Key: 4f8b2d3a-6ec2-4b3f-a6d1-25e72b9c1048
Content-Type: application/json

{
  "roomId": "R-08",
  "checkIn": "2026-12-01",
  "checkOut": "2026-12-03"
}
~~~~

If the first response is lost, the client resends **the same key** and **the same payload**:

~~~~http
POST /bookings
Idempotency-Key: 4f8b2d3a-6ec2-4b3f-a6d1-25e72b9c1048
Content-Type: application/json

{
  "roomId": "R-08",
  "checkIn": "2026-12-01",
  "checkOut": "2026-12-03"
}
~~~~

The server must return the existing booking outcome instead of creating `B-902`.

### 6.1. Idempotency Keys Must Be Properly Scoped

A solid contract specifies:

- **Who generates the key?** Client or server per flow; key survives restarts/retries.
- **Key scope:** scoped by tenant/customer and operation type, e.g., `(tenantId, operationType, key)`.
- **Payload binding:** same key with a different payload must be **rejected** rather than silently returning the old result.
- **Retention window:** exceeds retry windows and late-arriving retries, matching business risk.
- **Durability level:** ledger survives failover/restore per contract.
- **Atomic enforcement:** key and business effect share a sound barrier against races.
- **Incomplete states:** requires a recovery plan instead of leaving `PENDING` forever.

Never reuse one global idempotency key across all “room bookings,” because two distinct valid bookings must have distinct keys.

### 6.2. Same Key with Different Payload Is a Conflict

Example:

~~~~text
Key: OP-101
Payload attempt 1: room R-08, 2026-12-01 -> 2026-12-03

Payload attempt 2: room R-09, 2026-12-01 -> 2026-12-03
~~~~

If the server only checks whether the key exists and returns the old booking, the user might mistakenly believe changing rooms succeeded. Compare a semantic **request fingerprint**.

The fingerprint can hash canonicalized payload fields. Do not blindly hash raw JSON bytes if field ordering or timestamp/number formatting can vary with identical meaning.

### 6.3. Idempotency Keys Do Not Replace Business Unique Constraints

Two requests with **different keys** targeting the same room/slot must still be handled under concurrency control.

~~~~text
OP-101 -> reserve room R-08 at 2026-12-01
OP-102 -> reserve room R-08 at 2026-12-01
~~~~

If you only deduplicate identical keys, both can turn into two bookings. You still need a **unique key / conditional write** on room + time slot or an equivalent invariant mechanism.

**Idempotency solves “repeating the same intent”; concurrency control solves “two intents competing for the same resource.”**

## 7. Designing a Durable Operation Ledger

A common pattern stores an **operation outcome record** in the authoritative store.

Example:

~~~~json
{
  "tenantId": "hotel-42",
  "operationId": "OP-101",
  "operationType": "CREATE_BOOKING",
  "requestFingerprint": "sha256:...",
  "status": "COMMITTED",
  "bookingId": "B-901",
  "bookingVersion": 1,
  "resultCode": "BOOKING_CREATED",
  "createdAt": "2026-11-14T09:30:00Z"
}
~~~~

The goal is that when the client returns, the server can return:

~~~~json
{
  "operationId": "OP-101",
  "status": "COMMITTED",
  "bookingId": "B-901"
}
~~~~

**The ledger record must be reliably tied to the business decision.** Writing the booking first and the ledger in a separate independent write risks a crash in between, leaving a **committed booking with no ledger entry**.

### 7.1. When the Database Supports Multi-Item Transactions

Inside the same transaction:

~~~~text
BEGIN TRANSACTION

  1. Check (tenantId, operationId) is unused
  2. Guard room-hold conflict / verify slot
  3. Write Booking B-901
  4. Write OperationResult OP-101 -> B-901, COMMITTED
  5. Write Outbox BookingCreated (if event emission is needed)

COMMIT
~~~~

After commit, **booking, ledger, and outbox** form a single unit under the transaction's guarantees.

If the commit ACK is lost, a retry with the same key finds the ledger and returns `B-901`. If two `OP-101` requests arrive concurrently, the **unique constraint / conditional transaction** allows at most one to win.

### 7.2. `PENDING` State Needs Clear Semantics

In some multi-step flows, an application may store:

~~~~text
OP-101: PENDING
  -> PREPARED
  -> COMMITTED
or
  -> REJECTED
~~~~

If `PENDING` is persisted **before** executing the business effect, you need a recovery workflow:

- Does the `PENDING` record have a lease/owner and reasonable deadline?
- If the owner dies, can another worker claim it via compare-and-set?
- How do we know whether the side effect already happened before the owner died?
- Is a slow zombie worker prevented from writing after a new worker took over?
- When a ledger entry is stuck, does the system return `UNKNOWN` to the client or accidentally create another booking?

An **expired lease** does not prove the work never committed. When competing workers or slow side effects exist, you may need **fencing tokens / generation numbers** checked at the write target.

### 7.3. Idempotency Record TTL Is a Business Decision

If idempotency keys expire after 1 hour while clients can retry after 24 hours, the same key can be treated as brand new and create another booking.

Choose retention by evaluating:
- Maximum retry duration of clients and background jobs.
- Possibility of messages/webhooks replaying days later.
- Payment/reservation policies and audit obligations.
- Risks around restoring stale snapshots.
- Long-term ledger storage cost.

Some operations must preserve **immutable transaction IDs long-term**, even after a short-lived API idempotency cache expires. **Never blindly apply a 5-minute TTL to financial transactions** merely because an API cache defaults to 5 minutes.

## 8. When Only Single-Item Atomic Writes Are Available

Many NoSQL stores optimize atomicity within a single item/document/partition, while broader transactions have limits or are unsupported.

If you can **co-locate the invariant and `operationId` inside the same entity**, a single atomic conditional write may suffice:

~~~~json
{
  "slotKey": "ROOM#R-08#2026-12-01",
  "reservedByBookingId": "B-901",
  "lastOperationId": "OP-101",
  "version": 18
}
~~~~

Logical flow:

~~~~text
UPDATE slot S
IF slot S is available
THEN set reservedByBookingId = B-901,
         lastOperationId = OP-101,
         version = oldVersion + 1
~~~~

On timeout, read the slot at an **appropriate consistency level** and inspect **`lastOperationId`**. If `OP-101` already holds the slot, you have evidence the operation applied. If another operation owns the slot, handle the conflict.

However, this has limitations:

- If a valid `OP-102` later updates the same item, a single `lastOperationId` field gets overwritten; you cannot reconstruct full history from the latest state alone.
- If the booking also needs a record in another collection, a single-item atomic update **does not cover** that collection.
- If the business requires an audit log, you may need a **separate operation log with corresponding atomic guards** or a different data model.

**Designing schemas around atomic boundaries** is a core NoSQL engineering decision, not merely picking keys for fast lookups.

## 9. Re-Reading After a Timeout: What Can You Conclude?

A natural strategy:

~~~~text
1. Send COMMIT or conditional write.
2. Timeout.
3. GET status by operationId.
4. If COMMITTED -> return success.
5. If REJECTED -> return rejection.
6. If not found -> ???
~~~~

**Step 6 is where mistakes happen.**

### 9.1. If the Read Path Is Eventually Consistent

Not finding the operation record **does not prove** it failed to commit. The source may have committed while replicas, GSIs, or search indexes have not caught up.

Example:

~~~~text
10:00:00.000  Primary commits OP-101
10:00:00.050  ACK lost
10:00:00.100  Client reads GSI -> not found
10:00:01.000  GSI catches up -> shows COMMITTED
~~~~

If at `10:00:00.100` the client issues `OP-102`, the system can create a duplicate.

### 9.2. If the Read Path Is Strongly Consistent

A strongly consistent read from the authoritative source can confirm **a committed record** when found. Yet **not finding it at a point in time** still requires checking:

- Has the prior request's commit finished, or is it still in flight?
- Does a unique key / conditional guard stop it from committing **after** the read?
- Was the transaction ledger written atomically with the side effect?
- Could coordinator/replica failover or read routing violate expectations?

If the system allows an old in-flight request to commit after a “not found” read, that read does not guarantee the intent failed. The safer path is usually **retrying with the same `operationId` behind unique/conditional guards**, rather than inventing a new `operationId`.

### 9.3. Define a Clear Status Endpoint

An API can expose:

~~~~http
GET /operations/OP-101
~~~~

Example response:

~~~~json
{
  "operationId": "OP-101",
  "status": "COMMITTED",
  "resourceId": "B-901"
}
~~~~

Or:

~~~~json
{
  "operationId": "OP-101",
  "status": "PENDING",
  "retryAfterSeconds": 2
}
~~~~

If no record exists and an in-flight prior request cannot be ruled out, the system should report **UNKNOWN / NOT_YET_OBSERVED** per contract rather than inferring `NOT_COMMITTED`. A bare HTTP **404** can mislead callers unless its semantics are explicitly defined.

## 10. MongoDB: Unknown Commit Results and Transaction Retries

MongoDB supports transactions subject to product and version constraints/limits. When using transactions via a driver, two notable error labels appear:

- **`TransientTransactionError`:** transient error inside a transaction that may allow retrying **the entire transaction** per driver guidance, where safe.
- **`UnknownTransactionCommitResult`:** after sending commit, the client cannot tell whether commit succeeded; typical handling is **retrying the commit of the same transaction** per driver mechanics.

These labels carry distinct semantics; never catch a generic “timeout” exception and blindly retry all logic.

### 10.1. Flow Pattern with the MongoDB Java Driver (Pseudocode)

~~~~java
ClientSession session = mongoClient.startSession();

try {
    session.startTransaction(transactionOptions);

    // All writes must use the same session/transaction.
    insertBooking(session, booking);
    insertOperationResult(session, operationId, bookingId);
    insertOutbox(session, event);

    // When commit returns UNKNOWN, the driver/app must apply
    // a commit-retry strategy for the same transaction.
    commitWithUnknownResultHandling(session);

} finally {
    session.close();
}
~~~~

The code above is a **skeleton**; helper methods are undefined and it will not compile standalone. It illustrates transaction boundaries and the rule that all operations participate in **the same `session`**.

Never write:

~~~~java
try {
    commitTransaction();
} catch (SocketTimeoutException ex) {
    createNewBookingWithNewId(); // WRONG: may duplicate
}
~~~~

If the driver provides a transaction callback with automatic retries, understand **which errors the driver retries, whether it retries commit or the body, what label a final timeout surfaces**, and avoid external side effects inside the transaction callback.

### 10.2. Using a Transaction API Properly Does Not Mean “Exactly Once” for External Side Effects

Do not do this:

~~~~text
startTransaction
  insert booking
  charge payment provider over HTTP
  insert outbox
commitTransaction
~~~~

If the transaction body retries, **charging the provider can run again**. If the transaction aborts, the provider does not automatically roll back the charge.

Instead, the database transaction can record **booking intent/outbox**; a worker executes the payment using a provider idempotency key and updates state in a separate workflow.

### 10.3. Write Concern and Read Concern Must Be Defined

Whether a transaction or write is confirmed depends on **write concern**, while verification reads depend on **read concern and read path**. To recover state after failover, never assume the weakest default has the same durability as majority/snapshot/linearizable guarantees offered by the product.

Specifically, **commit timeout and transaction rollback are two different events**. If commit was sent and returned an unknown label, never say “it definitely rolled back” just because the client missed the result.

## 11. DynamoDB: Conditional Writes, Transactions, and `ClientRequestToken`

DynamoDB supports item-level atomic operations, conditional writes, and **`TransactWriteItems`** for groups of items within service limits.

A booking creation pattern:

~~~~text
TransactWriteItems:
  Put Booking B-901
      condition: does not exist
  Put Operation OP-101
      condition: does not exist
  Update Slot R-08#2026-12-01
      condition: available = true
~~~~

If all conditions pass and the transaction commits, its updates apply atomically under DynamoDB's contract. If a condition fails, the transaction is rejected per transaction mechanics, which the application must distinguish from a timeout.

### 11.1. `ClientRequestToken`

The **`TransactWriteItems`** API accepts **`ClientRequestToken`** to support idempotency for the same request within **a service-defined limited time window**. Retrying with an unchanged token and matching parameters avoids re-executing as a new request within that supported window.

However:

- **The idempotency window does not last forever.**
- Different parameters with an old token trigger a mismatch error.
- Never treat the SDK token as the sole business ID across the entire booking/payment lifecycle.
- Once the service window expires, you still need an **operation ledger and unique/conditional guards** in application data for long-term deduplication.

### 11.2. GSIs Are Not Where You Conclude Commit Status

An item committed in the base table may **not yet appear in a GSI** because GSIs update asynchronously. To look up `OP-101`, prefer querying **directly by key on the authoritative base table** with the right consistency level rather than querying a GSI and concluding “absent.”

### 11.3. Transactions Do Not Cover Other Services

A successful **`TransactWriteItems`** does not mean:
- Consumers processed the event.
- Search indexes are up to date.
- The payment provider captured funds.
- Confirmation emails were sent.
- Cross-Region replicas instantaneously offer the same read guarantees.

Components outside the transaction boundary need dedicated outboxes, reconciliation, and idempotency.

## 12. Cassandra: CAS/LWT and the Meaning of Unknown Outcomes

Cassandra optimizes distributed storage by partition and consistency level. For compare-and-set operations, it offers **lightweight transactions (LWT)** backed by a consensus mechanism within supported scopes, e.g., CQL:

~~~~sql
INSERT INTO booking_slots (
    slot_key, booking_id, operation_id
) VALUES (
    'ROOM#R-08#2026-12-01', 'B-901', 'OP-101'
) IF NOT EXISTS;
~~~~

Receiving **`[applied] = true`** gives the client evidence from the LWT mechanism that the conditional operation was accepted under the chosen contract and consistency.

Yet if the client **times out while the coordinator is processing**, it may be unknown whether the condition ultimately applied. Issuing a new booking command with a fresh ID without checking `operationId` is dangerous.

### 12.1. Store Idempotency Markers Inside the Protected Row

For example, `booking_slots` stores **`operation_id`** and **`booking_id`**. After a timeout, read that row using the appropriate consistency path to inspect the outcome. If `OP-101` already holds the slot, do not create a new booking merely because the earlier ACK was lost.

Additional design is needed when a booking spans **multiple days/slots**, multiple partitions, or external actions; a single-row LWT does not automatically become a multi-partition, multi-service transaction.

### 12.2. Logged Batches Do Not Imply Global ACID Isolation

Cassandra **batch** mechanisms carry specific semantics for writes, atomicity/logging, and visibility. Never infer that a logged batch automatically provides **multi-partition serializable isolation and multi-step rollback** like a relational transaction. Read your version's exact consistency contract, especially when combining conditional statements.

If the system must uphold invariants across multiple partitions, you may need to change data grouping, introduce a dedicated decision point, or use a suitable business workflow.

## 13. Redis: `MULTI/EXEC` Requires Accurate Understanding

Redis provides **`MULTI/EXEC`** to queue and execute a sequence of commands under Redis transaction semantics, and **`WATCH`** to detect changes prior to `EXEC`.

Example:

~~~~redis
WATCH booking:slot:R-08:2026-12-01
MULTI
SET booking:slot:R-08:2026-12-01 B-901
SET booking:op:OP-101 B-901
EXEC
~~~~

This illustrates syntax only and **is insufficient to protect** a slot without proper conditional read/check logic, locking policies, TTLs, and persistence.

Key points:

- **`MULTI/EXEC` does not provide relational-transaction rollback for already-executed commands if one command inside `EXEC` fails at runtime.**
- **`WATCH`** can abort execution if the watched key changed before `EXEC`; the application must handle retry logic.
- **Timeouts during or after `EXEC`** can still leave the client unsure whether commands ran.
- Survival across crashes/failovers depends on Redis persistence/replication settings; atomic command execution does not mean every ACK matches the durability of a financial ledger.
- An idempotency key with a short TTL can vanish before the client retries.

Prefer a suitably scoped script or atomic operation that **checks the slot is free and claims both slot and operation marker atomically**, rather than issuing separate unconditional `GET` and `SET` calls hoping the network never fails.

**Never use Redis as the sole source of truth for finalized payments unless durability, recovery, and retention are proven to meet business requirements.** Redis excels at caching, locks/coordination, or ephemeral state when used appropriately.

## 14. Database Transactions Do Not Cover Payments, Email, and Search

A typical booking flow includes:

~~~~mermaid
flowchart LR
    API["Booking API"] --> DB[("Booking DB")]
    DB --> OUT[("Outbox")]
    OUT --> WORK["Background worker"]
    WORK --> PAY["Payment provider"]
    WORK --> MAIL["Email provider"]
    WORK --> IDX[("Search / read model")]
~~~~

A transaction in Booking DB alone cannot make **HTTP payment charges**, **email delivery**, and **search index updates** roll back together as one ACID unit.

### 14.1. Transactional Outbox

A safe pattern:
1. Within the same source transaction, write the booking/operation ledger and an **outbox event**.
2. Commit the source.
3. A relay publishes events from the outbox to a broker or consumers.
4. Consumers process idempotently and ACK once required state is reliably saved.
5. Retries/reconciliation handle failed publishes or deliveries.

Example:

~~~~json
{
  "eventId": "evt-7b21",
  "operationId": "OP-101",
  "eventType": "BookingConfirmed",
  "bookingId": "B-901",
  "aggregateVersion": 1
}
~~~~

If the relay publishes and crashes before marking the event sent, the event may be published **twice**. Consumers must deduplicate by `eventId`/`operationId` and applied state.

Outboxes mitigate **dual-write** bugs, yet do not by themselves guarantee events are delivered only once.

### 14.2. Duplicate Events Must Not Cause Duplicate Side Effects

A worker handling `BookingConfirmed` might send email and update search:

~~~~text
Receive evt-7b21
  -> Check whether evt already applied
  -> Apply desired change idempotently
  -> Record completion durable
  -> ACK message
~~~~

A gap still exists between sending an external email and recording completion in the database. If the worker crashes after sending the email but before persisting completion, a retry can resend it.

Mitigations depend on the provider:
- Use **provider-supported idempotency keys** when available.
- Maintain an outbox/delivery ledger with clear semantics.
- Accept benign duplicates on low-risk side effects while adding detection.
- Never claim **end-to-end exactly-once** unless the external provider guarantees it too.

### 14.3. Payments Are a Critical Example

Wrong flow:

~~~~text
POST /charge 100,000 VND
  -> Provider captured funds
  -> Network timeout
API retries with a new paymentId
  -> Provider captures another 100,000 VND
~~~~

Safer flow:
- Generate **`merchantPaymentOperationId`** before sending the request.
- Pass the same key to the provider if their API supports idempotency.
- Persist source states: `PENDING`, `SUCCEEDED`, `FAILED`, or `UNKNOWN` per contract.
- On timeout, **query/reconcile** using `merchantPaymentOperationId` or provider reference.
- Never initiate a brand-new charge for the same intent merely because no response arrived.
- If reversal is needed, create a dedicated **refund transaction** with its own ID and audit trail.

**Never rely on a single late webhook as sole proof** when duplicate or out-of-order events are possible; reconcile against the provider's authoritative source along with versions/statuses.

## 15. Sagas, Compensation, and Intermediate States

When an action spans multiple services, use a **saga/workflow** rather than pretending everything fits in one database transaction.

Example:

~~~~text
1. Reserve slot       (Booking)
2. Authorize payment  (Payment)
3. Confirm booking    (Booking)
4. Send notification  (Messaging)
~~~~

If step 2 fails after step 1 succeeds, the workflow can issue **`ReleaseSlot`**. If step 3 commits yet notification fails, do not cancel the booking just because email failed; retry the notification instead.

### 15.1. Compensation Does Not Erase History

~~~~text
RESERVED -> CONFIRMED -> CANCELLED
~~~~

Each state transition is a business event with its own implications. If payment already captured, refunding is a separate transaction; sometimes providers take time to confirm refunds.

Hence workflow states may include:

~~~~text
BOOKING_PENDING_PAYMENT
PAYMENT_UNKNOWN
PAYMENT_SUCCEEDED
BOOKING_CONFIRMED
CANCELLATION_PENDING
REFUND_PENDING
BOOKING_CANCELLED
~~~~

Never collapse every transient state into **`FAILED`** simply because the app dislikes waiting.

### 15.2. Sagas Also Require Per-Step Idempotency

An orchestrator can crash between sending a command and saving its checkpoint. Upon restart, it may resend `ReserveSlot` or `AuthorizePayment`. Each participant needs:
- A unique `operationId` per step.
- Key-based deduplication.
- Guarded state transitions.
- Ability to query executed state.
- Timeouts, retries, and escalation when outcomes stay `UNKNOWN`.

Sagas solve coordination and compensation, **without eliminating the ambiguous-outcome problem**.

## 16. HTTP API Contracts When Commit Status Is Unknown

An API can distinguish:

| Case | Sensible Response | Meaning |
| --- | --- | --- |
| Booking committed and verified | `201 Created` or `200` on replay | Succeeded |
| Replay with same key and same payload that succeeded | `200/201` with same `bookingId` | Idempotent result replay |
| Same key with different payload | `409 Conflict` or equivalent error | Refuses changing key meaning |
| Room hold condition failed | `409 Conflict` | Definitive business rejection |
| Processing exceeds HTTP deadline with durable tracking | `202 Accepted` + operation status URL | Accepted for processing; **does not mean booking committed** |
| Unknown whether committed and no definitive status | `503/504` or explicit `UNKNOWN` status | Client must not infer rollback |

**HTTP status codes do not replace a transaction contract.** Choosing 202/503/504 depends on whether the server durably accepted and tracks the operation. Never return `202 Accepted` and lose all trace of the operation on restart.

A clean response while awaiting resolution:

~~~~json
{
  "operationId": "OP-101",
  "status": "PENDING",
  "statusUrl": "/operations/OP-101"
}
~~~~

Once resolved:

~~~~json
{
  "operationId": "OP-101",
  "status": "COMMITTED",
  "bookingId": "B-901"
}
~~~~

Clients should persist **`operationId`** durably before sending critical operations. If a mobile app loses power after sending but before receiving the response, it still has the ID to look up status on restart.

## 17. Sample Java Code: Representing Outcomes Explicitly

Never design a service returning only a **boolean `success`** for an operation that can be ambiguous.

An outcome model:

~~~~java
public enum OperationState {
    COMMITTED,
    REJECTED,
    PENDING,
    UNKNOWN
}

public record BookingResult(
        String operationId,
        OperationState state,
        String bookingId,
        String reason
) {}
~~~~

A client-side layer must map **timeouts** to `UNKNOWN`, never `REJECTED`:

~~~~java
public BookingResult submitBooking(
        String operationId,
        BookingCommand command
) {
    try {
        return bookingGateway.submit(operationId, command);
    } catch (TransportTimeoutException ex) {
        return new BookingResult(
                operationId,
                OperationState.UNKNOWN,
                null,
                "Commit outcome not observed"
        );
    }
}
~~~~

Types **`BookingCommand`**, **`bookingGateway`**, and **`TransportTimeoutException`** are application-defined illustrative components. The snippet will not compile standalone without those classes and interfaces.

### 17.1. Loop for Resolving `UNKNOWN`

Application-side pseudocode:

~~~~text
processBookingIntent(intent):
    opId = persistedClientOperationId(intent)
    fingerprint = canonicalHash(intent)

    response = submit(opId, fingerprint, intent)

    if response == COMMITTED:
        return bookingId

    if response == REJECTED:
        return businessError

    if response in {PENDING, UNKNOWN}:
        for attempt in boundedRetryBudget:
            state = queryAuthoritativeOperation(opId)

            if state == COMMITTED:
                return bookingId

            if state == REJECTED:
                return businessError

            maybeRetrySameOperationIdWithBackoff()

        return "processing status unknown; use operationId to check later"
~~~~

**Never generate a new `opId` on each retry.**

### 17.2. HTTP Client-Layer Retries Can Accidentally Duplicate

Beyond application code, proxies/load balancers, gateways, SDKs, and queues may auto-retry. Know:

- Does the SDK auto-retry any writes on timeout?
- Does the HTTP reverse proxy replay requests if an upstream disconnects?
- Does the queue have at-least-once delivery?
- Can the mobile app resubmit if the user taps the button again?
- Does the job scheduler re-run tasks after a worker crash?

Idempotency must be enforced **at the business source**, not merely in the UI by disabling the “Book Room” button.

### 17.3. Avoid Misleading Logs

Do not log:

~~~~text
ERROR: Booking creation failed
~~~~

when all you observed was a timeout. Instead log:

~~~~text
WARN: Booking commit outcome unknown
  operationId=OP-101
  requestFingerprint=...
  attempt=2
  timeoutMs=3000
  resolutionStatus=PENDING
~~~~

Never log raw payment tokens, passwords, PII, or full card payloads just for debugging.

## 18. Correctness Under Competing Operations

### 18.1. Slot Booking and Conditional Guards

Suppose two guests submit:

~~~~text
OP-101 -> room R-08, 01/12
OP-102 -> room R-08, 01/12
~~~~

Two distinct `operationId`s represent **two distinct intents**, not a retry. To avoid double booking:

~~~~text
ReserveSlot(slotId, bookingId)
  condition: slot is available / version matches
~~~~

A transactional store must ensure at most one of the two can claim the slot under its chosen atomicity/isolation contract. After a timeout on `OP-101`, the server must look up `OP-101`'s status rather than picking `OP-102` or waiting on a search index to decide.

### 18.2. Does Using Deterministic IDs Help?

If `bookingId` is deterministically derived from `operationId` or provided stably by the client, retries try writing the same ID and hit a unique constraint instead of creating two distinct IDs. That **helps** prevent duplication.

Still, be careful:

- IDs cannot simply be predictable public hashes if security constraints apply.
- Users must not mutate the payload under the same ID and overwrite an older booking.
- Fixed IDs do not resolve contention between **two different operations targeting the same slot**.
- External side effects still need independent idempotency.

### 18.3. “Exactly Once” Must Be Scoped

Messages may be delivered multiple times, transactions may commit once, and handlers may re-run. We can build an **effectively-once business effect** using `operationId`, unique constraints, and atomic ledgers, yet we should never claim “system-wide exactly once” when payments, email, search, and brokers obey different protocols.

A better statement:

> For each `(tenantId, operationId)` pair, Booking Store holds at most one committed booking outcome; retries with a matching request fingerprint return that outcome within the published retention window.

This is a **concrete, testable invariant**, not a slogan.

## 19. Durability and Replication: How Far Does an ACK Protect You?

A transaction ACKed under a weak configuration risks data loss if the leader crashes before replication/durability finishes under failure scenarios that configuration **does not guarantee against**.

Questions to answer before claiming a “durable commit”:

1. Does the write ACK require log flushing or `fsync`?
2. How many replicas confirm before ACK?
3. Did the write commit under what quorum/majority?
4. On failover, which writes could the new leader lack?
5. Do you distinguish **single-region durability** from **multi-region replication**?
6. Are linearizable reads after writes guaranteed under the chosen setup?
7. Is the transaction written atomically alongside the idempotency ledger and outbox?

There is no single universal answer across all NoSQL stores.

### 19.1. Client ACK and “Business Confirmed” Are Two Layers

A system can separate:
- **Database committed:** the booking record committed per the durability contract.
- **Business confirmed:** the slot was validly reserved, payment state meets requirements, and all mandatory workflow steps finished.

If business rules require payment before confirmation, committing `PENDING_PAYMENT` in the database does not mean displaying **`CONFIRMED`**. Never let a single “committed” flag stand in for the full workflow.

### 19.2. Restoring from Backups

Restoring from an older snapshot can drop ledgers or bookings committed after that backup point. If external systems already charged funds or sent emails, reconcile using `operationId` and provider references.

**RPO/RTO, ACK guarantees, and ledger reconstructability** must be designed together. Idempotency keys help only when the system can recover or reconcile key history across assumed failures.

## 20. When Does “Data Not Found” Actually Mean Something?

Consider two cases.

**Case A — No guard:**

~~~~text
Request R1 sent -> timeout
Strong read at t1 sees no booking
R1 still processing and commits at t2 > t1
~~~~

Seeing nothing at `t1` does not prove `R1` will never commit. Issuing `R2` with a new key risks duplicates.

**Case B — With unique/conditional guard:**

~~~~text
Request R1 with operationId OP-101 -> timeout
Client retries same OP-101
DB guarantees only one successful insert for OP-101
~~~~

Even if `R1` and `R2` overlap, the unique constraint or conditional write on the same key prevents creating two bookings **if ledger and booking writes are properly atomic**.

Therefore, the answer to unknown outcomes is rarely “just read once,” and instead:

> **Use stable identifiers + deduplication guards + outcome lookup + reads at an appropriate consistency level.**

## 21. Fault Injection: Testing Connection Loss at Every Boundary

You cannot verify `UNKNOWN` handling with happy-path unit tests alone. Deliberately inject failures at different points.

### 21.1. Failure Matrix

| Fault Location | How to Simulate in Test Env | Invariant to Uphold |
| --- | --- | --- |
| Before DB receives request | Block network before send | No booking created |
| After DB receives, before commit | Controlled transaction kill/abort | No partial state visible |
| After commit, before ACK | Drop commit response | Retrying same `operationId` does not duplicate |
| After ACK, before client saves state | Crash client process | Restart looks up `operationId` |
| During commit, status unclear | Leader failover or timeout | Never auto-report reject; reconcile |
| Concurrent client retries | Two threads call with same key | At most one business outcome |
| Same key, different payload | Send different fingerprint | Reject conflict, keep old result intact |
| Two keys competing for one slot | Send two requests in parallel | At most one holder for the slot |
| Ledger write vs. booking write | Crash between commands if non-transactional | Exposes non-atomicity; fix design |
| Broker delivers duplicate event | Publish same event multiple times | Never double-charge or double-increment |
| Provider captures, HTTP times out | Simulate provider unknown | Never re-capture with a new key |
| Lagging replica read | Read via lagging replica/GSI | Never treat absence as rollback |
| Idempotency key TTL expires | Retry past retention window | Clear policy, no unintended duplicates |
| Old backup restore | Restore snapshot and reconcile | Recover already-committed/charged effects |
| Worker lease expires | Old worker resumes while new worker runs | Fencing / conditional transitions protect state |

### 21.2. Tests Must Assert Final State, Not Just HTTP Codes

A thorough test checks:
- Booking record counts by `operationId` and by room/slot.
- Actual number of inventory deductions.
- Ledger, event/outbox, and version counts.
- Provider capture/refund counts by merchant reference.
- State after failover/restore.
- Retry response returning **the exact same `bookingId`**.
- No operations stranded in `UNKNOWN/PENDING` forever when recovery exists.
- Alerts firing if unresolved past deadline.

Asserting only “the API returned 504” verifies nothing about transaction outcomes.

### 21.3. Java Unit Test Simulating Unknown Outcome

A test suite can build a fake store:

~~~~java
// Pseudocode:
fakeStore.commitOperation("OP-101", "B-901");
fakeNetwork.dropCommitAck();

BookingResult first = service.create("OP-101", request);
assert first.state() == UNKNOWN;

// Later the client resends the same intent:
BookingResult second = service.create("OP-101", request);
assert second.bookingId().equals("B-901");

assert fakeStore.countBookingsForOperation("OP-101") == 1;
~~~~

This is **test pseudocode**, not standalone JUnit. You still need integration tests against **real databases and drivers**, because transaction, replica, and timeout semantics cannot be emulated accurately with fake objects alone.

## 22. Observability for Unknown Outcomes

A resilient system does more than retry—it tracks **how many operations are `UNKNOWN` and how fast they resolve**.

| Metric | Meaning | Action |
| --- | --- | --- |
| **`unknown_outcome_total`** | Count of operations losing final outcome | Investigate network, commit latency, failover |
| **`unknown_age_p95/p99`** | Time taken to resolve outcome | Check reconciliation / ledger |
| **`unresolved_operations`** | Operations currently awaiting resolution | Alert and trigger repair |
| **`oldest_unresolved_age`** | Age of oldest unresolved operation | Escalate if exceeding deadline |
| **`idempotency_replay_total`** | Retries recognized with same key | Evaluate retry layer |
| **`fingerprint_conflict_total`** | Same key with differing payload | Detect client bugs or abuse |
| **`duplicate_effect_prevented_total`** | Duplicates blocked by guards | Track idempotency effectiveness |
| **`conditional_conflict_total`** | Genuine business conflicts | Separate from network faults |
| **`transaction_commit_latency`** | Commit latency | Spot saturation / storage issues |
| **`payment_reconciliation_lag`** | Delay confirming capture/refund | Flag financial risk |
| **`outbox_pending_age`** | Committed change with unemitted event | Check relay / consumers |
| **`ledger_source_mismatch`** | Booking exists without matching operation ledger | Critical atomicity bug |

Attach **`operationId` and `traceId`** to telemetry while avoiding PII, payment credentials, or unbounded cardinality in metric labels.

### 22.1. Cross-Layer Tracing

A trace might carry:

~~~~text
clientRequestId  = REQ-77
operationId      = OP-101
bookingId        = B-901
dbTransactionId  = txn-...
paymentReference = PAY-554
outboxEventId    = evt-7b21
~~~~

Each ID serves a distinct role:
- **`requestId`** identifies an individual HTTP attempt.
- **`operationId`** links multiple attempts of **the same intent**.
- **`transactionId`** identifies a specific DB transaction execution.
- **`paymentReference`** reconciles with the payment provider.
- **`eventId`** deduplicates at consumers.

**Never use a per-attempt `requestId` as the idempotency key** if `requestId` is regenerated on every retry.

## 23. Runbook: API Timeout After Sending Commit

When operations receives a ticket saying “the customer saw an error, yet may have been charged or booked,” never blindly re-run the entire workflow.

### Step 1 — Identify the Operation

Gather:
- `operationId` / idempotency key and tenant.
- Fingerprint of the submitted request.
- Request and timeout timestamps.
- Write concern and transaction settings.
- Provider reference if payment was involved.
- `traceId`s for the initial request and retries.

### Step 2 — Query Authoritative Sources

Check:
- Does the ledger show **`COMMITTED/REJECTED/PENDING`**?
- Does the booking record carry the matching `operationId`?
- Which booking currently holds the room/slot conditional guard?
- Does the outbox contain an event from the same transaction?
- Was the write ACKed/committed under the configured durability level?

Never query only a search index, cache, or eventual GSI and conclude the record does not exist.

### Step 3 — While `UNKNOWN`, Do Not Create a New Operation

- Retry or look up **the same `operationId`** within safe bounds.
- If the driver supports retrying **commit of the same transaction**, use that mechanism.
- If the transaction identity is gone, rely on **idempotency ledger + conditional writes**.
- For external providers, query by merchant reference and follow their idempotent retry policy.
- If still unresolved, preserve `UNKNOWN` and surface an accurate message to UI/support.

### Step 4 — Handle Stuck `PENDING`

- Identify owner, lease/generation, and authoritative state.
- Use compare-and-set to claim a recovery job if needed.
- Before re-running side effects, verify whether **they may already have occurred**.
- Reconcile all mandatory saga steps.
- Route unresolvable cases to an audited manual resolution workflow.

### Step 5 — Finalize and Prevent Recurrence

- Persist the final outcome alongside `operationId`.
- Ensure UI/support displays the accurate status.
- Check whether duplicate bookings, charges, or notifications already slipped through.
- Investigate the timeout root cause: network, failover, slow commit, throttling, storage I/O, or tight client deadline.
- Add fault-injection tests/metrics and refine retry policies if needed.

## 24. Common Misconceptions

1. **“Timeout means the transaction rolled back.”** No; commit may have succeeded while the ACK was lost.
2. **“Not found in search means it didn't commit.”** Search/GSIs can lag.
3. **“Resending with a new ID is a retry.”** To the server, that looks like a **brand-new intent**.
4. **“Having an `Idempotency-Key` header is enough.”** The key must be stored/checked behind a guard atomic with the business outcome.
5. **“Rolling back the database rolls back payment too.”** No; external providers need workflows/compensation.
6. **“Every exception should retry the whole transaction.”** Distinguish definitive aborts from unknown commits.
7. **“Retrying commit and retrying the transaction body are the same.”** No; external side effects in the body could re-run.
8. **“One atomic write protects 10 records in another service.”** Only within the declared atomicity boundary.
9. **“Every ACK has the same durability.”** Write concern, fsync, and replication alter guarantees.
10. **“A strong read finding nothing proves the old request can no longer commit.”** Not if the request is still in flight without a guard.
11. **“Redis `MULTI/EXEC` rolls back all runtime errors.”** No relational-style rollback for already-executed commands.
12. **“DynamoDB `ClientRequestToken` prevents duplicates forever.”** Its idempotency window is bounded.
13. **“A Cassandra logged batch is a global serializable transaction.”** Never assume that.
14. **“Retrying with exponential backoff prevents duplicates.”** Backoff reduces load; it does not replace idempotency.
15. **“Once the client knows it committed, the whole business flow is done.”** Payments, search, emails, or saga steps may still remain.
16. **“If `PENDING` is stuck too long, just delete and recreate.”** Can trigger duplicate side effects; reconcile first.
17. **“Exactly once is a default property of broker + DB.”** You must scope the effect and prove the contract.
18. **“One idempotency key can be reused across transactions.”** Distinct valid intents need distinct keys.
19. **“Writing the booking first and ledger afterward is fine.”** A crash in between breaks outcome lookup.
20. **“404 from a status endpoint always means `NOT_COMMITTED`.”** Only true if the API rules out in-flight requests and queries an authoritative source.

## 25. Practice Exercise: Disconnected Booking and Payment

A booking application using Java 21 and NoSQL has:

- 5,000 booking requests/sec at peak.
- Each room/slot can have at most **one `CONFIRMED` booking**.
- The client generates and retains **`operationId`** across retries.
- Booking Store supports conditional writes; the environment also supports a multi-item transaction mechanism within declared limits.
- A search index displays available rooms asynchronously.
- The payment provider supports a merchant idempotency key, yet may time out after capturing funds.
- The API deadline is 3 seconds; some commits may take longer during failover.
- Outbox consumers can receive duplicate events.
- The UI must avoid falsely reporting success or failure while outcomes remain `UNKNOWN`.

### Part A — Distinguish Outcomes

Given three timelines:

~~~~text
A. Request never reaches server; client times out.
B. Source commits booking; commit ACK is lost.
C. Transaction is rejected because the slot was taken; rejection response is lost.
~~~~

State what the client **observes**, what the **true state** may be, and why A/B/C cannot be distinguished from a timeout alone. At what point can you conclude `COMMITTED` or `REJECTED`?

### Part B — Design the Operation Ledger

Propose a schema for:
- **Booking**: `bookingId`, `roomId`, `dateRange/slot`, `status`, `version`, `operationId`.
- **OperationResult**: `tenantId`, `operationId`, `requestFingerprint`, `state`, `bookingId`, `timestamps`.
- **RoomSlot**: `slotKey`, `holderBookingId`, `version`.
- **OutboxEvent**: `eventId`, `operationId`, `aggregateId`, `aggregateVersion`, `eventType`.

Choose a transactional/conditional design protecting **one booking per key** and **one holder per slot**, even when two requests arrive concurrently. Specify which parts genuinely share the same atomicity boundary.

### Part C — Client Retries

The client sends `OP-101` and times out. Describe the algorithm:
1. Preserve `OP-101` and its fingerprint.
2. Query outcome from the authoritative source.
3. If no definitive proof exists, retry the same `OP-101` with backoff and a bounded deadline.
4. While unresolved, what status should be displayed?
5. What should happen when the app reopens a day later?

Explain why generating `OP-102` when `OP-101` times out is dangerous.

### Part D — Commit and Rollback

Suppose Booking Store committed, the payment provider timed out, and search does not show the booking yet. Distinguish:
- Which transaction committed?
- Could payment already have been captured?
- Can you roll back the committed booking as if the transaction never happened?
- When must you issue compensation/cancellation/refund?
- May stale search data be used to decide a slot is free for writing?

### Part E — Fault Injection and Verification

Design tests for:
1. Dropping ACK after database commit.
2. Failover between transaction execution and ACK.
3. Sending `OP-101` twice concurrently.
4. Sending the same key with a different payload.
5. Sending two different keys for the same slot.
6. Payment timeout after capture.
7. Duplicate outbox events.
8. `PENDING` operation ledger left behind after worker crash.
9. Reading through a lagging replica or search index.
10. Retrying after the idempotency record's TTL expires.

For each test, state the **invariant**, verification method, metrics to watch, and action when the outcome is unclear.

### Part F — Incident Operations Response

A customer reports: “The app showed a network error, yet my bank shows the charge.” You have **`operationId` and `merchantPaymentReference`**. Draft a runbook to determine whether the booking committed, whether the provider captured funds or only authorized a hold, whether a refund is required, and how to prevent charging again.

### Solution Direction

Room-hold decisions must use **conditional/transactional writes at the source**, never relying on a search index. `operationId` and its request fingerprint must be persisted or guarded by a **unique/conditional guard**, ideally atomic with the booking and outbox within supported limits. Timeouts preserve **`UNKNOWN`**, followed by reliable reads and retries using **the same `operationId`**. Payments require independent idempotency/reconciliation; email/search use outbox and idempotent consumers. To cancel an already-committed booking, issue an **audited compensating action**, rather than assuming history can be rolled back.

**Conclusion:** In NoSQL, commit and rollback carry meaning only within **specific transaction, durability, and isolation boundaries**. Connection loss can leave the client unaware of the outcome even after the database finished deciding; hence **timeouts must never be guessed into rollbacks or successes**. A sound system combines **durable `operationId`s, idempotency/conditional guards, authoritative outcome lookups, error-specific retries, outboxes, compensation, and `UNKNOWN` observability**. The design must let the system recover from lost ACKs without **producing two business effects from a single intent**.
