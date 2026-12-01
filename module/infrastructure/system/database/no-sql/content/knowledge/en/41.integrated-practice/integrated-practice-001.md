# Describing a Business Domain and Building a Query Catalog with Invariants

When building a system with a **NoSQL database**, design flaws often appear before the very first query is written: the engineering team picks collections, tables, or partition keys without agreeing on what users need to do, how data will be read, and which business rules must never be violated.

With relational databases, normalizing a schema first and writing queries later is a familiar workflow. In many NoSQL systems—especially key-value and wide-column stores—the **access patterns** themselves determine how keys, indexes, partitions, and replicated data must be chosen. Therefore, a comprehensive integrated practice should begin with three verifiable deliverables:

1. **Business domain description:** actors, goals, success flows, failure flows, boundaries, and assumptions.
2. **Query/operation catalog:** each read or write operation with its inputs, filters, sorting, result size, frequency, and consistency expectations.
3. **Business invariants:** assertions that must always hold true after every committed state transition, even under concurrent requests, timeouts, or retries.

This lesson works end-to-end through an example of **workshop seat reservation with limited capacity**. The example is small enough to grasp while still containing real-world NoSQL challenges: list queries, unique keys, conditional updates, a single request modifying multiple records, temporary holds, expiration, retries, and reporting.

## 1. First step: writing a testable business description

### 1.1. Context and goals

A workshop hosting platform lets users browse upcoming sessions with open seats, place a temporary hold on 1 to 4 seats, and confirm their registration within a time window. Users may cancel. If a hold expires before confirmation, the system releases the seats so others can book them.

The platform has four participant groups:

| Actor | Goal | Corresponding permissions |
|---|---|---|
| Guest | Search workshops and view current open seat counts | Read-only access to public information |
| Registrant | Hold, confirm, cancel, and view their own reservation history | Operate only on reservations belonging to themselves |
| Organizer | Create workshop schedules, view reservation lists and summary reports | Manage workshop sessions for authorized organizations |
| System process | Release expired holds, emit events to downstream systems | Run in the background within configured scope and permissions |

**Scope of this practice:** one *reservation* belongs to **one workshop session**; `quantity` is a positive integer number of seats, up to 4. Payments, vouchers, specific seat selection, tiered seating, and refunds are out of scope. If those capabilities are added later, both the operation catalog and the invariants must be revisited.

Initial business rules:

- A session has a fixed `capacity` once registration opens.
- Each hold is assigned a `reservationId` and an `expiresAt` timestamp.
- A hold succeeds only when enough seats remain available.
- Confirmation is allowed only while the hold is still valid.
- Cancelling a hold or a confirmed registration returns the exact number of seats taken.
- A retried request carrying the same `idempotencyKey` must not affect seat counts a second time.
- Public listings may display slightly stale seat counts; **decisions to accept a hold must always rely on an atomic check at write time**.

These are design assumptions for this exercise, not default requirements for every ticketing or scheduling system.

### 1.2. Writing user stories and acceptance criteria

Example user story:

> As a registrant, I want to hold two seats for a workshop so I have time to confirm, and I do not want seats deducted twice if the network causes the app to retry the request.

Acceptance criteria:

1. A hold succeeds and returns a reservation ID and expiration time only when the session has at least two available seats.
2. If only one seat remains, a request to hold two seats is rejected; all counters and reservations remain accurate.
3. Two requests competing for the last remaining seats must never cause total held and confirmed seats to exceed capacity.
4. Retrying the same request with the same idempotency key must return the existing result or a retrievable status without allocating additional seats.
5. After expiration, a hold can no longer be confirmed; a background process eventually releases the seats.

Writing acceptance criteria upfront helps avoid vague statements like “supports concurrency,” “good data consistency,” or “ensures no data loss” that cannot be proven.

### 1.3. Describing success and alternative flows

```mermaid
flowchart TD
    A["Browse workshops"] --> B["View details and indicative seat count"]
    B --> C["Submit request to hold N seats"]
    C --> D{"Enough seats at update time?"}
    D -->|No| X["Return sold out or ask to select fewer seats"]
    D -->|Yes| E["Record hold, decrease available, increase held"]
    E --> F{"Confirmed before expiresAt?"}
    F -->|Yes| G["Transition HELD → CONFIRMED"]
    F -->|No| H["Transition HELD → EXPIRED"]
    G --> I{"User cancels?"}
    I -->|Yes| J["Transition CONFIRMED → CANCELLED"]
    I -->|No| K["Keep confirmed registration"]
    H --> L["Return seats to available"]
    J --> L
```

A happy path alone is insufficient: you must also describe concurrent holds by two users, users closing the browser, late-running release workers, connection drops after commit, and cancellation racing with confirmation.

## 2. Translating prose into domain language

### 2.1. Identifying entities and attributes

**WorkshopSession** represents a specific scheduled session; multiple sessions with the same title can take place at different times.

