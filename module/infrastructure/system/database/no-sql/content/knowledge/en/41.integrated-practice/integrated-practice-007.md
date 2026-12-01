# Verifying Idempotency When Write Requests Are Retried

A NoSQL write request does not necessarily reach the database only once. A client may retry after a timeout; an HTTP gateway may retry; a Java driver may retry an operation per policy; a queue or CDC consumer may redeliver the same event after a worker wrote data but crashed before sending an ACK. The real danger is not **two identical requests**, but **one business action being applied twice** when the user asked for it only once.

For example, suppose a rental system has only one unit left:

```text
10:00:00.000  POST /reservations, operationId=RES-77, quantity=1
10:00:00.010  NoSQL commit: available 1 -> 0, reservation RES-77 created
10:00:00.015  201 response lost due to network drop
10:00:01.000  Client retries with the same operationId=RES-77
```

If the retry decrements `available` again or creates a second reservation, the system is broken. If the retry locates the committed receipt and returns the original operation's outcome without causing a new side effect, the system achieves **business-effect idempotency**.

This lesson is an **integrated practice** in the **Database No SQL** chapter. You will build an API contract, design receipt storage, write a runnable **Java 17** simulation, inject faults around commit and ACK boundaries, test concurrency and replays, and then map the principles onto **MongoDB, DynamoDB, Cassandra/ScyllaDB, and Redis**. The goal is not merely saying “use a UUID to deduplicate,” but **producing concrete evidence** that data remains accurate even under adversarial retry schedules.

> **Claim to prove through testing:** Multiple deliveries of the same *logical command* are recognized properly, and the number of **business effects** committed for that command never exceeds one; ambiguous outcomes must be looked up or reconciled—never guessed from a timeout.

---

## 1. Learning outcomes

After completing this practice, you will be able to:

- Distinguish **idempotent commands**, **idempotent result replays**, **deduplication**, **exactly-once delivery**, and **exactly-once business effects**.
- Identify every layer where requests get retried: clients, gateways, HTTP libraries, Java drivers, queues, CDC, job runners, and failovers.
- Design **`Idempotency-Key`/`operationId`** with scope, retention, payload fingerprints, and conflict detection for mismatched payloads.
- Keep **receipts and mutations** inside one atomic boundary or a reconcilable protocol when the engine lacks cross-key transactions.
- Test **sequential** and **concurrent** duplicates, including timeouts with lost ACKs after commit.
- Verify protection against double-decrements, double-captures, duplicate inserts, stale writes, and tombstone resurrection.
- Build test oracles around **effect counts, receipt counts, and invariants** instead of HTTP status or latency alone.
- Apply conditional writes/transactions, Lua scripts, and LWT within each NoSQL engine's real bounds.
- Design retry budgets, backoff/jitter, deadlines, TTL retention, and operational reconciliation.
- Produce `PASS`/`FAIL`/`INCONCLUSIVE` reports backed by provenance and explicit coverage scope.

## 2. Prerequisites for this practice

You can run the Java 17 simulation with:

```text
JDK 17+
Terminal with javac/java
No database, Docker, Maven, or external libraries required for the simulation
```

Testing against real databases is an **extended exercise**; without an approved isolated environment, only model or prototype operations per API—never run fault injection against production data.

Target workload:

```text
Domain: inventory reservation for a rental listing
Tenant: T1
Listing: L-1001
Initial availability: 3
Command: Reserve quantity=1
Logical command identity: (tenantId, operationId)
Expected after one logical command: available=2, one reservation
```

These values are a test fixture, not a pre-existing system configuration.

## 3. Defining idempotency

For a state-transition function \(f\), mathematical idempotency is written as:

\[
f(f(x))=f(x)
\]

In distributed systems, the requirement is more specific: the same **logical operation** may be delivered to a service multiple times, yet its **business effect** must be applied at most once.

For a command \(c\) with deliveries \(d_1,\ldots,d_n\):

\[
\mathrm{AppliedBusinessEffects}(c,d_1,\ldots,d_n)\le 1
\]

For a valid command that was successfully acknowledged and not compensated by another business command, we want:

\[
\mathrm{AppliedBusinessEffects}(c)=1
\]

These are two separate properties: **at-most-once effect** prevents duplicates, while **eventual completion / liveness** ensures valid commands are not dropped forever. A system that rejects every request creates zero duplicates, yet it is not a working service.

## 4. A “retried request” is not always the same command

Consider two POSTs:

```http
POST /reservations
Idempotency-Key: RES-77

{"tenantId":"T1","listingId":"L-1001","quantity":1}
```

and:

```http
POST /reservations
Idempotency-Key: RES-77

{"tenantId":"T1","listingId":"L-1001","quantity":2}
```

Same key, **different business payload**. Never return the first request's receipt and silently pretend the second request succeeded.

Required contract:

```text
same key + same canonical business payload:
    duplicate; replay committed result or report in progress

same key + different canonical business payload:
    409 IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_PAYLOAD

new key + same-looking payload:
    a distinct logical command unless business constraint says otherwise
```

An idempotency key **does not infer business intent on its own**. It is how the client names a specific operational intent.

## 5. Command identity needs scope

A safer identity usually has the structure:

\[
K=(tenantId,operationType,idempotencyKey)
\]

or scopes by authenticated user/account and endpoint depending on the API contract.

For example:

```text
(T1, reserve, RES-77)
(T2, reserve, RES-77)
```

are two distinct commands if keys are allowed to overlap across tenants. Never use an unscoped global key and accidentally replay another tenant's response.

Verify:

- `tenantId` comes from verified identity/authorization, never an untrusted request body field.
- Key length and allowed character set are bounded.
- Sufficient entropy to prevent accidental collisions.
- Key persists across client retries, app restarts, and failovers.
- Key contains no PII or secrets.
- The same key is reused for the same intent—never generate a new key on retry.
- Cross-tenant receipt lookups are blocked so users cannot probe others' data.

## 6. Payload fingerprints

A receipt must store a **fingerprint** of the accepted business payload:

```text
operationType=reserve
tenantId=T1
listingId=L-1001
quantity=1
currency=none
schemaVersion=v1
```

Compute:

\[
F=\mathrm{SHA256}(\mathrm{CanonicalEncode}(\mathrm{BusinessCommand}))
\]

On replay:

- Compare operation identity.
- Compare fingerprint.
- Match → return result per contract.
- Mismatch → return conflict without mutating.
- Absent → attempt command execution under atomicity protocol.

**Never blindly hash raw JSON bytes**: key ordering, whitespace, `1` vs. `1.0`, null vs. missing, Unicode normalization, and defaults can differ at the byte level while sharing—or changing—domain meaning. Version your canonicalization contract.

## 7. Which metadata must stay out of the fingerprint?

Typically **exclude**:

```text
HTTP request timestamp
retry attempt count
traceId/correlationId
connection ID
user-agent
gateway hop
server-generated transport metadata
```

Because these change across retries, including them triggers false conflicts. Conversely, **include** every field governing the business effect—target entity, amount, currency, quantity, command type, expected revision, and tenant scope per contract.

If `expectedRevision` is a meaningful business precondition, retries of the same command must preserve the original precondition rather than quietly reading a newer revision and altering the fingerprint “to help the request pass.”

## 8. Deciding replay response semantics

Two valid API designs exist:

**A. Replay the original outcome:**

```text
First POST commits reservation R1, returns 201 Created.
Repeat identical POST returns stored outcome 201/receipt R1.
```

**B. Return an explicit duplicate state:**

```text
First POST returns 201 Created.
Repeat returns 200 AlreadyApplied with receipt R1.
```

In terms of **business effect**, both are idempotent. In terms of HTTP semantics, they differ; align your test oracle with the published contract.

Some systems persist the full HTTP status/body for verbatim replay. Others store the result receipt and reconstruct the response from authoritative state. Weigh schema/API evolution and retention accordingly.

## 9. Why `GET`, `SET`, and `INCR` differ in retry safety

| Command | Identical replay | Conditions and caveats |
| --- | --- | --- |
| GET/read | Usually produces no write effect | Logging or view-counter side effects may exist |
| `SET field = X` | Can be value-idempotent | Watch conditional versions and secondary effects |
| `UPSERT` deterministic ID | May not multiply record count | Can overwrite a newer version |
| `INSERT` unique business key | Duplicates rejected / return receipt | Is uniqueness scoped properly? |
| `DELETE` by stable key | Usually idempotent on “absent” state | Watch tombstones, conditional deletes, triggers |
| `INCR` counter | **Not idempotent** on replay | Needs receipts/dedup and atomicity |
| `APPEND` list/event | **Not idempotent** without unique event ID | Duplicate entries/sequences |
| CAS by version | One commit can block subsequent retries | Must reconcile outcome/receipts |
| Multi-record transaction | Depends on transaction semantics | Timeout may leave commit `UNKNOWN` |
| External charge/payment | Unsafe to re-invoke blindly | Needs provider idempotency and reconciliation |
| Batch | Not atomic by default | Partial success / unprocessed subsets |

There is no universal `retry=true` switch that is safe for every command.

## 10. Stacked retry layers

One call path may involve:

```text
Client retry = 3 attempts
Gateway retry = 2 attempts
Java application retry = 3 attempts
Driver retry = 2 attempts
```

Physical attempts can multiply across independent layers, alongside separate CDC replays.

**Mitigation:** define retry ownership/contracts per operation, overall deadlines, budgets, jitter, and idempotency. Every attempt of the same logical command must carry the **same `operationId`**—never let intermediate layers mint fresh command IDs.

## 11. The critical timeline: commit succeeded, ACK lost

```mermaid
sequenceDiagram
    participant Client
    participant API
    participant DB
    Client->>API: POST reserve(op-77)
    API->>DB: commit stock + receipt
    DB-->>API: commit OK
    Note over API: Connection lost before response
    Client--xAPI: no ACK, timeout
    Client->>API: retry reserve(op-77)
    API->>DB: lookup receipt(op-77)
    DB-->>API: APPLIED, reservation R-77
    API-->>Client: original outcome; no new effect
```

What to verify:

1. Durable commit occurred before ACK loss.
2. The receipt is retrievable from the authoritative source.
3. The retry returns **the same reservation identity**, never minting a new ID.
4. Inventory decreases **once only**.
5. Outbox or payment side effects do not fire a second time.
6. If the receipt cannot yet be read, return `UNKNOWN`/`RETRY_LATER` per contract rather than executing a fresh mutation.

## 12. Classifying outcomes after a timeout

| Evidence state | Meaning | Action |
| --- | --- | --- |
| `APPLIED` | Durable receipt and valid effect exist | Replay response; do not mutate |
| `REJECTED` | Durable business rejection | Replay or retry per defined policy |
| `NOT_APPLIED_CONFIRMED` | Authority proves commit did not happen | Safe to re-execute the same command |
| `IN_PROGRESS` | An owner is processing; outcome not final | Bounded wait/polling |
| `UNKNOWN` | Insufficient evidence of commit or abort | Reconcile; never duplicate effects |
| `CONFLICT` | Same key, mismatched fingerprint or invalid state | Return conflict; do not mutate |
| `INCONSISTENT` | Receipt and effect contradict each other | Controlled data incident / repair |

**A client timeout by itself is only a transport symptom**, never proof of `NOT_APPLIED`.

## 13. Practice API contract

Illustrative request:

```http
POST /api/v1/reservations
Authorization: Bearer <access-token>
Idempotency-Key: RES-77
Content-Type: application/json

{
  "listingId": "L-1001",
  "quantity": 1
}
```

The server extracts `tenantId` from the authenticated principal. On first success:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/v1/reservations/R-RES-77

{
  "reservationId": "R-RES-77",
  "listingId": "L-1001",
  "quantity": 1,
  "status": "RESERVED",
  "operationId": "RES-77"
}
```

On retry with the same payload:

```text
Same idempotency identity
Same reservationId
Same effective stock mutation count (1)
```

These HTTP/JSON examples are a proposed contract. Never use literal tokens in real environments, and never leak another user's fingerprint or receipt.

## 14. Independent status lookup API

An endpoint:

```http
GET /api/v1/operations/RES-77
```

returns status if the caller is authorized:

```json
{
  "operationId": "RES-77",
  "state": "APPLIED",
  "resourceId": "R-RES-77",
  "operationType": "RESERVE"
}
```

Uses:

- Reconcile after timeouts.
- Avoid blind retries.
- Assist operators and customer support.
- Avoid returning premature success before commit.
- Verify receipts after application restarts.

Note that the status endpoint must read the **authority under suitable consistency**; `NOT_FOUND` from a stale replica never proves a command did not commit.

## 15. Business data model

A simple model:

```text
Inventory:
    tenantId
    listingId
    availableUnits
    version

