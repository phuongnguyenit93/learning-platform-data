# Verifying Architecture Through an End-to-End Business Flow

A NoSQL architecture diagram may look reasonable on paper: an API writes to a database, an outbox emits events, a consumer updates a read model, a cache speeds up queries, and a dashboard displays results. However, **components working in isolation do not prove the overall business flow is correct**. Failures frequently occur right along boundaries: the database committed yet the HTTP response was lost; two requests reserve the same seat; the payment gateway captured funds yet the callback arrived late; an event was delivered twice; the read model serves stale data; or a user from another tenant reads a record because a query omitted an authorization filter.

Therefore, the most valuable way to verify an architecture is to pick **one concrete business flow from initial input request to final outcome**, and then prove using data, state, and observability that all critical guarantees hold—both during normal operation and when parts of the system fail.

This lesson belongs to **NoSQL Databases → Integration and Architecture**, titled **Verifying Architecture Through an End-to-End Business Flow**. We use the example of **reserving an event seat and paying for the ticket**, walking through the API, NoSQL write model, anti-double-booking guards, outbox/worker, payment provider, read model, and customer-facing views. We then design tests, fault injection, observability, and acceptance criteria thorough enough to answer: *Does the architecture genuinely protect the business?*

> Commands, endpoints, sample data, and metrics in this lesson are educational examples, not a production system or real benchmark measurements. Transaction capabilities, consistency, retries, and CDC vary by database, driver, version, and topology. Verify the real APIs before implementation.

## 1. How Far Does "End-to-End" Actually Go?

A `BookingService` unit test can prove a Java method returns `CONFIRMED` for valid inputs. Yet customer business workflows demand far more:

```text
Customer selects a seat
    -> sends a reservation request
    -> system authenticates and authorizes tenant and user
    -> NoSQL atomically writes seat-hold ownership
    -> creates booking intent / outbox record
    -> worker calls payment provider
    -> handles success, failure, or unknown outcome
    -> confirms or releases the seat
    -> updates the read model
    -> status API returns the accurate result
    -> customer observes the final state
```

An **end-to-end (E2E)** verification must cross boundaries faithful to the real system, rather than calling a single mocked method.

"End" can mean several dimensions:

- **Business end:** the ticket is validly confirmed, and money was captured exactly once.
- **Data end:** authoritative records and read projections converge consistently per contract.
- **User end:** APIs/UI display accurate status and never nudge the user into paying twice when the outcome is unknown.
- **Operational end:** when any step fails, sufficient traces, retries, reconciliation, and manual-review hooks exist to continue processing.

Not every E2E test needs a browser. An API + real database + event bus + provider sandbox verification can cover far more critical risk than a UI test clicking solely down the happy path.

## 2. Running Scenario: Buying an Event Ticket Seat

Suppose we have:

```text
Tenant:        T1
Show:          SHOW-42
Seat:          A-12
Buyer:         USER-100
Price:         150000 VND
Hold duration: 5 minutes
Payment:       external gateway
```

A customer wants to purchase a ticket for seat A-12. Multiple users may try to select the exact same seat concurrently.

### Valid Outcome on Success

```text
Booking BK-501: CONFIRMED
Seat SHOW-42/A-12: owned by booking BK-501
Payment intent PAY-501: CAPTURED once
Read model: displays ticket BK-501 within the freshness SLO
```

### Valid Outcome on Failure

```text
Booking BK-501: REJECTED / CANCELLED
Seat SHOW-42/A-12: no longer held by BK-501
Payment: no captured charge, or captured charge enters refund workflow
```

### Valid Intermediate State

```text
Booking BK-501: PAYMENT_UNKNOWN
Seat: remains protected per policy during reconciliation
Payment: lacks final proof to declare success or failure
```

An intermediate state **must never lie to the user**. A payment timeout after dispatching a charge does not prove the customer was not billed.

## 3. Bounding Scope So Verification Remains Meaningful

An E2E suite must state its *verification scope* explicitly to avoid overclaiming.

In this example, we verify:

1. The API authenticates and authorizes the proper tenant/user.
2. Any seat has at most one active confirmed booking.
3. Two competing requests cannot simultaneously win the seat hold.
4. One payment intent is never captured twice across retries.
5. A command that committed before its response dropped can still be looked up.
6. A booking is never confirmed without valid payment evidence.
7. Payment succeeding after seat ownership was lost enters compensation rather than illegally confirming the ticket.
8. Outbox events are never lost after source commit, and consumers handle duplicates safely.
9. The read model converges within the freshness SLO yet is never used as seat-hold authority.
10. When any component fails, the workflow progresses or escalates to audited manual review.

Out of scope for this example might be tax calculation, shipping physical tickets, company-wide accounting reconciliation, or multi-seat group tickets. Those scopes require separate verification before committing to production operations.

## 4. Start with Invariants, Not Diagrams

An **invariant** is a property that must always hold within its defined scope and moment, even under concurrent requests, retries, or failovers.

| ID | Invariant | Source of Proof |
| --- | --- | --- |
| I-01 | One `(tenantId, showId, seatId)` never has two concurrent valid confirmed bookings | Seat authority and booking commit history |
| I-02 | One payment intent never produces two independent capture charges | Payment provider + payment ledger/idempotency key |
| I-03 | `CONFIRMED` is recorded only with valid payment proof and active seat ownership | Booking state machine + provider receipt |
| I-04 | `CANCELLED/REJECTED` can never revert to `CONFIRMED` from a stale webhook | Version/generation and transition guard |
| I-05 | Same `operationId` and fingerprint produce at most one business effect | Dedup ledger and atomic boundary |
| I-06 | Tickets are never exposed to another tenant or unauthorized user | Authentication/authorization and scoped keys |
| I-07 | Every source commit yields a durable intent updating required projections | Atomic source/outbox commit or equivalent protocol |
| I-08 | Duplicate or out-of-order events never push the read model backward | Conditional apply, dedup, gap detection |
| I-09 | An `UNKNOWN` command is never blindly marked failed upon timeout | Operation-status authority/reconciliation |
| I-10 | Deleted/cancelled historical records are never resurrected by old replays | Tombstones/generations and retention policies |

Every invariant must have a **way to observe or prove it in tests**. Saying "the system is reliable" is not an executable acceptance criterion.

## 5. Distinguish Safety, Liveness, and Experience

**Safety:** bad things never happen.

Examples:

```text
Never sell two tickets for the same seat.
Never charge the same intent twice.
Never return CONFIRMED without payment proof.
```

**Liveness:** the system can resume making progress once conditions recover.

Examples:

```text
After the gateway returns, PAYMENT_UNKNOWN eventually reconciles.
After the consumer restarts, the outbox backlog drains.
```

**Experience:** users receive truthful and helpful feedback.

Examples:

```text
While payment outcome is unknown:
    UI shows "Verifying payment".
    Never force the user to submit a brand-new payment intent.
```

A system can preserve safety by halting all writes—yet fail liveness. Or it can achieve high throughput by accepting writes on both sides during a quorum split—yet break safety. An E2E suite must evaluate each category distinctly.

## 6. Business Contract and Mandatory Assumptions

Before designing, settle questions that cannot be derived from technology alone:

- How long is a seat held? From which exact instant do the 5 minutes start?
- When the hold expires while payment is still UNKNOWN, is the hold automatically extended?
- How many payment attempts may a buyer create for one booking?
- How does the payment provider support idempotency keys and status lookups?
- Is `AUTHORIZED` sufficient to confirm a ticket, or is `CAPTURED` required?
- Can seats be swapped after payment?
- Are refunds automatic or approval-gated?
- After how long must UNKNOWN cases escalate to manual review?
- How much read-model lag is tolerable?
- Can a booking be cancelled after confirmation?
- Which tenant owns the confirmed ticket, and who may read it?

**Assumptions for this lesson:** a ticket sale is confirmed only when the provider reports **CAPTURED** with a trusted receipt; seat ownership lives in one controlled authority; while payment is inconclusive, the seat is not blindly released; if seat ownership was already lost before the provider confirmed capture, the workflow records an exception and runs appropriate compensation/refund rather than double-confirming the seat.

If a real product uses auth-only followed by delayed capture, the state machine and tests must change to match that contract.

## 7. Target Architecture for a Booking Flow

```mermaid
flowchart TD
    U[Web/Mobile user] --> API[Booking API]
    API --> AUTH[AuthN + AuthZ]
    AUTH --> CMD[Booking command handler]
    CMD --> S[(Seat + Booking authority, NoSQL)]
    CMD --> O[(Durable Outbox)]
    O --> PUB[Outbox publisher]
    PUB --> BUS[(Event bus)]
    BUS --> PAY[Payment orchestrator]
    PAY --> PG[Payment provider]
    PG --> PAY
    PAY --> S
    BUS --> PROJ[Booking projector]
    S --> PROJ
    PROJ --> R[(Bookings read model)]
    U --> STATUS[Operation/status API]
    STATUS --> S
    U --> LIST[My tickets query]
    LIST --> R
    S --> RECON[Reconciliation worker]
    RECON --> PG
    RECON --> S
```

This diagram illustrates **flow of responsibilities**, not that the command handler writes source and outbox via two separate writes. You need **a supported commit boundary** or an equivalent durable protocol.

### Why Two Read Paths?

- `GET /operations/{operationId}` needs the authoritative outcome or `UNKNOWN`; it must not rely solely on an eventual read projection.
- `GET /me/tickets` needs to return lists fast; it can read the projection under a defined freshness contract.

Observing payment completion status is not equivalent to an ordinary full-text search.

## 8. Define the Authoritative Source for Each Piece of Data

