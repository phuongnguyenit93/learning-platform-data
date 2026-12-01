# Testing idempotency when the same request is retried

A Java application sends `POST /orders/O17/confirm` to a service backed by NoSQL. The database writes the `CONFIRMED` state, deducts one unit of inventory, and creates a notification event. Immediately after commit, the network connection drops before the HTTP response reaches the client. The client does not know whether the command succeeded or failed, so it sends **that exact same request** again. If the backend re-executes the entire logic, inventory may be deducted twice, the Order ends up with two confirmation histories, and the buyer receives two notifications.

This scenario is not rare: timeouts, HTTP client/gateway retries, leader failovers, worker restarts, message redeliveries, and duplicate queue deliveries can all cause **a single business intent to appear multiple times**. In distributed systems, “called once” does not mean “the server executed once”; “the client received no response” does not mean “the database did not commit” either.

**Idempotency** allows the same logical operation to be requested repeatedly while the final state/business effect remains equivalent to applying the operation once. However, merely adding an `Idempotency-Key` header is **not enough**; you must design where to store deduplication records, atomic execution alongside business data, key retention windows, how payload conflicts are handled, and failure behavior at every boundary.

In the **Correctness Testing** chapter of the **NoSQL Database** module, this lesson goes from definition to proof methodology: **which commands count as the same request, which oracles verify correctness, which concurrent schedules must be constructed, and how to inject faults at the commit/ACK boundary**. Examples illustrate Java, JUnit, MongoDB, DynamoDB, Cosmos DB, Cassandra/ScyllaDB, Redis, Firestore, and event pipelines.

> **Testing rule:** Do not claim idempotency just because two calls both return `200 OK`. You must prove that **only one authoritative business effect was committed**, repeated calls return results per contract, and no extra side effects are produced — even when commit occurs but the ACK is lost.

## 1. Defining the right scope of idempotency

A state-idempotent function `f` typically satisfies:

\[
f(f(s))=f(s).
\]

That is the idealized model; in real APIs you must specify **which state**, **which effects**, and **over which time window**. A request may create an access log entry on every receipt and still be business-idempotent, if that logging is not a side effect that the contract requires to happen only once.

### 1.1. Idempotent operation vs. duplicate message delivery

A message may be sent/received ten times, yet the business command must be applied only once. You do not need to guarantee that the network delivers only a single copy.

### 1.2. Idempotency vs. “the server does nothing”

The first call may transition the Order from `NEW` to `CONFIRMED`; subsequent calls carrying the same command may return the saved receipt without mutating state again.

### 1.3. Idempotency vs. “same visible state”

If inventory is deducted `-1` twice and another job compensates `+1`, the final state may happen to match, yet the side effect happened twice. Tests must inspect ledgers, events, or authoritative receipts, not just the current total.

### 1.4. Not necessarily the exact same HTTP response bytes

Depending on the contract, a retry may receive the same `orderId/result` and `200`, or `202` while the command is still in flight. **Business invariants** must hold; if the API commits to replaying the exact status/body, test that as well.

### 1.5. “Exactly once” must be scoped

Do not claim end-to-end exactly-once merely because the database supports transactions. A system typically guarantees **at-least-once delivery + at-most-once committed business effect within a defined key/retention/authority scope**. External payment/email requires its own protocol.

## 2. Naturally idempotent vs. non-idempotent operations

| Operation | Naturally safe to retry? | What to watch for |
|---|---|---|
| `set status = CONFIRMED` | Possibly, if conditions/side effects are right | State transitions, events, auth |
| `balance = 100` | Yes for value, but has concurrency risk | Lost update, version |
| `balance += 100` | **No** | Each retry adds more |
| `stock -= 1` | **No** | Each retry deducts more |
| `create order with new random ID` | **No** | Each retry creates another order |
| `create order using stable business ID` | Possibly | Conditional insert/unique key |
| `append event with random eventId` | **No** | Duplicate events |
| `upsert same document` | Depends | Version, timestamps, triggers |
| `delete by ID` | Usually converges to absent | Audit, deletion effects, version |
| `charge payment` | **No** if provider does not deduplicate | Provider idempotency/reconciliation |

### 2.1. `PUT` must not automatically be assumed safe

HTTP methods have intended semantics, yet code might send an email or increment a counter on every PUT. Test actual behavior rather than inferring from the method name.

### 2.2. Conditional writes can prevent duplicate state yet still emit side effects

If `status` is updated only when `NEW`, a retried request is rejected by the condition; however, if an email was sent **before** the conditional write, duplicate mail has already occurred.

### 2.3. Business uniqueness vs. idempotency key

A unique `orderNumber` can block two Orders with the same number, but it does not tell you whether two attempts carrying different payloads share the same intent. You need a dedicated contract for request identity.

### 2.4. Do not assume every retry is a duplicate

A user might intentionally buy the same two items twice. Two commands with the same payload but **different request IDs** may be two valid business operations.

## 3. Baseline scenario: lost ACK after commit

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Java API
    participant D as NoSQL DB
    C->>A: POST confirm, key=K
    A->>D: Atomic business commit + receipt K
    D-->>A: COMMITTED
    Note over A,C: Network response lost
    C->>A: Retry same key K
    A->>D: Lookup existing receipt K
    D-->>A: Already committed, result R
    A-->>C: R, no second business effect
~~~

### 3.1. A client observing a timeout cannot conclude the outcome

The request might not have reached the server, might have arrived and failed before commit, might have committed with the response lost, or the server might still be processing it. Tests must cover all branches.

### 3.2. If the receipt is not written together with the business mutation

The database may update the Order while the receipt is not yet saved; a retry sees no receipt and re-executes. This is a very common failure mode of two-step designs.

### 3.3. Test with faults in the exact right place

Block the **response after commit is confirmed at the authority**, instead of merely throwing an exception before calling the database. The goal is to simulate a real ambiguous outcome.

### 3.4. The oracle is not HTTP 200

Check the Order version, decrement count, ledger entry count, outbox event count, and receipt. A valid response where stock was deducted twice is still a FAIL.

## 4. Rigorously defining “same request”

An example command:

~~~json
{
  "orderId": "O17",
  "operation": "CONFIRM",
  "expectedVersion": 4,
  "paymentMethodRef": "P1"
}
~~~

Request header:

~~~text
Idempotency-Key: 20ef1d16-7789-4c63-b2ad-3d49005dbdc9
~~~

### 4.1. Same key, same payload

Treated as the same command within the defined scope; responds according to the existing receipt/status without re-applying the business effect.

### 4.2. Same key, different payload

This is a **key reuse conflict**, not a valid duplicate command. The server should reject it with a stable error code (for example `409 Conflict`) per the API contract; never let the new payload overwrite the old meaning.

### 4.3. Different key, same payload

Under key-based idempotency, these may be two distinct commands. If the domain forbids creating two Orders with the same external order ID, add business uniqueness/authority.

### 4.4. Scope of the key

The identifier should not be a system-wide `key` if users can guess or collide on it. An appropriate namespace can be `(authenticatedTenantId, operationType, idempotencyKey)`, plus caller principal or resource if the contract requires it.

### 4.5. Do not trust `tenantId` in the body

Tenant scope must come from the authenticated/authorized principal; do not let the client specify another tenant's namespace.

## 5. Payload fingerprinting: when are two requests identical?

Many systems store a fingerprint/hash of the semantic payload alongside the key. You need a stable convention: which fields belong in the fingerprint, value types, null/missing handling, normalization, and ordering.

### 5.1. JSON serialization is not always canonical

Two JSON objects:

~~~json
{"orderId":"O17","operation":"CONFIRM"}
~~~

~~~json
{"operation":"CONFIRM","orderId":"O17"}
~~~

have the same meaning in an API yet differ as raw byte text. Hashing the raw JSON string can report false conflicts.

### 5.2. Choose a canonical representation

Parse into a typed DTO; build the fingerprint from key business fields in a fixed order, with type/length framing or versioned canonical JSON. Do not concatenate strings ambiguously such as `tenantId + orderId` without strict separators/framing.

### 5.3. Exclude fields that do not define the command