Reservation:
    tenantId
    reservationId
    listingId
    quantity
    status

OperationReceipt:
    tenantId
    operationType
    operationId
    fingerprint
    state
    reservationId
    responseStatus
    responseBody or responseReference
    schemaVersion
    createdAt
    expiresAt/retention policy
```

Add fields as needed for payments, user auditing, cancelled reservations, or transaction lineage.

An invariant:

\[
Available = Initial - \sum_{\text{unique active reservations}}Quantity
\]

assuming this simple inventory model without restocks, fulfillment, or expirations. In full production systems, use a **signed, stateful lifecycle ledger** for reconciliation rather than applying a simplified equation to every inventory domain.

## 16. How must receipts couple to effects?

A principled transaction:

```text
BEGIN atomic boundary
    assert operation key not previously applied
    assert availableUnits >= requested quantity
    reserve quantity / update version
    create reservation with stable resource identity
    insert OperationReceipt(APPLIED, fingerprint, result)
COMMIT
```

When one atomic boundary covers all writes, these corrupted states cannot persist:

```text
inventory decremented but receipt absent
```

or:

```text
receipt APPLIED but inventory unchanged
```

When the database cannot update these records/partitions atomically, **never pretend a transaction exists**. Redesign the aggregate, use an operation ledger + reconciler, conditional per-key ownership, or an explicit stateful saga.

## 17. Why is check-then-write unsafe?

Anti-pattern:

```text
if not exists(operations, op-77):
    decrement(inventory)
    insert(operations, op-77)
```

Two workers can interleave as:

```text
Worker A: receipt not found
Worker B: receipt not found
Worker A: decrement
Worker B: decrement
Worker A: insert receipt
Worker B: insert receipt (duplicate rejected)
```

Even though a unique index blocks the second receipt insert, inventory was deducted **twice**. A `GET` before `INSERT` never replaces unique/conditional writes **inside an atomic boundary**.

## 18. Crash points between effect and receipt

Failure model:

```text
A. write inventory effect
B. write receipt
```

Windows:

| Crash point | Remaining state | Retry hazard |
| --- | --- | --- |
| Before A | No effect, no receipt | Safe to retry |
| After A, before B | Effect exists, receipt missing | Retry can double-apply effect |
| After B | Both effect + receipt exist | Replay if both durable |
| B before A | Receipt exists, effect missing | Retry may skip effect forever |
| After commit before ACK | Both durable; caller `UNKNOWN` | Retry must look up receipt |

Atomic transactions eliminate several of these windows; outside transactions, you need a proven state machine and reconciliation protocol.

## 19. Two concurrent requests with the same `operationId`

Timeline:

```text
Client A sends op-77.
Client B sends op-77 almost simultaneously.

A and B both pass local "not seen" cache.
Both reach different API instances.
```

A `ConcurrentHashMap` inside **each JVM** fails because instances do not share memory. Likewise, a Redis deduplication cache decoupled from MongoDB inventory lacks cross-store atomicity.

Only enforcement at the **authoritative storage or valid transaction/coordination boundary** reliably arbitrates one winner and one duplicate/replay.

## 20. Queue/CDC deduplication differs from API deduplication

A pipeline:

```text
POST reserve -> database commit -> outbox E1
Outbox publisher -> broker
Consumer -> search projection
```

Even when the API blocks duplicate POSTs, the outbox publisher can deliver `E1` twice. Consumers need **their own deduplication scope**:

\[
ConsumerEffectIdentity=(consumerId,eventId)
\]

If two consumers maintain two different projections, one event should apply **once per projection consumer**, not necessarily once globally across all consumers.

Never mechanically reuse the API `operationId` as `eventId` when one command emits multiple distinct events. Derive event IDs from event/business semantics.

## 21. Test oracle: look beyond HTTP responses

A practical oracle verifies:

```text
A. One logical operation identity.
B. One business reservation resource identity.
C. One APPLIED receipt with matching fingerprint.
D. Inventory delta applied exactly once.
E. No stale/out-of-order reapplication.
F. Correct tenant authorization.
G. Any emitted event has unique effect in each consumer.
H. Confirmed response matches durable receipt.
```

Asserting only:

```java
assert response.statusCode() == 201;
```

can still pass while two reservations sit in the database. Integration tests must inspect authoritative state and ledgers after workers converge.

## 22. Test fixture matrix

| Fixture | Initial available | Request | Expected unique effects |
| --- | ---: | --- | ---: |
| Normal | 3 | `op-A`, qty 1 | 1; `available=2` |
| Repeat | 3 | `op-A` repeated 10 times | 1; `available=2` |
| Concurrent same key | 3 | 50 workers sending `op-A` | 1; `available=2` |
| Same key, different body | 3 | `op-A qty1`, then `op-A qty2` | 1; second conflicts |
| Different keys | 3 | `op-A`, `op-B` qty 1 | 2; `available=1` |
| Exceed stock | 1 | `op-A qty2` | 0; business rejection |
| Last unit race | 1 | `op-A`, `op-B` qty 1 | 1 winner; `available=0` |
| Commit then lost ACK | 1 | `op-A` then retry | 1; same reservation |
| App process restart | 3 | Commit then new app instance retries | 1 if DB receipt durable |
| Cross-tenant key reuse | T1/T2 1 | Both send key `op-A` | One effect per scoped tenant |

Expected outcomes assume the simple quantity model of this lesson.

## 23. Tests must inspect both effect counts and attempt counts

Example:

```text
Logical command IDs = 1
HTTP attempts = 10
DB command attempts = 13
Confirmed reservations = 1
Inventory delta = -1
Receipts APPLIED for identity = 1
```

This passes. Conversely, if HTTP attempts = 1 yet reservations = 2 due to worker duplication, that is a `FAIL`.

Definitions:

\[
RetryAmplification=\frac{PhysicalAttempts}{UniqueLogicalOperations}
\]

\[
EffectMultiplicity(c)=\#\mathrm{committedEffectsFor}(c)
\]

Verify `EffectMultiplicity(c) <= 1` for every validated command. Never equate `HTTP 200` counts with business effect counts.

## 24. Detecting duplicates vs. conflicts via fingerprints

Example:

```text
K=(T1,RESERVE,RES-77)
F1=hash("L1,quantity=1")

Retry1: same K,F1 -> REPLAY.
Retry2: same K,F1 -> REPLAY.
Retry3: same K,F2 -> CONFLICT.
```

If a service **silently swaps the key to a new ID on conflict** “to help the client,” it destroys the idempotency contract. Clients should mint a new `operationId` **only for a genuinely new business intent**, never because of a timeout.

## 25. Even `SET` commands can trigger side effects

Suppose:

```text
SET order.status = PAID
```

Repeatedly setting `PAID` leaves the field equal to `PAID`, yet each call might:

- Emit an `OrderPaid` outbox event.
- Send a webhook or email.
- Increment `paidCount`.
- Append an audit event.
- Update a timestamp causing downstream replays.

Therefore, checking:

```text
same final field value
```

is insufficient. Verify **downstream business effects** and keep operation receipts/event IDs on meaningful branches.

## 26. Idempotency and commutativity are not the same

Two distinct commands:

```text
Set status=PAID.
Set status=CANCELED.
```

may each be individually idempotent, yet **execution order** decides the final state.

Definitions:

- **Idempotency:** replaying the same command produces no extra effect after the first execution.
- **Commutativity:** reordering two commands leaves the final state identical.
- **Ordering:** a stream or transaction preserves sequence within a scope.
- **Concurrency control:** prevents updates from violating revisions or invariants.

Idempotency alone never protects against **out-of-order updates** from two different operation IDs.

## 27. Version guards across distinct commands

If:

```text
op-A at rev7: set status=PAID
op-B at rev8: set status=REFUNDED
```

a late `op-A` arriving after `op-B` must never overwrite the status back to `PAID`.

Requirements:

- Monotonic revision/version on the authority.
- CAS or conditional updates.
- Per-key event ordering or gap detection.
- Unique operation receipts.
- Business state-machine validation.
- Explicit conflict policies.

Note that a replay of an already-applied `op-A` must be recognized as a duplicate **before** attempting the conditional update. If the receipt expired, rely on revisions, tombstones, or a business ledger to block stale replays.

## 28. Receipt TTL is a correctness decision

If receipts expire after 15 minutes while retries or queue replays can arrive 24 hours later:

```text
t=0: op-A committed.
t=15m: dedup marker expired.
t=2h: old op-A redelivered.
```

The service has lost its evidence and re-applies the effect.

Enforce:

\[
Retention_{\mathrm{receipt}}\ge
\max(
ClientRetryWindow,
QueueRedeliveryWindow,
CDCReplayWindow,
RollbackRecoveryWindow,
ExternalCallbackWindow
)
\]

plus headroom and an aligned data-retention policy. This is a **conservative design rule**, not a requirement to retain every receipt forever.

If privacy/retention mandates earlier deletion, enforce an approved secondary guard (minimal ledger metadata, one-way generation tokens, or authoritative business ID uniqueness).

## 29. Should business rejections be “remembered”?

Example:

```text
op-A requests qty=3 when stock=1 -> INSUFFICIENT_STOCK.
10 minutes later stock=10.
Same op-A retried.
```

Two valid contracts differ:

**Contract 1 — Replay terminal rejections:** the same key always returns `INSUFFICIENT_STOCK`; the user must issue **a new logical intent** with a new key to try again. Easy to reason about and test.

**Contract 2 — Retry certain pre-commit rejections:** the same key may retry if no business effect ever committed; requires defining precisely which errors are non-terminal and handling concurrent races.

Never treat “skipping receipts on failure” as an unexamined default, as it produces confusing behavior and races.

In the Java practice below, we choose **Contract 1** so terminal rejection outcomes remain deterministic.

## 30. Record receipts only with authoritative decisions

An ideal `OperationReceipt` distinguishes:

```text
RECEIVED
IN_PROGRESS
APPLIED
REJECTED
UNKNOWN/NEEDS_RECONCILIATION
```

If `IN_PROGRESS` is persisted separately before the mutation:

- Use leases, owners, and fencing.
- Set processing deadlines.
- Run a reconciler after crashes.
- Never leave `IN_PROGRESS` stuck forever.
- Block stale owners from committing late after handover.
- If the mutation committed before status updated, inspect the authoritative business state/ledger.

When the DB supports it, a simpler pattern is an **atomic transaction writing both the effect and final receipt**, avoiding durable intermediate states for short commands.

## 31. Should each request generate a random `reservationId`?

Anti-pattern:

```text
Request op-A attempt1 -> reservationId=random R1.
Request op-A attempt2 -> reservationId=random R2.
```

If the effect path lacks receipts and unique business keys, two attempts create two distinct resources.

Instead:
- Derive `reservationId` deterministically from the authenticated scope and `operationId` (when doing so leaks no secrets or PII).
- Or mint a DB-assigned resource ID **once** and store it atomically in the receipt.
- Look up any prior receipt before generating a new ID.
- Enforce a unique constraint on operation identity.

Do not blindly expose raw `operationId` hashes as external IDs if collisions, cross-tenant inference, or opaque-ID rules forbid it; the objective is **preserving the identity of one logical result**.

## 32. Response contract during concurrent duplicate requests

Two identical requests arrive simultaneously:

```text
A wins and commits.
B sees the command in progress.
```

Valid API responses depending on contract:

```text
A -> 201 APPLIED
B -> wait bounded then replay 201
```

or:

```text
B -> 202/409/425-like in-progress status
     with Retry-After and operation status URL