| Data | Source of Truth | Never Derive From |
| --- | --- | --- |
| Who holds seat ownership | Seat authority | Search cache or listing view |
| Whether Booking is CONFIRMED | Booking authority and commit condition | Email or local UI state |
| Whether Payment is CAPTURED | Payment provider / verified ledger | HTTP timeout or read model |
| Whether OperationId executed | Atomic dedup / operation ledger | An eventual index returning `NOT_FOUND` |
| Tickets displayed in user list | Booking read projection | Must never act as seat-hold authority |
| Whether notification was sent | Notification delivery status/outbox | Booking status alone |
| Whether refund completed | Provider refund record + ledger | Booking `CANCELLED` status alone |

Authoritative sources may vary by domain. **Never use "latest timestamp wins" to pick a winner** when the provider and booking DB hold conflicting evidence.

## 9. Choosing Data Models and Keys to Protect Uniqueness

Logical example:

```text
SeatAuthority:
    PK = TENANT#T1#SHOW#SHOW-42#SEAT#A-12
    currentHolderBookingId
    holdExpiresAt
    holderGeneration
    seatStatus
    revision

Booking:
    PK = TENANT#T1#BOOKING#BK-501
    showId, seatId, userId
    status
    paymentIntentId
    operationId
    revision

PaymentLedger:
    PK = TENANT#T1#PAYMENT#PAY-501
    bookingId
    providerChargeId
    providerStatus
    idempotencyKey
    revision

Outbox:
    eventId
    aggregateId
    sourceRevision
    eventType
    payload
    dispatchStatus
```

In a real implementation, seat identity uniqueness must be protected by **one authority or an atomic conditional transaction**. Simply keeping two booking documents and running `COUNT(CONFIRMED)=0` before inserting is insufficient, because two writers can both read `0`.

### Designing the Guard for One Seat

```text
Seat key = (tenantId, showId, seatId).

Acquire:
    succeeds only when ownership does not exist or is expired
    per policy and an atomic condition.

Confirm:
    succeeds only if holderBookingId = current booking,
    holderGeneration matches, and provider receipt is valid.

Release:
    releases only if owner/generation still matches.
```

`holderGeneration` prevents a stale worker from releasing the hold belonging to a newer booking after seat ownership changed hands.

## 10. A State Machine for Booking

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> HELD: Acquire seat committed
    REQUESTED --> REJECTED: Seat unavailable
    HELD --> PAYMENT_PENDING: Payment intent accepted
    PAYMENT_PENDING --> CONFIRMED: Verified capture + holder valid
    PAYMENT_PENDING --> PAYMENT_UNKNOWN: Provider result uncertain
    PAYMENT_UNKNOWN --> CONFIRMED: Verified capture + holder valid
    PAYMENT_UNKNOWN --> FAILED: Verified failure + release
    HELD --> EXPIRED: Safe expiry and release
    PAYMENT_PENDING --> FAILED: Verified failure
    PAYMENT_UNKNOWN --> NEEDS_REVIEW: Reconciliation budget exceeded
    CONFIRMED --> CANCEL_REQUESTED: Domain cancellation
    CANCEL_REQUESTED --> CANCELLED: Refund/compensation policy fulfilled
```

This is a **simplified state machine**. Production flows may add `REFUND_PENDING`, `REFUNDED`, `CAPTURED_BUT_SEAT_LOST`, `HOLD_RENEWING`, `CANCEL_UNKNOWN`, or separate states for payment vs. booking.

### Two Principles

1. **Never downgrade `CONFIRMED` to `PENDING`** simply because a stale webhook arrived late.
2. **Never release a seat while payment is UNKNOWN** if doing so risks confirming the same seat for two buyers. Explicit timeout, hold-renewal, and compensation rules are required.

A neat state machine on paper is not enough; every critical transition needs **atomic compare-and-write** against the source authority.

## 11. Payment Has Its Own State Machine

```text
NOT_STARTED
    -> REQUESTED
    -> AUTHORIZED
    -> CAPTURED

Or:
REQUESTED -> DECLINED
REQUESTED -> UNKNOWN -> CAPTURED
REQUESTED -> UNKNOWN -> DECLINED

After CAPTURED:
    REFUND_REQUESTED -> REFUNDED
```

Do not force booking and payment to share one overloaded `status` column and funnel every event into it. A payment may already be `CAPTURED` while the booking enters `NEEDS_REVIEW` because the seat was lost. The two domains must be reconciled.

**A refund is a new business transaction**—it does not make a `CAPTURED` payment "as if it never happened".

## 12. Happy Path Flow from Request to Ticket

```mermaid
sequenceDiagram
    participant U as User
    participant A as Booking API
    participant D as NoSQL Authority
    participant O as Outbox Worker
    participant P as Payment Gateway
    participant V as Read Projection
    U->>A: POST /bookings opId=op-501
    A->>D: Atomic reserve seat + booking HELD + outbox
    D-->>A: Committed, booking BK-501
    A-->>U: 202 PAYMENT_PENDING, bookingId
    O->>D: Read durable payment request event
    O->>P: Charge with stable payment intent
    P-->>O: CAPTURED receipt CH-781
    O->>D: Conditional confirm with holder generation
    D-->>O: Booking CONFIRMED committed
    O->>V: Publish/consume BookingConfirmed
    V-->>O: Projection applied rev N
    U->>A: GET /bookings/BK-501/status
    A->>D: Authoritative lookup
    D-->>A: CONFIRMED
    A-->>U: CONFIRMED + receipt reference
    U->>A: GET /me/tickets
    A->>V: Query read model
    V-->>A: Ticket BK-501, eventual/freshness
    A-->>U: Ticket list
```

In this sequence, **the payment worker does not directly prove the read model updated**; projection updates can lag and must be measured separately. `202 PAYMENT_PENDING` may be returned only after the hold/command is durably accepted per contract.

## 13. Build a "Step → Proof → Failure Consequence" Table

| Step | Action | Completion Proof | If Failed / Unknown |
| --- | --- | --- | --- |
| 1 | Authenticate user | Identity/tenant scope verified | Reject; zero side effects |
| 2 | Authorize show/seat | Explicit policy decision | Reject |
| 3 | Reserve seat | Atomic guard commit receipt | Reject concurrent contender or UNKNOWN |
| 4 | Create booking intent | Versioned booking record inside commit boundary | Recover via `operationId` |
| 5 | Persist outbox | Durable event intent tied to source commit | Do not ACK before durability is guaranteed |
| 6 | Publish event | Broker ACK/checkpoint | Retry publish; consumer deduplicates |
| 7 | Create/capture payment | Provider receipt / idempotency status | Mark UNKNOWN and reconcile; never mint a new charge ID |
| 8 | Confirm booking | Conditional state + seat-owner check | Retry/reconcile or compensate |
| 9 | Project booking | Target revision ≥ committed revision | Track lag / replay / rebuild |
| 10 | Expose status | Authoritative operation/booking state | Accurate unknown/not-ready semantics |
| 11 | Show ticket | Read model or source-backed view | Freshness handling |
| 12 | Reconcile audit | Zero invariant drift | Evidenced escalation |

This is the foundational table for writing integration tests: **each step has a verifiable signal and a recovery path**, not just a generic "service works" checkbox.

## 14. Command API: Payload and Idempotency

Example:

```http
POST /v1/bookings
Authorization: Bearer <token>
Idempotency-Key: book-T1-U100-SHOW42-A12-intent01
Content-Type: application/json

{
  "showId": "SHOW-42",
  "seatId": "A-12",
  "paymentMethodRef": "pm-12"
}
```

On the backend, tenant/user must come from **verified identity**, never trusting an arbitrary `tenantId` supplied by the client.

Upon receiving the command, the server:

- Creates or reads `bookingOperationId` from the idempotency key.
- Compares the request fingerprint.
- Resolves the authoritative seat store via authoritative routing.
- Performs conditional seat acquisition.
- Persists booking intent and outbox atomically if required by invariants.
- Returns status/receipt matching the commit outcome.

### Three Response Types

**Durably accepted, payment in progress:**

```http
HTTP/1.1 202 Accepted

{
  "operationId": "book-T1-U100-SHOW42-A12-intent01",
  "bookingId": "BK-501",
  "status": "PAYMENT_PENDING",
  "statusUrl": "/v1/operations/book-T1-U100-SHOW42-A12-intent01"
}
```

**Seat already held/sold:**

```http
HTTP/1.1 409 Conflict

{
  "status": "REJECTED",
  "code": "SEAT_UNAVAILABLE"
}
```

**Commit uncertain due to timeout:**

```http
HTTP/1.1 503 Service Unavailable

{
  "operationId": "book-T1-U100-SHOW42-A12-intent01",
  "status": "UNKNOWN",
  "nextAction": "CHECK_OPERATION_STATUS"
}
```

HTTP status codes here are illustrative. Never return `202` without proof the command is durably stored; never return "failed to acquire seat" just because a storage response dropped.

## 15. Idempotency Keys Must Cover Intent, Not Individual HTTP Attempts

Two submissions:

```text
Attempt 1:
    Idempotency-Key = intent01
    POST booking SHOW-42/A-12
    Timeout

Attempt 2:
    Idempotency-Key = intent01
    POST booking SHOW-42/A-12
```

must be interpreted as **one single intent**.

If Attempt 2 sends a different key, the backend treats it as a new intent.

When the same key carries a different payload:

```text
intent01 + seat A-12
intent01 + seat A-13
```

it must return a **key reuse conflict**, never silently mutating the old booking.

A fingerprint should cover stable semantic fields plus tenant/user scope—not raw JSON byte hashes if key order, formatting, or defaults can shift.

## 16. Atomicity: Where "Write Twice and Hope" Is Forbidden

Flawed design:

```text
1. Update seat.status = HELD.
2. Insert booking BK-501.
3. Insert outbox PaymentRequested.
```

If the process crashes between steps:

```text
Seat = HELD.
Booking record = absent.
Outbox = absent.
```

No payment worker triggers and the user cannot look up the booking. Data can remain wedged until expiration or require manual cleanup.

A safer approach when the database supports appropriate transactions:

```text
Atomic transaction:
    acquire seat guard conditionally
    create booking BK-501
    store operation marker
    append outbox event