`traceId`, gateway timestamps, and user-agent may vary across retries. If they do not change semantics, they should not change the fingerprint. Conversely, amount/currency/orderId must be included.

### 5.4. Amounts and Unicode

Use minor units/integers or canonical Decimal; define whether `100.0` and `100.00` have the same meaning. Unicode normalization for product/user data also needs an explicit policy.

### 5.5. A hash does not replace authorization

A matching fingerprint does not prove the caller is allowed to view someone else's receipt. Receipt lookup needs the same permissions and namespace as the business operation.

## 6. Contracts should state retry outcomes explicitly

| Request | Authority state | Expected behavior |
|---|---|---|
| New key K + payload P | No receipt yet | Apply once |
| K + P repeated after success | Already COMMITTED | Return recorded result, no extra write |
| K + P repeated while processing | IN_PROGRESS | Bounded wait or 202/409 per policy |
| K + Q differing from P | K already exists | Conflict, do not write Q |
| Key K2 + P | Does not collide with K | New command or domain uniqueness check |
| K after process restart | Durable receipt | Still deduplicated |
| K after receipt expiry | Policy-dependent | May be treated as new; risk must be managed |
| Tenant B uses A's K | Separated namespace | Cannot see/alter A's receipt |
| K with business validation failure | No business commit | Failure storage behavior explicitly defined |

### 6.1. Store the response or only the result identifier?

You can store the canonicalized status/body, or `resourceId/resultCode` and reconstruct the response. If reconstructing from current state, retries might return a newer version; test according to the chosen contract.

### 6.2. Are business failures cached?

If confirming an Order is rejected due to insufficient stock, the system may store a terminal failure so key K does not change meaning, or allow retry once state changes. This decision is a **domain/API contract**, with no single universal answer.

### 6.3. 5xx/throttling errors differ from terminal results

Do not cache every exception as “permanently FAILED” if the operation has not committed. Equally, do not blindly replay a mutation when the outcome is unknown. Resolve the receipt/authority.

### 6.4. HTTP status is not the source of truth

A `500` after a database commit does not mean it is safe to send a new business command. The client retries with the same key, and the server resolves the existing command.

## 7. Receipt model and processing states

A record identifying a command:

~~~json
{
  "tenantId": "T1",
  "operation": "CONFIRM_ORDER",
  "idempotencyKey": "K",
  "payloadFingerprint": "sha256:...",
  "status": "COMMITTED",
  "result": {"orderId":"O17","newVersion":5},
  "businessEntityId": "O17",
  "createdAt": "2026-11-14T10:00:00Z",
  "expiresAt": "2026-11-21T10:00:00Z"
}
~~~

### 7.1. `PENDING` and `COMMITTED`

A design with a state machine:

~~~mermaid
flowchart LR
    NEW["ABSENT"] --> P["PENDING"]
    P --> C["COMMITTED"]
    P --> R["RECOVERABLE / RESOLVE"]
    R --> C
    P --> F["TERMINAL_REJECTED (policy)"]
~~~

Transitions must be backed by atomicity or a recovery protocol. Do not simply write `PENDING`, edit the business record, and hope the receipt update always succeeds.

### 7.2. `PENDING` is not proof that the command has not committed

If a `PENDING` record is created before the business mutation and the process crashes after commit but before updating the receipt, retries must reconcile rather than committing again blindly.

### 7.3. Lease/fencing for in-progress ownership

If multiple workers contend for the same key, a lease/epoch can ensure only one worker coordinates. Lease expiration does not prove the old worker failed to commit; conditional/fencing checks are needed at the authority.

### 7.4. TTL and terminal states

Receipt expiry must align with the business retry horizon, external provider semantics, queue redelivery horizon, and legal/privacy policies. Do not set TTL too short merely to save storage.

## 8. The most important atomicity condition

Goal:

~~~text
Commit transaction:
    IF receipt K absent (or compatible resolved state)
    AND business preconditions hold
    THEN apply business mutation
         AND record receipt/result for K
    COMMIT ATOMICALLY
~~~

### 8.1. Why plain check-then-write fails

~~~text
T1: GET receipt K -> absent
T2: GET receipt K -> absent
T1: decrement stock
T2: decrement stock
T1: PUT receipt K
T2: PUT receipt K
~~~

A receipt written at the end **does not prevent** two decrements. Concurrency tests must force this exact schedule to occur.

### 8.2. Unique index/conditional put is a primitive

A uniqueness constraint on `(scope,key)` or conditional insert creates an atomic point of contention, yet the business mutation must also be protected within the same commit boundary or a recoverable protocol.

### 8.3. An atomic receipt alone is insufficient

If `receipt INSERT` succeeds and the service crashes before `stock -= 1`, a retry sees the receipt and returns a false success. Persist the outcome at the right moment or use a `PENDING` model with explicit recovery/compensation.

### 8.4. Appropriate transaction scope

Some NoSQL databases support multi-document transactions within a partition; some support limited distributed transactions; others only offer single-item CAS. Design and tests must reflect the actual scope and failure model.

### 8.5. External effects outside the transaction

A database transaction usually cannot directly wrap SMTP/payment providers in an atomic commit. Use an outbox and idempotent consumer/provider keys.

## 9. Failure matrix around commit

| Injected fault point | Database business mutation | Receipt | Behavior to prove |
|---|---|---|---|
| Before request reaches server | No | No | Retry can perform first execution |
| Before transaction begin | No | No | Safe to retry |
| Inside transaction before commit | Rolled back or unknown per engine | Consistent with transaction | Resolve properly |
| Commit succeeds, DB response lost | Committed | Committed if atomic | Retry reads receipt, does not mutate |
| DB responds success, HTTP response lost | Committed | Committed | Retry returns recorded result |
| Process crash right after commit | Committed | Committed | Still deduplicates after restart |
| Concurrent same-key requests | May race | One winner | Exactly one business commit |
| Receipt expired | Policy-dependent | Gone | Prevent domain duplicates if needed |
| CDC consumer redelivery | Source committed | Event/dedupe state | Projection/effect does not increment twice |

### 9.1. Fault injection must target the exact boundary

A test that only throws an exception before saving to the DB does not prove “lost ACK after commit”. Use a driver proxy/failpoint or abstraction that can force **COMMITTED while the caller sees a timeout**.

### 9.2. Recovery of unknown transactions

Some SDKs attach error labels for transaction retry or unknown commit outcome. Tests must avoid re-running the entire business logic when only commit retry/resolution is warranted; behavior depends on engine and API.

### 9.3. Do not use wall-clock time as proof

An event occurring “after 100 ms” does not prove whether commit happened before or after. Use recorded commit/version/receipt values and synchronization barriers.

## 10. Defining an oracle to test “once”

For `reserveOneItem`:

~~~text
Initial authoritative stock: 10
N repeated attempts with same command key K

Expected:
    committed reservation count for K = 1
    stock after = 9
    associated outbox event IDs for K = 1
    receipt for K = 1
    all completed retries return same reservation ID
~~~

### 10.1. Measure at the authoritative source

Do not check only caches or search indexes; they can lag. Read authoritative stock/ledger/receipt with appropriate consistency once the test reaches quiescence.

### 10.2. Check “effect” count rather than function invocation count

A handler may re-run code just to look up the receipt. A unit-test mock asserting `handle()` was called once is an overly strict assumption and can target the wrong thing. Count **committed mutations**.

### 10.3. Money invariants

For a command transferring 100,000 VND: one debit, one credit, one transfer ID, total balance conserved, and no second posting after retries.

### 10.4. Order invariants

An Order transitions from CREATED to CONFIRMED only once; one `ORDER_CONFIRMED` business event with a stable `eventId`; never two orders/reservations created.

### 10.5. Negative oracle

If a different payload reuses the same key, **no extra mutation** occurs; conflict is returned clearly. This test is just as important as duplicate-success.

## 11. Minimum test suite at the API boundary