```

No single status code fits every API; explicitly specify retryability and whether the caller should continue using the same key. If B gets `409` for a fingerprint mismatch, that is terminal; if it is an in-progress concurrency signal, the response must help the caller poll or retry without confusing it with a payload conflict.

## 33. Authoritative reads after timeouts

A read from a lagging cache or replica might return:

```text
Operation receipt not found.
```

even though the authority committed. If the app infers `NOT_APPLIED` and re-executes, a duplicate effect occurs.

Requirements:

- Look up receipts from a trusted source under verified consistency.
- Enforce unique/conditional writes **at the DB**, never trusting readback alone.
- Never treat an eventual GSI or cache miss as proof of absence.
- If the authority is unreachable, stay `UNKNOWN` or return a retryable pending status.
- Test failover and replica lag specifically around the commit window.

## 34. Retries and exponential backoff

A bounded strategy:

\[
D_n=\min(D_{\max},D_{\mathrm{base}}\times 2^n)
\]

Then apply **jitter** within the bound. For example:

```text
base 100ms, cap 2s
attempt 0: random delay 0..100ms
attempt 1: random delay 0..200ms
attempt 2: random delay 0..400ms
...
```

Include:
- Overall deadline.
- Max attempts.
- Rate limits.
- `Retry-After` support when provided.
- Retrying only transient error classes.
- Never retrying validation or payload-conflict errors.
- Looking up operation receipts when commit outcomes are ambiguous.
- Preventing nested retry storms.
- Keeping the same `operationId` and fingerprint across every attempt.

Backoff reduces load—**it does not replace idempotency**.

## 35. Initial acceptance checks

For a single `operationId`, verify:

```text
N identical deliveries >= 2
N unique committed reservations = 1
N unique APPLIED receipts = 1
Inventory actual = Inventory initial - qty
No duplicate outbox/business effects
Responses reference same resource
Payload conflict rejected with no new mutation
```

For two distinct `operationId`s when `available=1`:

```text
At most one reservation succeeds.
At most one unit consumed.
Other command gets legitimate rejection.
```

A system that suppresses duplicates yet oversells under **two distinct logical commands** must be classified clearly: **idempotency may PASS while inventory concurrency correctness FAILS**. This integrated practice tests both so they are never conflated.
## 36. Java 17 practice — standalone idempotency simulator

We build a service using **single-JVM in-memory state** with three rules:

1. `reserve` executes inside a demo `synchronized` atomic region.
2. Every logical command records a terminal `OperationReceipt` tied to its fingerprint.
3. Inventory mutation and receipt insertion happen inside the same demo critical section.

The purpose is observing **exact expected behavior** before swapping in real NoSQL storage. Never treat `synchronized` as a distributed correctness solution across multiple Java service instances.

### 36.1. Classes and methods

Save the following in `IdempotentReservationLab.java`:

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class IdempotentReservationLab {

    record StockKey(String tenantId, String listingId) {}

    record OperationKey(String tenantId, String operationId) {}

    record Command(
            String tenantId,
            String operationId,
            String listingId,
            int quantity) {}

    record Receipt(
            String state,
            int statusCode,
            String fingerprint,
            String reservationId,
            int quantity) {}

    static final class ReservationService {
        private final Map<StockKey, Integer> stock =
                new HashMap<>();
        private final Map<OperationKey, Receipt> receipts =
                new HashMap<>();

        synchronized void seed(
                String tenantId, String listingId, int available) {
            if (available < 0) {
                throw new IllegalArgumentException("Negative stock");
            }
            stock.put(new StockKey(tenantId, listingId), available);
        }

        synchronized Receipt reserve(Command command) {
            validate(command);

            OperationKey operationKey = new OperationKey(
                command.tenantId(), command.operationId());

            String fingerprint = fingerprint(command);
            Receipt existing = receipts.get(operationKey);

            if (existing != null) {
                if (!existing.fingerprint().equals(fingerprint)) {
                    return new Receipt(
                        "IDEMPOTENCY_CONFLICT",
                        409, fingerprint, null, 0);
                }

                // Returning a terminal result; no new mutation.
                return existing;
            }

            StockKey stockKey = new StockKey(
                command.tenantId(), command.listingId());

            int available = stock.getOrDefault(stockKey, 0);

            if (available < command.quantity()) {
                // Demo contract: business rejection is terminal.
                Receipt rejected = new Receipt(
                    "REJECTED_NO_STOCK",
                    409, fingerprint, null, 0);

                receipts.put(operationKey, rejected);
                return rejected;
            }

            // The mutation and receipt are in one synchronized
            // region ONLY within this demo JVM.
            stock.put(
                stockKey, available - command.quantity());

            String resourceId = "R-"
                + command.tenantId()
                + "-" + command.operationId();

            Receipt applied = new Receipt(
                "APPLIED", 201, fingerprint,
                resourceId, command.quantity());

            receipts.put(operationKey, applied);
            return applied;
        }

        synchronized int available(
                String tenantId, String listingId) {
            return stock.getOrDefault(
                new StockKey(tenantId, listingId), 0);
        }

        synchronized int appliedReceiptCount() {
            int count = 0;
            for (Receipt receipt : receipts.values()) {
                if ("APPLIED".equals(receipt.state())) {
                    count++;
                }
            }
            return count;
        }

        synchronized int totalReceiptCount() {
            return receipts.size();
        }

        synchronized Receipt receipt(
                String tenantId, String operationId) {
            return receipts.get(
                new OperationKey(tenantId, operationId));
        }
    }

    static void validate(Command c) {
        if (c == null
                || c.tenantId() == null
                || c.operationId() == null
                || c.listingId() == null
                || c.tenantId().isBlank()
                || c.operationId().isBlank()
                || c.listingId().isBlank()
                || c.quantity() <= 0) {

            throw new IllegalArgumentException("Invalid command");
        }
    }

    static void writeUtf8(
            DataOutputStream out, String value)
            throws IOException {

        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    static String fingerprint(Command c) {
        try {
            ByteArrayOutputStream buffer =
                    new ByteArrayOutputStream();

            DataOutputStream out =
                    new DataOutputStream(buffer);

            out.writeInt(1);  // Fingerprint schema version.
            writeUtf8(out, "RESERVE");
            writeUtf8(out, c.tenantId());
            writeUtf8(out, c.listingId());
            out.writeInt(c.quantity());
            out.flush();

            MessageDigest digest =
                MessageDigest.getInstance("SHA-256");

            return java.util.HexFormat.of().formatHex(
                digest.digest(buffer.toByteArray()));

        } catch (IOException | NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    static Receipt send(
            ReservationService service,
            Command command,
            boolean loseAckAfterCommit) throws IOException {

        Receipt result = service.reserve(command);

        if (loseAckAfterCommit) {
            // Simulates ACK loss only AFTER the service committed.
            throw new IOException("SIMULATED_ACK_LOST_AFTER_COMMIT");
        }

        return result;
    }

    static List<Receipt> sendConcurrent(
            ReservationService service,
            List<Command> commands) throws Exception {

        int count = commands.size();
        ExecutorService workers =
            Executors.newFixedThreadPool(count);

        CountDownLatch ready = new CountDownLatch(count);
        CountDownLatch start = new CountDownLatch(1);

        try {
            List<Future<Receipt>> futures = new ArrayList<>();

            for (Command command : commands) {
                futures.add(workers.submit(() -> {
                    ready.countDown();
                    start.await();
                    return service.reserve(command);
                }));
            }

            if (!ready.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Workers did not become ready");
            }

            start.countDown();

            List<Receipt> results = new ArrayList<>();
            for (Future<Receipt> future : futures) {
                results.add(future.get());
            }
            return results;

        } finally {
            start.countDown();
            workers.shutdownNow();
        }
    }

    static void require(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        ReservationService service =
            new ReservationService();

        service.seed("T1", "L1", 3);

        Command opA = new Command(
            "T1", "OP-A", "L1", 1);

        // 1. Effect commits, response is lost.
        try {
            send(service, opA, true);
            throw new AssertionError("Expected ACK loss");
        } catch (IOException expected) {
            System.out.println("ACK_LOST_AFTER_COMMIT");
        }

        // 2. Same operation is retried after timeout.
        Receipt retryA = send(service, opA, false);

        require("APPLIED".equals(retryA.state()),
            "Retry must return APPLIED receipt");
        require(service.available("T1", "L1") == 2,
            "One command must decrement once");
        require(service.appliedReceiptCount() == 1,
            "One receipt for first logical command");

        System.out.println(
            "ACK loss retry: PASS, reservation="
                + retryA.reservationId());

        // 3. Sixteen simultaneous copies of one command.
        Command opB = new Command(
            "T1", "OP-B", "L1", 1);

        List<Command> repeated =
            new ArrayList<>();

        for (int i = 0; i < 16; i++) {
            repeated.add(opB);
        }

        List<Receipt> concurrent =
            sendConcurrent(service, repeated);

        for (Receipt receipt : concurrent) {
            require("APPLIED".equals(receipt.state()),
                "Duplicate must replay committed receipt");
            require(receipt.reservationId().equals(
                    "R-T1-OP-B"),
                "All duplicates must reference one resource");
        }

        require(service.available("T1", "L1") == 1,
            "Concurrent duplicates must decrement once");

        require(service.appliedReceiptCount() == 2,
            "Only two unique operations applied");

        System.out.println("16 concurrent duplicates: PASS");

        // 4. Reusing a key with changed payload is a conflict.
        Receipt conflict = service.reserve(
            new Command("T1", "OP-B", "L1", 2));

        require("IDEMPOTENCY_CONFLICT".equals(
                    conflict.state()),
            "Fingerprint mismatch must fail");

        require(service.available("T1", "L1") == 1,
            "Conflict must not alter inventory");

        System.out.println("Payload fingerprint conflict: PASS");

        // 5. Two DIFFERENT commands race for the last unit.
        Command opC = new Command(
            "T1", "OP-C", "L1", 1);
        Command opD = new Command(
            "T1", "OP-D", "L1", 1);

        List<Receipt> competing =
            sendConcurrent(service, List.of(opC, opD));

        long winners = competing.stream()
            .filter(r -> "APPLIED".equals(r.state()))
            .count();

        long rejected = competing.stream()
            .filter(r -> "REJECTED_NO_STOCK".equals(r.state()))
            .count();

        require(winners == 1 && rejected == 1,
            "One winner, one business rejection");

        require(service.available("T1", "L1") == 0,
            "No overselling of last unit");

        require(service.appliedReceiptCount() == 3,
            "Exactly three reservations were accepted");

        require(service.totalReceiptCount() == 4,
            "Four unique operation receipts, including rejection");

        System.out.println("Different-key last-unit race: PASS");
        System.out.println("Available=" +
            service.available("T1", "L1"));
        System.out.println("AppliedReceipts=" +
            service.appliedReceiptCount());
        System.out.println("TotalReceipts=" +
            service.totalReceiptCount());
    }
}
```

### 36.2. Running the program

```bash
javac IdempotentReservationLab.java
java IdempotentReservationLab
```

Illustrative output:

```text
ACK_LOST_AFTER_COMMIT
ACK loss retry: PASS, reservation=R-T1-OP-A
16 concurrent duplicates: PASS
Payload fingerprint conflict: PASS
Different-key last-unit race: PASS
Available=0
AppliedReceipts=3
TotalReceipts=4
```

Key takeaways:

- `OP-A` **committed, then lost its ACK**; retrying produced no second effect.
- Sixteen simultaneous deliveries of `OP-B` all observed the same resource.
- Reusing `OP-B` with a different quantity triggered **`CONFLICT`**.
- `OP-C` and `OP-D` are **two distinct intents**: at most one claimed the final unit.
- These receipts are durable **only inside the running JVM's memory**, not production storage.

### 36.3. Why does the demo use `synchronized`?

In the demo, one lock protects:

```text
Check receipt existence
Check available stock
Decrement stock
Insert final receipt
```

This creates an atomic critical section **for one JVM only**. It is simple and clear for demonstrating expected behavior before adding a database.

It **does not** solve:

- Multiple service instances/pods acting simultaneously.
- Process crashes wiping in-memory stock and receipts.
- Network partitions and primary failovers.
- `UNKNOWN` DB commit outcomes.
- Independent server/driver retries.
- Transactions spanning multiple storage engines.
- Outbox, CDC, and external payment effects.
- Receipt TTL and retention.
- Data backup and restore.
- Real tenant authorization.

When moving to NoSQL, replace the **in-memory critical section** with properly scoped transactions, conditional updates, or ledger protocols at the **authoritative database**—never leave `synchronized` around DB calls and assume the job is done.

## 37. Lab A: 100 sequential retries

Extend the Java program above:

```java
for (int i = 0; i < 100; i++) {
    Receipt result = service.reserve(opA);
    require("APPLIED".equals(result.state()),
        "Original result must be replayed");
}
```

Run after `OP-A` commits and verify:

```text
available does not decrease further
appliedReceiptCount does not increase
reservationId remains R-T1-OP-A
fingerprint remains unchanged
```

**Evidence to capture:** submission count, logical operation ID count, pre/post stock state, and receipt/effect counts.

Never merely print 100 lines of `HTTP 201`—those are **transport outcomes**, not proof that stored state remained unchanged.

## 38. Lab B: 100 concurrent clients sending one command

Change 16 to 100 in the fixture, keeping in mind:

- Avoid spawning unbounded threads in real environments.
- Keep the start barrier so requests overlap closely.
- Collect all results and receipt identities.
- Verify only one mutation executed.
- Verify zero `ConcurrentModificationException` or data races in the demo.
- When testing against a real DB, use multiple service instances and real connection pools.

Concurrency tests require **authoritative storage evidence**, not a local JVM cache returning identical responses.