COMMIT
```

If the engine lacks atomicity at this scope, change the data layout or design a **multi-step workflow with intermediate states and recovery**—never pretend three separate writes are one transaction.

## 17. A Single-Aggregate Design Can Reduce Distributed Transaction Needs

Suppose each seat is an aggregate:

```json
{
  "tenantId": "T1",
  "showId": "SHOW-42",
  "seatId": "A-12",
  "status": "HELD",
  "holderBookingId": "BK-501",
  "holderGeneration": 9,
  "holdExpiresAt": "2026-11-14T08:05:00Z",
  "lastOperationId": "book-intent01",
  "revision": 34
}
```

An atomic conditional update on **one document/item** can protect seat-hold uniqueness. Still, if booking records and outbox entries live elsewhere, you still need:

- Transactions if cross-record atomicity is desired.
- Or a ledger-first / seat-as-authority protocol with durable intents and a recovery scanner.
- Idempotency for retrying after unknown commits.
- Cleanup/reconciliation for partial states.
- Never returning confirmed prior to completing required business steps.

**Minimizing the number of records involved in an invariant** makes proofs easier, though never stuff unbounded event histories and bookings into one document or partition forever.

## 18. Testing Concurrent Seat Acquisition: The Most Critical Test

Have 100 clients attempt to reserve seat A-12 simultaneously:

```text
All clients start at barrier B.
Each calls POST /bookings with a distinct operationId.
```

Expected outcome:

```text
At most one booking owns the active seat guard.
At most one booking can reach CONFIRMED.
Other attempts receive SEAT_UNAVAILABLE,
or UNKNOWN that is later reconciled accurately.
```

What to verify:

- After all requests settle, the authoritative seat record has at most one valid owner.
- Never two confirmed bookings for the same `(tenantId, showId, seatId)`.
- Timeouts are queried by `operationId`, never assumed definite failures.
- No payment side effects occur for bookings lacking policy-compliant seat ownership.
- Every client records its own latency and outcome.
- After failover/restart, the invariant still holds.

**Do not merely assert 99 HTTP 409s and 1 HTTP 202.** If one client timed out right after actually holding the seat, response counts may shift while safety must still be proven at the authority.

## 19. Never Use "Count Bookings Then Insert" for Uniqueness

A dangerous anti-pattern:

```text
Request A:
    SELECT count(confirmed bookings for seat A-12) -> 0

Request B:
    SELECT count(confirmed bookings for seat A-12) -> 0

Request A:
    INSERT booking confirmed

Request B:
    INSERT booking confirmed
```

Both requests read stale state before writing.

To prevent double booking, you need:

- A unique guard on the seat identity key with real enforcement semantics.
- Atomic conditional inserts/updates.
- Serializable transactions or intentionally designed isolation.
- LWT/CAS on the same authority where supported.
- Fencing on ownership/lease transitions.
- Protection across multiple API pods and regions.

An in-memory lock inside a single service instance **does not protect across all writers**.

## 20. MongoDB: Illustrative Conditional Update and Transaction

One approach using a MongoDB transaction when supported by topology/version and without violating sharding/uniqueness limits:

```javascript
await session.withTransaction(async () => {
  const seat = await db.collection("seats").findOneAndUpdate(
    {
      tenantId: "T1",
      showId: "SHOW-42",
      seatId: "A-12",
      status: "AVAILABLE"
    },
    {
      $set: {
        status: "HELD",
        holderBookingId: "BK-501",
        holderGeneration: 9
      },
      $inc: { revision: 1 }
    },
    { session, returnDocument: "after" }
  );

  if (!seat) {
    throw new SeatUnavailableError();
  }

  await db.collection("bookings").insertOne(
    {
      tenantId: "T1",
      bookingId: "BK-501",
      seatId: "A-12",
      status: "HELD",
      operationId: "intent01",
      revision: 1
    },
    { session }
  );

  await db.collection("outbox").insertOne(
    {
      eventId: "e-BK-501-1",
      bookingId: "BK-501",
      type: "PaymentRequested",
      revision: 1
    },
    { session }
  );
});
```

This is a **structural example**; add stable identities, unique indexes, request fingerprints, expiry, recovery, transaction error handling, and session lifecycle management before production.

### Constraints to Verify

- Seat identity keys must be unique in the intended scope under appropriate shard-key/unique-index semantics.
- `withTransaction` may retry its callback per driver policy; **never call the payment gateway inside the callback**.
- Transaction completion must confirm commit; unknown commit results require a lookup protocol.
- If a seat is `HELD` yet expired, predicates/transitions must enforce business rules; the example above matches `AVAILABLE` only.
- Never check a read projection for seat availability and skip the source conditional guard.

## 21. DynamoDB: Conditional Updates and `TransactWriteItems`

In DynamoDB, a model might use an item key:

```text
PK = SEAT#SHOW-42#A-12
```

and atomic `UpdateItem`/`ConditionExpression`, or `TransactWriteItems` when updating multiple items within supported transaction limits:

```text
Transaction:
    Condition: seat AVAILABLE or eligible for ownership transfer.
    Update: seat -> HELD with holder and generation.
    Put: booking intent BK-501 with no existing identity.
    Put: operation receipt/dedup marker.
    Put: outbox event intent, if within transaction limits.
```

This is pseudo-transaction syntax, not full AWS JSON. Verify:

- Whether actions fit current API limits and rules.
- Not targeting the exact same item with conflicting actions if disallowed.
- Transaction idempotency token scope and lifetime.
- Treating condition failures as business conflicts, never blindly retrying.
- Recognizing post-dispatch timeouts as unknown outcomes.
- Remember Global Secondary Indexes are usually eventual; **never use GSI absence to prove no booking exists**.
- Global Tables / multi-region replication carry specific semantics; never infer cross-region uniqueness from a single-region conditional write if the contract does not provide it.

## 22. Cassandra/ScyllaDB: LWT Protects One Key, Workflows Still Need Recovery

A seat guard table:

```sql
CREATE TABLE seat_ownership (
    tenant_id text,
    show_id text,
    seat_id text,
    booking_id text,
    generation bigint,
    status text,
    PRIMARY KEY ((tenant_id, show_id, seat_id))
);
```

A conditional operation can use LWT/CAS on the guard partition:

```sql
INSERT INTO seat_ownership (
  tenant_id, show_id, seat_id,
  booking_id, generation, status
)
VALUES (?, ?, ?, ?, ?, 'HELD')
IF NOT EXISTS;
```

In production, handle leases/expiry, versioned CAS updates, and full lifecycles. This snippet only highlights **the ownership latch**.

### Do Not Overgeneralize

- An LWT on the seat does not turn inserting a booking on another partition and publishing an event into a global serializable transaction.
- CQL batches do not replace cross-partition business transactions.
- If an LWT times out, the outcome may be unknown, requiring operation identity and authoritative lookups.
- Cassandra/Scylla have specific consistency levels and Paxos/LWT behaviors per version; follow exact contracts.
- Automatic row TTL expiration does not guarantee payment/cancellation workflows concluded cleanly.

A design may co-locate command/operation markers inside the same guard partition where appropriate, or use a ledger/outbox elsewhere with explicit saga recovery. The non-negotiable condition is **never confirming two bookings for the same seat**.

## 23. Redis: Cache/Search Availability Is Not Authoritative Seat Ownership

Redis provides atomic operations and Lua scripts; Redis Cluster adds hash-slot constraints for multi-key commands. Redis works well for:

- Fast seat availability listings.
- Rate limiting.
- Short-lived UI hold hints.
- Caching show metadata.
- Certain seat-authority workloads only if durability, failover, and consistency contracts are explicitly engineered and accepted.

However, **never assume `SET NX EX` alone guarantees accurate ticketing across failovers**:

- TTL is key expiration time, not a payment protocol.
- Replica promotion carries write durability/visibility caveats depending on configuration.
- An expired Redis lock can leave a paused old worker still executing.
- Two keys in different slots cannot participate in arbitrary single transactions.
- Seeing `AVAILABLE` in Redis cache must never bypass source conditional reservation.

If Redis is strictly a read cache, seat authority must live somewhere with proper write fencing/uniqueness; the cache is invalidated by events or bounded TTL with explicit freshness.

## 24. The Payment Provider Is an External Boundary Outside Any DB Transaction

Even if your database supports multi-document transactions, calling an external payment API **cannot participate in the same ACID transaction**.

Dangerous pattern:

```text
Begin DB transaction
    update seat HELD
    call provider charge
    update booking CONFIRMED
Commit DB
```

If the provider captures funds and the DB rolls back, the customer is charged with no booking record. If the DB driver retries the transaction callback, the provider could be billed again.

A **saga/orchestration** model is safer:

```text
Step 1. Reserve seat and persist command/outbox.
Step 2. Commit local transaction.
Step 3. Payment worker calls provider with stable paymentIntentId.
Step 4. Reconcile provider response/status.
Step 5. Confirm booking conditionally when capture verified.
Step 6. On verified failure or expiry, release/compensate safely.
```

A saga does not magically create a distributed atomic commit. Instead, it makes **intermediate states, orchestration ownership, and recovery** explicit.

## 25. Payment Idempotency Differs from Booking Idempotency

These IDs relate yet are not interchangeable:

```text
bookingOperationId = book-T1-U100-SHOW42-A12-intent01
bookingId          = BK-501
paymentIntentId    = pay-BK-501-attempt01
providerChargeId   = CH-781
```

Clients retry booking commands using the same `bookingOperationId`. The payment worker retries a provider call using the same `paymentIntentId` per the provider contract.

Minting a fresh `paymentIntentId` merely because a worker hit a socket timeout risks double-charging the buyer.

You must query the provider/ledger:

```text
provider.lookup(paymentIntentId)
    -> CAPTURED(receipt)
    -> DECLINED(final reason)
    -> PROCESSING
    -> UNKNOWN_UNAVAILABLE