| ID | Request sequence | Expected behavior |
|---|---|---|
| T01 | K,P once | One commit + receipt |
| T02 | K,P twice sequentially | No second increment of effect |
| T03 | K,P 100 times sequentially | Same semantic result |
| T04 | K,P concurrently from 100 clients | One winner/commit |
| T05 | K,P then K,Q | Conflict, Q not written |
| T06 | K,P then K2,P | Per business contract for new command |
| T07 | Client timeout after commit, retry K | Exactly one commit |
| T08 | Crash/restart between two attempts | Durable receipt |
| T09 | Both gateway and SDK retry | Effects do not multiply |
| T10 | Tenant A's K, Tenant B sends K | No receipt leak and proper namespace |
| T11 | K with casing/JSON field-order variation | Fingerprinted per policy |
| T12 | K after TTL expiry | Defined behavior, no unintended effect |
| T13 | Validation failure with same K | Stable policy |
| T14 | Business conflict and retry | Does not bypass `expectedVersion` |
| T15 | CDC/outbox duplicate delivery | Downstream idempotent |

### 11.1. Same response is not enough

A backend may return a cached response while a worker actually performed two DB writes; inspect the authoritative source after requests complete.

### 11.2. Same-key/different-payload race

Two requests for K carrying payloads P and Q arrive simultaneously. The system must allow at most one payload to win and return conflict for the other, never applying both.

### 11.3. Timeout is not a definite failure

The test client must retry the same K rather than generating a new UUID on each HTTP retry. If the HTTP library injects a new key per attempt, the contract breaks.

### 11.4. Cleanup after tests

Cases use isolated sandbox datasets/fake tenants, ensuring no real charges, no real emails, and no disruption to production.

## 12. Time-based testing: how long do keys live?

Idempotency receipts cannot be kept forever in every system. Still, TTL must match the window over which retries can arrive.

### 12.1. TTL shorter than the retry horizon

If a receipt lives for 5 minutes while an offline mobile queue replays after 1 hour, the system may treat the old command as new and deduct stock a second time.

### 12.2. Expired TTL does not erase business uniqueness

With a stable `paymentId` or `orderId`, domain uniqueness can block duplicates longer than the receipt TTL. Test both the “dedupe window” and the “domain invariant lifetime”.

### 12.3. Asynchronous TTL cleanup

In many NoSQL databases, TTL expiry does not mean physical deletion at the exact second of `expiresAt`; verify logical behavior against the storage contract rather than relying on cron running to the millisecond.

### 12.4. Clock skew

`expiresAt` should rely on an authoritative time policy, not client-supplied timestamps. Test multiple instances with skewed clocks and requests near the boundary.

### 12.5. Legal/privacy retention

Receipts may contain PII or serialized responses. Choose minimal fields and a retention policy that balances deduplication against data protection/erasure obligations.

## 13. Concurrency testing: 100 clients with the same key

Simply calling the API 100 times in a loop does not simulate a race. Threads must be synchronized so many requests contend for the same receipt key.

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant R as Receipt Store
    participant D as Business Data
    A->>R: Claim key K
    B->>R: Claim key K
    R-->>A: Won claim
    R-->>B: Already claimed
    A->>D: Commit effect + receipt atomically
    B->>R: Resolve final receipt
    R-->>B: Same result
~~~

### 13.1. `CountDownLatch` to start together

Tests use a start gate so all threads fire simultaneously; do not use `Thread.sleep` and hope the OS scheduler triggers a race.

### 13.2. Randomized schedules

Repeat tests across multiple seeds/schedules, injecting network delays/CPU pauses and process restarts to surface rare bugs.

### 13.3. Do not check only “no exceptions”

Count receipts/commits/ledger entries; verify all response semantics, zero unhandled hangs, and retry budgets.

### 13.4. Parallelism must match the scope

If every thread uses a different key, you test throughput rather than same-key deduplication. Include positive load across distinct keys as well to confirm the system does not unnecessarily serialize globally.

### 13.5. Multiple server instances

An in-memory map on a single pod can pass unit tests yet fail when requests hit two pods. Integration tests should run across multiple processes sharing one durable authority.

## 14. Java: interface governing an atomic business command

An abstraction clarifying the repository contract:

~~~java
import java.util.Objects;

public record ConfirmOrderCommand(
    String tenantId,
    String orderId,
    String idempotencyKey,
    String payloadFingerprint,
    long expectedVersion
) {
    public ConfirmOrderCommand {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(idempotencyKey);
        Objects.requireNonNull(payloadFingerprint);
        if (tenantId.isBlank() || orderId.isBlank()
                || idempotencyKey.isBlank() || expectedVersion < 0) {
            throw new IllegalArgumentException("invalid command");
        }
    }
}

public record ConfirmOrderResult(
    String orderId,
    long committedVersion,
    String confirmationId
) {}

public sealed interface ConfirmOutcome
    permits Confirmed, KeyConflict, VersionConflict, InProgress {
}

public record Confirmed(ConfirmOrderResult result)
    implements ConfirmOutcome {}
public record KeyConflict() implements ConfirmOutcome {}
public record VersionConflict() implements ConfirmOutcome {}
public record InProgress() implements ConfirmOutcome {}

public interface AtomicOrderCommandStore {
    // Must enforce receipt+business effect atomicity or
    // an explicitly recoverable protocol at its authority.
    ConfirmOutcome executeOrReplay(ConfirmOrderCommand command);
}
~~~

### 14.1. An interface does not create atomicity

Implementations must use transaction/conditional-write primitives or a recoverable state machine appropriate to the NoSQL backend. Do not write `find receipt; if absent then update; save receipt` inside one method and call it atomic.

### 14.2. Fingerprints should be generated server-side

The client sends the key, and the server computes the canonical fingerprint from validated command fields. Client-supplied fingerprints must not be trusted as proof of identical payloads.

### 14.3. Scope must be trusted

`tenantId` enters the constructor only after extraction from an authenticated principal/authorization context; an arbitrary request body must never pick the namespace.

### 14.4. `InProgress` does not imply failure

The client may wait for a bounded interval or retry after `Retry-After`; do not submit the command under a new key.

## 15. Java: fake store for contract testing

An in-memory fake using `synchronized` only models **one atomic authority inside one JVM**; it is **not** a production implementation and lacks durability, distributed locking, and network failures. It is useful for defining the test oracle before running the same tests against a real DB adapter.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

public final class InMemoryAtomicFake
    implements AtomicOrderCommandStore {

    private record Saved(
        String fingerprint, ConfirmOrderResult result) {}

    private final Map<String, Saved> receipts = new HashMap<>();
    private final Map<String, Long> orderVersions = new HashMap<>();
    private final AtomicInteger businessCommits = new AtomicInteger();

    public synchronized void seedOrder(
            String tenantId, String orderId, long version) {
        orderVersions.put(tenantId + "/" + orderId, version);
    }

    public int committedMutations() {
        return businessCommits.get();
    }

    @Override
    public synchronized ConfirmOutcome executeOrReplay(
            ConfirmOrderCommand c) {
        String receiptKey =
            c.tenantId() + "/CONFIRM/" + c.idempotencyKey();
        Saved saved = receipts.get(receiptKey);
        if (saved != null) {
            if (!saved.fingerprint().equals(c.payloadFingerprint())) {
                return new KeyConflict();
            }
            return new Confirmed(saved.result());
        }

        String entityKey = c.tenantId() + "/" + c.orderId();
        Long current = orderVersions.get(entityKey);
        if (current == null || current != c.expectedVersion()) {
            return new VersionConflict();
        }

        long next = current + 1;
        ConfirmOrderResult result = new ConfirmOrderResult(
            c.orderId(), next, "CONFIRM-" + c.idempotencyKey());
        orderVersions.put(entityKey, next);
        receipts.put(receiptKey, new Saved(
            c.payloadFingerprint(), result));
        businessCommits.incrementAndGet();
        return new Confirmed(result);
    }
}
~~~

### 15.1. Keys in the fake are illustrative only

`tenantId + "/" + key` is not binary-safe framing for arbitrary data; production should use typed compound keys or a defined canonical encoding.

### 15.2. Why a passing fake does not prove production correctness

It relies on a JVM-wide monitor lock and has no multiple nodes, disk crashes, TTL, leader failover, or transaction ambiguity. Integration tests must target real NoSQL implementations.