## 39. Lab C: changing payload while keeping the same key

Test:

```text
K=(T1,RESERVE,OP-B), listingId=L1, qty=1 -> APPLIED
K=(T1,RESERVE,OP-B), listingId=L2, qty=1 -> CONFLICT
K=(T1,RESERVE,OP-B), listingId=L1, qty=2 -> CONFLICT
```

These semantically meaningful changes must produce distinct fingerprints. Never silently overwrite the stored fingerprint to “let the new request through.”

Also test:

```text
HTTP JSON key order changes.
Whitespace changes.
TraceId changes.
```

When the canonical business payload is unchanged, the fingerprint must remain identical per contract—raw JSON byte differences must never trigger false conflicts.

## 40. Lab D: losing responses at multiple points

Fault locations:

```text
F0: before server accepts command
F1: after validation, before DB transaction
F2: during transaction, commit unknown
F3: after confirmed DB commit, before API response
F4: after API sends response, before client receives
F5: after event delivered to consumer, before consumer ACK
```

For each point:

1. State whether the command could have committed.
2. Identify the authoritative source evidence.
3. Specify which `operationId` retries must use.
4. State where reconciliation happens.
5. Analyze whether duplicate effects are possible.
6. Analyze whether dropped effects are possible.
7. Define the expected response/error contract.

**F3/F4** are critical: the client times out even though the mutation committed. **F2** can be `UNKNOWN` even to the server depending on the engine and connection state.

## 41. Lab E: comparing flawed vs. sound designs

**Flawed design:**

```text
Read dedup key from cache.
If not present:
    decrement inventory counter.
    write dedup key to cache.
```

Inject crash:

```text
decrement succeeded
worker crashes
dedup key not written
retry decrements again
```

Evidence:

```text
one logical key
two decrements
one/few cache markers
```

**Conditionally sound design:**

```text
Atomic authority boundary:
    commit inventory mutation + unique receipt
```

or a reconcilable protocol where cross-record atomicity is unsupported. Compare both under the exact same injected crash.

Never try to patch the anti-pattern simply by raising cache TTL or replication—**the crash window between writing the effect and writing the marker remains open**.

## 42. Lab F: stale replica responses

Create:

```text
Authority receipt: APPLIED
Replica/cache receipt: NOT_FOUND
Client retries same command
```

Expectations:

- Zero second effect thanks to authority-side unique/conditional guards.
- API never concludes `NOT_APPLIED` from a stale `NOT_FOUND`.
- Falls back to authoritative lookup or returns `UNKNOWN`.
- Eventual view converges after replication lag.
- Traces record the read path and observed checkpoint.

Distinguish:

```text
Duplicate found in stale cache?
```

from:

```text
Effect uniquely enforced at authoritative write point?
```

Only the latter protects races during cache misses or replica lag.

## 43. Lab G: retrying after a server restart

In the in-memory simulation, restarting the program **loses all receipts**. That is an intentional limitation.

In a DB integration lab:

1. Send a command and confirm a durable receipt exists.
2. Kill and restart the **application process** without wiping the DB.
3. Retry the same key and payload against the fresh instance.
4. Verify identical result and zero second effect.
5. On DB failover, verify the storage durability and consistency contract.
6. When restoring from an older backup, evaluate receipt retention and log-replay coverage.

What must be proven is that **idempotency outlives application processes**, not merely a static map inside one JVM.

## 44. Lab H: idempotency under resource limits

Suppose the service is overloaded:

```text
request times out at gateway
database command may still be running
retry arrives while first request is in flight
```

Expectations:
- Same-key requests serialize or atomically deduplicate.
- Never queue unboundedly on one key.
- Never spawn dozens of competing DB commands.
- Return bounded waits or in-progress status.
- Include `Retry-After` / backoff per contract.
- Prevent timeout storms on hot partitions.
- Measure goodput as **unique confirmed reservations/s**, not DB attempts/s.

Idempotency ensures safety without guaranteeing latency—verify liveness and backpressure too.

## 45. Lab I: zero stock and terminal rejections

Setup:

```text
available=1
op-A requests quantity=2 -> REJECTED_NO_STOCK
```

Retry the same key even after another command restocks; under this lesson's contract:

```text
op-A still -> REJECTED_NO_STOCK
new op-B -> can reserve after restock, if policy allows
```

A business rejection recorded in a receipt is not a transport failure. Clients should not repeatedly hammer a business-rejected payload the way they retry `503`.

If a product chooses a different contract for transient preconditions, update both **spec and test oracle** explicitly rather than letting deployments diverge.

## 46. Lab J: receipt retention expiration

Simulate by deleting receipt `op-A` and re-delivering the old command.

Questions:

- Does a duplicate effect occur?
- Do unique entity/business IDs block it?
- Do revision guards block it?
- Does the status lookup API break?
- Can queues or CDC replay older than the TTL?
- When compliance forces receipt deletion, what duplicate guard remains?

In production, never delete receipts on live data to test this. Use an isolated test DB or simulate TTL using synthetic operation IDs. The goal is proving **`retention window > exposure window`**, not merely that TTL “runs.”

## 47. Lab K: canonicalization version changes

Suppose API v1 sends:

```json
{"listingId":"L1","quantity":1}
```

API v2 sends:

```json
{"quantity":1,"listingId":"L1","clientNote":null}
```

If `clientNote` does not affect the business outcome, both carry the same logical meaning. If `clientNote` is audited and meaningful, omitting it from the fingerprint is wrong.

Requirements:

- Versioned fingerprint schemas.
- Exclude trace/retry transport metadata.
- Define null vs. missing vs. default semantics per contract.
- Keep older canonicalizers for receipts within the retention window, or migrate receipts.
- Test Unicode, numeric precision, and nested arrays.
- Never swap digest algorithms without storing the version.

If fingerprints cannot be compared across versions, return a clear `INCONCLUSIVE`/`CONFLICT`—never blindly re-apply the effect.

## 48. Lab L: one command across two event-delivery layers

Model:

```text
HTTP client retries command.
DB commits once.
Outbox publisher delivers event twice.
Projection consumer retries event.
```

Oracle:

```text
unique source business effects = 1
outbox logical event IDs for this transition = 1
delivery attempts may be >=2
unique consumer-projection effect = 1
```

If consumers maintain multiple projections, verify scope per `(consumerId,eventId)`. Inspect:

- Applied-event ledgers.
- Source revisions.
- Target revisions.
- Delete propagation.
- Crashes after target write before broker ACK.
- Checkpoint gaps.
- Replay after restore.

**Preventing duplicate POSTs** does not prove **preventing duplicate CDC effects**; they are separate boundaries.

## 49. Lab M: distinct requests racing for the last unit

```text
Available = 1.
op-A -> reserve qty 1.
op-B -> reserve qty 1.
```

Both carry **different idempotency keys** because they are genuinely different requests. At most one may succeed when overbooking is forbidden.

Requirements:
- CAS / conditional updates.
- Unique reservation identities.
- Monotonic versions.
- Deterministic business rejections.
- Never mistake same-key dedup for stock checking.

A system that suppresses duplicates cleanly yet lets two distinct intents claim the last unit still **fails overall**. This separates **per-operation idempotency** from **cross-operation concurrency safety**.

## 50. Lab N: retried delete/cancel requests

Command:

```text
Cancel reservation R1, operationId=C-77
```

Test:
- Multiple retries.
- Cancelling an already-cancelled `R1`.
- Cancel racing with payment capture.
- Cancel retry after TTL.
- Late `RESERVED` event arriving after `CANCELED`.
- Another `RESUME` or `REBOOK` command at a newer revision.

Invariants:
- A cancellation restores inventory **at most once**.
- Never release twice and inflate `available`.
- Old reservation events never resurrect cancelled bookings.
- Refunds/fees apply only per business receipt, never blindly retried.

Raw `DELETE` may be idempotent on “record absent,” whereas **business cancel workflows with side effects** need dedicated receipts.

## 51. Lab O: retried payment captures

Payment request:

```text
Capture payment order O1, providerKey=PAY-O1-CAPTURE1
```

Possible sequence:
- DB records intent.
- PSP captures funds.
- HTTP response drops.
- App retries.
- PSP returns the same capture receipt if provider idempotency supports it.
- Internal ledger needs a consistent receipt.

Sample invariants:
- One logical capture has one provider reference.
- Captured amount never exceeds approved rules.
- Refunds use unique operation IDs.
- Never infer payment failure from a timeout.
- Reconcile against the PSP ledger if the local DB lacks a receipt.

**Never capture real money** in practice labs. Use a sandbox provider or deterministic fake adapter, and never assume every PSP shares identical retention or capture idempotency semantics.

## 52. Lab P: batch writes with partial outcomes

A batch:

```text
op-A, op-B, op-C, op-D
```

DB returns:

```text
processed: A, B
unprocessed: C, D
```

The client must:
- Keep stable IDs.
- Retry specifically `C` and `D` per API semantics.
- Never re-emit non-idempotent `A` and `B` blindly.
- If retrying the entire batch, deduplicate per operation at the authority.
- Reconcile logical effects and receipts.
- Never treat an HTTP 200 on the batch call as proof every item succeeded.

A batch is **not atomic or exactly-once by default**, even with ordered execution flags.

## 53. Lab Q: schema evolution and older responses

A receipt stores:

```text
responseSchemaVersion=v1
responseBody={ "reservationId": "R1" }
```

After deploying API v2, clients expect additional fields.

When replaying the same `operationId` from v1/v2 clients, choose one strategy:
- Replay the original v1 status/body verbatim;
- Transform the receipt result to v2 without losing meaning;
- Return resource status per negotiated version.

Never create a new reservation merely because the response schema changed. Test across rolling deployments and app rollbacks.

## 54. Lab R: multi-tenant authorization

Given:

```text
T1 operationId=RES-77
T2 operationId=RES-77
```

Verify:
- Both can be valid scoped operations.
- T1 cannot fetch T2's receipt or response.
- `tenantId` binds from trusted identity.
- Identical keys across tenants do not collide if the contract scopes by tenant.
- Receipt lookups never reveal existence for another tenant.
- Logs and traces never expose raw payment or user PII.
- Quotas and rate limits apply per tenant.

A security breach is an **overall FAIL** even if zero duplicate stock deductions occurred.

## 55. Lab S: stalled two-phase receipts

If the architecture uses `IN_PROGRESS`:

```text
op-A receipt state=IN_PROGRESS, owner=worker-1, leaseEpoch=5
worker-1 crashes.
worker-2 takes over epoch=6.
```

Verify:
- `worker-1` cannot commit after `worker-2` takes ownership.
- `worker-2` inspects source business effects before retrying.
- `IN_PROGRESS` never stays stuck forever.
- If the effect already committed, status advances cleanly to `APPLIED`.
- If commit is `UNKNOWN`, never blindly apply a new effect.
- Leases do not replace database-side fencing.
- A reconciler monitors oldest pending age.

This pattern is far more complex than committing a final receipt atomically and should be chosen only for long-running workflows.
## 56. Moving the Java simulation to real NoSQL

The simulation uses a single-JVM lock. In a real distributed system, determine:

```text
Where is the authoritative write boundary?
What operation enforces uniqueness under concurrency?
Can receipt and business effect commit atomically?
How is an unknown commit reconciled?
Can the same command be replayed across regions/restarts?
What if a service or database fails over mid-write?
```

Never cite a passing `synchronized` demo as proof that MongoDB, DynamoDB, Cassandra, or Redis automatically exhibits the same behavior. For every engine, design data models and fault tests matching its concrete semantics.

## 57. MongoDB: transaction design with receipts

Collection layout:

```text
inventory:
    _id = tenantId + ":" + listingId
    available
    revision

reservations:
    _id = stable reservationId
    tenantId
    listingId
    quantity
    status
    operationId

operations:
    _id = scoped operation identity
    payloadFingerprint
    state
    reservationId
    responseStatus
    responseSchemaVersion
    createdAt

outbox:
    _id = stable business eventId
    type
    aggregateId
    revision
```

Enforce unique indexes matching real business identities (e.g., unique `(tenantId,operationType,operationId)` if not encoded directly into `_id`).

In a MongoDB deployment/version supporting transactions across the relevant collections and shards, the conceptual flow is:

```text
start transaction with supported session/read/write concerns
    prior = find operation receipt by scoped key

    if prior exists:
        if fingerprint mismatch:
            return conflict after transaction-safe handling
        return prior receipt

    update inventory
        where available >= quantity
        and owner/tenant conditions
        increment revision/decrement available

    if no inventory record matched:
        insert terminal REJECTED receipt under chosen contract
    else:
        insert reservation with stable ID
        insert final APPLIED receipt
        insert corresponding outbox event

commit transaction
```