```

Never convert `UNKNOWN_UNAVAILABLE` into `DECLINED` on your own.

## 26. Failure After the Provider Already Charged

Timeline:

```text
T0: Seat BK-501 HELD.
T1: Worker calls charge with paymentIntentId PAY-501.
T2: Provider CAPTURED 150000 VND.
T3: Provider response is dropped.
T4: Worker receives READ_TIMEOUT.
```

Wrong:

```text
Retry with paymentIntentId PAY-502.
```

Better:

```text
Mark/keep PAYMENT_UNKNOWN.
Lookup provider by PAY-501.
If CAPTURED:
    verify amount/currency/merchant/booking reference;
    attempt conditional CONFIRMED;
    if seat no longer valid -> exception/compensation.
If DECLINED:
    release according to policy.
If still unknown:
    schedule bounded reconciliation.
```

**A response timeout is an observation failure, not proof that a financial transaction failed.**

## 27. Hold Expiry and Late Payment Results

Tricky scenario:

```text
10:00 Booking A holds seat A-12 until 10:05.
10:04 Payment for A requested.
10:05 Hold expires.
10:05+ Reservation B attempts same seat.
10:06 Payment A is reported CAPTURED.
```

Policies must be decided before this hits production:

- While payment is actively processing, can the hold be extended?
- Who is authorized to extend it and up to what cap?
- Is there a timer/fencing guard so stalled workers never hold seats indefinitely?
- If A's payment is CAPTURED after seat ownership moved to B, may A be confirmed? **No**, once B holds valid rights and invariants forbid two confirmed bookings.
- Should A be refunded automatically or routed to manual review?
- How do we ensure A and B cannot both return `CONFIRMED`?

### A Sound Conceptual Protocol

```text
Hold generation 9 belongs to BK-501.

Confirm A:
    require owner=BK-501 and generation=9,
    and permitted state, plus verified payment receipt.

Release A:
    require owner=BK-501 and generation=9.

Acquire B:
    require no valid holder according to authoritative lease policy;
    allocate generation 10.
```

If A arrives late with generation 9 after B acquired generation 10, the conditional confirm must **fail**, routing A into compensation/reconciliation. A bare TTL deleting the record does not deliver this entire protocol.

## 28. Clocks and TTLs Alone Do Not Define Business Authority

Systems involve multiple clocks:

```text
Client wall clock
API node clock
Database server clock
Payment provider clock
Queue event timestamp
```

Clocks can skew. If source authority relies on expiry timestamps, specify clearly **which clock and condition govern decisions**.

Never do:

```text
if client.now() > holdExpiresAt:
    blindly release seat
```

followed by an unconditional delete. Check owner/generation and policy at the source.

Key reminders:

- TTL cleanup runs asynchronously and does not enforce exact business cutoffs.
- `UNKNOWN` payments require hold-extension or compensation rules.
- Crash recovery must verify whether renewal authority is still valid.
- Delayed timer jobs must be fenced.
- Only return a seat to `AVAILABLE` when authoritative state permits.

## 29. Outbox Protects the "Committed-Yet-Unpublished" Gap

A classic race:

```text
T0: Booking BK-501 reserves seat, DB commits.
T1: Service crashes before invoking the payment worker.
```

If the service only publishes events from RAM:

```text
Seat is locked in HELD.
Payment worker never receives the request.
```

With an outbox committed atomically alongside the booking:

```text
Atomic source commit:
    seat HOLD
    booking HELD
    outbox PaymentRequested(eventId=e1)
```

After restart, the outbox publisher picks up `e1` and publishes it.

Caveats:

- The publisher may **duplicate** events if it crashes after broker ACK before updating its checkpoint.
- Consumers must be idempotent on `eventId`/`paymentIntentId`.
- Do not delete outbox rows until delivery proof exists per protocol.
- Retain enough history/checkpoints for retries and rebuilds.
- An outbox guarantees a **durable intent to publish**, not that the provider charged the customer.

## 30. How Does `BookingConfirmed` Reach the Read Model?

Suppose the source committed:

```json
{
  "bookingId": "BK-501",
  "status": "CONFIRMED",
  "revision": 7,
  "generation": 9
}
```

The projector receives:

```json
{
  "eventId": "evt-BK-501-r7",
  "eventType": "BookingConfirmed",
  "bookingId": "BK-501",
  "sourceRevision": 7,
  "generation": 9,
  "tenantId": "T1",
  "userId": "USER-100"
}
```

Read view:

```text
tickets_by_user:
    PK = TENANT#T1#USER#USER-100
    SK = SHOW#SHOW-42#BOOKING#BK-501
    status = CONFIRMED
    sourceRevision = 7
    generation = 9
```

A query:

```text
GET /me/tickets
```

reads this projection. In return, you must handle:

- Late-arriving events.
- Duplicate event deliveries.
- Older events arriving after cancellation/refund events.
- Missing/dropped records in the projection.
- Rebuilding from an old snapshot resurrecting cancelled bookings.

The read model needs **conditional apply + replay/reconciliation**, never a blind `INSERT` whenever a message arrives.

## 31. Idempotent Projections: Snapshots vs. Deltas Differ

Snapshot event example:

```text
BookingRevision=7, status=CONFIRMED
```

The target can apply:

```text
if event.generation is valid
   and event.revision > target.revision:
       replace state atomically
```

when the payload carries **full state**, missing no mandatory intermediate transitions.

By contrast, a delta event:

```text
TicketSold: dailySoldCount += 1
```

is unsafe under duplicate delivery. You must:

- Deduplicate `eventId` atomically with the increment; or
- Store one contribution row per `bookingId` and aggregate; or
- Recompute from the authoritative ledger when needed.

**Last-write-wins timestamps** cannot protect monetary or ticket counters under out-of-order events.

## 32. Read-Your-Writes and Customer-Facing State

After receiving:

```json
{
  "bookingId": "BK-501",
  "status": "CONFIRMED",
  "sourceRevision": 7
}
```

the client may open "My Tickets" immediately while the projection still sits at `revision=6`.

Options include:

1. Booking detail API reads the authoritative source.
2. Queries accept `minRevision=7` and wait within a bounded timeout.
3. If not fresh enough, return `NOT_READY` or explicit freshness metadata.
4. UI displays confirmation using the verified receipt while list syncing catches up.
5. Push updates once the projection catches up if replaying after reconnect.

**Never show `CONFIRMED` in the UI while source is `PAYMENT_UNKNOWN`**, and never conclude a booking does not exist merely because the list projection has not appeared yet.

## 33. Read Model Freshness Must Be Measurable

Illustrative targets:

```yaml
readModel:
  targetP99FreshnessSeconds: 5
  maxAllowedLagForMyTicketsSeconds: 15
  fallbackForBookingDetail: "authoritative"
  onLagExceeded: "show_syncing_or_not_ready"
```

Measure accurately:

- Source commit timestamp/sequence.
- Outbox publish delay.
- Broker lag.
- Consumer processing delay.
- Target index visibility delay.
- End-to-end lag per booking/partition.

Never report the view as fresh solely from `projector.lastUpdatedAt = now()`: the projector may just have processed an hour-old event.

Across multiple stream partitions, **each partition offset has its own scope**; never treat the highest single offset as proof that every projection partition caught up.

## 34. Failure Boundaries Must Be Mapped Clearly

A booking flow spans these boundaries:

```text
Boundary A:
    HTTP client <-> API

Boundary B:
    API/driver <-> NoSQL source

Boundary C:
    NoSQL source <-> outbox publisher

Boundary D:
    Outbox publisher <-> message broker

Boundary E:
    Broker <-> payment worker

Boundary F:
    Payment worker <-> provider

Boundary G:
    Payment/booking authority <-> read projector

Boundary H:
    Read projector <-> read model

Boundary I:
    Query API <-> UI
```

Each boundary can:

- Fail to transmit the request.
- Transmit successfully then lose the response.
- Time out after the receiver committed.
- Duplicate work on retry.
- Deliver messages out of order.
- Experience asymmetric one-way partitions.
- Recover using a stale checkpoint.

A sound E2E architecture does not prevent every physical fault; it ensures **invariants never break and state remains deterministically recoverable**.

## 35. Classifying Commit State Upon Observing Errors

| Observation | Can Write Outcome Be Inferred? | Action |
| --- | --- | --- |
| Rejected cleanly by pre-write validation | REJECTED | Return error, no blind retry |
| Clear CAS condition mismatch response | Mutation was not applied | Re-read and re-evaluate business state |
| Definite connect failure pre-dispatch with no prior attempt | Not sent by this attempt | Safe retry if policy permits |
| Read timeout post-dispatch | UNKNOWN | Lookup by `operationId`, preserve identity |
| Database committed, HTTP response dropped | Caller UNKNOWN, source APPLIED | Return receipt from authority |
| Outbox publisher crashed after broker ACK | Event may already be published | Retry publish with same `eventId`, consumer deduplicates |
| Provider capture response timed out | Provider outcome UNKNOWN | Query by `paymentIntentId`; never mint new charge |
| Read projector returned NOT_FOUND | Does not prove source absence | Check freshness / authoritative store |
| Leader failover mid-transaction | Possibly UNKNOWN | Use driver commit recovery + operation ledger |

Never collapse everything into `catch(Exception) { retry(); }`.

## 36. Sequence for a Post-Commit Timeout

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Booking API
    participant D as NoSQL Authority
    C->>A: Reserve opId=op501
    A->>D: Conditional seat hold + booking + outbox
    D->>D: Commit succeeds
    Note over A,D: Network response lost
    D--xA: Commit ACK not delivered
    A-->>C: UNKNOWN, operationId=op501
    C->>A: GET /operations/op501
    A->>D: Authoritative lookup by op501
    D-->>A: HELD / PAYMENT_PENDING receipt
    A-->>C: Same original booking BK-501
```

If the API server crashes before returning UNKNOWN, the client must retain `operationId` and query status after network errors. **A dropped HTTP response must never create a second booking when the user reloads.**