| Attribute | Meaning |
|---|---|
| `sessionId` | Stable key for a session |
| `organizerId` | Organizing entity |
| `title`, `category`, `startsAt` | Display and search information |
| `capacity` | Total seats the session can accept |
| `available` | Unallocated seats |
| `held` | Seats currently held temporarily |
| `confirmed` | Seats successfully registered |
| `status` | `DRAFT`, `OPEN`, `CLOSED`, or `FINISHED` |
| `version` | Version number for conditional updates if needed |

**Reservation** represents a hold request and its confirmation/cancellation lifecycle:

| Attribute | Meaning |
|---|---|
| `reservationId` | Reservation key |
| `sessionId`, `userId` | Target session and booking subject |
| `quantity` | Number of seats, from 1 to 4 |
| `state` | `HELD`, `CONFIRMED`, `CANCELLED`, `EXPIRED` |
| `createdAt` | Creation timestamp |
| `expiresAt` | Deadline for confirming the hold |
| `confirmedAt`, `cancelledAt` | State transition timestamps |
| `idempotencyKey` | Retry protection key for a business request |
| `requestFingerprint` | Hash of normalized request payload to detect key reuse with mismatched payload |

A session can have many reservations. When a user cancels and rebooks, that can be a **new reservation** with a new key; there is no need to resurrect a cancelled record.

### 2.2. Sample data in document form

```json
{
  "_id": "session-ws-101",
  "organizerId": "org-42",
  "title": "Java Programming Workshop",
  "category": "software",
  "startsAt": "2026-12-05T02:00:00Z",
  "status": "OPEN",
  "capacity": 12,
  "available": 12,
  "held": 0,
  "confirmed": 0,
  "version": 1
}
```

```json
{
  "_id": "res-1001",
  "sessionId": "session-ws-101",
  "userId": "user-07",
  "quantity": 2,
  "state": "HELD",
  "createdAt": "2026-12-01T03:00:00Z",
  "expiresAt": "2026-12-01T03:10:00Z",
  "idempotencyKey": "hold-request-001",
  "requestFingerprint": "hash-of-normalized-request"
}
```

The timestamps above use UTC and JSON strings for readability. In a real application, use the native date/time type supported by your driver and database, standardize representation on write and comparison, and never compare timestamps from two machines using different conventions.

### 2.3. Distinguishing source-of-truth data from derived data

`available`, `held`, and `confirmed` are **counters stored on the session** to quickly decide whether enough seats remain. At the same time, reservation states serve as the source records to reconcile held and confirmed quantities.

This design is intentionally **denormalized** so reading seat counts does not require scanning every reservation. In exchange, every state transition must update both the reservation and the counters under the same correctness mechanism. If the datastore does not support atomic updates across both objects as designed, you must change either the data model or the coordination workflow.

## 3. Drawing the state machine before writing queries

A state machine helps catch disallowed transitions such as confirming a cancelled hold or returning seats twice.

```mermaid
stateDiagram-v2
    [*] --> HELD: Hold succeeded
    HELD --> CONFIRMED: Confirmed before expiry
    HELD --> CANCELLED: Hold cancelled
    HELD --> EXPIRED: Expiration processed
    CONFIRMED --> CANCELLED: Registration cancelled
    CANCELLED --> [*]
    EXPIRED --> [*]
```

The two terminal states `CANCELLED` and `EXPIRED` are retained as history. The system does not immediately delete an expired reservation just to “save space,” because deletion does not guarantee the seats were returned and can erase evidence needed when handling retried requests.

| Current state | Command | Condition | New state | Seat adjustment |
|---|---|---|---|---|
| No reservation | Hold | Session `OPEN`, enough seats, new request key | `HELD` | `available -= q`, `held += q` |
| `HELD` | Confirm | `now < expiresAt` and valid authorization | `CONFIRMED` | `held -= q`, `confirmed += q` |
| `HELD` | Cancel | Authorized canceller | `CANCELLED` | `held -= q`, `available += q` |
| `HELD` | Expire | `now >= expiresAt` | `EXPIRED` | `held -= q`, `available += q` |
| `CONFIRMED` | Cancel | Policy permits cancellation | `CANCELLED` | `confirmed -= q`, `available += q` |
| `EXPIRED` | Confirm | Any | Unchanged | Unchanged |
| `CANCELLED` | Duplicate cancel | Any | Unchanged | Unchanged |

In this example, `q = reservation.quantity`, and all changes in a row must execute as **one logical state transition**. Updating the counters and updating the reservation must never be treated as two independent successes.

## 4. Building the query catalog by use case

With NoSQL, start from **who needs what data**, by **which conditions**, in **what order**, **how many items at most**, and **how many times per second**. Only then should you decide keys and indexes.

A query catalog table uses these columns:

- **ID:** stable reference linking to APIs, indexes, tests, and invariants.
- **Goal:** the business question the query answers.
- **Input/Filter:** lookup keys and predicates.
- **Sort/Page:** how results are ordered and bounded.
- **Output:** fields returned and whether sensitive data is included.
- **Cardinality/Load:** expected size and request rate.
- **Consistency:** data freshness, atomicity, or transactional rules.
- **Invariants:** rules that must be protected and verified.

### 4.1. Read operation catalog

| ID | Caller / goal | Filter and sort | Returned data | Expectations |
|---|---|---|---|---|
| **Q01** | Guest views a session | `sessionId = ?` | Title, time, status, indicative seat count | Key lookup; displayed seat count may lag per contract |
| **Q02** | Guest browses upcoming workshops | `category = ?`, `status = OPEN`, `startsAt >= now`, sort ascending by time | Summary list, cursor | Paginated; avoid full scans |
| **Q03** | Guest searches by organizer | `organizerId = ?`, `startsAt` in range | Sessions belonging to the organizer | Query by organizer and time |
| **Q04** | User views a reservation | `reservationId = ?` + `userId` authorization check | State, `expiresAt`, `quantity` | Never return another user's reservation |
| **Q05** | User views booking history | `userId = ?`, sort `createdAt` desc, cursor | User's reservations | Stable pagination without scanning all data |
| **Q06** | Organizer views session roster | `sessionId = ?`, filter by state, paginated | Permitted reservation list | Only the organizer owning the session |
| **Q07** | Organizer views seat totals | `sessionId = ?` | `available`, `held`, `confirmed`, `capacity` | Read from accurately updated session record |
| **Q08** | Admin views daily reports | `organizerId` and time range | Hold, confirm, cancel counts per session | May be an asynchronous read model/report |

For Q02, `startsAt >= now` changes continuously. Do not store `now` as part of a physical storage key; the query takes the current timestamp as a parameter and uses an appropriate index or range access path. For Q04, looking up by `reservationId` is fast but **insufficient for security**: you must verify that the reservation belongs to the authenticated user or an authorized session manager.

### 4.2. Write command and background job catalog

| ID | Command / purpose | Read/preconditions at write time | Changes | Success criteria |
|---|---|---|---|---|
| **C01** | Create session | New `sessionId`, valid organizer | Create session, initialize counters from capacity | No duplicate ID created |
| **C02** | Hold `q` seats | Session `OPEN`, `available >= q`, valid idempotency | Create `HELD` reservation and update counters | Both changes succeed together |
| **C03** | Confirm hold | Reservation `HELD`, not expired, authorized user | `HELD → CONFIRMED`, move `held → confirmed` | Confirmed at most once |
| **C04** | Cancel reservation | `HELD` or `CONFIRMED`, cancellable | Transition to `CANCELLED`, return exact seats | Repeated cancel never restores seats twice |
| **C05** | Expire hold | `HELD` and `expiresAt <= now` | `HELD → EXPIRED`, return seats | Cannot race-win against C03/C04 on the same hold |
| **C06** | Reschedule session | Organizer permission, policy permits change | Update schedule attributes and version | Does not invalidate reservations without a defined workflow |
| **C07** | Emit state-change event | Committed state transition exists | Store or publish event for downstream | Safe retries, reconcilable |

IDs `Qxx` denote queries/reads, and `Cxx` denote commands/write operations. In NoSQL architecture documentation, a “query catalog” typically covers both read and write access patterns; naming them separately clarifies which commands require atomic conditions.

### 4.3. Adding expected load and result bounds

Suppose the test system has:

| Access pattern | Assumed load | Result size | Illustrative target |
|---|---|---|---|
| Q01 view session | 300 req/s | 1 document | p95 under 100 ms in the chosen test environment |
| Q02 browse list | 80 req/s | Up to 20 items/page | p95 under 200 ms |
| Q05 personal history | 40 req/s | Up to 30 items/page | Cursor-based, never load entire history |
| C02 place hold | 40 req/s, with bursts/hot sessions | 1 session + 1 reservation | Zero oversell, respond within business deadline |
| C03 confirm | 20 req/s | 1 reservation + 1 session | Never confirm past expiration |
| C05 expire holds | Periodic batch | A batch of expired holds per scan | Bounded batch size and safe to rerun |

These are **exercise assumptions**, not benchmarks or universal SLOs for every system. In production, you must measure or estimate from user traffic, sales campaigns, and growth projections. C02 can concentrate heavily on one hot session even if the aggregate 40 req/s looks modest.

## 5. Expressing invariants as testable assertions

An **invariant** is a condition that the durable state of the system must satisfy after every committed operation. Unlike a UI requirement, an invariant can be verified with a query or proven mathematically.

For a session `s`:

- \(C_s\): total capacity (`capacity`).
- \(A_s\): available seats (`available`).
- \(H_s\): currently held seats (`held`).
- \(F_s\): confirmed seats (`confirmed`).

### 5.1. I01 — Seat conservation

\[
\boxed{C_s=A_s+H_s+F_s}
\]

All quantities are non-negative integers:

\[
C_s\ge 0,\quad A_s\ge 0,\quad H_s\ge 0,\quad F_s\ge 0
\]

If `capacity = 12`, `available = 4`, `held = 3`, `confirmed = 5`, the invariant holds. However, `available = 4`, `held = 4`, `confirmed = 5` sums to 13—meaning corruption has occurred even though each individual counter is non-negative.

I01 must hold after **every committed state transition**. Values served via caches or asynchronous reports may lag, but the authoritative record must preserve this equation.

### 5.2. I02 — Counters match actual reservations

For the set of reservations belonging to session \(s\):

\[
H_s=\sum_{\substack{r.sessionId=s\\r.state=HELD}}r.quantity
\]

\[
F_s=\sum_{\substack{r.sessionId=s\\r.state=CONFIRMED}}r.quantity
\]

If an expired hold **has not yet been transitioned to `EXPIRED` by the worker**, it remains in `HELD` state and is still counted in `held`; it must not be excluded from the sum merely because time has passed. It is **no longer eligible for confirmation**, but seats are released only when the state transition and counter update commit together.

I02 requires every workflow that modifies reservations and counters to stay consistent. Periodic reconciliation checks can detect drift, but reconciliation does not replace updating data correctly at transaction time.

### 5.3. I03 — Never hold beyond available capacity

For command C02 requesting \(q\) seats:

\[
1\le q\le 4,\quad A_s^{before}\ge q
\]

If the command succeeds:

\[
A_s^{after}=A_s^{before}-q,\qquad
H_s^{after}=H_s^{before}+q
\]

If the precondition is not met, no changes may be committed. Checking `available` with a read followed by an unconditional write introduces a race condition: two clients that both observe one remaining seat could both commit a hold.

### 5.4. I04 — One business effect per request

An `idempotencyKey` scoped to the user/organization and action type must map to the same normalized request and **the same durable outcome**. Reusing a key while changing `sessionId` or `quantity` is a conflict.

Store the key alongside the payload fingerprint and enforce a unique constraint or conditional create within the proper scope. Do not rely on “read-not-found then insert,” because two concurrent clients can both observe that the key does not yet exist.

The retention period for idempotency records must cover the promised retry window. Evicting them too early lets a retried old request produce a duplicate business effect.

### 5.5. I05 — Valid and single-shot state transitions

Only transitions defined in the state machine in Section 3 are allowed. If two operations attempt to move `HELD` to another state concurrently, at most one may succeed from **the same initial state**.

For example, confirm and expire arriving simultaneously: you cannot both transition `HELD → CONFIRMED` and `HELD → EXPIRED` and let both adjust counters. Use a conditional update on `state = HELD` combined with time bounds, or an equivalent transaction/concurrency mechanism.

### 5.6. I06 — Clear expiration semantics

- C03 succeeds only when `state = HELD` and `now < expiresAt`.
- C05 succeeds only when `state = HELD` and `now >= expiresAt`.
- `now` must be evaluated under a consistent time convention accounting for clock skew; applications can use a trusted backend clock and an agreed deadline policy.

A delayed worker may allow a hold to stay in `HELD` longer, but it must never allow that hold to be confirmed past its deadline. Relying on “TTL deletes the record on expiration” does not automatically decrement `held` or increment `available`.

### 5.7. I07 — Cancellation never refunds seats twice

If a `HELD` reservation with `quantity=q` is cancelled, only one transition may increase `available` by \(q\). Duplicate cancellation requests must return an idempotent result or the already-cancelled status without adding seats again.

When cancelling `CONFIRMED`, decrement `confirmed` and increment `available` according to policy; do not decrement `held`, which already dropped to 0 at confirmation. These are two distinct logic branches—do not implement a state-blind “refund seats” operation.

### 5.8. I08 — Ownership and data boundaries

A `userId` may read, confirm, or cancel only their own reservations; an organizer may view only data belonging to sessions they manage. Possessing a `reservationId` does not grant permission to operate on it.

In multi-tenant environments, every key-based query must combine tenant/ownership checks or equivalent access controls. Never trust a `userId` field in the request body as proof of identity; derive identity from verified authentication.

### 5.9. I09 — Confirmed data is recoverable

A reservation returned as `CONFIRMED` is considered successful under the configured durability and consistency guarantees. If a client times out around commit time, the outcome is ambiguous; look up by idempotency key or reservation ID before retrying.

A lost response **does not prove the write failed**. When retrying, reuse the same identifier and payload—never generate a new reservation just because the earlier response went missing.

### 5.10. I10 — Side-effect events never corrupt source data

If the system emits `ReservationConfirmed` to email or analytics pipelines, a retried transaction must not send emails or messages directly from a callback that can re-execute. Use an outbox when the backend supports atomic updates alongside the source data, or use a reconcilable event-publishing workflow with idempotent consumers and clearly documented bounds.

Reports may lag, but they must eventually converge with committed data without double-counting the same business event.