**Implementation details to verify:**

- Read/write concerns and transaction retry behavior for your driver and server version.
- Unique index scope, collation, and partial-index semantics.
- Retry the whole transaction on transient conflicts without changing `operationId`.
- If `commitTransaction` returns **`UNKNOWN`**, never re-trigger external side effects; use driver commit-retry semantics and authoritative receipt reconciliation.
- A unique-key collision can signal either a duplicate command or a payload conflict; look up the receipt.
- Never treat an eventual cache or secondary `NOT_FOUND` as proof of absence.
- Transactions have time, size, and scope limits; never place an external PSP call inside a DB transaction assuming both commit atomically.

If transactions cannot cover the real workload's data layout, change the data model or adopt a durable saga and reconciliation protocol.

## 58. MongoDB: Java pseudocode example

This is **illustrative pseudocode**, not copy-paste production code, because exact APIs and error labels depend on the MongoDB Java Driver:

```java
// PSEUDOCODE: implement with correct driver and error labels.
Result reserveWithTransaction(Command c) {
    String key = scopedOperationKey(c);
    String fingerprint = canonicalFingerprint(c);

    return mongoTransaction(session -> {
        var prior = operations.findByKey(session, key);

        if (prior != null) {
            return compareAndReplay(prior, fingerprint);
        }

        var inventoryResult = inventory.conditionalDecrement(
            session, c.tenantId(), c.listingId(), c.quantity());

        if (!inventoryResult.applied()) {
            operations.insertTerminalReceipt(
                session, key, fingerprint, "NO_STOCK");
            return rejectedResult();
        }

        String reservationId = stableId(c);
        reservations.insert(session, reservationId, c);
        operations.insertAppliedReceipt(
            session, key, fingerprint, reservationId);
        outbox.insert(session,
            eventId(c), "ReservationCreated", reservationId);

        return appliedResult(reservationId);
    });
}
```

Scenarios to test:
- Two same-key requests hitting two Java instances.
- Two different-key requests racing for one unit.
- DB primary election after writes before commit response.
- Transaction conflicts and unique-constraint deduplication.
- Commit `UNKNOWN`.
- Duplicate outbox deliveries.
- Retries after app restarts.
- Replays across schema versions.

If you have unique receipts yet execute the inventory decrement outside the transaction, tests will expose the unresolved race.

## 59. MongoDB: retryable writes vs. business idempotency

MongoDB and its drivers support **retryable writes**, scoped to specific commands, conditions, session/transaction states, and deployment topologies.

That feature does not automatically prevent:
- Clients generating a new `operationId` on retry.
- Apps issuing two different commands for one business intent.
- Double external payment captures.
- Outbox consumers applying duplicate effects.
- Application transactions re-executing external non-DB side effects.
- Receipt retention expiring sooner than replay windows.

Therefore, you still need business `operationId`s, unique receipts/conditional guards, `UNKNOWN` commit reconciliation, and invariant/ledger tests. Driver retries are **one technical layer**, not an end-to-end business contract.

## 60. DynamoDB: conditional item writes and transactions

A model:

```text
PK=TENANT#T1, SK=INVENTORY#L1
    availableUnits=3, revision=10

PK=TENANT#T1, SK=OPERATION#RESERVE#OP-A
    fingerprint=..., state=APPLIED, reservationId=...

PK=TENANT#T1, SK=RESERVATION#R-T1-OP-A
    quantity=1, status=RESERVED
```

Design `TransactWriteItems` to:
1. `Put` the operation receipt conditioned on key non-existence.
2. `Update` inventory conditioned on `availableUnits >= quantity`.
3. `Put` the reservation conditioned on non-existence.

**Transaction action pseudocode:**

```text
TransactWriteItems:
  Put receipt:
      condition: attribute_not_exists(PK) and
                 attribute_not_exists(SK)

  Update inventory:
      availableUnits = availableUnits - :qty
      condition: availableUnits >= :qty

  Put reservation:
      condition: attribute_not_exists(PK) and
                 attribute_not_exists(SK)
```

Verify exact API constraints and expression syntax per item and key. If everything fits inside the supported transaction and commits, receipt and effect exist together.

When an action fails due to a duplicate receipt:
- Never assume it automatically means out-of-stock.
- Look up the receipt within the authenticated scope.
- Compare fingerprints.
- Replay `APPLIED`/`REJECTED` or return `CONFLICT`.
- Never use an eventual GSI to prove absence.
- On `UNKNOWN` transaction outcomes, look up and reconcile receipts rather than minting a new key.

## 61. DynamoDB: terminal failure receipts need dedicated design

If the transaction above aborts because `availableUnits < quantity`, **the entire transaction rolls back**. Consequently, any `Put receipt(REJECTED)` inside that same transaction is also discarded.

If the practice contract requires:
```text
Same operationId that got NO_STOCK must keep returning NO_STOCK
```
you must add a separate concurrency-guarded branch to persist terminal rejections or use another state-machine/aggregate model.

Options:
- Persist only terminal validation failures while treating `NO_STOCK` as a retryable precondition per revised contract (updating tests accordingly).
- Record durable rejection receipts when stock is out, guarded and reconciled across paths.
- Serialize per-key reservation decisions inside an authoritative aggregate/protocol.

**Never claim an aborted transaction still wrote a receipt inside itself.** That is exactly where a `same key after restock` test catches mismatches between spec and implementation.

## 62. DynamoDB: service tokens do not replace long-lived receipts

DynamoDB offers idempotency for certain transaction APIs via a **client request token with specific time windows and rules**. Consult exact API docs for version limits, durations, and payload-mismatch behavior.

Never rely solely on service tokens to protect:
- Payment callbacks arriving hours or days later.
- Historical CDC replays.
- Restores from older snapshots.
- Client retries past the token window.
- A business intent spanning multiple API requests or external systems.

Long-lived business commands require a **durable operation receipt/ledger with planned retention**. SDK tokens are an extra layer, not a complete replacement.

## 63. DynamoDB: batch APIs and idempotent writes

`BatchWriteItem` is not `TransactWriteItems`:
- It can return `UnprocessedItems`.
- It lacks per-item conditional expressions matching single-item/transactional APIs.
- It enforces distinct item/byte limits.
- Retrying subsets must be safe.
- Unconditional puts can overwrite newer versions if misused.

Never use plain `BatchWriteItem` to implement a reservation needing atomic conditional stock deduction plus receipt persistence.

## 64. Cassandra/ScyllaDB: per-partition LWT and limits

Cassandra/ScyllaDB offers CQL conditional writes/LWT within engine- and version-supported scope. They allow a single writer to win on **one properly designed logical key/partition**.

However:
- `INSERT receipt IF NOT EXISTS` on partition P1, and
- `UPDATE inventory ...` on partition P2

do **not** become an atomic multi-partition business transaction merely because both use LWT or sit inside a `BATCH`.

Options:
- Keep invariants inside **one authoritative aggregate/partition** guarded by CAS/LWT.
- Move the atomic decision to a service/DB supporting the needed scope while Cassandra stores ledgers/projections.
- Use an idempotent operation ledger + saga/reconciliation.
- Bound conflict domains and key cardinality.

Avoid storing unbounded `appliedOperationIds` forever in one partition, which creates oversized partitions and LWT overhead; plan retention.

## 65. Cassandra/ScyllaDB: a ledger alone does not guard inventory

Illustrative layout:

```text
reservations_by_operation:
    partition key (tenantId, operationId)
    listingId, quantity, state, version

availability_by_listing:
    partition key (tenantId, listingId)
    dateBucket, state, version
```

Claiming a unique reservation ID via conditional insert is **not enough** to protect one open spot when two different operation IDs compete.

You need a **single authoritative availability decision**—such as a per-listing/date slot owner, a conditional aggregate, or a ledger using an appropriate strong-decision protocol.

If availability is an eventual projection, tests must distinguish:
- Authoritative acceptance.
- Read-model lag.
- Replayed events.
- Projection convergence.
- Business invariants at the authority.

Never use non-idempotent counter increments/decrements without receipts: if the counter updates and the marker fails before committing, retries double-apply.

## 66. Cassandra/ScyllaDB: timestamps, TTLs, and stale replays

An old update replayed with a **newer timestamp** can overwrite newer state under last-write-wins conflict resolution.

Requirements:
- Source revisions and `operationId`s.
- Fencing and conditional acceptance.
- Never use consumer replay time as business commit ordering.
- Keep tombstones/TTL retention longer than replay windows.
- Test network partitions and repair.
- Reconcile ledgers and unique receipts.

LWT timeouts can leave outcomes `UNKNOWN`: never reissue with a new key. Read consistency and repair topology affect receipt visibility.

## 67. Redis: Lua scripts for atomic dedup + mutation

On a single Redis instance, a Lua script checks the receipt and decrements the counter **atomically within Redis execution**. In Redis Cluster, keys in the script must satisfy **hash-slot constraints**.

Example keys sharing a hash tag:

```text
KEYS[1] = "{listing:T1:L1}:available"
KEYS[2] = "{listing:T1:L1}:receipt:OP-A"
```

Arguments:

```text
ARGV[1] = payload fingerprint
ARGV[2] = quantity
ARGV[3] = stable reservationId
ARGV[4] = retention milliseconds
```

Illustrative script:

```lua
local oldFingerprint =
    redis.call("HGET", KEYS[2], "fingerprint")

if oldFingerprint then
    if oldFingerprint ~= ARGV[1] then
        return {"CONFLICT"}
    end

    local prior = redis.call("HGET", KEYS[2], "result")
    return {"REPLAY", prior}
end

local quantity = tonumber(ARGV[2])
local available = tonumber(
    redis.call("GET", KEYS[1]) or "0"
)

if quantity == nil or quantity <= 0 then
    return {"INVALID"}
end

if available < quantity then
    redis.call(
        "HSET", KEYS[2],
        "fingerprint", ARGV[1],
        "result", "REJECTED_NO_STOCK"
    )
    redis.call("PEXPIRE", KEYS[2], ARGV[4])
    return {"REJECTED_NO_STOCK"}
end

redis.call("DECRBY", KEYS[1], quantity)

redis.call(
    "HSET", KEYS[2],
    "fingerprint", ARGV[1],
    "result", ARGV[3]
)
redis.call("PEXPIRE", KEYS[2], ARGV[4])

return {"APPLIED", ARGV[3]}
```

**This is an illustrative script**—review input/type/expiry handling and deployment behavior before production use. Specifically:
- All keys must map to the same Redis Cluster slot.
- Validate types and arguments **before any mutating command**; a runtime error mid-Lua script does not automatically roll back earlier writes in that script.
- `PEXPIRE` must receive a valid TTL covering the replay window.
- Long scripts block the Redis event loop.
- Redis memory eviction can drop receipts prematurely.

Atomic execution does not guarantee **durability across failovers** under RDB/AOF/replication settings, nor does it commit atomically with an external database or payment provider.

## 68. Redis: a cache marker is insufficient when effects live elsewhere

Suppose Redis holds only a dedup key while authoritative inventory lives in MongoDB:

```text
Redis key OP-A exists.
MongoDB inventory decremented.
```

If Redis evicts or expires the key, a retry decrements MongoDB a second time. Because both systems do not share an atomic durable boundary, deduplication is unreliable.

If Redis is the sole authority, test persistence, replication, failover durability, and disable eviction policies that drop receipts early. If Redis is a cache, use it to **shed duplicate load**, while keeping unique/conditional guards at the authoritative database.

## 69. Primitive selection table by scope

| Engine | Useful primitives | Dangerous boundaries | Evidence |
| --- | --- | --- | --- |
| MongoDB | Unique index + transaction/conditional update | Commit `UNKNOWN`, external PSPs | Zero duplicates across primary elections |
| DynamoDB | `ConditionExpression`, `TransactWriteItems` | Eventual GSIs, abort/rejection semantics, token TTL | Single stock decision, receipt, no double effect |
| Cassandra/ScyllaDB | Per-partition LWT/CAS, ledgers | Cross-partition invariants, counters/tombstones | Unique command + stock invariant |
| Redis | Atomic Lua/Functions execution | Failover persistence, eviction, Cluster slots | Replay, durability, zero duplicates |
| Queue/CDC | Event IDs, markers, checkpoints | At-least-once + crash before ACK | Single consumer effect |
| Payment provider | Provider idempotency key + receipt | Provider windows, external settlement | Single capture per logical intent |

No primitive alone yields **end-to-end exactly-once delivery across all networks and stores**. The achievable target is **at-least-once retries + durable idempotent business effects + reconciliation**.