## 37. Sequence for Payment Timeout and Reconciliation

```mermaid
sequenceDiagram
    participant W as Payment Worker
    participant P as Provider
    participant L as Payment Ledger
    participant D as Booking Authority
    W->>P: Capture with paymentIntentId=PAY501
    P->>P: Capture succeeds
    P--xW: Response lost
    W->>L: Mark PAYMENT_UNKNOWN / enqueue reconcile
    W->>P: Lookup PAY501
    P-->>W: CAPTURED receipt CH781
    W->>D: Conditional confirm BK501, seat owner/generation
    D-->>W: CONFIRMED or seat-lost exception
    W->>L: Persist verified receipt/outcome
```

Note: persisting the payment ledger and confirming the booking across two separate stores introduces additional partial failure points. The workflow itself needs state, `operationId`, and replay rules to prevent wrong confirmations; **diagrams alone do not create cross-store atomicity**.

## 38. Special Risk: Payment Captured Yet Confirmation Fails

Scenario:

```text
Provider: CAPTURED.
Booking source: confirm conditional check failed.
```

Never do:

```text
force update booking CONFIRMED
```

because the seat may already belong to another booking.

Instead:

1. Verify provider receipt, amount, currency, and booking identity.
2. Identify why the guard failed: seat owner changed, generation mismatch, booking cancelled, or routing bug?
3. Record state `CAPTURED_BUT_NOT_CONFIRMED`/`NEEDS_REVIEW`.
4. Guarantee no ticket is issued and no double-sale occurs.
5. Trigger refund/compensation using a **separate `operationId`** per policy.
6. Track the refund to final settlement—do not treat issuing a refund request as completed.
7. Inform the user honestly and preserve an audit trail.

**Compensation is not an ACID rollback**; it is a new business action with its own side effects and failure modes.

## 39. Authorization Is Part of E2E Verification

Verify more than just booking logic. For example:

```text
GET /v1/bookings/BK-501/status
```

must enforce:

- The user belongs to tenant T1.
- The user owns the booking or holds an authorized role.
- `bookingId` does not permit enumeration or cross-tenant access.
- Query keys include tenant scope.
- Read models enforce equivalent permissions.
- Revoked permissions take effect per the security contract.
- Logs and events never leak payment tokens, PII, or secrets.

Every E2E suite must **test cross-tenant access**. A fast system allowing `USER-200` to read `USER-100`'s receipt is a severe architectural failure.

## 40. Defining a Representative Test Environment

Environment tiers:

| Environment | Verifies Well | Limitations |
| --- | --- | --- |
| Unit tests with mocks | Business transition logic, validation | Does not prove atomicity or failover |
| Local containers / integration | Drivers, schemas, transaction APIs, queues | Topology may differ from production |
| Production-like staging | Sharding, replica counts, CDC, load, failover | Dataset/traffic shape may differ |
| Provider sandbox | Payment contracts, idempotency, status lookup | Sandboxes sometimes omit edge behaviors |
| Controlled production canary | Live traffic and latency | Must never inject destructive user-data faults |
| Synthetic production audits | Detects drift and freshness violations | Cannot prove every failure mode |

An E2E test running purely against an in-memory fake DB **never proves real NoSQL conditional writes are atomic**.

## 41. Test Data Needs Scope and Isolation

Fixed sample fixture:

```yaml
tenantId: "T-TEST-401"
showId: "SHOW-TEST-42"
seatId: "A-12"
userA: "USER-TEST-A"
userB: "USER-TEST-B"
bookingOperationA: "book-test-401-A"
bookingOperationB: "book-test-401-B"
paymentIntentA: "pay-test-401-A"
```

Guidelines:

- Use dedicated test tenants, shows, and keys.
- Never use real payment cards or real PII.
- Never let production workers scan unisolated test data.
- Support resetting test state and post-verifying uniqueness.
- Never reuse operation IDs across independent test runs unless intentionally testing deduplication.
- Record seed, topology, schema version, and timestamp.
- For concurrency, use start barriers to maximize race probability rather than hoping two threads happen to collide.

## 42. Test Oracle: Where Do You Look to Know Truth?

A **test oracle** is the authoritative source of rules and evidence deciding pass/fail.

Never rely on:

```text
UI displays CONFIRMED.
=> E2E pass.
```

because the UI might display stale cached state.

A better oracle:

```text
Seat authority:
    one rightful owner, generation matches.

Booking source:
    CONFIRMED with valid transition history.

Payment provider:
    one CAPTURED charge for intended payment key.

Payment ledger:
    matches provider receipt.

Outbox:
    durable event for committed state.

Read projection:
    converged to expected revision within freshness SLO.

API/UI:
    honest status at each phase, tenant authorization correct.
```

Avoid circular oracles: never use the read projection under test as proof that the source committed properly.

## 43. Verify Operation Histories, Not Just Final State

Suppose two users try to buy the same seat:

```text
T0 A receives CONFIRMED.
T1 B receives CONFIRMED.
T2 Repair job cancels B.
```

At the end of the test, only one confirmed booking remains. Yet **user B briefly received a false confirmation**, violating the customer guarantee.

Record:

- Invocation timestamps.
- Response timestamps.
- `operationId` and `bookingId`.
- Commit receipts.
- State transitions and versions.
- Seat ownership epochs.
- Provider charge histories.
- Read responses observed after acknowledged writes.

**Final-state equality alone cannot prove concurrency safety.** Linearizability or unique-commit requirements require inspecting execution histories and ordering.

## 44. Coordinating Multiple Test Types

1. **Contract tests:** API request/response and event schemas.
2. **Repository integration tests:** real conditional writes and transactions.
3. **Service integration tests:** command + outbox + worker.
4. **E2E functional tests:** API through user-visible outcome.
5. **Concurrency tests:** contending for the same seat/operation.
6. **Fault injection tests:** dropped ACKs, crashes, partitions, failovers.
7. **Recovery tests:** worker restarts, replays, checkpoints.
8. **Projection consistency tests:** duplicate, out-of-order, and gapped events.
9. **Security tests:** tenant and user isolation.
10. **Load/latency tests:** p95/p99 and resource headroom.
11. **Data reconciliation tests:** source/provider/view consistency.
12. **Disaster recovery drills:** restoring from backup without resurrecting invalid state.

Do not expect a single "ticket purchase succeeds" test to cover every layer. Combine proofs into **an end-to-end chain of evidence**.

## 45. Test 1: Evidenced Happy Path

Steps:

```text
Given:
    Seat SHOW-42/A-12 AVAILABLE.
    Payment provider sandbox returns CAPTURED for PAY-501.
    Read model consumer running.

When:
    USER-100 POST booking with operationId=op-501.

Then:
    Booking intent committed.
    Exactly one active seat holder BK-501.
    Provider has exactly one captured payment for PAY-501.
    Booking reaches CONFIRMED.
    Outbox BookingConfirmed has durable evidence.
    Read projection reaches sourceRevision >= confirmed revision.
    GET status returns CONFIRMED from authority.
    GET my tickets shows BK-501 inside freshness SLO.
```

The test should log **receipts, source versions, event IDs, projection watermarks, and user responses**—never assert HTTP 200 alone.

## 46. Test 2: Concurrent Contenders

```text
Given:
    One available seat A-12.
    Users U1 and U2 with distinct valid credentials.

When:
    Both call reserve simultaneously,
    one hundred iterations with fresh seat IDs.

Then:
    No run has two valid confirmed bookings for same seat.
    Only the rightful holder can confirm.
    Loser receives conflict or reconcileable unknown.
    Provider is not charged for loser without a corresponding compensating protocol.
```

Repeated runs still cannot formally prove every possible interleaving, yet they catch races in guards, routing, unique indexes, and retries.

## 47. Test 3: Lost Response After Commit

```text
Given:
    operationId=op-501.
    Seat available.

When:
    Database commits seat/booking/outbox.
    Proxy drops DB->API response.

Then:
    API/client outcome may be UNKNOWN.
    Re-query by op-501 finds same BK-501.
    No second booking created.
    No duplicate payment intent produced.
    Outbox event remains durable.
```

Simulate true **post-commit response loss**, not merely mocking a repository to throw **before writing**. Those two scenarios produce completely different business states.

## 48. Test 4: Provider Captured Yet Response Dropped

```text
Given:
    Booking HELD with valid seat owner.
    paymentIntentId=PAY-501.

When:
    Provider captures payment.
    Response is dropped.
    Worker retries/reconciles.

Then:
    Provider has one charge for PAY-501.
    Worker reuses PAY-501, does not generate PAY-502.
    Final booking status follows verified capture + guard check.
    No double charge or duplicate confirmation event.
```

If the sandbox cannot simulate lost responses faithfully, use a **fault proxy or provider emulator** capable of committing before dropping the HTTP response. Pure mocks do not test real network semantics.

## 49. Test 5: Duplicate Events and Worker Crash

```text
Given:
    Outbox event e-501 = BookingConfirmed revision 7.

When:
    Consumer applies e-501.
    Consumer crashes before broker ACK.
    Broker redelivers e-501.

Then:
    Read model contains one ticket BK-501.
    No duplicate count or notification.
    Consumer advances checkpoint only after safe apply.
```

If email notifications run in the same handler, emails also need a **delivery deduplication key** or persistent send-status store, not just read-model protection.

## 50. Test 6: Out-of-Order Events and Deletion

```text
e7:  booking CONFIRMED, rev7
e8:  booking CANCELLED, rev8
e6:  booking HELD, rev6 (arrives last)
```

Expectations:

- Target never reverts to `HELD` after observing `CANCELLED` rev8.
- Cancelled tickets never reappear as active tickets.
- If payloads are deltas, the consumer detects gaps and never skips mandatory mutations.
- Tombstones/generation markers persist sufficiently long.
- Rebuilding from older snapshots never resurrects cancelled/deleted bookings against policy.

### One Distinction to Keep Clear