### 5.11. Invariant and verification matrix

| ID | Invariant | Risky operations | Verification evidence |
|---|---|---|---|
| I01 | `capacity = available + held + confirmed`; non-negative | C01–C05 | Read counters after every state transition |
| I02 | `held/confirmed` match reservation sums by state | C02–C05 | Aggregate reservations by `sessionId` |
| I03 | Reject holds when capacity is insufficient | C02 | Concurrent execution test and final seat sum |
| I04 | One idempotency key produces at most one effect | C02, C03/C04 retries | Unique record, fingerprint, stock delta |
| I05 | Transitions follow the state diagram, once only | C03–C05 | State transition history and counters |
| I06 | Expired holds cannot be confirmed | C03, C05 | Boundary timing and concurrent execution tests |
| I07 | Cancellation restores seats at most once | C04 | Duplicate and concurrent cancellation tests |
| I08 | Principals cannot access unauthorized data | Q04/Q06, C03/C04 | Cross-user/cross-organizer access tests |
| I09 | Confirmed data persists within durability contract | C02/C03, failover | Pre/post-failure reconciliation |
| I10 | Events/retries cause no duplicate side effects | C07, consumers | Event replay, consumer restart, reconciliation |

## 6. Mapping queries and invariants to NoSQL storage

Do not pick indexes just because a query “might” appear later. Use the catalog in Section 4 to identify the critical access paths.

### 6.1. Proposed collection layout for MongoDB

Suppose there are two collections:

```text
sessions
  _id
  organizerId, category, startsAt, status
  capacity, available, held, confirmed, version

reservations
  _id
  sessionId, userId, quantity, state
  idempotencyKey, requestFingerprint
  createdAt, expiresAt, confirmedAt, cancelledAt
```

Candidate indexes by query:

| Query | Candidate index | Notes |
|---|---|---|
| Q01/Q07 | `sessions._id` | Direct single-document lookup |
| Q02 | `(category, status, startsAt, _id)` | Supports filtering and time-ordered pagination; verify with `explain` |
| Q03 | `(organizerId, startsAt, _id)` | Browse organizer sessions chronologically |
| Q04 | `reservations._id`, check `userId` | Ownership filter can be included in the query |
| Q05 | `(userId, createdAt desc, _id desc)` | Keyset pagination; avoid deep `skip` |
| Q06 | `(sessionId, state, createdAt desc, _id desc)` | Filter reservation roster by state |
| C05 | `(state, expiresAt, _id)` | Batch scan for expired holds |
| C02 retry | Unique key scoped to `idempotencyKey` | Enforces uniqueness at the database level |

This list is only a set of **candidates to evaluate**, not a claim that every index is required. Indexes add write overhead and storage cost; validate them using query plans, cardinality, and workload statistics. If sharding collections, account for unique index and shard key rules in your specific MongoDB version.

### 6.2. Using DynamoDB or wide-column stores

In systems centered around partition-key lookups, you may need:

- Key for sessions by `sessionId`.
- Key/index to list sessions by `category` and `startsAt`.
- Key/index to retrieve reservation history by `userId` and `createdAt`.
- Dedicated key/index/job to sweep expired holds by time bucket without scanning the whole table.

In DynamoDB, table keys and GSIs follow access patterns; conditional writes use `ConditionExpression`. If C02 updates **both the session and the reservation**, design a multi-item transaction such as `TransactWriteItems` within service limits, or adjust the data model to preserve invariants differently. Do not assume a GSI always returns strongly consistent reads; GSIs have their own consistency semantics.

In Cassandra, design partition keys so every read query is efficient and evaluate whether lightweight transactions (LWT) fit when compare-and-set is required. Do not assume cross-partition transactions behave like MongoDB transactions. If a design cannot enforce I01–I07 acceptably, that is a signal to redesign the model or reconsider the datastore—not a reason to drop invariants.

### 6.3. Questioning replicated data

Q02 displays seat counts in the workshop listing. If listing queries become too expensive when reading across many sessions, you can introduce a dedicated read model or search index. When doing so, explicitly document:

- What is the authoritative source of `available`?
- What is the expected replication lag for updating the read model via events or change streams?
- Does the UI tolerate showing “seats available” even if C02 immediately fails because the last seat was taken?
- Can the read model be rebuilt via backfill or replay?

Allowing stale caches or read models is a UX decision; **never trust a cached seat count to approve a hold write**.

## 7. Turning invariants into atomic write operations

Implementation thinking starts from invariants, then selects data primitives that enforce them. You do not need every query written out during requirements analysis, but you should prove at least one critical case has a sound implementation path.

### 7.1. The flaw of “read then write”

Suppose one seat remains:

```text
T1: read available = 1
T2: read available = 1
T1: create reservation R1 (1 seat)
T2: create reservation R2 (1 seat)
T1: update available = 0
T2: update available = 0
Result: available is non-negative, yet two holds exist for one seat
```