## 70. Cross-region active-active: two writers may receive the same command

Suppose two regions:

```text
Region A receives OP-A.
Region B receives OP-A at the same moment.
```

If deduplication is purely local, both observe `NOT_FOUND` and commit.

Requirements:
- Single authority per key/tenant/epoch.
- Global coordination or conditional writes with matching semantics.
- Deterministic routing and fencing.
- Conflict resolution that preserves business invariants.
- Receipt replication with sufficient consistency.
- Bounded failover and reconciliation.

Never rely on eventual replication of receipt IDs to guarantee **one global winner** when both regions accept independent writes.

## 71. Offline client queues and multi-day replays

A mobile app might queue:

```text
operationId=OP-42
intent=reserve listing L1
queuedAt=day 1
deliveredAt=day 3
```

Requirements:
- Command expiration policies.
- Stable keys across retries (never mint new keys).
- Current stock and revision checks.
- Auth renewal and user consent checks.
- Sufficient receipt retention.
- `EXPIRED_COMMAND` responses where appropriate.
- Never use a 15-minute dedup TTL when offline queues replay two days later.

## 72. `TraceId` is not an idempotency key

If a gateway generates a fresh ID on each HTTP retry:

```text
Frontend operationId: OP-1
Gateway attemptId 1: GW-11
Gateway attemptId 2: GW-22
```

The backend must deduplicate by `OP-1`, not `GW-11` or `GW-22`.

- `operationId` identifies the logical intent.
- `attemptId` identifies the physical request attempt.
- `traceId` links observability and correlation.
- Each ID has its own scope and retention.

Propagate all cleanly and protect against client-forged tenant IDs.

## 73. Replaying old responses after state has moved on

```text
OP-CREATE committed -> R1 RESERVED
OP-CANCEL committed -> R1 CANCELED
Client retries OP-CREATE
```

If the API replays the original outcome, it returns the receipt showing R1 was created even though the current state is `CANCELED`; a `GET` on the resource reflects `CANCELED`.

If the API returns current state, it reports `CANCELED`. Neither creates a new effect, yet their **response semantics differ**. Choose the contract explicitly, and never let a retried `CREATE` overwrite a newer cancellation.

## 74. Fingerprint collisions, encoding, and privacy

SHA-256 over a canonical command has negligible collision risk, yet:
- Use versioned encoding.
- Avoid delimiter ambiguity.
- Exclude transport fields.
- Never treat digests as identity authentication.
- Low-entropy domain inputs inside hashes can be guessed.
- Store fingerprints/receipts with proper access controls.
- Never leak another user's raw payload inside conflict responses.

## 75. Idempotency does not cure every bug

A system can always return the same receipt and still fail by:
- Recording the wrong quantity in the receipt.
- Allowing negative stock via two distinct `operationId`s.
- Dropping outbox events.
- Issuing two refunds under different keys.
- Letting stale events overwrite newer state.
- Breaking tenant authorization.
- Losing receipts during failover.
- Setting receipt TTL too short.

Acceptance therefore spans idempotency, business invariants, durability, authorization, projections, recovery, and load.

## 76. Combining idempotency with optimistic concurrency control

Command:

```text
operationId=OP-9
expectedRevision=17
newStatus=CONFIRMED
```

The first attempt commits rev 18, then loses the ACK. The retry still carries `expectedRevision=17`; raw CAS alone fails unless prior receipts are checked first.

Required logic:
1. Deduplicate by `operationId`.
2. If prior receipt is `APPLIED`, replay rev 18.
3. If absent, verify precondition `expectedRevision`.
4. Commit business effect + receipt atomically.
5. Never auto-bump `expectedRevision` on retry.

**A CAS failure on retry does not mean the initial command FAILED.**

## 77. Downstream event redelivery

Event:

```json
{
  "eventId": "EVENT-001",
  "type": "ReservationCreated",
  "reservationId": "R-OP-A",
  "sourceRevision": 11
}
```

A projection consumer receives it twice. Running a bare `INCR reservationCount` corrupts totals. Requirements:
- Consumer-scoped applied `eventId`.
- Atomic target effect + marker, or a reconciler.
- Monotonic source revision checks.
- Checkpointing only after durable target writes.
- Gap and out-of-order handling.
- Tombstones and rebuilds.

Measure **effect multiplicity**, not merely delivery counts.

## 78. Snapshot/restore can lose committed receipts

```text
T0 snapshot.
T1 OP-A committed, receipt APPLIED.
T2 crash.
T3 restore only snapshot T0.
T4 client retries OP-A.
```

The restored DB lacks T1's receipt. If a PSP already captured payment, a retry can double-charge.

Use PITR/CDC replay, external receipt reconciliation, explicit recovery cuts/RPOs, and quarantine `UNKNOWN` commands. A byte-valid snapshot does not guarantee duplicate safety after restore.

## 79. Receipt retention and privacy

Receipts hold tenant/user IDs, payload digests, business IDs, or payment references. Manage:
- Data classification.
- Legitimate retention periods.
- Scoped access controls.
- Redacted logs free of raw PII/tokens.
- Backup/restore policies.
- Data-erasure lifecycles.
- Alternative anti-replay guards if receipts must be purged early.

Never retain entire raw request bodies forever merely for retry deduplication.

## 80. At-most-once is not enough: liveness matters

A system returning `IN_PROGRESS` forever causes zero duplicates yet completes zero business work.

Verify:
- Valid commands reach terminal `APPLIED` or `REJECTED`.
- Pending items have owners, leases, and reconcilers.
- Deadlines and status APIs exist.
- Oldest unresolved age is monitored and alerted.
- Locks are never held indefinitely.
- Backpressure and rate limits protect capacity.

At-most-once effects and eventual resolution are **two independent gates**.

## 81. Fault matrix by commit timing

| Fault | Might commit? | Evidence | Action |
| --- | --- | --- | --- |
| Rejected by validation before DB | No if no effect ran | Validation outcome | Never retry unchanged |
| Connection refused before send | Usually unsent; verify boundary | Transport/authority | Retry with same key |
| Timeout while server running | Yes | Receipt/logs | Reconcile |
| Primary election after commit | Yes | Durable receipt | Lookup |
| DB committed, API ACK lost | Yes, actually `APPLIED` | Receipt | Replay |
| Consumer crash before effect | Not at target yet | Applied ledger | Retry same event |
| Consumer crash after effect before ACK | Yes | Target marker | Deduplicate |
| Marker-only commit | Effect may be missing | Business state | Incident |
| Effect-only commit | Receipt may be missing | Ledger/versions | Incident |
| Retry after TTL expiry | Committed in the past | Business ID/ledger | Never blindly re-apply |
| Stale snapshot restore | External effect may exist | PITR/provider | Reconcile |
| Concurrent writes in two regions | Two commits may occur | Global owner | Fence |

Never treat a timeout or exception class alone as proof of non-commit.

## 82. Metrics for proving idempotency

```text
logical_commands_received_total
physical_write_attempts_total
idempotency_receipt_created_total
idempotency_replay_total
idempotency_payload_conflict_total
operation_unknown_total
operation_unknown_age_seconds
duplicate_business_effect_confirmed_total
inventory_invariant_violation_total
cdc_redelivery_total
receipt_without_effect_total
effect_without_receipt_total
```

Never add raw `operationId` as a metric label (high cardinality and PII risk). Aggregate by operation class, endpoint, tenant cohort, region, and outcome; use access-controlled traces for per-command investigation.

## 83. Goodput is not DB attempt count

Example:

```text
1000 logical commands/s
3000 physical attempts/s
950 confirmed unique effects/s
30 business rejections/s
20 unresolved commands/s
```

\[
Goodput=\frac{\mathrm{ConfirmedCorrectUniqueEffects}}{\Delta t}
\]

Here goodput is 950 effects/s (once receipts are verified), not 3,000. Measure time-to-terminal-receipt, retry amplification, DB load, p95/p99, reconciliation lag, and duplicate violations.

## 84. HTTP responses for duplicate, in-progress, and unknown states

| Case | Sample response | Client |
| --- | --- | --- |
| Newly committed | `201`/`200` + receipt | Store result |
| Exact duplicate | Replay `201`/`200` | Do not mint new intent |
| Same key, different payload | `409 Conflict` | Stop; fix payload or use new key |
| In progress | `202` + status URL/`Retry-After` | Bounded polling |
| Authority unavailable / `UNKNOWN` | `503`/`202` per contract | Keep key, reconcile |
| Business rejection | `409`/`422` per contract | Never retry blindly as transient |
| Invalid key/body | `400`/`422` | Never retry unchanged |
| Unauthorized | `401`/`403` | Never expose receipts |

Exact status codes depend on API style; what matters is never returning success before durability guarantees hold.

## 85. Multi-layer retry storms

```text
client retries × gateway retries × service retries × driver retries
```

Define a single retry owner, per-command deadlines, max attempts, exponential backoff with jitter, circuit breakers/bulkheads, rate budgets, `Retry-After`, and receipt lookup before expensive mutations. Idempotency prevents data corruption, **not duplicate load**.

## 86. Key reuse after retention expiry

Operation key `OP-1` was used last month, its receipt expired, and now the client reuses `OP-1` for a new intent—or an old retry arrives late; the system may confuse them.

Enforce high-entropy keys, proper scoping, creation epochs/deadlines, unique IDs, and clear replay/retention windows. Never use counters that reset after app reinstalls without namespaces.

## 87. API and codec version changes

A deployment may change field defaults, monetary units, canonicalizers, response schemas, or TTLs. Test:

```text
v1 request commits
v2 handles retry of same logical command
v2 does not create second effect
v1 still reads receipt after rollback if required
```

Never re-apply a mutation merely because the new code failed to parse an old receipt schema; that is a compatibility bug.
## 88. Idempotency test matrix

For each case below, record:
- `logicalOperationId` and request/attempt IDs.
- Initial authoritative state.
- Fault-injection point and timeline.
- Final authoritative state.
- Durable operation receipts.
- Business effects and downstream effects.
- Expected result per contract.
- `PASS`/`FAIL`/`INCONCLUSIVE`.

Not every test should use fault injection on production. Use isolated test clusters, synthetic keys, and approved scopes.

| ID | Scenario | Required outcome |
| --- | --- | --- |
| T01 | Single valid reservation | One effect, one receipt |
| T02 | Same request sent twice sequentially | Same resource, one effect |
| T03 | Same request sent 100 times | Effect multiplicity = 1 |
| T04 | 16 concurrent clients, same key | At most one committed effect |
| T05 | 100 concurrent clients across multiple pods | Distributed unique guard holds |
| T06 | Same key, quantity changed | Fingerprint conflict, zero effect |
| T07 | Same key, listing changed | Conflict |
| T08 | JSON field order changed | Canonically equivalent if contract allows |
| T09 | Whitespace/`traceId` changed | No false conflict |
| T10 | Null vs. missing semantically distinct | Fingerprint distinguishes |
| T11 | Unicode equivalent under canonical schema | Stable fingerprint |
| T12 | Different monetary decimal/scale | Amount semantics preserved |
| T13 | Same key across two tenants | Scopes stay isolated |
| T14 | Unauthorized receipt lookup | Zero data leaked |
| T15 | Timeout before server receives | Same-key retry safe |
| T16 | Timeout after DB commit | Receipt replayed |
| T17 | Lost ACK before HTTP client receives | One effect |
| T18 | Timeout with `UNKNOWN` commit | Do not assume failed; reconcile |
| T19 | Primary failover after commit | Acknowledged effect preserved per durability |
| T20 | App restart then retry | Durable receipt survives |
| T21 | Multiple app replicas, local cache miss | DB authority guard holds |
| T22 | Stale replica receipt `NOT_FOUND` | Zero double effect |
| T23 | Same key currently `IN_PROGRESS` | Bounded wait/status, no double commit |
| T24 | Worker dies after marker, before effect | Incident/recover without lost effect |
| T25 | Worker dies after effect, before marker | Zero duplicate after replay |
| T26 | Durable marker and effect atomic | No half-committed state |
| T27 | Receipt expires prematurely | Safety gate `FAIL` |
| T28 | Replay past expected retention | Expired-command or business guard holds |
| T29 | Key reused within window | Conflict/replay per contract |
| T30 | Same key rejected, restocked later | Consistent contract |
| T31 | Two distinct keys race for last unit | One winner, zero oversell |
| T32 | Multiple keys with `quantity > remaining` | Stock never negative |
| T33 | Concurrent CAS retries | Accurate versions and receipts |
| T34 | New command after cancel | Valid state machine |
| T35 | Duplicate cancel | Inventory released once |
| T36 | Late create event after cancel | No resurrection |
| T37 | Duplicate outbox publication | One downstream effect |
| T38 | Consumer crash before ACK | Idempotent replay |
| T39 | Consumer marker without effect | Detected |
| T40 | Consumer effect without marker | Detected/reconciled |
| T41 | CDC replay with gap | Never marked false `PASS` |
| T42 | Out-of-order distinct operations | Revision guard holds |
| T43 | Partial batch success | Only unresolved items retried |
| T44 | Retry storm / hot key | Bounded attempts, invariants preserved |
| T45 | HTTP 200 before durability ACK | Design rejected |
| T46 | DB restore predating receipt commit | External effects reconciled/recovered |
| T47 | Multi-region dual authority | Zero duplicate commit or explicit conflict protocol |
| T48 | Payment provider capture ACK lost | Unique provider receipt |
| T49 | API v1 receipt replayed under v2 | Zero second business effect |
| T50 | Security/retention deletion | Zero unauthorized receipt exposure |
| T51 | Receipt matches but amount/inventory wrong | Business invariant `FAIL` |
| T52 | Fast duplicate replies but pending ops stuck | Liveness `FAIL` |
| T53 | Multiple request IDs, one logical ID | Goodput exact, attempts tracked separately |
| T54 | High retries under throttling | Backoff/jitter and bounded budgets |
| T55 | Duplicate across Redis Cluster slots | Slot/atomicity constraints enforced |
| T56 | MongoDB transaction commit uncertainty | Commit-retry/lookup preserves effect |
| T57 | DynamoDB conditional transaction abort | Correct absence/rejection semantics |
| T58 | Cassandra counter increment redelivered | Zero double contribution |
| T59 | Redis marker evicted after effect | Cross-store dedup test catches failure |
| T60 | Burst after region failover | Ownership/fencing + receipt proof |