`CANCELLED` revokes ticket usage rights; `DELETE` may remove the data representation itself. The two actions carry distinct retention and audit semantics and must not be conflated.

## 51. Test 7: Reading Stale Projection Right After Commit

```text
Given:
    Booking source = CONFIRMED rev7.
    Read model = PAYMENT_PENDING rev6.

When:
    User immediately opens My Tickets.

Then:
    UI does not report "does not exist" as a definitive outcome.
    Source-backed status returns CONFIRMED.
    Read model lag is tracked.
    Projection eventually reaches rev7 inside freshness SLO.
```

If the freshness SLO is breached, the test must report **FAIL on freshness** even when source authority is accurate. An E2E run can have multiple acceptance verdicts: PASS on safety while FAIL on performance/freshness.

## 52. Test 8: Tenant and User Isolation

```text
Given:
    BK-501 belongs to tenant T1, USER-100.

When:
    A valid user from tenant T2 queries BK-501.
    Another user in T1 without booking access queries BK-501.

Then:
    No booking/payment PII leaks.
    Authorization is checked on status and list paths.
    Source and read projection use tenant-scoped query.
    Error response does not reveal sensitive existence details contrary to policy.
```

**Successful authentication does not grant authorization across every booking.**

## 53. Test 9: Partial Network Partition

```text
Client/API zone A can reach NoSQL authority.
Payment worker zone B cannot reach provider.
Read projector is healthy.

When:
    User starts a valid booking.

Then:
    Seat can be HELD if authority allows.
    Payment remains PENDING/UNKNOWN, not CONFIRMED.
    Retry budget prevents provider request storm.
    Hold policy remains safe during uncertainty.
    After network recovery, worker reconciles same paymentIntentId.
```

Never silently weaken consistency or fabricate `CONFIRMED` without a verified provider receipt.

## 54. Test 10: Node Failover During Seat Acquisition

```text
Request acquire seat sent to current leader.
Leader commits or may commit.
Response is lost during failover.
Client retries with same operationId.
```

Expectations:

- Two leaders never concurrently accept conflicting authoritative owners.
- Request outcome is resolved via source/operation records.
- Zero duplicate bookings or payments.
- New leader/replicas uphold the configured durability/consistency contract.
- Stale writers are fenced if the protocol uses terms/epochs.

Test against a replica topology close to production; single-node mocks reveal nothing about real leader elections, quorums, or replication lag.

## 55. Risk Coverage Summary Table

| Failure Point | What Can Happen | Required Proof / Safety Mechanism |
| --- | --- | --- |
| Before API auth | Reject | Zero side effects |
| Post-auth, pre-DB write | Timeout | Reuse same `operationId` |
| DB commit, ACK lost | Unknown outcome | Authoritative operation lookup |
| DB transaction conflict | One command rejected | CAS / business revalidation |
| Outbox publish succeeds, ACK lost | Duplicate event | `eventId` deduplication |
| Payment capture succeeds, ACK lost | Unknown provider outcome | Same `paymentIntentId` lookup |
| Payment DECLINED | Must not confirm | Verified final rejection |
| Hold expires while payment UNKNOWN | Race | Lease/fencing, compensation |
| Confirm attempted after seat changed owner | Conditional reject | Zero double-sales |
| Projection update fails | Stale UI | Replay, alert, source fallback |
| Stale event arrives post-cancellation | Resurrection risk | Generation/revision guard |
| Worker crashes before checkpoint | Redelivery | Idempotent apply |
| Single node down | Reduced capacity | Failover/quorum headroom |
| One AZ partitioned | Partial availability | Authority/consistency policy |
| Cross-tenant booking query | Data leak | Scoped authorization |
| Old snapshot restored | Stale/resurrected data | CDC/ledger/tombstone reconciliation |

## 56. An E2E Verification Must Be Observable

IDs that should propagate end to end:

```text
traceId
requestId
bookingOperationId
bookingId
seatKey
holderGeneration
paymentIntentId
providerChargeId
outboxEventId
aggregateRevision
projectionRevision
reconciliationCaseId
```

Not all IDs should be exposed publicly; some are strictly internal with access control.

Suggested trace hierarchy:

```text
Trace root: BookingRequest op-501
  Span: authenticate/authorize
  Span: seat-conditional-acquire
  Span: booking-source-transaction
  Span: outbox-publish e-501
  Span: payment-attempt PAY-501
  Span: provider-status-lookup PAY-501
  Span: booking-confirm-CAS
  Span: projection-apply rev7
  Span: status-api-read
```

Asynchronous spans can connect via **trace links/correlation IDs** rather than a strict parent-child tree, as workers might execute minutes or hours later.

Never log raw card tokens, secrets, or sensitive user PII.

## 57. Cross-Flow Business Metrics

```text
booking_commands_received_total
booking_commands_applied_total
booking_commands_rejected_total
booking_commands_unknown_total

seat_acquire_conflicts_total
seat_double_owner_violations_total
seat_hold_expired_total
seat_hold_renewal_failures_total

payment_requests_total
payment_captured_total
payment_declined_total
payment_unknown_total
payment_duplicate_suppressed_total
payment_provider_lookup_failures_total

outbox_pending_count
outbox_oldest_age_seconds
event_redeliveries_total
projector_lag_seconds
projection_revision_mismatches_total
projection_deleted_record_mismatches_total

booking_confirmation_latency_p95_p99
booking_time_to_final_state_seconds
unknown_outcome_age_seconds
manual_review_backlog
refund_pending_age_seconds
cross_tenant_access_denials_total
```

Metric names are illustrative, not built-in defaults provided by a NoSQL engine.

**Never attach raw `bookingId`, `paymentIntentId`, or `userId` as metric labels** due to cardinality and privacy exposure; use traces, structured logs, or ledgers to inspect specific operations.

## 58. Sample SLOs for an E2E Flow

| Category | Illustrative Target | How to Prove |
| --- | --- | --- |
| Safety | 0 double-confirmed seats in test scope | Histories + authoritative guard audit |
| Payment | 0 duplicate captures per intent | Provider sandbox / ledger receipts |
| Idempotency | 1 business effect despite 20 retries | Retry fault test |
| Latency | Command-accept p99 below project threshold | End-to-end histograms |
| Business completion | 99% bookings terminal within X seconds | Time-to-final-state distribution |
| Freshness | 99.9% projection updates within Y seconds | Source-to-view lag measurement |
| Availability | N-1 nodes uphold consistency contract | Controlled failover |
| Recovery | Outbox backlog drains after worker restart | Recovery drill |
| Security | 0 unauthorized booking disclosures in tests | Cross-tenant integration test |
| Observability | Every operation retains correlation trail | Trace/ledger audit |

`X`, `Y`, and p99 numbers are **product-defined parameters**. Never apply one universal threshold across all systems or providers.

## 59. Load Tests Must Use Realistic Contention Distributions

Hypothetical workload:

```text
100,000 seats across shows.
95% requests for available unrelated seats.
5% requests concentrate on one popular show.
During a burst, 1000 clients contend for 20 seats.
```

Measure:

- Per-seat contention and CAS conflict rate.
- Top show/tenant traffic skew.
- p95/p99 command latency.
- Payment worker queue age.
- Retry amplification.
- Database CPU, IOPS, locks, and transactions.
- Outbox publishing throughput.
- Projection lag under load.
- Provider API rate limits.
- Saga completion times and manual-review backlog.

A load test generating random seat IDs so no two clients ever contend **fails to stress the primary risk point of a ticketing architecture**.

## 60. Do Not Confuse API Throughput with Valid Bookings

Suppose metrics report:

```text
10,000 requests/s
99.9% HTTP 2xx
```

Yet many requests sit indefinitely at `202 PENDING`, projections fall behind, and the `PAYMENT_UNKNOWN` backlog climbs.

To measure real progress:

```text
Booking intents admitted/s
Seat holds committed/s
Bookings confirmed/s
Bookings terminal/s
Payment captures verified/s
Unknown cases reconciled/s
Refund backlog growth
```

A system serving high HTTP QPS while failing to drive workflows to terminal states **fails end-to-end liveness**.

## 61. Data Reconciliation Must Compare Each Store by Role

Post-test, inspect:

```text
Seat authority:
    owner, generation, revision, active status.

Booking authority:
    operationId, state, paymentIntentId, revision.

Payment provider:
    charge status, amount, currency, idempotency key.

Payment ledger:
    receipt/last verified status.

Outbox:
    event IDs, published checkpoint.

Read model:
    booking state, source revision, delete marker.
```

Checks include:

- Every confirmed booking maps to the rightful seat owner per policy.
- Every captured payment maps to a matching booking or reconciliation case.
- Zero duplicate charges per payment intent.
- Read model is missing no confirmed booking past the freshness deadline.
- Zero expired pending outbox events left behind post-commit.
- Refunds/compensations carry complete status and audit logs.
- Zero cross-tenant projection entries.

**Never compare just `COUNT(bookings)` to `COUNT(payments)`**: a booking may legitimately have declined retries, partial refunds, or multiple ledger records.

## 62. Post-Incident Audit After a Fault Window

Suppose the provider disconnects for 10 minutes:

```text
1000 bookings HELD/PAYMENT_UNKNOWN.
No confirmed booking without provider receipt.
Network recovers.
Reconciler resumes.
```

A meaningful audit report states:

- Out of 1,000 operations, how many remain UNKNOWN?
- How many succeeded capture yet lost seat ownership?
- How many refunds/compensations are required?
- What are p50/p95/p99 time-to-terminal metrics?
- Did retries exceed provider rate limits?
- Are any seats stuck held indefinitely?
- Was any user told a booking failed despite a captured charge?
- Are any projections still lagging?
- Was one tenant disproportionately impacted?

**"All services are green again" does not prove the business has fully recovered.**

## 63. Example Java Interfaces for Cross-Flow Verification

These interfaces express **contracts**, independent of any specific framework:

```java
public interface SeatAuthority {
    AcquireResult acquire(
        String tenantId,
        String showId,
        String seatId,
        String bookingId,
        String operationId);

    ConfirmResult confirmIfOwner(
        String tenantId,
        String showId,
        String seatId,
        String bookingId,
        long holderGeneration,
        String verifiedPaymentReceipt);

    ReleaseResult releaseIfOwner(
        String tenantId,
        String showId,
        String seatId,
        String bookingId,
        long holderGeneration);
}

public interface PaymentProvider {
    PaymentResult capture(
        String paymentIntentId,
        long amountMinor,
        String currency);

    PaymentStatus queryByIntentId(String paymentIntentId);
}

public interface BookingAuthority {
    BookingStatus findByOperationId(
        String tenantId, String operationId);
}

public interface TicketReadModel {
    TicketView find(
        String tenantId, String userId, String bookingId);
}
```

An E2E test must execute against **real adapters** or environments sharing identical semantics. Clean interface names do not prove `acquire()` is atomic; the adapter must use proper conditional writes/transactions.

## 64. Java: Orchestrator Must Not Mint a New Payment Intent on Timeout

Pseudocode:

```java
public PaymentWorkflowResult process(
        Booking booking,
        PaymentProvider provider,
        BookingAuthority bookings,
        SeatAuthority seats) {

    String intentId = booking.paymentIntentId();

    PaymentResult attempt =
        provider.capture(intentId, booking.amountMinor(),
                         booking.currency());

    if (attempt.isVerifiedCaptured()) {
        return confirmWithSeatGuard(
            booking, attempt.receipt(), bookings, seats
        );
    }

    if (attempt.isVerifiedDeclined()) {
        return releaseAndReject(booking, seats);
    }

    // Timeout/network error is not DECLINED.
    // Do not mint a new intentId.
    scheduleReconciliation(booking.id(), intentId);

    return PaymentWorkflowResult.unknown(intentId);
}
```

This snippet omits helper definitions and full race handling. It illustrates one vital rule: **a dropped response never authorizes retrying with a brand-new intent**.

In production, `capture` may throw exceptions; the worker must record a durable reconciliation task, maintain leases/fencing, and never confirm a booking missing a receipt.

## 65. Java: Concurrency Testing with a Barrier

Conceptual Java 17+ pattern using `ExecutorService` and `CountDownLatch`:

```java
int workers = 100;
ExecutorService executor =
    Executors.newFixedThreadPool(workers);

CountDownLatch ready = new CountDownLatch(workers);
CountDownLatch start = new CountDownLatch(1);

List<Future<BookingAttempt>> futures =
    new ArrayList<>();

for (int i = 0; i < workers; i++) {
    final int index = i;
    futures.add(executor.submit(() -> {
        ready.countDown();
        start.await();

        return bookingClient.reserve(
            "T-TEST-401",
            "SHOW-TEST-42",
            "A-12",
            "test-op-" + index
        );
    }));
}

ready.await();
start.countDown();

for (Future<BookingAttempt> future : futures) {
    BookingAttempt result = future.get();
    recordHistory(result);
}

executor.shutdown();

// After reconciling in-flight operations:
// assert authoritative unique-owner invariant.
// Do not only assert HTTP success counts.
```

This is a **code skeleton**, omitting imports, `bookingClient`, `BookingAttempt`, and `recordHistory`. Real environments should add timeouts on `Future.get()` so tests never hang. What matters is **contending on the exact same key** via a synchronized start barrier and asserting authority/histories.

## 66. Test Harnesses Should Control Time and Faults

A test harness can inject:

```text
Clock:
    simulated hold expiry / clock skew

Network:
    delay/drop response after commit
    disconnect provider
    asymmetric partition between zones

Process:
    restart outbox publisher
    kill projector after target commit
    pause worker past lease expiry

Database:
    inject transient transaction conflicts
    simulate leader election
    throttle target writes

Messages:
    duplicate event
    reorder event
    delay event
    drop event within test harness

Read:
    lagging replica
    projection not updated
    cache invalidation failure
```

Pinpoint **exact fault-injection moments**. "Kill services randomly" helps chaos testing yet does not replace deterministic race tests proving specific failure windows.

## 67. Testing Deleted Records and Stale Replays

Example:

```text
Booking BK-501 confirmed rev7.
Booking cancellation committed rev8.
Read model removes ticket.
A delayed BookingConfirmed rev7 arrives.
```

Expectations:

- The projection does not resurrect the ticket.
- Cancellation/refund state is preserved.
- Tombstones or generation/revision markers block stale events.
- Restoring from older backups must replay deletion/cancellation events.
- Cached/search records are purged per retention policy.
- If a user requests PII deletion, copies are handled per policy.

This is one of the easiest regressions to miss when E2E tests only cover "create then read".

## 68. Testing Read-Your-Writes Must Respect Real Ordering

History:

```text
Client A:
    POST booking -> confirmed response at T1.

Client A:
    GET booking detail starts at T2 > T1.
```

If an API **promises read-your-writes / strong detail reads**, `GET` must never return stale state violating that contract.

If `GET /me/tickets` is explicitly eventual, it may briefly omit the ticket yet must converge inside the freshness SLO; the UI should rely on receipts or show syncing state.

Never compare two APIs with **different consistency contracts** and call one broken merely because they differ at a single instant.

## 69. Routing and Shard Placement Must Be Tested

If seat authority shards by `(showId, seatId)`:

```text
SHOW-42/A-12 -> partition P7
```

both clients must hit the exact same authoritative guard regardless of which router/node accepts each request.

Scenarios:

- Router caches a stale shard map.
- A key range is migrating ownership.
- Leader changes mid conditional reserve.
- A shard experiences a flash-sale hotspot.
- Retries route to a new node after timing out on the old one.
- Two regions receive commands simultaneously.

Tests must prove **no two owners ever hold conflicting commit authority**, and retries carry identical operation identity across route changes.

## 70. When Are Mocks Permissible in an E2E Test?

Use mocks to:

- Produce deterministic business responses.
- Simulate provider sandbox scenarios that the real sandbox lacks.
- Emit duplicate or out-of-order events in consumer tests.
- Exercise business state transition logic.

Mocks are insufficient when they hide core risks:

- A fake DB lacking real transaction or conditional-write semantics.
- A fake queue assuming exactly-once when production is at-least-once.
- A fake provider always returning clean failures while production timeouts leave unknown outcomes.
- An in-memory lock masking races across multiple API pods.
- A single-node setup lacking failovers or quorums.

A good suite **uses mocks intentionally** while still running real-adapter, production-like topology tests for critical guarantees.

## 71. Architecture Verification Report Template

```markdown
# E2E Architecture Verification — Ticket Booking

## Scope and assumptions
- Tenant/show/seat:
- Data stores and versions:
- Replication/consistency configuration:
- Payment provider sandbox and guarantees:
- Read model freshness contract:

## Invariants
- Unique confirmed seat:
- One charge per payment intent:
- Idempotency and commit evidence:
- Cross-tenant authorization:
- Delete/cancellation and retention:

## Test execution
- Start/end time:
- Environment/topology:
- Dataset and workload:
- Fault scenarios and injection points:
- Request/operation IDs and trace links:

## Results
- Happy path:
- Concurrent contention:
- Lost ACK after commit:
- Provider unknown outcome:
- Worker crash and event redelivery:
- Out-of-order/delete replay:
- Leader failover/network partition:
- Projection freshness:
- Security:
- p95/p99 and capacity:

## Evidence
- Seat authority state and revisions:
- Booking/operation receipts:
- Provider capture IDs:
- Outbox/consumer checkpoints:
- Projection versions:
- Reconciliation and refund cases:

## Decision
- PASS / FAIL / INCONCLUSIVE:
- Unverified assumptions:
- Known residual risks:
- Owner and remediation:
```

A report filled with **concrete evidence and clear boundaries** beats "100% E2E pass" without knowing whether dropped ACKs or failovers were even tested.

## 72. Classifying PASS, FAIL, INCONCLUSIVE

**PASS within verified scope** when:

- Zero invariant violations occur across tested histories.
- End-to-end business states are accurate.
- Unknown commits reconcile against the authoritative source.
- Zero duplicate payments.
- Read models stay accurate and converge within SLO.
- Security/tenant isolation passes.
- Latency/capacity targets hold.
- Recovery works cleanly after injected faults.

**FAIL** when:

- Two clients receive confirmed for the same seat.
- One intent is captured twice.
- A booking is confirmed without a valid receipt.
- Timeouts are coerced into definite rejections, causing duplicates.
- Projections expose deleted data as valid past deadlines.
- Another tenant reads booking/payment PII.
- Reconciliation backlogs stop draining.
- p99 or freshness breaches mandatory SLOs.

**INCONCLUSIVE** when:

- Tests only used a mock DB without real atomicity checks.
- Operation histories or provider receipts were not captured.
- Post-commit/pre-ACK drops were never injected.
- Concurrency was never exercised.
- Only final state was checked, ignoring per-request responses returned earlier.
- Load did not resemble production skew.
- Read-path consistency contracts were unspecified.
- Data to reconcile source vs. projection was missing.

Never stamp an evidence-starved report as PASS simply because CI turned green.

## 73. Frequent Pitfalls in E2E Verification

**"API returned 200, so everything worked."** HTTP responses prove nothing about payment receipts, read projections, security, or recovery.

**"Both unit tests pass, so integration must work."** Races and partial failures emerge right at boundaries.

**"One booking per seat at test end is good enough."** It could have confirmed two buyers earlier and quietly cleaned up one.

**"Record missing from read model means source never committed."** Projections can lag eventually.

**"Timeout means failed."** Source or provider may have committed right before the ACK dropped.

**"Retry using a new payment intent."** Causes duplicate charges.

**"Wrapping in a DB transaction covers the payment provider too."** External APIs sit outside that transaction.

**"An in-RAM lock stops two instances double-booking."** In-memory locks never guard other nodes.