Checking only `available >= 0` misses this bug. Invariants I02 and I03 catch the mismatch between reservations and actual capacity.

### 7.2. Conditional update on a single document

In MongoDB, deducting seats can use an atomic filter and update on **one session**:

```javascript
db.sessions.updateOne(
  {
    _id: "session-ws-101",
    status: "OPEN",
    available: { $gte: 2 }
  },
  {
    $inc: {
      available: -2,
      held: 2,
      version: 1
    }
  }
);
```

This command protects seat deduction inside a single document. However, **it is not enough** to guarantee the corresponding reservation is created together with it. If inserting the reservation fails after the update, I02 breaks.

### 7.3. Transaction boundary for C02

In a backend with suitable multi-document transaction support, the workflow looks like this:

```text
HOLD(sessionId, userId, quantity, idempotencyKey):
  validate input and permissions
  if idempotencyKey already exists:
      compare fingerprint
      same payload → return stored result
      different payload → return conflict

  transaction:
      insert reservation(HELD, quantity, expiresAt, idempotencyKey)
      update session
          WHERE _id = sessionId
            AND status = OPEN
            AND available >= quantity
          SET available = available - quantity
              held = held + quantity
      if no session matched:
          abort transaction
  commit
  return reservationId, expiresAt
```

A unique constraint on the idempotency key protects against **two transactions concurrently observing that the key does not exist**. If the insert fails with a duplicate key error, the service layer reads the existing reservation and handles replay or conflict using the fingerprint. When a transaction outcome is unknown, recover by querying state rather than generating a new key.

Every command modifying counters and reservations needs the same commit boundary. For instance, C03 also guards with `state=HELD AND expiresAt>now` so only one flow confirms, updating counters in the same transaction. C05 guards with `state=HELD AND expiresAt<=now` and competes cleanly against C03/C04 on the same reservation.

**Never rely on TTL to restore seats automatically:** TTL typically only deletes records by time; it does not execute business logic to decrement `held` and increment `available`. Delete or archive records only after transitioning state and after idempotency/audit retention expires.

### 7.4. Alternative strategies also deserve evaluation

If the backend lacks multi-document transactions with suitable guarantees, you can model **one aggregate document per session** containing hold entries within a single atomic boundary, or allocate seat tokens/counters via a strict coordination pattern. This changes document size limits, contention, per-user history queries, and write amplification.

No single data structure fits every backend. The key evaluation criterion is **whether invariants can be proven under concurrency** at acceptable load and cost.

## 8. Walking through a data timeline

Suppose a session has `capacity = 12`, initially with zero bookings.

| Step | Action | available | held | confirmed | Total |
|---|---|---:|---:|---:|---:|
| 0 | Create session | 12 | 0 | 0 | 12 |
| 1 | U1 holds 2 seats | 10 | 2 | 0 | 12 |
| 2 | U2 holds 3 seats | 7 | 5 | 0 | 12 |
| 3 | U1 confirms | 7 | 3 | 2 | 12 |
| 4 | U2 expires and worker processes it | 10 | 0 | 2 | 12 |
| 5 | U3 holds 4 seats | 6 | 4 | 2 | 12 |
| 6 | U3 cancels hold | 10 | 0 | 2 | 12 |
| 7 | U1 cancels confirmed booking | 12 | 0 | 0 | 12 |

At every step, the total equals 12. If the expiry worker processes U2 twice and restores 3 seats a second time, `available` becomes 13 at step 4 and I01 fails. If U1 confirms an expired hold, I06 fails even though the counter sum still adds up.

### 8.1. A short concurrency test

Set `capacity=1`, `available=1`. Two users simultaneously request 1 seat using **different idempotency keys**:

```text
Given: 1 available seat, 0 reservations
When: U1 and U2 concurrently execute C02
Then:
  at most 1 HELD reservation commits
  available = 0, held = 1, confirmed = 0 if one side succeeded
  the other side receives sold-out or an appropriate conflict error
  no partial reservation exists without deducted seats
```

The test need not mandate that U1 always wins. Execution order decides the winner; invariants decide **what must never go wrong**.

## 9. Linking the query catalog to the test suite

A query catalog is only useful when it drives verification. Build the following matrix:

| Test ID | Query/Command | Scenario | What it proves |
|---|---|---|---|
| T01 | Q01/Q02 | Lookup session by ID, category, date; paginated | Read paths return expected fields and order |
| T02 | C02 | Hold exact seats when capacity suffices | I01–I03 |
| T03 | C02 | Request more seats than available | No data changes when precondition fails |
| T04 | C02 | Two threads race for the last seat | Zero oversell, no orphaned reservations |
| T05 | C02 | Retry with same idempotency key and payload | I04, no extra seats held |
| T06 | C02 | Same idempotency key, different quantity | Reject conflict, preserve original outcome |
| T07 | C03 | Confirm before expiration | `held` decreases, `confirmed` increases, valid state |
| T08 | C03/C05 | Confirm and expiry race on same hold | Only one transition wins |
| T09 | C04/C05 | Cancel and expiry run concurrently | Seats never restored twice |
| T10 | C04 | Duplicate cancels and retry after timeout | I07, I09 |
| T11 | Q04/Q06/C03 | Unauthorized user attempts read/cancel | I08, no data leakage |
| T12 | C05 | Worker runs late after expiration | Expired hold cannot confirm; seats eventually released |
| T13 | C02/C03 | Failure after one write before commit | No partially committed state |
| T14 | C02/C03 | Response lost after commit | Outcome recovered by key; no double effect |
| T15 | Q05 | Multiple reservations, paginate during new inserts | Cursor/sort stays stable per contract |
| T16 | Q08/C07 | Event consumer restarts and replays | Read model converges without double-counting |

In every test, distinguish **API response** from **final database state**. For example, T14 may return a timeout to the client even though the reservation committed; the test must query by idempotency key instead of assuming nothing was written just because the response failed.

### 9.1. Verifying with property-based thinking

Instead of testing only fixed schedules, generate random sequences of valid and invalid actions:

```text
CreateSession(capacity = C)
Repeat randomly:
  Hold(user, q, key)
  Confirm(reservation)
  Cancel(reservation)
  Expire(reservation)
  Retry(previous_command)

After every committed operation:
  assert available >= 0
  assert held >= 0
  assert confirmed >= 0
  assert capacity == available + held + confirmed
  assert held == SUM(quantity WHERE state == HELD)
  assert confirmed == SUM(quantity WHERE state == CONFIRMED)
  assert a request key produces at most one business effect
```

Running tests against a real database matching your chosen topology and transaction model yields far stronger concurrency evidence than mocks alone. You can start with pure domain logic in unit tests, then verify behavior with multi-client/multi-session integration tests.

## 10. Documentation templates for teams

A domain YAML template:

```yaml
business:
  name: "Workshop Seat Reservation"
  purpose: "Hold and confirm limited seats"
  actors: [guest, member, organizer, expiry-worker]
  scope:
    included:
      - "Browse sessions and seat counts"
      - "Hold, confirm, and cancel reservations"
      - "Release expired holds"
    excluded:
      - "Payments"
      - "Specific seat selection"
  policies:
    max_quantity_per_reservation: 4
    hold_duration_minutes: 10
    public_inventory_may_be_stale: true
  authoritative_entities: [session, reservation]
  dependencies:
    - "User authentication"
    - "Expiry processing worker"

access_patterns:
  - id: Q02
    kind: read
    actor: guest
    filter: [category, status, startsAt]
    sort: [startsAt, sessionId]
    page_size: 20
    consistency: "Displayed seat counts may lag"
  - id: C02
    kind: command
    actor: member
    input: [sessionId, quantity, idempotencyKey]
    atomic_boundary: [session, reservation]
    consistency: "Conditional seat deduction and hold creation commit together"
    invariants: [I01, I02, I03, I04]

invariants:
  - id: I01
    expression: "capacity == available + held + confirmed"
    required_after: "every committed transition"
  - id: I02
    expression: "held/confirmed equal corresponding reservation sums"
    required_after: "every committed transition"
  - id: I04
    expression: "one business effect per idempotency key + payload"
    required_after: "every retry or duplicate request"

open_questions:
  - "Can CONFIRMED reservations be cancelled close to start time?"
  - "If an organizer reduces capacity, how are existing holds handled?"
```

This template intentionally omits the remaining entries for brevity; when submitting the practice assignment, fill in **all** access patterns and corresponding invariants. The `open_questions` field explicitly records unresolved decisions instead of inventing rules mid-schema design.

### 10.1. Sample catalog entry

```text
ID: C02
Name: Hold seats
Actor: Authenticated user
Input: sessionId, quantity, idempotencyKey
Output: reservationId, state, expiresAt or business conflict
Load: 40 req/sec; bursts concentrated on a single session
Precondition: status=OPEN and available>=quantity
Atomicity: session counters + reservation + idempotency
Consistency: booking decision must read authoritative state
Retry: same key, same payload; handle commit-unknown states
Index/Key: sessionId; unique idempotency key in proper scope
Related: I01, I02, I03, I04, I05, I09
Tests: T02, T03, T04, T05, T06, T13, T14
```

An entry like this forces the database designer to answer concrete questions: does the backend support conditional updates, at what scope does uniqueness apply, are transactions or alternative atomic patterns available, and how many round trips does one operation take?

## 11. Self-check for unresolved decisions

Even after building a catalog and invariants, product questions remain for stakeholders:

| Question | Why does it impact NoSQL design? |
|---|---|
| Can one user hold multiple reservations for the same session? | Determines unique keys, anti-spam limits, and race conditions |
| Is cancellation allowed after the start time? | Changes the state machine and seat restoration rules |
| Can an organizer increase/decrease capacity while holds exist? | Affects I01, update predicates, and concurrency tests |
| Must holds expire to millisecond precision? | System clocks, transaction conditions, expiration worker design |
| Is temporary overselling acceptable? | Fundamentally changes consistency requirements and distribution model |
| Can a session accumulate millions of reservations? | Drives partitioning, indexing, pagination, TTL retention, and archiving |
| Do reports need real-time data or can they lag by minutes? | Chooses direct aggregate queries vs. materialized views |
| How long must cancelled history be retained? | Retention, idempotency tracing, auditing, and storage costs |
| Is data isolated per tenant or region? | Unique key scoping, data locality, privacy, and replication |
| What happens if an entire session is cancelled? | Bulk state transitions, notifications, reconciliation, and rollbacks |

Leaving questions that affect correctness unanswered means the design is **not yet finalized**—not that the system may silently make up its own behavior.

## 12. Common mistakes in this exercise

| Flawed approach | Consequence | Improvement |
|---|---|---|
| Designing collections before understanding query needs | Partition/index choices struggle with real access patterns | Start with user stories and a catalog |
| Writing only “CRUD workshop/reservation” | Missing filters, sorts, scale, and concurrency rules | Document each access pattern with an ID |
| Writing only “must not go negative” | Two holds can still claim the same last seat | Check conservation and reconcile reservations |
| Reading cached seat counts to approve holds | Stale cache causes overselling | Enforce atomic conditions on the authoritative source |
| Creating reservations and decrementing counters independently | Crash between writes leaves corrupted state | Use transactions or a fitting atomic aggregate |
| Deleting holds via TTL assuming seats return automatically | TTL does not update business counters | Use an expiry worker with conditional transitions |
| Generating a fresh key on retry | Creates duplicate bookings after timeouts | Keep idempotency keys stable across retries |
| Omitting authorization from the catalog | ID-based reads leak other users' data | Enforce ownership/tenant checks on every access path |
| Asserting only API responses | Fails to catch drift between inventory and reservations | Verify database state after operations |
| Treating eventual reporting as an invariant violation | Confuses read-model lag with corrupted source data | Separate authoritative invariants from read-model lag |
| Adding excessive indexes without justification | Slow writes and higher storage costs | Tie every index to a query and measure |
| Assuming all NoSQL databases share identical transaction semantics | Design relies on guarantees the datastore lacks | Verify backend semantics and adjust aggregates |

## 13. Integrated practice deliverable

Use the reservation domain above, or choose another domain with **limited resources, state transitions, and at least one competing operation** such as inventory management, library lending, promo-code issuance, or class enrollment.

### Part A — Business description

Write roughly one page explaining goals, actors, boundaries, and authoritative data. Draw the happy-path flow and state machine. Document at least three failure cases: insufficient resources, retry after timeout, and two competing requests.

### Part B — Query catalog

Build a table with at least **8 read queries or write commands**, including key lookup, paginated list query, secondary-attribute search, conditional update, duplicate-safe creation, and one background process. Each row should include input/filter, output, sort/page if applicable, volume/rate, consistency, and proposed index/partition key.

### Part C — Invariant list

Write at least **6 invariants** as assertable expressions or rules. Link each invariant to the commands that could violate it. Include at least one invariant each for resource conservation, idempotency, state transitions, and access control.

### Part D — NoSQL feasibility check

Pick a specific backend and describe how data is structured to support the catalog. For two race-prone commands, specify the atomic boundary, conditional filter, uniqueness enforcement, and conflict/retry handling. Explicitly note the backend's limitations, such as multi-document transactions, index consistency, or single-item atomicity.

### Part E — Tests and evidence

Create at least five Given/When/Then scenarios. They must cover two requests competing for the last unit, retry with the same key, timeout with unknown commit status, an invalid state transition, and an authorization check. Each test must specify **what data to read back** to prove the invariant.

A complete submission folder should include:

```text
business-scenario.md     # Narrative, actors, scope, state machine
access-patterns.md       # Qxx/Cxx, input/filter/sort/load/consistency
invariants.md            # Ixx, expressions, when they must hold
data-model.md            # Keys/partitions/indexes and atomicity choices
test-cases.md            # Given/When/Then, expected state, retry/race
open-questions.md        # Unresolved business rules
```

These filenames only illustrate the output structure of the practice exercise; you may combine them into a single document if your project requires. In your submission, maintain explicit traceability: **user story → query/command → invariant → storage design → test**.

For example, the requirement “two guests simultaneously book the last seat” traces to C02, I01–I04, a conditional update within a transaction, and T04. If you cannot connect these pieces, you have not yet proven that the design satisfies the business domain.

The core skill of this lesson is turning a plain-language story into an **executable and testable data contract**. From that contract, choosing MongoDB, DynamoDB, Cassandra, or another NoSQL engine becomes well-founded: the chosen database must serve real access patterns, preserve invariants, and provide ways to verify outcomes under load, failures, and contention.