A strong test suite includes **negative tests** capable of catching an implementation intentionally missing its guard. Running only happy paths and 20 sequential retries in one JVM is insufficient proof.

## 89. Acceptance criteria

| ID | Criterion | Evidence |
| --- | --- | --- |
| AC-01 | Logical command identity has clear scope | API spec / keys |
| AC-02 | Tenant derived from authenticated identity | Auth tests |
| AC-03 | Key preserved across retries | Traces / headers |
| AC-04 | Key uniqueness and collision policy defined | Contract |
| AC-05 | Canonical fingerprint is versioned | Schema / spec |
| AC-06 | Same key + different payload rejected | Negative test |
| AC-07 | Same key + same payload creates no second effect | Receipt + state diff |
| AC-08 | Sequential duplicate requests pass | Integration log |
| AC-09 | Concurrent duplicates across instances pass | Concurrent integration |
| AC-10 | Distinct keys preserve stock invariant | CAS / concurrency |
| AC-11 | Receipt stores resource and result identity | Stored receipt |
| AC-12 | Receipt and effect share atomic boundary or proven protocol | Transaction / design |
| AC-13 | No effect without receipt outside recoverable states | Reconciliation |
| AC-14 | No `APPLIED` receipt without business effect | Invariant report |
| AC-15 | `UNKNOWN` commits properly classified | Receipt lookup |
| AC-16 | Lost ACK after commit creates zero duplicates | Fault injection |
| AC-17 | Failover preserves durability contract | Recovery test |
| AC-18 | Receipt lookups never trust stale absence | Read consistency test |
| AC-19 | Retry policy has owner, deadline, and budget | Config / load report |
| AC-20 | Retries never mint new `operationId`s | Attempt correlation |
| AC-21 | Business rejections have clear terminal/retryable contract | API docs / tests |
| AC-22 | `IN_PROGRESS` has resolution and liveness | Recovery job |
| AC-23 | Receipt TTL covers retry and replay windows | Retention analysis |
| AC-24 | Old events and tombstones never resurrect data | Revision tests |
| AC-25 | Outbox/CDC consumers are idempotent | Delivery/effect proof |
| AC-26 | Checkpoints follow durable target writes | Crash tests |
| AC-27 | Batch partial outcomes never ignored | Per-item reports |
| AC-28 | External/payment effects use provider receipts | PSP reconciliation |
| AC-29 | Engine-specific limitations documented | Architecture record |
| AC-30 | Multi-region ownership/fencing enforced | Two-writer tests |
| AC-31 | API versions support compatible receipt replays | Version tests |
| AC-32 | Access control blocks cross-tenant receipt leaks | Negative auth |
| AC-33 | No sensitive payloads or secrets logged | Logging review |
| AC-34 | Operation IDs traced under access control | Observability design |
| AC-35 | Goodput measures unique confirmed effects | Metrics / report |
| AC-36 | DB attempts and HTTP codes not conflated with effects | Measurement report |
| AC-37 | `PASS` states data scope and consistency cut | Verification manifest |
| AC-38 | Unresolved `UNKNOWN` outcomes block `PASS` | Decision gate |
| AC-39 | Recovery plan exists for expired/lost receipts on restore | DR drill |
| AC-40 | Domain invariants independent of idempotency pass | Inventory/payment ledger |
| AC-41 | Stop criteria defined if duplicate effect detected | Runbook |
| AC-42 | Owner and approval defined for data repairs | Incident record |
| AC-43 | Negative test catches unsafe check-then-write | Regression |
| AC-44 | Complete evidence collected before go-live | Test manifest |
| AC-45 | Post-commit timeout scenario reproduced | Fault timeline |
| AC-46 | API never signals false success before durable ACK | Contract assertion |
| AC-47 | Canonical payload includes all effect-bearing fields | Schema tests |
| AC-48 | Receipt retention complies with privacy/legal policy | Data policy approval |

Not every application needs cross-region or payment exceptions; apply the rows relevant to your system, and **never drop critical invariants** just to report a clean pass.

## 90. Report statuses must be accurate

**PASS:**

```text
Required scope covered.
Business effect multiplicity at most one per command.
All required terminal receipts/effects consistent.
No critical invariant violation.
Unknown outcomes resolved according to contract.
```

**FAIL:**

```text
Duplicate effect.
Missing acknowledged effect.
Receipt/effect contradiction not explained by valid protocol.
Payload mismatch accepted as same command.
Cross-tenant receipt leak.
Unsafe replay after delete or TTL expiry.
```

**INCONCLUSIVE:**

```text
Cannot establish authoritative commit boundary.
Test only observed HTTP responses, not final state.
Receipt source unavailable.
Recovery history/gaps missing.
Coverage incomplete.
Some UNKNOWN operations have no reliable evidence.
```

**RECOVERING:**

```text
Operations queued for reconciliation.
Read model/receipt replication not yet caught up.
Quarantine active; no unsafe mutations admitted.
```

Never report `PASS` merely because no duplicate was observed when tests skipped concurrency or ACK loss.

## 91. Evidence manifest for a lab run

```yaml
verificationId: "IDEMPOTENCY-LAB-EXAMPLE"
environment: "isolated-staging"
applicationBuild: "<build-id>"
javaRuntime: "17+"
database:
  engine: "<name/version>"
  topology: "<nodes/regions>"
  receiptConsistency: "<declared>"
scenario:
  name: "ack-loss-after-commit"
  logicalOperationId: "<synthetic-id>"
  payloadFingerprintVersion: "v1"
  attemptedRequestCount: 20
  concurrentClients: 16
injection:
  point: "after-db-commit-before-http-ack"
  method: "<fault-hook>"
expected:
  committedBusinessEffects: 1
  uniqueAppliedReceipts: 1
  inventoryDelta: -1
  distinctReservationIds: 1
observed:
  committedBusinessEffects: "<measured>"
  uniqueAppliedReceipts: "<measured>"
  inventoryDelta: "<measured>"
  distinctReservationIds: "<measured>"
  unresolvedOutcomes: "<measured>"
coverage:
  tenants: "<scope>"
  operations: "<scope>"
  faultPoints: "<scope>"
  verifierVersion: "<version>"
decision:
  correctness: "INCONCLUSIVE"
  reason: "awaiting authoritative evidence"
```

Placeholders are not real measurements. Attach log/report hashes and provenance, restrict read access, and keep PII out of public evidence.

## 92. Summary report by scenario

| Scenario | Logical cmds | Attempts | Confirmed effects | Duplicate effects | Unknown | Gate |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Same key 100 retries | 1 | 100 | 1 | 0 | 0 | PASS |
| Same key 16 concurrent | 1 | 16 | 1 | 0 | 0 | PASS |
| Same key changed payload | 1 key, conflict | 2 | 1 | 0 | 0 | PASS |
| Two distinct keys, last unit | 2 | 2 | 1 | 0 | 0 | PASS |
| Commit then ACK lost | 1 | 2 | 1 | 0 | 0 after reconciliation | PASS |
| DB lost, no receipt evidence | 1 | 2 | ? | ? | 1 | INCONCLUSIVE |
| Duplicate payment capture | 1 | 2+ | 2 | 1 | 0 | FAIL |

Numbers above are illustrative examples, not actual test output. `PASS` also requires meeting authorization, durability, retention, and coverage requirements.

## 93. Exercise 1 — Finding flaws in check-then-write

Given pseudocode:

```text
if redis.get("op:" + operationId) == null:
    mongo.inventory.inc(-quantity)
    redis.setex("op:" + operationId, 3600, "DONE")
```

Tasks:
1. List at least three race or crash windows.
2. Distinguish Redis eviction from MongoDB commit `UNKNOWN`.
3. Show how two Java pods can both pass the check.
4. Redesign with authoritative receipt + effect.
5. Build a fault test simulating a crash right after `inc`.
6. Explain why raising TTL cannot fix atomicity.

## 94. Exercise 2 — Tracing two concurrent requests

Trace:

```text
A: read receipt -> absent
B: read receipt -> absent
A: decrement inventory
B: decrement inventory
A: insert receipt
B: insert receipt -> unique conflict
```

Questions:
- How many mutations may have occurred?
- Why is the final unique receipt insert insufficient?
- If using a transaction, at which boundary should it be tested?
- When the unique conflict fires, should the whole workflow retry?
- Construct the matching schedule that yields exactly one effect.

## 95. Exercise 3 — Classifying timeouts

Cases:

```text
F0 before TCP send
F1 after DB receives
F2 after business commit
F3 after HTTP body sent but client connection dropped
```

For each:
- What does the client know?
- Could the DB have committed?
- What evidence confirms it?
- Should a new key be generated?
- What is the right operation state?
- How should retry budgets/deadlines be set?

## 96. Exercise 4 — Fingerprint differences

Request 1:

```json
{"listingId":"L1","quantity":1}
```

Retry A:

```json
{"quantity":1,"listingId":"L1"}
```

Retry B:

```json
{"listingId":"L1","quantity":2}
```

Tasks:
- Design a canonical encoder.
- Classify A as matching / B as conflict.
- Pick fields to include vs. exclude from the hash.
- Explain null vs. missing semantics.
- Include fingerprint schema versioning.
- Write a negative test for another tenant.

## 97. Exercise 5 — Two commands competing for stock

```text
Stock=1
op-A reserve 1
op-B reserve 1
```

Two distinct keys. Specify:
- Invariant.
- CAS / conditional write mechanism.
- Expected statuses.
- Receipt rules.
- 100-worker concurrency test.
- Why key-only idempotency is insufficient.

## 98. Exercise 6 — Consumer killed at the worst time

```text
Consume E1.
Target increments projection.
Worker crashes before ACK.
E1 redelivered.
```

Tasks:
- Design an applied-event ID/marker.
- Separate effect commitment from offset ACK.
- Choose the atomic boundary.
- If transactions are unavailable, describe a reconciler.
- Test an older version arriving after a newer version.
- Measure duplicate deliveries separately from confirmed effects.

## 99. Exercise 7 — DynamoDB transaction abort

A transaction includes `Put receipt`, conditional `Update inventory`, and `Put reservation`, yet stock is insufficient.

Questions:
- Was a `REJECTED` receipt persisted?
- Why did the API abort?
- What must change if terminal rejections must be persisted?
- If rejections stay retryable, what changes in the contract and tests?
- What happens on retry with the same key after restocking?
- What is `UNKNOWN`, and when do you look up the receipt?

## 100. Exercise 8 — Redis Lua and durability

Suppose an atomic Lua script completes, the client receives a success ACK, and then Redis fails over and loses recent writes under its persistence settings.

Tasks:
- Contrast execution atomicity with durability.
- What receipts and counter updates can be lost?
- If an external PSP already charged, what risk arises?
- Design recovery and receipt authority.
- Design failover and cache-eviction test scenarios.
- If keys cross slots in Redis Cluster, how must the data model adapt?