**"TTL expiration safely frees the seat."** Timers do not resolve unknown payments or fenced stale workers.

**"The event bus may duplicate, but code only inserts so it's fine."** Duplicates inflate counts, emails, and side effects.

**"Outbox publishes once and we're done."** Publishers can crash after broker ACK; consumers still need idempotency.

**"Boost consistency with extra retries."** Retries cannot restore lost quorums and can trigger retry storms.

**"Load test purely random keys."** Fails to model single-seat contention or hot shows.

**"The UI ticket screen is the database oracle."** UIs cache or render optimistic state.

**"Sandbox declined cleanly, so production won't hit unknown outcomes."** Networks can always drop responses after side effects.

**"Zero errors in one run proves every concurrent history is safe."** Test coverage is bounded; code/protocol review and complementary verification are needed.

## 74. Practice 1: Map the Flow and Circle Commit Boundaries

Given:

```text
Booking API
MongoDB
Outbox publisher
Kafka
Payment gateway
Search index
```

Tasks:

1. Draw both command and query paths.
2. Mark where authoritative state resides.
3. Mark transaction boundaries.
4. Highlight where atomic commits with MongoDB are impossible.
5. Identify 5 places a post-commit response can drop.
6. Propose `operationId`/`eventId` for each point.
7. Write a recovery path for provider-unknown outcomes.

A strong answer distinguishes **source write commit** from **provider capture** and **projection freshness**.

## 75. Practice 2: Contending for One Seat

Two clients:

```text
A reserve A-12 at revision 10.
B reserve A-12 at revision 10.
```

Questions:

- Why is read-then-insert unsafe?
- How do you enforce conditional CAS / unique guards?
- If A commits yet loses the ACK, what must A do?
- If B times out, can you conclude B lost?
- If the coordinator fails over mid-writes, which oracle must be inspected?
- How must tests log response histories?

Goal: a single authority guarding seat identity and handling unknown outcomes.

## 76. Practice 3: Payment Succeeded, Booking Failed

Scenario:

```text
Booking A holds seat generation 9.
Provider CAPTURED.
Holder generation became 10 for B.
Confirm A condition fails.
```

Questions:

1. May you force-confirm A?
2. May you pretend A's payment failed?
3. What state and reconciliation case are required?
4. What compensation is appropriate?
5. How do you ensure refunds never run twice on worker retries?
6. What should customers A and B each see?

Goal: protect uniqueness, maintain auditability, and isolate refunds as an independent workflow.

## 77. Practice 4: Outbox and Projector

Scenario:

```text
e7: BookingConfirmed BK-501
e7: duplicated
e8: BookingCancelled BK-501
e7: arrives again
```

Design:

- Idempotent application.
- Revision/generation guard.
- Tombstone retention.
- Notification deduplication.
- Source vs. read-model status querying.
- Rebuild strategy from snapshot + events.
- A test proving cancelled tickets never resurrect.

## 78. Practice 5: Gherkin Acceptance Tests

```gherkin
Feature: A seat is confirmed at most once

  Scenario: Two guests contend for the same seat
    Given seat "A-12" of event "SHOW-42" is available
    And two valid users belong to tenant "T1"
    When both request to hold the seat simultaneously with different operationIds
    Then at most one booking holds valid seat ownership
    And at most one booking is confirmed
    And any captured payment unable to confirm enters reconciliation
```

Add scenarios for:

- Database commits then response drops.
- Provider captures then response drops.
- Event delivered twice.
- Projector reorders cancellation and confirmation.
- User from another tenant queries booking.
- Worker dies mid-lease.
- Read model exceeds freshness SLO.

Every scenario needs **observable verification evidence**, not mocked return values.

## 79. Practice 6: Design a Trace Dashboard for One Flow

A trace carries:

```text
bookingOperationId=op-501
bookingId=BK-501
paymentIntentId=PAY-501
outboxEventId=e7
sourceRevision=7
```

Tasks:

1. List spans across API, DB, broker, provider, and read side.
2. Propose metrics measuring time-to-confirmation.
3. Distinguish provider timeouts from database timeouts.
4. Measure projection lag relative to source revision/commit.
5. Keep raw IDs out of metric labels.
6. Write a log query spotting cases where payment is `CAPTURED` yet booking is not `CONFIRMED`.

## 80. Acceptance Criteria for Architecture Verification

| Code | Criterion | Proof Method |
| --- | --- | --- |
| AC-01 | One seat never has two confirmed owners | Concurrent histories + source guard audit |
| AC-02 | Seat holds are atomic/conditional | Real NoSQL repository test |
| AC-03 | Same booking `operationId` creates no second intent | Lost-response / retry test |
| AC-04 | Same ID / different payload is blocked | Fingerprint conflict test |
| AC-05 | Source commit creates durable outbox intent | Crash-after-commit test |
| AC-06 | Publisher redelivery causes no duplicate effects | Broker duplicate test |
| AC-07 | Repeated capture attempts for one intent never double-charge | Provider sandbox receipt audit |
| AC-08 | Payment timeouts are never treated as declines | Unknown-outcome test |
| AC-09 | Booking confirms only with verified receipt | State transition test |
| AC-10 | Stale holder/generation cannot mis-confirm or mis-release | Expiry/fencing race test |
| AC-11 | Late capture post seat-loss enters compensation | Delayed provider response test |
| AC-12 | Compensation is idempotent and audited | Duplicate refund test |
| AC-13 | Duplicate projector delivery never doubles tickets/counters | Redelivery test |
| AC-14 | Out-of-order events never regress state | Revision test |
| AC-15 | Deletes/cancellations never resurrect | Tombstone and replay test |
| AC-16 | My Tickets converges within freshness SLO | End-to-end watermark measurement |
| AC-17 | Status API never treats stale projection as authority | Immediate post-write test |
| AC-18 | APIs enforce proper tenant and user authorization | Cross-tenant authorization test |
| AC-19 | Node failover creates no split-brain bookings | Leader/route fault test |
| AC-20 | Retry budgets protect systems during provider outages | Load + network fault test |
| AC-21 | UNKNOWN operations reconcile or escalate | Recovery scanner test |
| AC-22 | Read model can be rebuilt from source/replay | Snapshot+CDC rebuild test |
| AC-23 | Business completion p99 meets target | Mixed load benchmark |
| AC-24 | Distributed traces span all boundaries | Correlation/audit drill |
| AC-25 | Zero data leaks across read/cache/search | Security/privacy tests |
| AC-26 | Verification report states scope and residual risks | Review report |

Exact timeouts, retry counts, and performance thresholds must stem from business SLOs, data shapes, and real engine/provider limits.

## 81. Phased Architecture Verification Runbook

### Phase A — Choose the Flow and Lock Contracts

1. Select **one high-value, high-risk business flow**, such as seat reservation with payment.
2. List actors, request IDs, entities, and data sources.
3. Document business invariants alongside terminal and intermediate states.
4. Lock consistency, durability, expiry, and freshness contracts.
5. Define external provider behaviors and refund policies.

### Phase B — Map Boundaries

6. Diagram API → command → write source → outbox → worker → provider → read model → UI.
7. Mark every atomic/transaction boundary.
8. Identify boundaries incapable of shared atomic commits.
9. Choose `operationId`/`eventId`, versions/generations, and fencing semantics.
10. Assign sources of truth, status lookup paths, and reconciliation loops.

### Phase C — Establish Proof Mechanisms

11. Build the step → evidence source → failure recovery table.
12. Wire oracles directly to authorities and providers, not just UI caches.
13. Prepare isolated test tenants and resettable datasets.
14. Configure traces, metrics, log correlation, and audit trails.
15. Build harnesses injecting faults at deterministic moments.

### Phase D — Execute Flows

16. Execute happy paths and business rejections.
17. Execute single-key concurrency contention.
18. Execute post-commit lost ACKs.
19. Execute payment captures with dropped responses.
20. Execute worker crashes and duplicate/out-of-order events.
21. Execute expiry / late provider captures and compensation.
22. Execute failovers, partial network faults, and stale routers.
23. Execute cross-tenant authorization and privacy/deletion flows.
24. Execute skewed load tests with hot keys and bursts.

### Phase E — Reconcile and Decide

25. Cross-check seat authority, booking states, provider receipts, and event logs.
26. Verify projection revisions and freshness watermarks.
27. Confirm zero duplicate business effects.
28. Separate safety PASS from latency/freshness FAIL.
29. Account explicitly for any remaining UNKNOWN cases.
30. Issue an evidenced PASS / FAIL / INCONCLUSIVE report.
31. Remediate residual risks prior to wider rollout.
32. Monitor canaries and expand acceptance tests as workloads evolve.

## Conclusion

**Verifying an architecture through an end-to-end business flow** turns NoSQL design choices into observable, testable commitments. In a ticket booking flow with payments, that spans **authentication, atomic seat-hold guards, booking authority, idempotency, outboxes, payment providers, sagas/reconciliation, read projections, and customer-facing states**. No isolated unit test, sequence diagram, or HTTP 200 response suffices to prove the whole flow works.

What must be proven are **business invariants**: never double-selling a seat, never double-charging an intent, never confirming without proof, never coercing unknown states into false failures, never resurrecting cancelled records from stale events, and never leaking cross-tenant data. Alongside safety stand **liveness and freshness**: once faults clear, workers replay cleanly, payments reconcile, read models catch up, and users see trustworthy outcomes.

A rigorous verification process begins with **clear contracts**, maps **commit/authority boundaries**, defines **proof per step**, and tests **happy paths, concurrent contention, post-commit response drops, node/network faults, duplicate/out-of-order events, deletions, and skewed loads**. Output must include traces, source/provider receipts, operation histories, metrics, and key-by-key reconciliation. The goal is never claiming an architecture "never fails"—it is proving that **when infrastructure fails, data stays accurate, uncertainty is reported honestly, and the workflow has a reliable path to recover**.