### 15.3. Equality and canonical fingerprints

The fake merely compares fingerprint strings supplied by the caller. A production service must compute the fingerprint on the server from the semantic DTO, never allowing a client to supply matching hashes for different payloads.

## 16. JUnit: sending the same request 100 times concurrently

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

final class DuplicateConcurrentRequestTest {
    @Test
    void commitsOnlyOnceForConcurrentDuplicates() throws Exception {
        InMemoryAtomicFake store = new InMemoryAtomicFake();
        store.seedOrder("T1", "O17", 4);

        ConfirmOrderCommand command = new ConfirmOrderCommand(
            "T1", "O17", "K-123", "hash:confirm-o17-v4", 4);

        int clients = 100;
        ExecutorService pool = Executors.newFixedThreadPool(clients);
        CountDownLatch ready = new CountDownLatch(clients);
        CountDownLatch start = new CountDownLatch(1);

        try {
            List<Future<ConfirmOutcome>> futures = new ArrayList<>();
            for (int i = 0; i < clients; i++) {
                futures.add(pool.submit(() -> {
                    ready.countDown();
                    if (!start.await(5, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("gate timed out");
                    }
                    return store.executeOrReplay(command);
                }));
            }
            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();

            for (Future<ConfirmOutcome> future : futures) {
                ConfirmOutcome outcome = future.get(
                    10, TimeUnit.SECONDS);
                assertInstanceOf(Confirmed.class, outcome);
                assertEquals(5,
                    ((Confirmed) outcome).result().committedVersion());
            }
            assertEquals(1, store.committedMutations());
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

### 16.1. What this test proves

One hundred threads contend on the same key; the fake commits only one mutation and replays the same result. This is a contract/fake test, **not yet a real database test**.

### 16.2. Integration tests must run across multiple server instances

Swap the fake for a real MongoDB/DynamoDB/Cosmos/Cassandra/Redis adapter in an isolated environment, sending requests through the API/gateway to cover JSON parsing, auth, retries, and the network path.

### 16.3. Thread count does not guarantee 100 truly concurrent database commits

A barrier aligns the starting point, yet scheduling/network timing still varies. You can place fault barriers at receipt claim/commit to force specific races.

### 16.4. Deadlocks/timeouts are test outcomes

If a test hangs because 100 requests wait on a lock indefinitely, it fails. Bound waiting/deadlines and verify pool exhaustion behavior.

## 17. JUnit: same-key different-payload must conflict

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

final class KeyReuseConflictTest {
    @Test
    void rejectsNewMeaningForOldKey() {
        InMemoryAtomicFake store = new InMemoryAtomicFake();
        store.seedOrder("T1", "O17", 4);

        ConfirmOrderCommand first = new ConfirmOrderCommand(
            "T1", "O17", "K", "hash:payload-A", 4);
        ConfirmOrderCommand changed = new ConfirmOrderCommand(
            "T1", "O17", "K", "hash:payload-B", 4);

        assertInstanceOf(Confirmed.class,
            store.executeOrReplay(first));
        assertInstanceOf(KeyConflict.class,
            store.executeOrReplay(changed));
        assertEquals(1, store.committedMutations());
    }
}
~~~

### 17.1. Vary critical fields

Change amount, currency, orderId, operation type, or expected version under the same key; the server must reject according to the fingerprint policy.

### 17.2. Vary JSON field ordering

If the contract treats meaning as identical, `{"a":1,"b":2}` and `{"b":2,"a":1}` should not trigger a conflict solely due to serializer field order.

### 17.3. Test key collision across tenants

Tenant A uses K first, then Tenant B sends K with the same payload; namespaces/authorization must stay independent without leaking A's result.

### 17.4. Test mixed concurrent requests for the same key

Send P and Q simultaneously, verifying at most one payload commits while the other receives conflict; never let both succeed.

## 18. Testing lost response after commit via fault injection

Assume a test-only adapter/proxy can enforce this sequence:

~~~text
request K
    -> database commits receipt + stock mutation
    -> fault injector drops HTTP response
client observes timeout
client retries K
    -> API replays receipt, no mutation
~~~

### 18.1. Two-phase observation

After the initial timeout, query the database via a test path with appropriate consistency to prove the real mutation actually committed. After retry, query again to prove commit count remains 1.

### 18.2. Do not simulate with “throw before commit”

Such a test only proves retry after a known failure; it misses the most dangerous case: **unknown commit outcome**.

### 18.3. Fault at the response gateway

You can drop the response at an HTTP reverse proxy after the service completes, without faking database state. Make sure the test harness knows for certain that commit already happened.

### 18.4. Fault at the DB driver

You can inject a connection reset after the server commits but before the driver receives the ACK, if the framework/test harness supports it. Read the authoritative receipt to resolve.

### 18.5. Repeat across the same fault point

When a client retries 3–10 times, commits remain 1. Tests must not rely on sleep timing or hope the network happens to fail at the right moment by chance.

## 19. Testing crashes/restarts at every cut point

An execution sequence might look like:

~~~text
1. Validate command.
2. Begin transaction.
3. Record command claim/receipt.
4. Apply stock/order mutation.
5. Record outbox event.
6. Commit.
7. Build response.
8. Send HTTP response.
~~~

### 19.1. Crash before commit

The transaction must roll back or the recovery protocol must determine the state. A retry can run as a first execution and create exactly one receipt.

### 19.2. Crash after commit before response

A retry after process restart must see the durable receipt and produce no second mutation. In-memory deduplication is definitely insufficient.

### 19.3. Crash after writing `PENDING`

If the design stores a separate `PENDING` record outside an atomic transaction, you must determine whether commit happened using the authority/command log; never leave `PENDING` stuck forever or apply twice.

### 19.4. Crash while outbox is unpublished

Durable outbox records must be processed by the publisher after restart; no events lost. If published twice, consumers deduplicate via `eventId`.

### 19.5. Perform real process-kills in integration environments

Do not merely simulate exceptions; restarting/killing a process clears memory/caches while the database retains state, exposing accidental dependence on a JVM instance.

## 20. Testing expired receipts and delayed replays

### 20.1. Define the retention horizon

A retry after 10 minutes, a message after 3 days, and an offline mobile request after 14 days may all carry the same key. The contract must specify whether they replay or count as new commands.

### 20.2. Test the TTL boundary

Send K,P before expiry, at expiry, and after expiry (using a fake clock if available). Avoid brittle timing tests with `Thread.sleep(24h)`.

### 20.3. Receipt expires while the Order still exists

Domain business keys/unique constraints can prevent duplicate resources. If a `stock -= 1` command has no separate business uniqueness, TTL expiry can cause an extra deduction; that risk choice must be understood and tested.

### 20.4. Avoid replaying from archived queues

If DLQ messages are replayed after 30 days, a 7-day receipt TTL will not preserve idempotency. You may need durable business event IDs or longer ledger retention.

## 21. Testing stacked retry layers

~~~text
Mobile client: up to 3 attempts
API gateway: up to 2 attempts
Java HTTP client: up to 3 attempts
DB SDK: internal transient retry
~~~

### 21.1. Retry amplification

A command may be sent far more times than expected when retry layers are uncoordinated. Measure via tracing/receipt counts rather than assuming a single retry loop.

### 21.2. Every attempt keeps the same identity

The idempotency key header must never be regenerated at a gateway/service boundary; `traceId` may change per attempt, while the business `commandId` stays constant.

### 21.3. Timeout budgets

Retries need deadlines/backoff/jitter/rate limits to avoid overloading the database. Idempotency preserves correctness, not capacity under a retry storm.

### 21.4. Retryable errors vs. input-fix errors

Invalid payloads, permission denied, and key reuse conflicts should not be retried indefinitely. Unknown outcomes require resolution; 429/503 may retry within budget per contract.

### 21.5. Test classification logic

Mock/inject response codes and network exceptions to verify retries preserve the key and stop on terminal rejections.

## 22. MongoDB: unique receipt and transactional mutation

A model with `idempotency_receipts` and `orders` collections:

~~~javascript
db.idempotency_receipts.createIndex(
  {tenantId: 1, operation: 1, idempotencyKey: 1},
  {unique: true}
);
~~~

Required condition: the receipt insert, Order mutation, and outbox intent are committed within **the same backend-supported transaction**, with appropriate read/write concerns/durability. Subsequent receipt lookups on duplicates must remain tenant-scoped.

### 22.1. What happens if two requests share K?

The unique index ensures one winner creates the receipt; the loser hits a duplicate/conflict error and reads the receipt. Waiting/resolution may be needed if the winner is still in-progress. Do not conclude “duplicate key” always means identical payload: compare fingerprints.

### 22.2. Do not send email inside the transaction callback

MongoDB transaction helpers may retry the entire callback under certain conditions. External mail/payment side effects inside the callback can run multiple times even though the DB transaction commits once.

### 22.3. Unknown commit result

An unknown-commit-outcome error label requires retry/resolution aligned with the driver and transaction API. Never restart the mutation under a new `commandId`.

### 22.4. Read concern and replica failover

Test receipt durability after leader election/restart under the configured acknowledged write concern and deployment topology. An acknowledged write with weak durability settings can roll back under certain failure models; idempotency does not fix that.

### 22.5. Do not rely on a unique index alone

A standalone unique receipt with the Order update outside the transaction still leaves a crash gap. Inject a failpoint between the two writes to catch it.

## 23. DynamoDB: conditional put and transactional writes

One way to build an idempotency receipt is an item keyed uniquely by tenant/operation/request key. A conditional `PutItem` with `attribute_not_exists(PK)` prevents two duplicate claims. If the business item and receipt are separate items, `TransactWriteItems` may be needed within API limits.

~~~text
TransactWriteItems:
    Put receipt item
        Condition: receipt PK must not exist
    Update Order item
        Condition: expected order version
    Put outbox event item
        Condition: event ID must not exist
~~~

### 23.1. Single-shot transaction

With an atomic transaction, the receipt and Order update commit together or neither commits per DynamoDB guarantees. After an unknown timeout, the client inspects the receipt and state before deciding how to retry.

### 23.2. `ClientRequestToken` has a limited scope

Transaction APIs support a client request token with a bounded idempotency window; **do not treat the SDK token as a permanent business receipt**. When retries span hours/days, persist your own receipt/domain ID by policy.

### 23.3. Same token, changed parameters

The API can reject parameter mismatches under token semantics. Test both token reuse with the same request and with changed parameters against the exact version/SDK contract.

### 23.4. Read after failure

Inspect receipts using appropriate consistency and verify the transaction outcome; do not assume an eventual read immediately reflects every state across all paths/indexes.

### 23.5. TTL cleanup

DynamoDB TTL deletion is not instantaneous; do not use physical deletion timing as an oracle. The business dedupe window must remain independent of housekeeping mechanics.

## 24. Cosmos DB for NoSQL: transactions per logical partition

Cosmos DB transactional batches provide atomic guarantees within **the same logical partition key** per the supported API.

### 24.1. Same partition

If the Order, receipt, and outbox share an appropriate partition key, writes can be grouped in a transactional batch with conditions/ETags as needed. Test duplicate same keys and concurrent claims.

### 24.2. Different partitions

Do not assume batches provide atomicity across multiple logical partitions. You may need re-partitioning, a single authority record, saga/outbox patterns, and reconciliation.

### 24.3. ETag and optimistic concurrency

`If-Match`/ETag prevents lost updates, yet a retried request after commit may encounter precondition failed. The service must resolve the receipt to detect duplicate-success instead of returning a fresh business error.

### 24.4. RU throttling

429/retry-after responses and timeouts trigger repeated attempts; test the same key under throttling without creating duplicate effects. Rate limits do not replace idempotency.

### 24.5. Session/eventual reads

If reading receipts with weak consistency or across replica lag, a retry may temporarily miss a commit. Never treat a “not found” read from a lagging projection as license to re-execute.

## 25. Cassandra/ScyllaDB: LWT and atomicity boundaries

Lightweight transactions/conditional writes can establish a unique receipt or entity state per key/partition and consistency configuration, yet they **do not automatically create transactions across arbitrary partitions**.

### 25.1. `IF NOT EXISTS`

A command receipt row can be claimed via conditional insert. However, after claiming, a business write in a different partition is not automatically atomic; you need a state machine/recovery protocol if they cannot share a boundary.

### 25.2. Consistency levels

Choose serial consistency and read/write consistency appropriate to LWT semantics and replica topology. Test leader/replica outages and post-timeout retries.

### 25.3. Ambiguous LWT results

A timeout may occur whether the operation applied or not; read the authoritative source/receipt to resolve instead of sending a command with a new request ID.

### 25.4. TTL and tombstones

Receipts with TTL generate tombstones; deletion/compaction timing and delayed replays must be accounted for. Receipt TTL differs from commitlog retention.

### 25.5. Do not use logged batches as general multi-partition transactions

Batch semantics do not substitute for distributed multi-record transactional isolation. Design idempotency around the authority source.

## 26. Redis: atomic scripts and persistence boundaries

Redis can use Lua scripts or transactions to run receipt check + update in one atomic execution **within the appropriate server/slot boundary**. If Redis is merely a cache while business state lives in another NoSQL database, it cannot enforce atomicity with that authority by itself.

~~~text
Redis-only conceptual atomic script:
    IF receipt(K) exists:
        verify fingerprint
        return existing result
    ELSE:
        update one owned Redis state
        set receipt(K) with bounded TTL
        return committed result
~~~

### 26.1. An atomic Redis script does not equal durable ACK after failover

Redis persistence/replication semantics, disk snapshots/AOF, and failover all affect durability. Test crashes/restarts and acknowledged outcomes against actual configuration, rather than inferring safety solely from script atomicity.

### 26.2. Redis Cluster slots

Keys accessed in a single script/multi-key operation must obey cluster slot constraints; hash tags help locality at the tradeoff of hot slots.

### 26.3. Key eviction

If a Redis receipt is evicted before its TTL due to memory pressure, late retries lose deduplication. Do not place the **sole** receipt protecting money/stock in an evictable cache when the domain demands stronger guarantees.

### 26.4. External DB

A Redis `SETNX` claim before a MongoDB write does not make the two operations atomic. Test crashes between them to catch stuck-pending/duplicate bugs.

## 27. Firestore: transaction callbacks can re-run

The Firestore SDK provides transactional reads/writes and can retry transaction callbacks under contention. Therefore:

- Do not send emails, invoke payment APIs, or trigger irreversible side effects inside the callback.
- Write the receipt/idempotency document and domain mutation inside the transaction when within API capabilities/limits.
- Test concurrent transaction conflicts and callback retries.
- Scope by tenant/user namespace and store fingerprint + result.

### 27.1. Callback re-execution vs. duplicate API requests

Even a single HTTP request can trigger multiple runs of a transaction callback. Java lambda execution count does not equal business commit count.

### 27.2. Document IDs

If each callback invokes `new random document ID`, retries can create different references. Use deterministic IDs when the design requires identical command results.

### 27.3. Listener/index lag

Responses/projections from listeners may arrive after commit; read receipts authoritatively using a supported consistency mode.

## 28. Outbox: request idempotency alone is not enough for side effects

Suppose the Order transition commits once, while the message broker has at-least-once delivery:

~~~mermaid
flowchart LR
    API["Command K"] --> TX["Atomic Order + Receipt + Outbox E"]
    TX --> PUB["Outbox publisher"]
    PUB --> MQ["Message broker"]
    MQ --> CON["Consumer receives E possibly more than once"]
    CON --> DED["Consumer dedupe + effect"]
~~~

### 28.1. Event IDs must be stable

An outbox event has one durable `eventId`. The publisher retries that same `eventId` rather than minting a new event ID per publish attempt.

### 28.2. Consumer deduplication

Consumers use `(consumerName,eventId)` or a business key as a receipt. If both the effect and consumer receipt lie inside the same transactional boundary, they can commit atomically; otherwise a dedicated protocol is needed.

### 28.3. Lost broker ACK

The publisher sends the event successfully, the broker ACK is lost, and the publisher resends; the broker/consumer may see duplicates. Test this exact case.

### 28.4. External side effects

An email can be sent twice if a consumer crashes after SMTP success before saving its receipt. Payment providers may support their own idempotency key; otherwise reconciliation and acceptance/compensation policies are required.

### 28.5. Do not call “Kafka exactly-once” end-to-end

Broker transaction guarantees have defined boundaries. They do not automatically merge a NoSQL database and payment/SMTP providers into one transaction.

## 29. Testing external effects

### 29.1. Payment

Send the same business payment command repeatedly, keeping a stable provider idempotency key. The oracle checks provider charge count, receipt, ledger posting, amount/currency, and refunds/unknown outcomes.

### 29.2. Email/notification

Simulate the provider accepting the send while the response is lost. If the provider does not deduplicate, tests must make the guarantee limit explicit; notification IDs/provider tracking can avoid duplicates within API capabilities.

### 29.3. Inventory

One unique reservation ID and one stock decrement. Releasing a reservation twice must not add stock back twice.

### 29.4. External webhooks

Webhook providers deliver the same event multiple times without ordering guarantees. Consumers must use `eventId`/version and idempotent application.

### 29.5. Never run destructive tests against production

All external-effect tests use isolated sandbox/fake/test accounts; never charge real customers or send real emails.

## 30. Property-based and model-based testing

Beyond fixed example tests, generate random sequences of operations and faults:

~~~text
Operations:
    submit(K,P), retry(K,P), submit(K,Q),
    restartServer(), delayResponse(), dropAck(),
    expireReceipt(), redeliverEvent(E),
    failoverLeader(), readAuthority()

Model:
    at most one committed business effect per scoped K
    key reuse with different semantic payload is rejected
    no decreasing aggregate version
    no duplicate ledger/outbox effect IDs
~~~

### 30.1. Simple abstract model

Maintain `Map<(tenant,operation,key), fingerprint/result>` and business state in a sequential reference model. Compare SUT outputs/invariants under concurrent schedules.

### 30.2. Random schedules and seeds

Log seeds, sequences, and fault schedules so failures are reproducible. Random tests without replay metadata are very hard to debug.

### 30.3. Linearizability

If the contract requires each command to be atomic at a linearization point, inspect the invocation/response history and find a valid sequential order. Not every eventual projection must be linearizable; apply the constraint only to the source of truth.

### 30.4. State machine testing

Test `ABSENT -> PENDING -> COMMITTED`, disallow `COMMITTED -> PENDING`, and disallow the same key with a different fingerprint from reaching `COMMITTED` a second time.

### 30.5. Shrinking

When a test finds a 500-event sequence causing a duplicate, shrink it to a minimal sequence such as “A commit; response lost; B retry” to pinpoint the root cause.

## 31. What to observe in integration tests with real NoSQL

### 31.1. Run across two API instances

Send the same key to two pods/instances sharing one DB. A JVM-local in-memory dedupe cache can pass single-process tests yet fail in distributed setups.

### 31.2. Leader/primary failover

During a transaction/conditional write, trigger a controlled failover in the test environment; after recovery verify durability + deduplication.

### 31.3. Network partitions

Drop responses between API and DB or between API and client at the right moment; avoid corrupting the baseline dataset unrecoverably.

### 31.4. Throttling and retries

Inject bounded 429/503/timeouts. The oracle measures business commits, receipt state, and retry amplification.

### 31.5. Restart the entire API layer

After the first commit, kill/restart all service instances and retry the key; the durable receipt must remain and prevent double effects.

### 31.6. Validate consistency modes

Reading through an eventual index may temporarily miss the receipt. Tests must distinguish temporary lag from duplicate mutations, using reads appropriate to authority semantics.

## 32. Testing two different requests arriving simultaneously with the same key

A specific race:

~~~text
Client A: key K, payload P = amount 100
Client B: key K, payload Q = amount 200

Both arrive simultaneously.
~~~

### 32.1. Correctness condition

At most one payload may commit for key K. The other request must receive a key-reuse conflict, or an in-progress status followed by conflict once the fingerprint is known.

### 32.2. Do not replace the receipt

If A saved fingerprint P, B must not overwrite the receipt with Q and cause A's retry to appear as a different command.

### 32.3. Do not use last-write-wins

LWW can let a committed command's metadata be overwritten by another command even though the first business effect remains intact.

### 32.4. Test replay after the race

Resend P then Q. One must replay the winner's result, and the other must conflict. Zero new mutations.

## 33. Testing against unintended key reuse

### 33.1. Client creates one key per business intent

A key is generated when the user clicks “Pay” for a transaction; HTTP retries reuse that key. Performing another payment must use a new key.

### 33.2. Queue message identity

A producer resending the same event must keep the same `eventId`. If each delivery is wrapped in a brand-new ID, consumer deduplication by delivery ID does not help.

### 33.3. Batch commands

If a batch holds N items, clarify whether idempotency is per-batch or per-item. A mid-batch failure must not silently double-apply the 90 already-committed items when the whole batch is retried.

### 33.4. Key length and entropy

Validate format/length to avoid overly long user-controlled keys causing storage/DoS issues; cryptographic randomness avoids collisions but never replaces namespace/authorization.

### 33.5. Business retries after editing input

If a user changes the amount from 100 to 200 after a failure, that is a **new command** with a new key—do not reuse K hoping the server applies the new payload.

## 34. Testing negative business outcomes

### 34.1. Insufficient stock

If request K is rejected due to insufficient inventory, the API may persist a terminal failure in the receipt. Retrying after restock either returns the saved failure or permits retry per policy; test the chosen contract.

### 34.2. `expectedVersion` conflict

The client sends version 4 while the Order is already at version 5. Retrying the same key must not drop `expectedVersion` and force an update. If the retry duplicates an already-committed command, receipt resolution occurs before or alongside precondition checks depending on design.

### 34.3. Permission denied

Do not let an idempotency receipt bypass authorization after a role is revoked. Replaying sensitive results should check permissions at read time.

### 34.4. Validation mismatch

Malformed JSON schemas, missing currency, or invalid `orderId` values must be rejected before business mutation. Never store a terminal “success” record for invalid input.

### 34.5. Same key, new authenticated principal

If keys are tenant-scoped yet the principal changes, the API must define who is allowed to replay the result; never let a different user access private data just by guessing a key.

## 35. Observability: seeing retries and deduplication

| Metric | Meaning |
|---|---|
| `command_attempts_total` | Requests/attempts received |
| `command_new_commits_total` | Newly committed business commands |
| `idempotency_replays_total` | Requests served from a receipt |
| `idempotency_key_conflicts_total` | Same key / different fingerprint |
| `idempotency_in_progress_total` | Duplicate requests currently in flight |
| `command_unknown_outcome_total` | Ambiguous commits needing resolution |
| `receipt_resolution_latency` | Time to read/recover outcome |
| `duplicate_event_deliveries_total` | Outbox/consumer redeliveries |
| `ledger_duplicate_prevented_total` | Intentional conditional conflicts |
| `receipt_expired_retries_total` | Retries arriving after retention |
| `invariant_violations_total` | Imbalances/duplicate authoritative effects |

### 35.1. Do not put the full key in metric labels

Idempotency keys have high cardinality and may be sensitive. Use bounded operation/result/tenant-tier labels; IDs belong only in redacted/access-controlled structured logs/traces.

### 35.2. Correlation ID and command ID are different

Each HTTP attempt has a different `traceId`, while `commandId` stays stable. Tracing should link attempts back to the same business command without exposing sensitive payloads.

### 35.3. High replay rate is not always a bug

Mobile networks/retries generate legitimate duplicate attempts. What matters is when committed effects exceed distinct business command IDs, key conflicts spike, or unknown outcomes remain unresolved.

### 35.4. Audit receipts

Record `createdAt`, `committedAt`, result ID, fingerprint digest, scope, expiration policy, and source version; avoid raw passwords/payment details in logs.

## 36. Case study: inventory deducted twice after timeout

The application holds `stock=20`; two requests with the same K arrive from a gateway retry. Legacy service:

~~~text
check stock > 0
update stock = stock - 1
respond 200
~~~

### 36.1. Bug

The first request commits, then the ACK is lost; the second request checks `stock > 0` again and deducts another unit, leaving 18 instead of 19.

### 36.2. Fix design

A stable `reservationId`/key, conditional stock decrement, and receipt/reservation record inside a supported atomic boundary or source-authority protocol.

### 36.3. Test suite

Sequential 2×, concurrent 100×, lost ACK, restart, key conflict, releasing reservation twice, and two distinct keys contending for 1 remaining unit of stock.

### 36.4. Oracle

`stock=19`, one reservation, one receipt, one event, no negative stock. When two distinct keys compete for the last unit, only one reservation succeeds.

## 37. Case study: duplicate orders on flaky networks

A `POST /orders` endpoint generates a random UUID whenever called. If a mobile app retries, two Order IDs appear even though the user tapped once.

### 37.1. Design

Attach an idempotency key per intent and persist `key -> orderId/result` alongside the create operation. Never generate a new `orderId` on retry.

### 37.2. Key reuse with a different payload

Retrying the same key with changed cart items/amount must conflict. If the user edited the cart, a new intent with a new key is required.

### 37.3. Test

Timeout after Order commits; retry from a fresh client/different process; assert one Order and the same logical `orderId` returned.

### 37.4. Backup/recovery

After restoring from an older backup, receipts may be lost while a downstream payment was already charged. A recovery policy/ledger/provider reconciliation is needed rather than assuming all stores rewind to the same timestamp.

## 38. Case study: Kafka redelivery and projections

An outbox commits an `ORDER_CONFIRMED` event; the consumer writes a search projection and crashes before sending the broker ACK. The broker redelivers the event.

### 38.1. Projections can upsert by version

If the consumer applies `set status=CONFIRMED, version=5` with a monotonic version condition, replaying v5 becomes a no-op.

### 38.2. Event side effects are not automatically idempotent

A consumer sending an email on every event arrival will send it twice. Use a notification outbox/receipt or provider-supported deduplication.

### 38.3. Test sequence

Deliver E, apply projection, drop ACK, restart consumer, redeliver E; check projection version and notification count against contract.

### 38.4. Duplicate events can arrive late

After the projection advances to version 7, event v5 is redelivered. The consumer must not overwrite back down to v5.

## 39. Case study: receipt TTL too short

A command key K has a 15-minute TTL. Mobile offline queues may replay after 24 hours; event processors may replay after 72 hours.

### 39.1. Scenario

At 09:00 command K commits. At 09:15 the receipt logically expires. The next day the mobile app resends K because it never saw an ACK. The system mistakes K for new.

### 39.2. If the domain operation is a decrement

Stock gets deducted twice if there is no unique business reservation ID/ledger left. TTL is not a protection mechanism for long retry horizons.

### 39.3. Fix

Choose adequate retention, keep durable domain identities or provider event IDs, and prohibit reusing business command IDs for the same entity per policy.

### 39.4. Test

Fake clock/controlled expiration; retry at 14 minutes, 16 minutes, 24 hours, and 3 days; check invariants and documented behavior.

## 40. Fault-injection test design runbook

### Step 1 — Define the operation

Pick `ConfirmOrder`, `ReserveStock`, `ChargePayment`, or `AppendEvent`; document semantic payload, scope, key, and `expectedVersion`.

### Step 2 — Identify the authoritative source

Where is the receipt? Where is the business mutation? What transaction scope exists? Is the outbox in the same commit? Does the external provider offer an idempotency API?

### Step 3 — Write the oracle

One committed mutation per command, no duplicate ledger entries, non-negative stock, same semantic result, conflict on mismatch.

### Step 4 — Build sequential test cases

First attempt, immediate retry, repeated 100 times, same-key/different-body, new-key/same-body, tenant isolation.

### Step 5 — Build concurrent schedules

N threads sharing one key, mixed-payload race, multiple processes, distinct keys competing for one finite resource.

### Step 6 — Inject faults at boundaries

Before commit, during commit, after commit before ACK, dropped HTTP response, process restart, leader failover, event redelivery, receipt TTL expiry.

### Step 7 — Read authoritative state

Inspect receipts, entity versions, balances/stock, outbox, provider receipts, and absence of duplicates.

### Step 8 — Repeat and save seeds

Run multiple schedules with bounded deadlines; log fault timing/seeds/repro steps instead of relying on random sleeps.

### Step 9 — Scope your claims

Claim guarantees only within the tested model: single region, single database/partition, receipt TTL, consistency level, and mocked/sandbox external effects.

## 41. Suggested test dataset

~~~text
Tenant A:
  Order O17: status=NEW, version=4
  Inventory SKU-X: stock=10
  No command receipt K

Tenant B:
  Order O17: status=NEW, version=9
  Inventory SKU-X: stock=20
  No command receipt K

Commands:
  K/P: Confirm A/O17 with expectedVersion=4
  K/Q: Confirm A/O17 but changed payload
  K2/P: Separate business intent with same fields
  B/K: Tenant B request with same textual key K
~~~

### 41.1. Why do two tenants share the same `orderId`/key?

To prove scoping/authorization is correct, with no global-key collision or receipt leakage. Keep the dataset in an isolated test environment.

### 41.2. Establish a clean baseline before each run

Reset via a supported API or use a fresh test namespace; never confuse leftover state from a previous run with the replay under test.

### 41.3. Record receipts with result references

Use stable `confirmationId`/`reservationId` values for the oracle; do not treat random timestamps as proof of a single commit.

## 42. Testing batch and bulk commands

A request containing 100 Order updates:

~~~text
BatchId=B1
Items=O1..O100
~~~

### 42.1. Atomic batch if supported by the engine

If the business contract requires the entire batch to be atomic, the receipt and all 100 effects must share an appropriate transaction. Most NoSQL engines have transaction size/scope limits; tests must account for them.

### 42.2. Partial batches

If only 90/100 items commit before a crash, retrying B1 must recognize each completed item and avoid running those 90 items a second time. A single coarse `DONE/FAILED` batch receipt is insufficient.

### 42.3. Stable item IDs

Each item needs a sub-`commandId`/unique effect ID or per-item processing record so retries remain idempotent.

### 42.4. Mismatched batch payloads

Same `batchId` with a different item list must conflict per policy; never conflate two batches sharing an ID.

### 42.5. Reporting

The API returns replayable per-item results/terminal outcomes; never mark full success while 10 items remain pending.

## 43. Misconceptions to avoid

### “Returning `200 OK` twice means it is idempotent”

No: the DB may have been updated twice while returning identical responses.

### “Having an `Idempotency-Key` header is enough”

No: you need durable receipts, fingerprints, atomic effects/claims, and a TTL policy.

### “Reading the receipt before writing prevents races”

No: two concurrent requests can both read absent.

### “A unique receipt index makes everything atomic”

No if the business update and receipt save occur in two independent commits.

### “A timeout means nothing committed”

No: the ACK may have been lost after commit.

### “When a transaction retry callback re-runs, business side effects are protected”

Only DB writes inside the transaction can be protected; external mail/payment calls inside the callback can still repeat.

### “Redis `SETNX` protects a payment in MongoDB”

There is no cross-engine atomicity from `SETNX` alone.

### “A 1-hour receipt TTL is plenty because HTTP timeouts are 30 seconds”

No if mobile queues, DLQs, or event replays arrive hours or days later.

### “Same payload always means the same business operation”

No: a user may intentionally submit two identical commands under different keys.

### “Same key with a different payload should pick the newer request”

No: key reuse conflicts must be handled explicitly, never silently overwritten.

### “At-least-once delivery equals exactly-once effect”

Not automatically: you need idempotent effects/receipts at the consumer authority.

### “Unit tests on one JVM prove production safety”

No: you need multi-instance tests, a durable DB, and failure injection.

### “A cached receipt is enough for business-critical writes”

No if cache eviction/restart/failover drops the receipt before the retry horizon.

### “Idempotency does not need authorization checks”

No: replaying another tenant's result can leak data.

### “Testing concurrency eliminates the need to test lost ACKs”

They are independent failure modes; test both.

### “Restoring a DB from backup preserves all idempotency records”

No if receipts and downstream effects are restored to different points in time.

## 44. Checklist before shipping an idempotent API

1. Have you defined the concrete **business operation** and what counts as an “effect”?
2. Is there a stable idempotency key per user intent?
3. Do client/gateway retries preserve the exact key?
4. Is the key scoped appropriately by authenticated tenant/operation?
5. Are same-key/different-payload requests rejected cleanly?
6. Is the fingerprint canonical and versioned?
7. Are receipts stored durably rather than in a JVM-local map?
8. Are claim/receipt and business mutation atomic or recoverable?
9. Are unique keys/conditional writes enforced at the authority?
10. Are version/CAS guards in place to prevent lost updates?
11. Are `PENDING`/`COMMITTED` states and an `UNKNOWN` resolution protocol defined?
12. Does the receipt store the result ID/status needed for replay?
13. Is receipt retention longer than the retry/delayed-replay window?
14. Have TTL expiry semantics been tested?
15. Does domain uniqueness protect after receipt expiry where needed?
16. Do all side effects via outbox/providers have their own deduplication?
17. Are event IDs and command IDs stable across retries?
18. Are transaction retry callbacks free of direct external side effects?
19. Are concurrent requests with the same K handled properly?
20. Have concurrent same-K/different-payload races been tested?
21. Have lost ACKs **after commit** been tested?
22. Have process restarts after commit been tested?
23. Have leader failovers/connection resets been tested per backend?
24. Have stacked multi-layer retries been tested?
25. Have 429/throttling and retry budgets been tested?
26. Have tenant isolation and receipt-replay permissions been tested?
27. Do assertions check **authoritative business effects**, not just responses?
28. Has outbox/CDC redelivery been verified?
29. Have partial batch success/resume cases been tested if supported?
30. Are replay/conflict/unknown/invariant-violation metrics in place?
31. Has backup restore/receipt loss been tested if part of the recovery model?
32. Have published guarantees been explicitly scoped?

## 45. Practice exercises

### Exercise 1 — What is idempotency?

Distinguish between “the HTTP request arrived once”, “the handler ran once”, and “the business effect committed once”. Why is only the last one the critical oracle?

### Exercise 2 — Identifying operations

Classify `set status=PAID`, `counter+=1`, `put item`, `append event`, and `delete by id` by natural idempotency and hidden side effects.

### Exercise 3 — Lost ACK

Write a timeline: server commits, ACK is lost, client times out, retry arrives. State the expected state/receipt and how a fault injector forces the exact timing.

### Exercise 4 — Same key, same payload

Send K,P 100 times sequentially; specify the status/result contract and business mutation count.

### Exercise 5 — Concurrency

Use `CountDownLatch` to have 100 threads send K,P together; assert one commit and identical semantic results.

### Exercise 6 — Payload mismatch

Send K,P then K,Q with a different amount; why must it conflict rather than picking the latest request?

### Exercise 7 — Concurrent mismatch

Two requests K,P and K,Q arrive simultaneously. Design the oracle for “at most one payload committed” and the loser's response.

### Exercise 8 — Different key, same body

A user buys two identical items twice using K1 and K2. Why should you not deduplicate solely on raw payload hash?

### Exercise 9 — JSON canonicalization

Design a fingerprint that stays stable when JSON field order changes while still catching changes to amount, currency, or `orderId`.

### Exercise 10 — Tenant isolation

Tenants A and B both use textual key K. Design the receipt namespace and test that results do not leak across tenants.

### Exercise 11 — Check-then-write

Two threads both read receipt absent and then deduct stock. Diagram the interleaving and pick an appropriate atomic primitive.

### Exercise 12 — Receipt first, effect later

A service saves a `COMMITTED` receipt before updating the Order, then crashes. Why can a retry report a false success?

### Exercise 13 — Effect first, receipt later

A service updates the Order and crashes before saving the receipt. Why can a retry duplicate? Propose a transaction or recoverable protocol.

### Exercise 14 — `PENDING`

Design a `PENDING`/`COMMITTED`/`UNKNOWN` state machine with lease/fencing, and explain recovery when the old worker is still running.

### Exercise 15 — Transaction callback

A MongoDB transaction callback sends an email. If the callback is retried, what happens? Design an outbox alternative.

### Exercise 16 — DynamoDB

Design `TransactWriteItems` combining conditional receipt item + Order update + outbox event, noting the limits of `ClientRequestToken`.

### Exercise 17 — Cosmos DB

Why can a receipt and Order in the same logical partition use a transactional batch while across different partitions they require another protocol?

### Exercise 18 — Cassandra

An LWT receipt claim succeeds, yet the Order update in another partition fails. Analyze the atomicity gap and recovery.

### Exercise 19 — Redis

Redis `SETNX` claims a receipt, followed by a MongoDB decrement. The service crashes between steps. Why is the Redis claim insufficient, and how would you test this?

### Exercise 20 — Firestore

A transaction callback re-runs due to contention. Design a test proving callback count differs from business commit count.

### Exercise 21 — TTL

Receipt TTL is 15 minutes while mobile retries after 24 hours. Propose a policy preventing duplicates on stock/payment operations.

### Exercise 22 — Different errors

Classify validation error, key conflict, 429, transient DB timeout, and unknown commit; how may the client retry each?

### Exercise 23 — Retry amplification

Mobile retries 3×, gateway retries 2×, backend SDK retries 3×. Design metrics/deadlines verifying one business effect across all attempts.

### Exercise 24 — Outbox

Order commits and event E appears once in the outbox; the broker delivers E three times. Write the consumer dedupe oracle.

### Exercise 25 — Payment provider

The provider accepts a charge but the response is lost. Design a stable provider key, receipt lookup, and reconciliation before charging again.

### Exercise 26 — Notifications

A consumer sends an email and crashes before ACK. What guarantees can and cannot be promised if the SMTP provider does not support deduplication?

### Exercise 27 — Batch

A 100-item batch commits 90 items and crashes. Design per-item identities/checkpoints so retries do not duplicate.

### Exercise 28 — Model-based

Build a reference model for `(tenant,operation,key) -> result` and generate random submit/retry/restart/dropAck/expire events.

### Exercise 29 — Linearizability

Collect an invocation/response history for two concurrent same-key requests. Find a valid sequential ordering or pinpoint the violation.

### Exercise 30 — Failover

Inject a leader failover after commit but before response. Verify receipt durability and business correctness per write concern/consistency.

### Exercise 31 — Fake vs. real DB

A `synchronized` fake passes a 100-thread test while two pods in production duplicate. List the integration tests needed.

### Exercise 32 — Read replicas

A receipt just committed, yet an eventual replica read still reports absent. Why must that never be taken as proof to re-apply?

### Exercise 33 — Authorization

A user guesses another tenant's idempotency key; how do you stop the replay API from returning sensitive results?

### Exercise 34 — Restore

A backup restores the Order and receipt from yesterday, yet the payment provider already processed a charge today. Design reconciliation and idempotency to avoid double charging.

### Exercise 35 — End-to-end Java/NoSQL

Design `POST /orders/{id}/confirm` using Java + a NoSQL database of your choice: typed DTO, fingerprint, receipt/transaction authority, `expectedVersion`, outbox, retry/unknown outcome, TTL, tenant scope, and 15 test scenarios with oracles.

---

**Conclusion:** **Testing idempotency when the same request is retried** must prove something deeper than “the API did not error”: **one business intent produces at most one authoritative effect within its published scope and lifetime**, even when clients, gateways, SDKs, or message brokers redeliver. The single most important test is **database commit succeeds while the ACK never reaches the client**, followed by **concurrent requests sharing the same key** and **same key with different payloads**. To pass these checks, a system needs scoped keys/fingerprints, durable receipts, atomic transactions/conditional writes or sound recovery protocols, version/tombstone guards, appropriate TTLs, and outbox/consumer idempotency for side effects. Never check only HTTP status codes: read **authoritative receipts, versions, ledgers, stock counts, and event IDs** to verify there is no second effect, no missed first effect, and no confusion between a new command and an old retry.