## 101. Exercise 9 — Receipt TTL and offline retries

```text
Receipt TTL: 30 minutes.
Mobile offline queue: up to 7 days.
Webhook callback retries: up to 3 days.
```

Tasks:
- Identify retention mismatches.
- Choose secondary dedup ledger or business-ID guards.
- Design a command expiration policy.
- Handle expired/deleted records.
- Verify legal/privacy retention rules.
- Build tests using a fake clock and restored backups.

## 102. Exercise 10 — Migration go/no-go

Hypothetical results:

```text
Sequential duplicate: PASS
Concurrent duplicate on same pod: PASS
Concurrent duplicate across pods: NOT_TESTED
Commit ACK loss: FAIL (2 effects)
Payment provider reconciliation: NOT_RUN
p99 latency: excellent
```

Tasks:
- Make the GO/NO-GO decision.
- Explain why great p99 cannot offset duplicate effects.
- List mandatory missing tests.
- Write a stop/incident plan.
- Identify required owners and evidence.
- Propose an atomicity fix.

## 103. Runbook when duplicate effects are detected

**Trigger:** one logical `operationId` produced multiple committed business effects.

1. Open an incident ID; identify affected tenants, keys, operations, and time window.
2. Pause or throttle write paths producing further duplicates per policy without breaking other invariants.
3. Preserve logs, request attempts, operation receipts, DB commit evidence, and CDC positions.
4. Separate duplicate transport attempts from duplicate committed effects.
5. Reconcile against the authoritative source ledger.
6. Identify the broken window: receipt race, cache eviction, crash, TTL, failover, or schema bug.
7. Audit external side effects (payments, shipping, notifications).
8. Never manually delete receipts or “fudge stock numbers” without ledger entries.
9. Design idempotent repair/compensation with owner approval.
10. Verify per-key amounts, revisions, and unique contributions.
11. Re-run fault cases after the fix.
12. Update runbooks, regression tests, and monitoring.

If duplicate payments occurred, prioritize payment-provider reconciliation and finance procedures—never pretend deleting a DB row issues a refund.

## 104. Runbook when many operations are `UNKNOWN`

1. Collect request/`operationId`s and last acknowledged responses.
2. Query authoritative receipts under proper consistency.
3. Distinguish stale replica `NOT_FOUND`.
4. Inspect DB transaction logs, CDC, and outbox within authorized scope.
5. Query external providers if business effects left the database.
6. Never mint new `operationId`s “just to get an answer.”
7. Bound retries and concurrency to prevent storms.
8. Route unresolved operations to a reconciliation queue.
9. Classify each as `APPLIED`, `NOT_APPLIED_CONFIRMED`, or `UNKNOWN`.
10. Resume mutations only with authoritative evidence or atomic guards.
11. Monitor `UNKNOWN` age and resolution SLAs.
12. Present accurate user-facing status.

A read timeout while checking a receipt is not proof the original write failed.

## 105. Runbook when receipts and business effects disagree

Two failure modes:

```text
Receipt APPLIED but reservation missing.
Reservation/inventory effect exists without receipt.
```

Procedure:

1. Preserve evidence and block potentially harmful replays.
2. Identify the actual commit boundary and transaction scope.
3. Inspect record versions, tombstones, TTLs, and backup/restore cuts.
4. Check whether read-model lag or true authority loss occurred.
5. Identify the single source of truth.
6. Assess business invariants and external side effects.
7. Apply approved one-time repairs with proper receipts.
8. Never relabel `UNKNOWN` as `REJECTED` merely because a marker is missing.
9. Re-run count, key-digest, and ledger verifications.
10. Keep normal traffic gated until risk checks pass.

## 106. Runbook when retry storms create hot partitions

1. Separate logical commands/s from physical DB attempts/s.
2. Identify which layer is retrying: client, gateway, app, SDK, or consumer.
3. Preserve stable `operationId`s.
4. Enable bounded backoff + jitter and deadlines per policy.
5. Throttle concurrency and redundant in-flight work.
6. Verify receipt lookups use authoritative paths efficiently.
7. Inspect hot-key and CAS contention.
8. Check timeout budgets and pool queues.
9. Never weaken consistency or atomicity just to boost RPS.
10. Measure goodput, p99 terminal confirmation, and unknown backlogs.
11. Reconcile inventory/payment ledgers post-incident.
12. Document lessons on retry ownership.

## 107. Runbook for retrofitting idempotency onto a legacy system

1. Inventory every write endpoint and business side effect.
2. Define idempotency key scope and canonicalization version.
3. Choose terminal rejection policies and response replay formats.
4. Design unique, durable receipt storage.
5. Prove atomicity with business mutations, or adopt a reconcilable protocol.
6. Specify authoritative lookup consistency.
7. Define retention, retry, CDC, and rollback windows.
8. Instrument `operationId`s, `attemptId`s, and outcomes.
9. Run shadow/read-only validation where feasible.
10. Test sequential/concurrent duplicates, ACK loss, and restarts/failovers.
11. Test negative mismatched payloads and cross-tenant lookups.
12. Test older clients and API rollback compatibility.
13. Canary with stop criteria on any duplicate effect.
14. Reconcile business ledgers and external effects.
15. Roll out broadly only after all gates pass.

## 108. Practice report template

```markdown
# Verifying Idempotency When Write Requests Are Retried

## Metadata
- Experiment/incident ID:
- Feature/endpoint:
- Business operation scope:
- Application build/Java version:
- Database engine/version/topology:
- Environment and timestamp:
- Tester/reviewer:

## Contract
- Idempotency key format/scope:
- Payload canonicalization/fingerprint version:
- Business invariant:
- Receipt schema/retention:
- Response replay/terminal rejection:
- Authority consistency:
- Retry/deadline policy:

## Scenario
- Fault injection point:
- Concurrent clients:
- Logical commands:
- Physical attempts:
- API response/timeout breakdown:
- Authoritative commit cut/watermark:

## Evidence
- Unique operation receipts:
- Confirmed business effects:
- Inventory/ledger pre/post:
- Duplicate/changed-key conflicts:
- UNKNOWN operations:
- Outbox/CDC downstream effects:
- Security/tenant negative results:
- Failover/restart behavior:

## Conclusion
- Correctness PASS/FAIL/INCONCLUSIVE:
- Business invariants PASS/FAIL:
- Liveness/performance PASS/FAIL:
- Coverage and limitations:
- Violating trace IDs:
- Action/owner/approval:
- Evidence location/hash:
```

This template has value only when populated with **real data** from tests or labs—never mark `PASS` wishfully.

## 109. Short checklist before reporting PASS

```text
[ ] Command has a stable idempotency identity within authenticated scope.
[ ] Fingerprint includes all meaningful business fields.
[ ] Same key with different payload is rejected.
[ ] Retrying same key creates no second reservation.
[ ] Concurrent duplicates across instances create no second effect.
[ ] Receipt and mutation share an atomic boundary or verified protocol.
[ ] Post-commit ACK loss tested; timeouts never treated as failed.
[ ] Receipt lookups use proper authority consistency.
[ ] In-progress states never hang indefinitely.
[ ] Terminal rejection semantics are explicit.
[ ] Two distinct operations racing for stock preserve invariants.
[ ] Duplicate cancels never release stock twice.
[ ] Receipt TTL/retention covers replay and recovery windows.
[ ] Stale events never overwrite newer revisions or tombstones.
[ ] Outbox/CDC consumers deduplicate events and checkpoint safely.
[ ] Payment/external effects reconcile independently.
[ ] Restore/failover preserves promised receipts.
[ ] Retry policies are bounded without causing retry storms.
[ ] Attempt IDs are distinct from operationId and traceId.
[ ] Logging is redacted and tenant authorization passes.
[ ] Source/target states read at consistent logical cuts.
[ ] Counts, effects, and receipts reconciled.
[ ] Negative tests and fault injection included.
[ ] UNKNOWN never rounded up to success or failure.
[ ] PASS/FAIL/INCONCLUSIVE and limitations stated clearly.
[ ] Owners and stop criteria defined if duplicates appear.
```

## 110. Common misconceptions

**“The client sends one request, so the effect runs once.”** Gateways, drivers, queues, and CDC all retry.

**“An HTTP timeout means the DB did not commit.”** It may have committed right before the ACK dropped.

**“Using a UUID makes it idempotent.”** The UUID must stay identical across retries, be enforced at the authority, and couple to receipts and effects.

**“Same payload always means the same intent.”** Two identical purchases can be two distinct intents requiring separate operation IDs.

**“Same key + different payload should update the receipt and proceed.”** That masks client bugs and causes unintended side effects.

**“Hashing the JSON string is a valid fingerprint.”** Field ordering, encoding, decimals, and nulls require canonicalization.

**“Storing dedup keys in a local map works across pods.”** Pods do not share JVM memory.

**“Checking the receipt first and mutating afterward is atomic.”** Check-then-write has a race window.

**“A unique receipt insert at the end undoes a double decrement.”** Databases do not automatically roll back earlier separate writes outside a transaction.

**“An aborted transaction can still save a REJECTED receipt inside itself.”** An aborted transaction commits nothing inside itself.

**“Redis Lua atomicity means committing with a payment provider is atomic too.”** No single transaction spans both systems like that.

**“Redis receipts with TTL always block duplicates.”** TTLs, evictions, and failovers can drop receipts.

**“DynamoDB SDK tokens protect retries for years.”** They have bounded windows; long-term retries need business receipts.

**“Cassandra BATCH turns cross-partition writes into general ACID transactions.”** Never assume that.

**“MongoDB retryable writes replace business operation IDs.”** They do not stop application, external, or consumer duplicates.

**“A `NOT_FOUND` from a replica proves the write never committed.”** Replicas can lag.

**“A CAS failure on retry means the first write failed.”** The first write may have been the one that advanced the version.

**“Setting the same value again creates no duplicate side effects.”** Outbox events, webhooks, audits, and counters can still fire twice.

**“Running `DELETE` twice is always harmless.”** Business cancellations can restore stock or issue refunds twice.

**“An idempotent command means different commands cannot conflict.”** You still need concurrency control and invariants.

**“Consumer receiving an event once equals one business effect.”** Delivery differs from durable effect commitment.

**“Outbox never duplicates because the DB transaction was atomic.”** Publishers can redeliver; consumers still need idempotency.

**“A one-hour receipt TTL fits every system.”** Account for offline queues, replays, callbacks, and recovery windows.

**“Restoring an old snapshot preserves all receipts.”** Commits after the snapshot are missing.

**“Zero duplicates across 10 sequential requests proves production safety.”** Races and failovers require stress and fault testing.

**“Identical HTTP responses prove inventory is accurate.”** Always inspect authoritative state and ledgers.

**“Increasing retry counts always boosts reliability.”** It can amplify storms and crush hot partitions.

**“Exactly-once delivery is the default for every queue.”** Read the exact guarantees and protect business effects directly.

**“If the write outcome is unknown, retry with a fresh key.”** Extremely dangerous for money and inventory.

**“No duplicates means PASS even if requests stay pending forever.”** Liveness is a separate mandatory gate.

**“Great p99 makes up for a double payment.”** Correctness gates are non-negotiable.

## Conclusion

**Verifying idempotency when write requests are retried** is a practice in **evidence**, not an annotation or a `retry=true` flag. Whenever an HTTP request, database command, or CDC event is retried, the system must recognize the **same business intent**, verify the **payload fingerprint**, and ensure the **effect and receipt commit under a provable atomicity boundary or protocol**. A post-commit timeout must remain unknown on the client until reconciled via a receipt—never arbitrarily retried under a new intent.

The Java 17 lab demonstrates the core hazard windows: lost ACKs after commit, sequential replays, 16 concurrent clients submitting the same command, key reuse with mismatched payloads, and two distinct commands racing for the last unit. When moving to real NoSQL stores, replace the JVM lock with engine-appropriate primitives: **MongoDB transactions + unique receipts**, **DynamoDB conditional transactions with clear rejection semantics**, **Cassandra/ScyllaDB LWT aligned with partition boundaries**, or **Redis Lua respecting hash slots and durability contracts**. No database engine automatically shields external effects like payment captures; those require dedicated receipts and reconciliation.

Acceptance passes only after proving **zero duplicate business effects, zero lost acknowledged effects, zero receipt/effect contradictions, intact inventory/payment invariants, zero tenant data leaks, and full coverage across retry/CDC/recovery windows**, with every `UNKNOWN` outcome handled transparently. Request counts, HTTP 200s, and low latency cannot substitute for this evidence. Reliable idempotency means not merely “retries don't throw errors,” but **no matter how networks, processes, or queues retry, users receive only the exact single effect they requested**.
