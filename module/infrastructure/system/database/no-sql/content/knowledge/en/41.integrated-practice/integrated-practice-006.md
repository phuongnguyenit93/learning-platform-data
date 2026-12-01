# Protecting Concurrent Updates with Conditional Writes or Appropriate Transactions

A Java booking application has **one seat** left on a trip. Two customers click “Book now” at the same time. Both API instances read `remaining = 1`, both write `remaining = 0`, and both return success. The stored value ends up at 0, yet the system sold **two tickets for one seat**. In another scenario, two requests both read a balance of 500,000 VND; one deducts 100,000 and the other adds 200,000. If both compute results from the stale read and overwrite each other, a valid transaction is lost.

This is a **concurrent update** bug. In NoSQL systems, a single document or key typically provides the strongest atomic guarantees, while multi-record consistency depends heavily on the specific engine, partitioning scheme, and API. Replicas, WALs, or write durability alone do not prevent lost updates, double bookings, or write skew.

This lesson belongs to the **Integrated Practice** chapter of the **Database No SQL** module. We will design a lab protecting inventory and reservations using **conditional writes, compare-and-set (CAS), optimistic concurrency/versioning, and transactions when needed**; implement a Java 17 model; build multi-threaded and fault-injected tests; and compare primitives across MongoDB, DynamoDB, Cosmos DB, Cassandra/ScyllaDB, Redis, Firestore, and other document stores.

> **The goal is not “zero conflicts.”** Competing requests may legitimately be rejected. The goal is **never committing state that violates business invariants**, never losing acknowledged writes, never doubling effects on retries, and returning clear responses so clients can handle conflicts cleanly.

## 1. Expected outcomes of this practice

After this lesson, you will be able to:

1. Define an operation's invariants before writing queries.
2. Distinguish single-document atomic updates from multi-record transactions.
3. Write conditional updates checking `available >= quantity` directly at storage.
4. Use `version`/ETag/CAS to block overwrites based on stale reads.
5. Separate **concurrency control** from **retry idempotency**.
6. Identify when transactions still fall short due to isolation levels or write skew.
7. Design tests with concurrent start barriers, fault injection, and data oracles.
8. Select the right primitive for the engine and partition scope while weighing costs.

### 1.1. Running problem

We manage `InventoryItem` keyed by `(tenantId, sku)` and `Reservation` identified by a stable `commandId`. When reserving `q` units:

~~~text
Precondition:
    item exists
    q > 0
    available >= q

Commit:
    available := available - q
    version := version + 1
    create a unique reservation for commandId
    record an idempotency receipt
    record an outbox event if required

Invariant:
    available >= 0
    one business reservation per commandId
    no successful response without durable reservation
    committed operations do not disappear under supported failure model
~~~

### 1.2. Multiple inventory units

When `available = 10` and 20 users simultaneously reserve 1 unit each, the right outcome is **at most 10 successful reservations**, `available = 0`, and zero duplicate reservations. All 20 requests need not succeed.

### 1.3. Multi-tenancy

Tenant A and Tenant B may both have the same `sku`. Every condition, uniqueness rule, and authority must include a trusted tenant scope; never trust a client-fabricated `tenantId` to access another tenant.

## 2. Business invariants differ from performance targets

A system can sustain 50,000 writes/s and still be broken if one transaction oversells stock. Define:

| Invariant | Meaning | Scope |
|---|---|---|
| `available >= 0` | Never reserve beyond stock | One `InventoryItem` |
| `version` advances on state change | Never regress state | One `InventoryItem` |
| Each `commandId` creates at most one reservation | Retries never multiply effects | Key namespace |
| One seat has at most one active booking | Zero double booking | One seat/time slot |
| Total debits = total credits | Conservation of money | Multiple ledger entries |
| Never two active write leaders | Single authority | Shard/epoch |
| Zero cross-tenant reads/writes | Authorization isolation | Tenant, API, storage |

### 2.1. Which invariants can be protected on one key?

`available >= 0` on a single `InventoryItem` can be enforced with a conditional update on that item as long as **every writer** goes through the same authority.

### 2.2. Which invariants span multiple keys?

Deducting stock, creating a reservation, and writing an outbox record across separate documents may require a **transaction** within engine-supported bounds or a recoverable protocol.

### 2.3. What makes a commit correct?

Not merely the database returning `success`, but confirming all coupled fields/records per contract: stock updated, reservation written, idempotency uniqueness enforced, and durability satisfied.

### 2.4. A transaction does not replace authorization

Even an atomic operation can mutate the wrong tenant if the filter omits `tenantId`. Security predicates are part of correctness.

## 3. Lost updates: unprotected read–modify–write

Initial item:

~~~json
{
  "tenantId": "T1",
  "sku": "SEAT-17",
  "available": 1,
  "version": 4
}
~~~

Two handlers:

~~~text
Time    Request A                         Request B
--------------------------------------------------------
T0      read available=1
T1                                        read available=1
T2      calculate next=0
T3                                        calculate next=0
T4      write available=0
T5                                        write available=0
T6      return RESERVED                   return RESERVED
~~~

### 3.1. Why is the final state misleading?

`available=0` looks valid, yet two reservations were accepted. A test checking only `available >= 0` misses the bug; you must reconcile reservations and actual side effects.

### 3.2. Counter lost updates

One thread writes `balance = 500 - 100` while another writes `balance = 500 + 200`; last-write-wins yields 400 or 700 instead of 600. A valid mutation was silently dropped.

### 3.3. Java `synchronized` alone is insufficient

A single-JVM lock cannot coordinate two pods, batch workers, or other services writing to the database. Neither does an in-memory lock survive process crashes or leader failovers.

### 3.4. Strong reads followed by unconditional writes are still broken

A strongly consistent read does not make the **read + later write** pair atomic. Another writer can interleave right after the read.

## 4. Common anti-pattern: check-then-act

~~~java
// UNSAFE under multiple concurrent writers.
Inventory item = repository.findByTenantAndSku(tenant, sku);
if (item.available() >= quantity) {
    repository.save(item.withAvailable(
        item.available() - quantity));
    return "RESERVED";
}
return "INSUFFICIENT";
~~~

### 4.1. Race window

Between `find` and `save`, other writers can intervene. Even a simple read-committed transaction will not eliminate the race unless writes carry matching guards.

### 4.2. Application-only checks do not protect data

Push invariant preconditions down into the same atomic operation at the authoritative storage layer.

### 4.3. Read–modify–write still works when paired with CAS

Reading current state, computing a candidate, and writing with `version = expected` is valid optimistic concurrency when every writer respects and handles CAS failures.

## 5. Single-item solution: conditional atomic update

Conceptually:

~~~text
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE tenantId = :tenant
  AND sku = :sku
  AND available >= :quantity
  AND item exists;
~~~

This is **pseudo-query notation**, not universal syntax across all NoSQL engines. Both the predicate and deduction must execute **atomically on the same authoritative item**.

### 5.1. Only one writer wins the last unit

Two requests with `q=1`, `available=1`: the DB serializes or linearizes the conditional updates properly; one succeeds, and the other sees the predicate fail and is rejected.

### 5.2. Conditions evaluate committed state at write time

Never check `available` from request JSON or caches. Predicates must evaluate stored authoritative state per engine semantics.

### 5.3. Do not overgeneralize from “atomic increment”

An unconditional atomic decrement can push `available` negative. Atomicity of an arithmetic operator does not enforce a domain constraint.

### 5.4. Interpreting conditional failures

A `condition failed` outcome can mean missing item, stale version, insufficient stock, or another conflict. Design an error taxonomy and conditional re-reads to disambiguate when needed.

### 5.5. One operation does not guard external side effects

If an email is sent before the conditional update, both requests might send emails even though only one reservation committed. Side effects need an outbox and idempotency.

## 6. Optimistic concurrency with version or ETag

A conditional update:

~~~text
Read:
    Order version = 12, status = NEW

Attempt:
    IF version == 12 AND status == NEW
    THEN set status=CONFIRMED, version=13
~~~

### 6.1. Compare-and-set (CAS)

CAS permits a mutation only if the version or token still matches expectations, preventing stale snapshots from overwriting newer state.

### 6.2. How should versions increment?

On a successful update, increment `version` inside the **same atomic operation**. Reading a version and updating it in a separate command still races.

### 6.3. ETag

Some document stores provide server-generated ETags or CAS tokens. Pass the token in `If-Match` conditional writes per API—never synthesize ETags from client timestamps.

### 6.4. Conflicts are valid outcomes

A CAS failure signals another writer updated state, not a database malfunction. Clients can reload, merge, or return `409 Conflict` per business rules.

### 6.5. Never retry a CAS failure by dropping the guard

Seeing a `version conflict` and issuing an unconditional overwrite “to make it succeed” destroys the entire lost-update protection.

## 7. When to guard by version vs. value?

### 7.1. Preventing negative quantities

`available >= qty` expresses the invariant directly. Guarding only by `version` without rechecking `available` leaves room for calculation bugs in stale readers.

### 7.2. Preventing profile edit overwrites

`version = expected` fits when a client updates a record it inspected—say one person edits an address while another edits a phone number. A conflict creates an opportunity to merge changes.

### 7.3. Combining both conditions

`available >= qty AND version = expected` is appropriate when callers insist on acting on a specific snapshot/version. Note that it raises contention; if only non-negative stock matters, the version precondition may be unnecessary.

### 7.4. Enforcing domain transitions

`status = PENDING AND version = expected` blocks jumping straight from `CANCELLED` to `PAID`. Version checks never replace state-machine validation.

### 7.5. Checking multiple fields

Predicates can span multiple fields of the same document, provided the engine evaluates predicate + mutation atomically and every writer goes through that authority.

## 8. Concurrency control differs from idempotency

Consider three requests:

~~~text
A: reserve seat S, commandId=K1
B: reserve seat S, commandId=K2
C: retry exactly A, commandId=K1
~~~

### 8.1. A and B are competing intents

At most one may claim the seat if only one remains. This requires conditional updates, unique constraints, or transactions.

### 8.2. A and C are the same intent

If A succeeded and the response dropped, C must not reserve another seat. This requires an **idempotency receipt**, deterministic reservation ID, or command-level uniqueness.

### 8.3. Conditional decrements alone do not prevent retry duplicates

With 10 seats left, A decrements 10→9; a retried C without deduplication decrements 9→8 because both still satisfy `available >= 1`.

### 8.4. Where are receipts stored?

Store `(authenticatedTenantId, operation, commandId)` alongside a fingerprint and outcome in durable storage, sharing an atomic boundary or recoverable protocol with the business mutation.

### 8.5. Same key, different payload

If `K1` previously ran with `quantity=1` and a retry arrives with `quantity=3`, that is a key-reuse conflict. Never silently accept the new payload or replay the old success without checking fingerprints.

## 9. Processing flow for a reservation

~~~mermaid
flowchart TD
    REQ["Reserve(tenant, sku, q, commandId)"] --> AUTH["Authorize tenant + validate payload"]
    AUTH --> REC{"Receipt exists?"}
    REC -->|Yes, same fingerprint| REPLAY["Replay stored result"]
    REC -->|Yes, different fingerprint| CONFLICT["Key conflict"]
    REC -->|No| ATOMIC["Atomic reserve + receipt + outbox"]
    ATOMIC -->|Committed| OK["Reservation result"]
    ATOMIC -->|Insufficient| NO["Terminal rejection per policy"]
    ATOMIC -->|Unknown outcome| RESOLVE["Resolve authoritative receipt"]
    RESOLVE --> REC
~~~

### 9.1. Receipt lookups alone do not guarantee safety

Two requests can both observe the receipt as absent. Winner vs. loser must be arbitrated by storage-level uniqueness or conditional transactions.

### 9.2. Are terminal business failures recorded?

When stock is insufficient, you may persist a failure receipt for `commandId` or allow retries after restocking. State the contract explicitly; this lab **persists terminal `INSUFFICIENT` receipts**.

### 9.3. Unknown commit is not failure

A timeout after commit leaves the client uncertain of the outcome. Retries keep the same `commandId` and look up the authoritative receipt rather than generating a fresh command.

## 10. Multiple records: a single-item guard is not enough

Reserving a seat may involve:

~~~text
Inventory: available := available - 1
Reservation: create unique reservationId
Order: status := RESERVED
Outbox: append ReservationCreated
Receipt: commandId -> result
~~~

If each write is independent, crashing after the decrement but before creating the reservation permanently leaks a seat; crashing after creating the reservation but before writing the receipt lets retries double-reserve.

### 10.1. Properly scoped transactions

If the engine supports atomic transactions across the related documents, put preconditions, mutations, receipt, and outbox in the **same transaction** within size, duration, and partition bounds.

### 10.2. Fitting aggregates/documents

If fields that must change together fit inside one bounded item, single-item CAS/transactions can be simpler and faster than distributed multi-document transactions.

### 10.3. Never embed unbounded reservation lists

To gain single-document atomicity, never dump all reservations into an unbounded array. Balance atomic boundaries against document size and retention.

### 10.4. When transactions are unavailable

Use a single authoritative record/ledger, a reservation state machine, and recoverable outbox/CDC/sagas with explicit idempotency and invariants—never merely “write both sides and retry.”

## 11. Atomicity, isolation, and durability are three separate questions

| Capability | What it answers | What it does NOT automatically guarantee |
|---|---|---|
| Atomicity | A set of writes commits all-or-nothing | Business uniqueness outside the set |
| Isolation | How concurrent transactions see each other | Durability across failovers |
| Durability | Which failures ACKed commits survive | Logic errors causing double booking |
| Conditional write | Protects a predicate on one update | Consistency across independent items |
| Idempotency | Replaying the same command adds no extra effect | Competing commands for shared stock |
| Ordering/fencing | Who holds write authority and in what order | Other domain constraints |

### 11.1. “Supports transactions” does not mean serializable

An engine can support snapshot isolation while still permitting write skew across transactions writing disjoint documents.

### 11.2. Match isolation to invariants

Set-wide predicates (like `at least one on-call doctor`) require serializable transactions or an explicit shared guard/constraint; snapshot isolation alone can fall short.

### 11.3. At what boundary do guarantees hold?

Check whether guarantees span a local partition, collection, table, database, region, or globally. Never infer transaction scope from the generic phrase “NoSQL transaction.”

### 11.4. Durability must align with goals

An atomic write acknowledged under weak replication settings can still vanish during failover under your failure model. Choose and test matching write concern, quorum, and durability settings.

## 12. Write skew: two writers mutating different documents

Doctors A and B are both on call. Business rule: **at least one doctor must always remain on call**.

~~~text
Transaction T1:
    read A=ON, B=ON
    set A=OFF

Transaction T2:
    read A=ON, B=ON
    set B=OFF

Both commit under an isolation model allowing write skew.
Final state: A=OFF, B=OFF  (violates invariant)
~~~

### 12.1. Why is per-doctor CAS insufficient?

T1 writes A and T2 writes B; their writes touch disjoint version keys, so both can succeed despite reading the same prior snapshot.

### 12.2. Snapshot isolation can permit write skew

This differs from lost updates. Snapshot-consistent transactions do not automatically protect multi-row/multi-document invariants.

### 12.3. Safeguards

Use serializable transactions or predicate locks where supported, funnel both transitions through a shared `OnCallGuard` document updated via CAS, or serialize commands through a single authoritative scheduler.

### 12.4. Tests must inspect both records

After both transactions finish, the oracle asserts `count(ON) >= 1`—never merely checking that each update returned HTTP 200.

## 13. Unique constraints and double booking

Example: seat S17 on flight F1 may have at most one active reservation.

### 13.1. Checking “nobody booked it” then inserting is broken

Two writers can both observe zero reservations and each insert a distinct document.

### 13.2. Use a unique key per slot

An authoritative row keyed `(tenantId, flightId, seatId)` with conditional insert or conditional state transitions prevents two claims on the same slot.

### 13.3. Uniqueness must have the right scope

Uniqueness on `(tenant,seat)` fails because seat S17 exists on many flights. Uniqueness on `(tenant,flightId,seatId)` fits the domain.

### 13.4. Partitioning affects uniqueness

If constraints enforce uniqueness **within one partition**, competing claims for a slot must live in the same partition or use an authoritative unique registry.

### 13.5. Expiration/cancellation differs from blind deletes

Cancelling a reservation must guard on version/state so a delayed stale cancel never deletes a newer booking that claimed the freed slot.

## 14. Choosing primitives by update scope

| Need | Preferred primitive | Additional checks |
|---|---|---|
| Non-negative counter on one item | Atomic conditional decrement | Idempotency, consistency |
| Lost updates on one document | `version`/ETag CAS | Retry/reload on conflict |
| Conditional state transition | State + version predicate | Domain state machine |
| Unique resource creation | Conditional create/unique key | Namespace, tenant |
| One command updating multiple items | Conditional transaction | Isolation, size/partition limits |
| Predicate spanning multiple documents | Serializable or guard key | Write skew / phantoms |
| Source lacks needed transaction | Single authority + saga/outbox | Recovery, reconciliation |
| Multi-writer lock | Lock/lease with fencing | Crashes, TTL, stale owners |
| Replicated multi-region writes | Conflict/authority protocol | RPO, merge semantics |

### 14.1. Pick the smallest primitive that upholds the invariant

When a single-item condition suffices, avoid multi-document transactions that add latency, cost, and contention.

### 14.2. Never pick smaller than the invariant

A conditional update on `Inventory` does not guarantee the `Reservation` record and receipt exist. If business success requires both, expand the atomic boundary.

### 14.3. Add complexity deliberately

Introduce distributed locks, queues, or sagas only when well-scoped CAS or transactions cannot satisfy the workload or invariants.

## 15. Lab: data, API, and requirements

Illustrative API:

~~~text
POST /tenants/{tenantId}/inventory/{sku}/reservations
Idempotency-Key: command-123
If-Match: version=5  # optional per business contract

Body:
    { "quantity": 1 }

Success:
    { "reservationId": "...", "remaining": 0, "version": 6 }
~~~

### 15.1. Setup

Seed item `T1 / SEAT-17` with `available=10`, `version=0`. Generate 100 requests comprising 80 distinct command IDs and 20 retries reusing keys from issued commands.

### 15.2. Endpoint is illustrative

Having `tenantId` in the URL path does not make it trustworthy. The server must extract the trusted tenant from the auth principal and verify it against the path.

### 15.3. Response contract

`201/200` for committed reservations or replays per API, `409` for version or idempotency conflicts, and `422`/business error for insufficient stock per contract. Unknown outcomes must let clients query by `commandId`.

### 15.4. Success oracle

With 10 units and 80 unique `quantity=1` intents, **at most 10—and absent permanent errors, exactly 10—** succeed. `available=0`, each key produces at most one reservation, and committed unique reservations equal 10.

## 16. Designing the NoSQL documents for the lab

~~~json
{
  "pk": "INV#T1#SEAT-17",
  "tenantId": "T1",
  "sku": "SEAT-17",
  "available": 10,
  "version": 0
}
~~~

~~~json
{
  "pk": "RECEIPT#T1#RESERVE#command-123",
  "tenantId": "T1",
  "commandId": "command-123",
  "fingerprint": "sha256:...",
  "status": "COMMITTED",
  "reservationId": "res-command-123",
  "remaining": 9
}
~~~

~~~json
{
  "pk": "RESERVATION#T1#command-123",
  "tenantId": "T1",
  "sku": "SEAT-17",
  "quantity": 1,
  "state": "ACTIVE"
}
~~~

### 16.1. Logical identities differ from partition keys

In one engine, these records may share a logical partition; in another, they span different partitions. This is a **logical model** that must be mapped onto your engine's real transaction scope.

### 16.2. Receipt fingerprints

Compute from semantic fields (`operation`, trusted tenant, SKU, quantity, and `expectedVersion` if part of the contract). Never hash uncanonicalized raw JSON to avoid false conflicts.

### 16.3. Result stored in the receipt

Retrying the same `commandId` and payload returns the recorded `reservationId` and outcome without running the decrement again.

### 16.4. Avoid custom unique registries when a native primitive suffices

If a conditional create on a key representing the seat/slot suffices, use it. Avoid extra layers of state that easily drift.

## 17. Java 17: domain commands and outcomes

The types below are driver-agnostic; NoSQL adapters must uphold the atomic contract.

~~~java
import java.util.Objects;

public record ReserveCommand(
    String tenantId,
    String sku,
    String commandId,
    int quantity
) {
    public ReserveCommand {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(sku);
        Objects.requireNonNull(commandId);
        if (tenantId.isBlank() || sku.isBlank()
                || commandId.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("invalid request");
        }
    }
}

public sealed interface ReserveOutcome
    permits Reserved, Insufficient, UnknownItem, KeyConflict {
}

public record Reserved(
    String reservationId,
    int remaining,
    long committedVersion
) implements ReserveOutcome {}

public record Insufficient(
    int remaining
) implements ReserveOutcome {}

public record UnknownItem() implements ReserveOutcome {}
public record KeyConflict() implements ReserveOutcome {}

public interface ReservationPort {
    // One logical command must have at most one business effect.
    ReserveOutcome reserveOrReplay(ReserveCommand command);
}
~~~

### 17.1. Ports define business operations, not SQL queries

MongoDB, DynamoDB, or Cosmos adapters implement transactions, conditions, and receipts. Never let the service layer `find` and `save` without CAS.

### 17.2. Unknown outcomes in real interfaces

This minimal example assumes the port returns stable outcomes. Production adapters need a dedicated result type or exception for **ambiguous commits** so callers resolve or retry with the same `commandId` instead of confusing it with `Insufficient`.

### 17.3. Never treat `KeyConflict` as stock contention

It occurs only when the same `commandId` carries different meaning. Two distinct `commandId`s competing for the last unit get `Insufficient`, not a key conflict.

### 17.4. Access protection

Pass `tenantId` after server authentication and authorization. Never let a mobile payload select another tenant.

## 18. Java: in-memory fake authority for defining tests

This fake uses a JVM-wide lock to **simulate a single commit point in memory**. It is strictly for unit tests and illustration—**never use it in production**, as it is non-durable and unprotected across processes.

~~~java
import java.util.HashMap;
import java.util.Map;

public final class InMemoryReservationFake
    implements ReservationPort {

    private record StockKey(String tenantId, String sku) {}
    private record ReceiptKey(
        String tenantId, String operation, String commandId) {}
    private record Stock(int available, long version) {}
    private record Receipt(
        ReserveCommand original, ReserveOutcome result) {}

    private final Map<StockKey, Stock> stock = new HashMap<>();
    private final Map<ReceiptKey, Receipt> receipts = new HashMap<>();
    private int committedReservations;

    public synchronized void seed(
            String tenantId, String sku, int available) {
        if (available < 0) throw new IllegalArgumentException();
        stock.put(new StockKey(tenantId, sku),
            new Stock(available, 0));
    }

    @Override
    public synchronized ReserveOutcome reserveOrReplay(
            ReserveCommand cmd) {
        ReceiptKey receiptKey = new ReceiptKey(
            cmd.tenantId(), "RESERVE", cmd.commandId());
        Receipt prior = receipts.get(receiptKey);
        if (prior != null) {
            return prior.original().equals(cmd)
                ? prior.result()
                : new KeyConflict();
        }

        StockKey key = new StockKey(cmd.tenantId(), cmd.sku());
        Stock current = stock.get(key);
        ReserveOutcome result;

        if (current == null) {
            result = new UnknownItem();
        } else if (current.available() < cmd.quantity()) {
            result = new Insufficient(current.available());
        } else {
            int next = current.available() - cmd.quantity();
            long newVersion = current.version() + 1;
            stock.put(key, new Stock(next, newVersion));
            committedReservations++;
            result = new Reserved(
                "RES#" + cmd.tenantId() + "#" + cmd.commandId(),
                next,
                newVersion);
        }
        // Fake critical section stands for an atomic business
        // state + receipt commit at the real storage authority.
        receipts.put(receiptKey, new Receipt(cmd, result));
        return result;
    }

    public synchronized int available(
            String tenantId, String sku) {
        return stock.get(new StockKey(tenantId, sku)).available();
    }

    public synchronized int commits() {
        return committedReservations;
    }

    public synchronized int receiptCount() {
        return receipts.size();
    }
}
~~~

### 18.1. What the fake protects

Only one thread checks stock and writes the receipt at a time. Because the fake uses one monitor, concurrent requests cannot oversell within **the same JVM**.

### 18.2. Failure contract

Here both `Insufficient` and `UnknownItem` are persisted as terminal receipts; production may choose differently, provided the policy is consistent and explicit.

### 18.3. The fake does not simulate durable commits

When the process exits, maps disappear. Crash-retry integration tests must swap the fake for a real datastore with durable receipts.

### 18.4. Be careful with IDs

`"RES#"+tenant+"#"+commandId` is illustrative; production should use typed or binary-safe key framing to avoid delimiter collisions and validate lengths/charsets.

### 18.5. TTL and outbox omitted

In production, add receipt retention, unique reservation records, and outbox events committed atomically or via a recoverable protocol.

## 19. JUnit: two distinct requests racing for one unit

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

final class InventoryConcurrencyTest {
    @Test
    void onlyOneDistinctCommandWinsLastSeat() throws Exception {
        InMemoryReservationFake store =
            new InMemoryReservationFake();
        store.seed("T1", "SEAT-17", 1);

        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        try {
            List<Future<ReserveOutcome>> jobs = new ArrayList<>();
            for (int i = 0; i < 2; i++) {
                final String id = "command-" + i;
                jobs.add(pool.submit(() -> {
                    ready.countDown();
                    if (!start.await(5, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("gate timeout");
                    }
                    return store.reserveOrReplay(
                        new ReserveCommand("T1", "SEAT-17", id, 1));
                }));
            }
            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();

            int successful = 0;
            for (Future<ReserveOutcome> job : jobs) {
                ReserveOutcome result = job.get(
                    10, TimeUnit.SECONDS);
                if (result instanceof Reserved) {
                    successful++;
                } else {
                    assertInstanceOf(Insufficient.class, result);
                }
            }
            assertEquals(1, successful);
            assertEquals(1, store.commits());
            assertEquals(0, store.available("T1", "SEAT-17"));
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

### 19.1. Why use a barrier?

`CountDownLatch` maximizes the chance both tasks start simultaneously. Calling A then B sequentially tests ordering, not races.

### 19.2. Passing on the fake is not passing on NoSQL

Re-run the same scenario across multiple API instances and a real database adapter. Network scheduling can prevent overlap; use failpoints or storage-adjacent barriers when deterministic interleaving is needed.

### 19.3. Multi-part oracle

One success, stock 0, exactly one reservation, and version incremented once. The fake inspects `commits`; production tests must inspect real reservation, receipt, and outbox records.

## 20. JUnit: 100 retries with the same `commandId`

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

final class ReservationIdempotencyTest {
    @Test
    void sameCommandHasOneEffect() throws Exception {
        InMemoryReservationFake store =
            new InMemoryReservationFake();
        store.seed("T1", "SEAT-17", 10);
        ReserveCommand cmd =
            new ReserveCommand("T1", "SEAT-17", "K1", 1);

        int n = 100;
        ExecutorService pool = Executors.newFixedThreadPool(n);
        CountDownLatch ready = new CountDownLatch(n);
        CountDownLatch go = new CountDownLatch(1);
        try {
            List<Future<ReserveOutcome>> jobs = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                jobs.add(pool.submit(() -> {
                    ready.countDown();
                    if (!go.await(5, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("gate timeout");
                    }
                    return store.reserveOrReplay(cmd);
                }));
            }
            assertTrue(ready.await(5, TimeUnit.SECONDS));
            go.countDown();
            String reservationId = null;
            for (Future<ReserveOutcome> job : jobs) {
                Reserved result = assertInstanceOf(
                    Reserved.class, job.get(10, TimeUnit.SECONDS));
                if (reservationId == null) {
                    reservationId = result.reservationId();
                }
                assertEquals(reservationId, result.reservationId());
            }
            assertEquals(9, store.available("T1", "SEAT-17"));
            assertEquals(1, store.commits());
            assertEquals(1, store.receiptCount());
        } finally {
            go.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

### 20.1. Different outcome from the previous test

Two distinct keys racing for one unit yield one winner; 100 attempts with **the same key** must all return the single committed reservation without deducting 100 times.

### 20.2. Concurrent retries and timeouts

If an adapter returns `IN_PROGRESS` while the winner is still committing, tests may check bounded wait/202 responses before eventual replay per API contract. The fake serializes calls and returns immediately.

### 20.3. Testing different payloads under the same key

Send `K1` with `quantity=1` then `K1` with `quantity=2`: must return `KeyConflict` and leave stock untouched. The fake compares the whole typed command; production compares canonical semantic fingerprints.

## 21. MongoDB: atomic conditional update on a single document

In MongoDB, an update on **a single document** combines filter conditions and `$inc` in one atomic operation. Illustrative Java MongoDB driver example:

~~~java
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;
import static com.mongodb.client.model.ReturnDocument.AFTER;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.FindOneAndUpdateOptions;
import org.bson.Document;

public Document tryDecrease(
        MongoCollection<Document> inventory,
        String trustedTenant,
        String sku,
        int quantity) {
    if (quantity <= 0) throw new IllegalArgumentException();

    return inventory.findOneAndUpdate(
        and(eq("tenantId", trustedTenant),
            eq("sku", sku),
            gte("available", quantity)),
        combine(inc("available", -quantity),
                inc("version", 1)),
        new FindOneAndUpdateOptions().returnDocument(AFTER));
}
~~~

### 21.1. The condition must be part of the filter

Never find the document first and then run `updateOne` keyed only by `_id` without `available >= quantity`. The guard must live inside the update itself.

### 21.2. `null` does not only mean insufficient stock

A `findOneAndUpdate` miss can mean missing item, wrong tenant, insufficient quantity, or another filter mismatch. Disambiguate with appropriate reads and authorization without leaking tenant existence.

### 21.3. Unique key/index required

Ensure each `(tenantId,sku)` maps to at most one inventory document via a unique key/index where supported; if duplicate documents exist, a single-document condition fails to protect total inventory.

### 21.4. Idempotency is a separate problem

The statement above will deduct twice if retried while stock remains. Handling receipts, reservations, and outbox records requires a multi-document transaction or a fitting bounded aggregate.

### 21.5. MongoDB transaction scope

MongoDB supports multi-document transactions within configuration and version limits; inside a transaction you can write the unique receipt, update `Inventory`, and create `Reservation`/`Outbox`. Handle transaction conflicts and unknown commit outcomes per driver semantics, and never trigger external side effects inside retryable callbacks.

## 22. DynamoDB: conditional `UpdateItem`

In DynamoDB, an item update combines a condition expression with arithmetic updates:

~~~text
Key:
    PK = INV#T1#SEAT-17

UpdateExpression:
    SET #available = #available - :quantity,
        #version = #version + :one

ConditionExpression:
    attribute_exists(PK) AND #available >= :quantity

ExpressionValues:
    :quantity = 1
    :one = 1
~~~

This is an **expression pattern**; in Java AWS SDK code, declare expression attribute names/values and table keys explicitly.

### 22.1. `ConditionCheckFailed` is a normal contention outcome

When stock runs out, a request fails the condition check; this is not an infrastructure error to retry blindly. Separate `Insufficient` from `VersionConflict` per contract.

### 22.2. Include `version` for read–modify–write

Add `#version = :expected` when an update depends on a prior snapshot. Never drop the version predicate on retry.

### 22.3. Multi-item transactions

With `TransactWriteItems`, you can conditionally `Put` a unique receipt, conditionally `Update` `Inventory`, and `Put` a unique `Reservation` and `Outbox` inside **one transaction within API limits**. If `commandId` already exists, read the receipt to verify the fingerprint and replay the result.

### 22.4. Client transaction tokens have limits

An SDK transaction idempotency token has a service-defined time window and semantics; never rely on it instead of durable business receipts for retries hours or days later.

### 22.5. Partitioning and cost

Hammering a hot inventory key can trigger throttling even when table capacity has headroom; transactions and conditional writes carry extra cost and contention. Never split the same inventory across independent keys in ways that break the invariant.

## 23. Cosmos DB for NoSQL: ETag and transactional batch

### 23.1. Single-document CAS

Read the item with its ETag, then issue replace/patch with `If-Match` where supported. If the ETag changed, the write is rejected to prevent overwriting newer state.

### 23.2. Stock preconditions

Checking ETag alone is insufficient unless code also validates `available >= qty` from the read version. Compute the next value from the snapshot and CAS on the ETag; on conflict, re-read and **revalidate business conditions**.

### 23.3. Transactional batch within one logical partition

When `Inventory`, `Receipt`, `Reservation`, and `Outbox` share the same logical partition key and fit within limits, a transactional batch commits them atomically. If they span multiple logical partitions, never assume global atomicity from batch APIs.

### 23.4. Distinguish 412 from 429

Precondition failed (412) signals a concurrency conflict; 429 signals throughput throttling. Retry policies must classify them separately while preserving `commandId` and expected semantics.

### 23.5. Data models shape transactions

Choosing a partition key by business aggregate simplifies transactions while increasing hot-partition and fan-out pressures. Measure transaction scope, load, and RU costs together.

## 24. Cassandra/ScyllaDB: LWT and versioned CAS

Cassandra/ScyllaDB designs tables around partition keys; LWT/conditional statements provide compare-and-set within engine-supported scope and consistency settings.

~~~sql
-- Illustrative pattern for a versioned item:
UPDATE inventory
SET available = ?, version = ?
WHERE tenant_id = ? AND sku = ?
IF version = ?;
~~~

Before invoking this, the service reads `(available,version)` with matching consistency, verifies `available >= qty`, computes `nextAvailable = available - qty` and `nextVersion = version + 1`, and attempts the conditional update. If LWT returns `[applied]=false`, re-read and revalidate.

### 24.1. CAS prevents stale-snapshot overwrites

Two writers both expecting v5: only one advances to v6; the other must re-read rather than writing values computed from v5.

### 24.2. LWT does not turn multiple partitions into arbitrary transactions

`Receipt`, `Inventory`, and `Reservation` in separate partitions are not protected by one shared atomic transaction. Design an explicit authority model and recovery state machine.

### 24.3. Serial consistency and timeouts

LWT carries serial consistency/quorum semantics, extra latency, and distinct timeout behavior per engine and config. Timeouts can be ambiguous; resolve state at the authority before retrying commands.

### 24.4. Avoid blind batches

Cassandra logged batches do not provide multi-partition isolation equivalent to RDBMS transactions.

### 24.5. Contention

A hot key receiving heavy LWT traffic suffers elevated latency; add per-aggregate queuing, reduce write rates, or adjust domain decomposition if needed.

## 25. Redis: atomic Lua, with durability caveats

A Redis Lua script can check state and decrement in one atomic execution on the owning server/slot:

~~~lua
-- KEYS[1] = inventory hash key
-- ARGV[1] = positive quantity
local q = tonumber(ARGV[1])
if not q or q <= 0 then
    return redis.error_reply("invalid quantity")
end
local available = tonumber(redis.call("HGET", KEYS[1], "available"))
if not available then
    return redis.error_reply("missing inventory")
end
if available < q then
    return {0, available}
end
local next = redis.call("HINCRBY", KEYS[1], "available", -q)
redis.call("HINCRBY", KEYS[1], "version", 1)
return {1, next}
~~~

### 25.1. Atomicity does not automatically make retries idempotent

Without checking a receipt key, retrying the same command while stock remains will decrement again. A complete script checks/stamps a receipt inside the same atomic slot/scope with an appropriate TTL.

### 25.2. Redis Cluster slot constraints

All keys accessed by a script must hash to the same slot under Redis Cluster rules. Hash tags provide colocation at the risk of creating hot slots.

### 25.3. Durability and failover

Atomic execution does not guarantee acknowledged writes survive every failover; AOF, RDB, and replication settings determine durability. Test against your exact failure model.

### 25.4. Cached Redis should never be inventory authority

If authoritative inventory lives in another database, a Lua script on the cache cannot enforce that database's invariants. Keep one unambiguous source of truth.

## 26. Firestore: transaction callbacks and versioned preconditions

### 26.1. API-scoped transactions

Firestore transactions perform reads followed by writes with SDK-managed concurrency and retries. Use them to verify stock and write state/receipts within limits and data model constraints.

### 26.2. Callbacks can re-execute

Never send emails or charge payments inside a transaction callback. One HTTP command may run the callback multiple times even though only one DB commit succeeds.

### 26.3. Server timestamps and preconditions

Never use local timestamps as ad-hoc CAS tokens. Use storage-supported transaction/update preconditions and revalidate invariants inside the callback.

### 26.4. Read costs and contention

Hot documents and transaction retries increase latency and billable operations; benchmark p95/p99 under realistic conflict ratios.

## 27. Couchbase and document CAS

KV/document stores like Couchbase return a CAS token on read; clients replace documents only if the CAS token still matches.

### 27.1. ETag/CAS is a token, not a timestamp

Never compare `updatedAt` timestamps assuming no concurrent write landed in the same millisecond. Use server tokens and write-time preconditions.

### 27.2. Single document vs. multiple documents

CAS works well for single-document state. When multiple collections or keys must update atomically, inspect transaction support, isolation, and failure recovery in your version and deployment.

### 27.3. Retries

After a CAS conflict, fetch fresh state and re-evaluate the business transition; never blindly resubmit the stale payload.

## 28. Transaction retries must protect side effects

~~~text
BEGIN
  conditional stock update
  create unique reservation
  create receipt
  create outbox event
COMMIT

After commit:
  outbox publisher sends external notification
~~~

### 28.1. Never send email inside a transaction callback

Database drivers or frameworks may retry transactions; SMTP could fire twice even though only one DB commit ultimately lands.

### 28.2. Outbox belongs inside the commit

Record the outbox event alongside business state in the transactional boundary. Publishers may redeliver, so consumers must deduplicate using a stable `eventId`.

### 28.3. Idempotency at payment providers

When calling third parties, pass provider-supported idempotency keys and reconcile. NoSQL transactions cannot generally commit atomically with remote payment captures.

### 28.4. Resolve unknown commits

A timeout after commit is an unknown outcome. Retries should look up the receipt or command status—never assume the transaction rolled back.

### 28.5. Layered retries

HTTP clients, gateways, services, and SDKs may all retry independently. Use deadlines, backoff, jitter, stable `commandId`s, and track retry amplification.

## 29. Retry policies by error class

| Outcome | Meaning | Response |
|---|---|---|
| `INSUFFICIENT` | Business precondition failed | Return business error / receipt |
| `VERSION_CONFLICT` | State changed since snapshot | Reload + revalidate, or return 409 |
| `KEY_REUSE_CONFLICT` | Same key, different payload | Never retry with that key |
| `THROTTLED` | Resource/rate limit hit | Backoff + jitter, bounded retries |
| `TRANSIENT_UNAVAILABLE` | Temporary DB/service error | Bounded retry per semantics |
| `UNKNOWN_COMMIT` | May or may not have committed | Resolve receipt; retry with same ID |
| `AUTH_DENIED` | Unauthorized | Never auto-retry |
| `INVALID_INPUT` | Schema/domain validation failure | Fix request |
| `LOCK_TIMEOUT` | Could not acquire guard | Check lease/fencing, bounded retry |

### 29.1. Conflicts are not always transient infrastructure errors

CAS conflicts from users editing the same Order are normal domain contention. Unlimited retries cause starvation and worsen contention.

### 29.2. Re-read and revalidate

If the client intent is “reserve a unit if still available,” after a conflict it can read current availability and retry conditionally. If the user intent is “update only the exact version I viewed,” return conflict rather than silently altering the intent.

### 29.3. Retries still require idempotency

A timed-out attempt may have committed, so every attempt for that intent must reuse the same `commandId` and replay its receipt.

### 29.4. Retry budgets must be finite

If 1,000 clients race on one item, immediate retries amplify contention. Backoff, jitter, or per-aggregate queuing stabilize throughput.

## 30. Deadlocks, livelocks, and starvation

### 30.1. Deadlocks

Two transactions acquire resources in opposite orders and block on each other. Engines may detect and abort one; applications must handle rollbacks and bounded retries.

### 30.2. Livelocks

Writers repeatedly conflict and retry without making progress, especially under unbacked-off optimistic retries at high load.

### 30.3. Starvation

One request repeatedly loses CAS races while others succeed. Correctness holds, yet latency and fairness miss SLOs.

### 30.4. Canonical lock ordering

When updating or locking multiple entities in a transaction, enforce deterministic ordering where supported to prevent deadlocks.

### 30.5. Timeouts and cancellation

Client cancellation does not prove the server aborted before committing. Asynchronous APIs should expose `PENDING`/`UNKNOWN` and support status lookup to avoid duplicate effects.

## 31. Distributed locks, leases, and fencing tokens

### 31.1. Why TTL locks can be dangerous

Worker A holds a 10-second lease and pauses for 15 seconds (e.g., GC). The lease expires; Worker B acquires a new lease and writes. When A wakes up, if A can still write, two writers are active.

### 31.2. Fencing tokens

Each lease/owner epoch issues a monotonically increasing token. Storage rejects stale tokens at write time—checking only inside the Java client is unsafe.

### 31.3. Locks do not replace conditional invariants

Even holding a lock, code must still validate stock and status at the authority; stale locks or bugs can still corrupt state.

### 31.4. Prefer CAS when sufficient

Server-side CAS is usually far simpler than operating a distributed lock service. Use locks/leases only when workflows truly need exclusive multi-step control beyond a single conditional write.

## 32. Multi-region writes and conflict resolution

### 32.1. Two regions writing concurrently

If two regions independently reserve the same `seatId` and merge asynchronously later, double booking occurs before conflicts are even detected.

### 32.2. Last-write-wins cannot protect invariants

LWW keeps one reservation and silently drops the other acknowledged reservation—leaving two users holding confirmations.

### 32.3. Single authority or quota allocation

Assign one region/partition as authority for a seat reservation, or use proven escrow/quota allocation; the choice trades latency against availability and business risk.

### 32.4. Network partitions

During a partition, you cannot allow both sides to mutate shared invariants independently while guaranteeing zero conflicts without coordination. Define explicit failure semantics.

### 32.5. Failover testing

Measure whether acknowledged writes survive failover under your durability policy, whether stale leaders are fenced, whether retries remain idempotent, and how projections converge.

## 33. Test data correctness, not just response codes

A test with 100 requests and 10 initial seats:

~~~text
Expected authoritative conditions:
    available >= 0
    available + sum(activeReservation.quantity) == initialSeats
    every reservationId is unique
    one receipt per scoped commandId
    no same commandId with two distinct committed payloads
    all acknowledged commits are present
    event/outbox count corresponds to business commits
~~~

### 33.1. Read the authoritative source

Never verify invariants against a lagging cache or search projection. Read the source with proper consistency after writes, transactions, and retries settle.

### 33.2. Counting HTTP 2xx responses is insufficient

A request can commit while its response times out. During reconciliation, check receipts and authoritative state for all unknown outcomes.

### 33.3. Checking stock alone is insufficient

`available=0` alongside 11 reservations is still broken. Conservation sums detect oversells even when stock stops at zero.

### 33.4. Negative assertions

Assert zero duplicate receipts, zero cross-tenant reservations, zero invalid state transitions, and zero duplicated event side effects.

## 34. Concurrency and fault test matrix

| Case | Schedule | Oracle |
|---|---|---|
| C01 | Single reservation, enough stock | Commits once |
| C02 | Two distinct keys, one unit | At most one succeeds |
| C03 | 100 distinct keys, 10 units | Up to 10 succeed; non-negative |
| C04 | 100 attempts with same `commandId` | One effect, identical result |
| C05 | Same key, different quantity | Key conflict |
| C06 | Two writers, same version | One CAS wins |
| C07 | CAS fails, then retry with revalidation | No stale overwrite |
| C08 | Two transactions read shared predicate | Zero write skew |
| C09 | Crash before commit | Zero partial business success |
| C10 | Crash after commit before response | Retry replays receipt |
| C11 | Failover mid-commit | ACKed writes preserved per policy |
| C12 | Receipt TTL expires | Behavior matches dedupe horizon |
| C13 | Outbox event redelivered | Downstream effects not multiplied |
| C14 | 429/timeout storm | Bounded retries, invariants hold |
| C15 | Tenant key collision | No cross-namespace leak or sharing |
| C16 | Multi-region split | Never two authorities booking same seat |
| C17 | Cancellation after dispatch | Resolves outcome, no double refund |
| C18 | Concurrent insert for unique slot | One active booking |

### 34.1. Sequential tests do not replace concurrency tests

`reserve(); reserve();` verifies sequential order, not the race where “both read stale state simultaneously.”

### 34.2. Concurrency tests do not replace unknown-outcome tests

Two requests racing on one key and losing an ACK after commit are distinct failure modes. Test both.

### 34.3. Inject faults at the right moment

To simulate “committed then lost ACK,” intercept the response **after** storage commits rather than throwing an exception before calling the DB.

### 34.4. Test timeouts need deadlines

Never let stress tests hang forever. Bound worker joins/futures and log scheduler seeds or fault markers for reproduction.

## 35. Fault injection: four critical cut points

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as NoSQL
    C->>A: Reserve(commandId=K)
    A->>D: Atomic conditional transaction
    Note over A,D: Fault F1 before DB request
    Note over D: Fault F2 during transaction
    D-->>A: COMMITTED
    Note over A,C: Fault F3 drop response after commit
    C->>A: Retry same K
    A->>D: Resolve K receipt
    D-->>A: Previous committed result
    A-->>C: Replay result
    Note over A,D: Fault F4 process restart/re-delivery
~~~

### 35.1. F1 — before writing

No effect occurred; retrying with the same key acts as the first real attempt.

### 35.2. F2 — during commit

Drivers may return conflict, transaction abort, timeout, or unknown result. Adapters must classify and resolve per API contract.

### 35.3. F3 — committed, then response lost

This is the most commonly missed case. Retrying must produce zero second business effect and return the exact committed `reservationId`.

### 35.4. F4 — restarts and redeliveries

Receipts and outbox records must be durable and recoverable; in-memory locks or caches are insufficient.

## 36. Testing multiple real-world writers

### 36.1. Multiple JVM instances

Run at least two API replicas against a shared DB authority, interleaving requests for the same key. Local `synchronized` locks cannot protect them.

### 36.2. Multiple writer types

APIs, scheduled jobs, admin batches, CDC processors, and legacy services must all obey the same CAS/transaction rules. One writer bypassing guards breaks the invariant.

### 36.3. Mixing distinct and duplicate intents

Avoid tests with only duplicate keys (testing only idempotency) or only distinct keys (testing only contention). Mix both.

### 36.4. Hot-key workloads

With 10,000 clients racing on one SKU, measure throughput, p95/p99, failed CAS ratios, retry storms, and fairness. Add per-aggregate queuing if contention grows excessive.

### 36.5. Multiple partitions

For multi-SKU batch reservations, test items in the same partition and across different partitions to verify real transaction boundaries.

## 37. Isolation levels: building discriminating tests

### 37.1. Dirty reads

Reading uncommitted state and acting on it fails if the transaction rolls back. Verify your engine's read semantics.

### 37.2. Non-repeatable reads

Reading the same document twice within one transaction and observing different values breaks logic expecting a snapshot.

### 37.3. Phantoms

Running a predicate query twice (e.g., counting active reservations) returns different results due to concurrent inserts. Use predicate-safe algorithms when invariants assert “none exist.”

### 37.4. Lost updates

Two transactions update the same document from a stale snapshot; CAS/versions or write-conflict detection must prevent one update from vanishing.

### 37.5. Write skew

Two transactions mutate different documents based on a shared predicate; snapshot isolation can allow both to commit. Use serializable isolation or a shared guard item.

### 37.6. Never infer full behavior from an isolation label

Engines document snapshot, read committed, serializable, eventual, or quorum modes differently. Write tests and verify against your exact backend and configuration.

## 38. Case study: double payment on the same cart

A client sends two `PAY` requests for a `NEW` Order because the first response dropped.

### 38.1. CAS on `status=NEW` alone is insufficient

Charging an external payment gateway before CAS-ing the Order can charge twice even though only one DB update commits.

### 38.2. Stable payment intent

Create a durable payment intent ID/`commandId`, pass a provider idempotency key, and record receipts tracking `PENDING`/`PAID`/`FAILED` per protocol.

### 38.3. Transaction boundaries

Order status and internal outbox/receipts can commit together inside a DB transaction where supported; external provider charges must be reconciled.

### 38.4. Testing

Drop provider ACKs, retry APIs, overlap callbacks and webhooks, and race refunds with cancellations; verify exactly one charge and one ledger posting against the authoritative provider/ledger.

## 39. Case study: inventory and reservation on different partitions

`Inventory` is keyed by `(tenantId,sku)` while `Reservation` is keyed by `(tenantId,bookingId)`. The engine is atomic only within one logical partition.

### 39.1. Problem

Inventory deduction succeeds, creating Reservation fails; the two writes do not commit atomically. Retries deduct inventory again.

### 39.2. Option A: change keys to colocate

Design keys so records belonging to one aggregate share a transactional partition if sizing and hotspot bounds permit.

### 39.3. Option B: single authority + projections

Represent inventory and reservation claims inside one authoritative item/ledger, updating other read models via idempotent outbox/CDC.

### 39.4. Option C: stateful saga

Model `PENDING -> CONFIRMED/COMPENSATED` reservation lifecycles with durable command IDs, idempotent compensation, and recovery. Specify precisely when the customer sees success.

### 39.5. Never mistake eventual repair for zero oversell

Acknowledging bookings to two users and letting a background job cancel one later violates business commitments even if data “eventually” looks consistent.

## 40. Case study: “at least one doctor on call” write skew

Two doctors both read A and B as `ON`, then each turns off their own shift.

### 40.1. Per-doctor CAS

Each document has its own version; the two writes touch disjoint keys, so both commit under snapshot isolation.

### 40.2. Guard document

Maintain a `ScheduleGuard` with `onCallCount` and `version`; both transactions update the guard via CAS or serializable protection. Only one succeeds in decrementing from 1 while `onCallCount > 1` holds.

### 40.3. Guard must update atomically with state

Decrementing the guard and updating the doctor outside a shared transaction lets guard and reality drift. Keep both inside one transaction/authority or recoverable protocol.

### 40.4. Invariant test

Two requests toggle off concurrently; after settling, `count(ON) >= 1`, the guard matches reality, and zero un-committed confirmations were returned.

## 41. Case study: late-arriving reservation cancellation

Timeline:

~~~text
T1: Client A reserves seat S with reservationId=R1
T2: A cancels R1, seat becomes FREE
T3: Client B reserves same seat as R2
T4: Delayed retry of A's cancellation arrives
~~~

### 41.1. Deleting by `seatId` alone is dangerous

If cancelling `R1` blindly sets `seat = FREE` by `seatId`, the delayed cancel wipes out B's active claim `R2`.

### 41.2. Guard on current owner

Release only when `activeReservationId == R1` and version/epoch matches. If the current owner is `R2`, cancelling `R1` is a no-op or receipt replay.

### 41.3. Idempotent release

Releasing `R1` twice must never increment stock twice. Use conditional reservation state transitions and receipts.

### 41.4. Test

Execute reserve A, cancel A, reserve B, retry cancel A; confirm the seat still belongs to B and availability is exact.

## 42. Observability for concurrent updates

| Metric | Meaning |
|---|---|
| `inventory_attempts_total` | All reservation attempts |
| `inventory_commits_total` | Committed business effects |
| `inventory_insufficient_total` | Insufficient-stock rejections |
| `inventory_cas_conflicts_total` | Stale versions / competing writers |
| `idempotency_replays_total` | Retries served from receipts |
| `idempotency_key_conflicts_total` | Key reuse with mismatched payload |
| `transactions_aborted_total` | Transaction aborts by reason |
| `transactions_unknown_total` | Ambiguous commit outcomes |
| `reservation_orphans_total` | Stock vs. reservation mismatches |
| `outbox_lag_seconds` | Side-effect materialization lag |
| `negative_stock_violations_total` | Invariant breaches |
| `retry_attempts_total` | Retry amplification / overload |

### 42.1. High conflict rates are not automatically wrong

CAS conflicts show the guard is actively blocking lost updates. Excessive conflicts, however, inflate latency and cost and may warrant redesigning the data model.

### 42.2. Never put full idempotency keys in metric labels

Keys have high cardinality and may embed sensitive data. Keep metric labels bounded (operation, result, tenant tier) and use access-controlled, redacted logs for details.

### 42.3. Trace retries of the same business command

Individual HTTP attempts have distinct trace IDs while sharing a stable `commandId`. Correlate them to separate client, gateway, and SDK retries.

### 42.4. Audit committed effects

Record commit version, `reservationId`, and outbox event ID. An HTTP “success” status alone is not a durable receipt.

## 43. Performance costs and contention reduction

### 43.1. CAS is not free

Every failed CAS consumes read/write capacity, network RTTs, and CPU. On hot keys, optimistic retries waste significant resources.

### 43.2. Wider transactions cost more

Multi-item transactions add coordination overhead, lock/validation conflicts, and throughput limits. Include only records whose invariants genuinely require joint atomicity.

### 43.3. Partitioning aggregates by invariant

When seats are booked independently, partitioning by seat distributes load. When a trip-wide quota must hold strictly, never split it blindly across counters without a quota-transfer protocol.

### 43.4. Per-hot-entity queues

A per-SKU sequencer/queue cuts CAS contention, though it must handle durable enqueueing, worker crashes, ordering, and lag—never assume a queue restores correctness after premature ACKs.

### 43.5. Escrow/quota allocation

Finite stock can be partitioned into conserved quotas across shards, provided you prove quotas never exceed physical stock and include a reclaim protocol for failed nodes.

### 43.6. Measure tail latency

Measure p95/p99, conflicts, retry attempts, committed commands/s, hot-key skew, and side effects; raw CRUD throughput alone cannot validate concurrency designs.

## 44. End-to-end practice workflow

### Step 1 — Document invariants

`available >= 0`, one reservation per scoped `commandId`, one owner per seat/slot, zero acknowledged data loss, and tenant isolation.

### Step 2 — Write an intentionally broken baseline

Read `available`, check in Java, and write a precomputed value unconditionally. Write a concurrency test in a test environment to observe overselling and lost updates firsthand.

### Step 3 — Fix with a single-item conditional update

Apply your backend's atomic predicate/`$inc`/CAS/ETag/LWT/Lua primitive. Re-run the two-request race on the last unit.

### Step 4 — Add idempotency receipts

Define namespace, fingerprint, TTL, and outcomes; couple receipt claims and business writes in a transaction or recovery protocol. Test 100 concurrent retries with the same key.

### Step 5 — Add reservations and outbox

Persist related records inside a supported transaction boundary; otherwise, use an authoritative state machine and test partial-failure recovery.

### Step 6 — Test errors and timeouts

Drop ACKs after commit, kill/restart API pods, fail over the DB in a sandbox, and redeliver outbox events; verify authoritative receipts and state.

### Step 7 — Test multiple partitions

Put `Inventory` and `Reservation` on separate partition keys to verify transactions do not magically span unsupported boundaries. Implement colocation or a saga.

### Step 8 — Test write skew

Two doctors go off-call concurrently; prove per-document CAS fails to block it, then add a guard document or serializable solution.

### Step 9 — Measure costs

Compare single-item CAS against wider transactions on p99, conflict rates, retries, billable RUs/IO, and capacity.

### Step 10 — Finalize the API contract

Specify when the API returns success, 409, insufficient stock, or pending/unknown; instruct clients on retaining `commandId` and how the system recovers.

## 45. Production readiness checklist for concurrent updates

1. Are business invariants expressed as testable assertions?
2. Is the authoritative source clear for every entity/aggregate?
3. Is the engine/version's exact **atomicity and transaction scope** verified?
4. Do all writers go through the same conditional/transactional protocol?
5. Are unconditional `read-check-save` paths eliminated?
6. Do conditions evaluate committed authoritative state rather than caches?
7. Are CAS/version/ETag guards used whenever updates depend on prior snapshots?
8. Does `version` increment inside the same atomic operation?
9. Are business conflicts separated from timeouts and throttling?
10. Do competing distinct keys prevent overselling?
11. Do retries with the same `commandId` avoid duplicate business effects?
12. Do same-key mismatched payloads raise conflicts?
13. Are receipts scoped by tenant/operation and verified by fingerprint?
14. Are receipts and mutations atomic or cleanly recoverable?
15. Does receipt TTL cover the delayed retry horizon?
16. Are unknown commit outcomes resolved after lost ACKs?
17. Do reservation unique keys match business scope?
18. Do multi-record invariants share a transaction or single authority?
19. Are write skew and phantom predicates checked where relevant?
20. Does the engine's real isolation level satisfy the invariants?
21. Are external side effects excluded from retryable transaction callbacks?
22. Are outbox publishers and consumers idempotent?
23. Are delayed cancellations/releases and stale owners tested?
24. If using leases/locks, is fencing enforced at storage write time?
25. Are multi-region conflict/authority semantics defined?
26. Have tests run across multiple processes, not just threads in one JVM?
27. Are failovers and leader changes tested under the durability policy?
28. Are timeouts tested *after* commit as well as *before* commit?
29. Are authoritative effects, versions, and events reconciled?
30. Do retry budgets and backoff prevent overload and starvation?
31. Are query/transaction costs measured on hot keys?
32. Are conflicts, unknowns, replays, and invariant breaches instrumented?
33. Are recovery, reconciliation, and incident-ownership runbooks ready?
34. Do all write filters enforce tenant authorization?
35. Are legacy jobs and admin scripts prevented from bypassing guards?
36. Are regression tests planned after resharding, schema, or SDK upgrades?

## 46. Practice exercises

### Exercise 1 — Analyzing lost updates

Two requests both read `balance=500`; one subtracts 100 and one adds 200. Trace interleavings that produce final balances of 400 or 700 instead of 600.

### Exercise 2 — Overselling the last unit

Inventory has one unit left; two clients submit distinct `commandId`s. Write the exact oracle for final state, reservations, and responses.

### Exercise 3 — Conditional expression

Write pseudocode for atomic `available -= q` guarded by `available >= q`, `tenantId`, and item existence.

### Exercise 4 — CAS versions

Order v4 has `status=NEW`. Two actors concurrently transition it to `CONFIRMED` and `CANCELLED`. Design `expectedVersion` handling and conflict responses.

### Exercise 5 — State transitions

A stale request tries to move a `CANCELLED` order to `PAID`. Beyond `version`, what business predicate is required?

### Exercise 6 — Never use strong reads as locks

Why does a strongly consistent read followed by an unconditional write still race? Design a test interleaving another writer between read and write.

### Exercise 7 — Two types of concurrency

Contrast two distinct `commandId`s competing for 1 SKU against 100 attempts sharing one `commandId`. Pick the right primitive for each.

### Exercise 8 — Idempotency conflict

Send `K` with `quantity=1`, then retry `K` with `quantity=2`. What fingerprint must the server store and what should it return?

### Exercise 9 — Receipt crash gap

The receipt writes first, inventory decrements second; the process crashes in between. Why must retries not blindly return success?

### Exercise 10 — Reverse crash gap

Inventory decrements first, receipt writes second; crash in between. Why can a retry double-decrement?

### Exercise 11 — Multi-record transaction

Design a transaction combining conditional stock update, unique reservation, receipt, and outbox. State the backend scope required.

### Exercise 12 — Transaction limits

If the transaction engine supports only single-logical-partition transactions while records span different partitions, choose redesign vs. saga and justify.

### Exercise 13 — Write skew

Two doctors switch off-call concurrently starting from both `ON`. Trace a schedule under snapshot isolation and show the failure.

### Exercise 14 — Guard documents

Design a CAS guard for `onCallCount >= 1`; why must guard and doctor updates share an atomic or recoverable boundary?

### Exercise 15 — Unique seats

Design keys/schema so `(tenant,flightId,seatId)` allows at most one active booking; handle cancellations and rebooking.

### Exercise 16 — Delayed cancellations

Reserve R1, cancel R1, reserve R2, retry cancel R1. What condition protects R2?

### Exercise 17 — MongoDB

Write `findOneAndUpdate` with tenant, SKU, `available >= quantity`, and `$inc`, and explain `null` returns.

### Exercise 18 — MongoDB transactions

Design a unique receipt index, a stock + reservation + outbox transaction, and an unknown-commit test.

### Exercise 19 — DynamoDB

Write `UpdateExpression` and `ConditionExpression` for `quantity=2`; contrast conditional check failures with throttling.

### Exercise 20 — DynamoDB `TransactWrite`

Combine receipt `Put`, stock `Update`, and reservation `Put` in one transaction; test a same-key retry after timeout.

### Exercise 21 — Cosmos DB

Read an item with its ETag, compute next `available`, and write with `If-Match`. On 412, how do you avoid regressing state?

### Exercise 22 — Cosmos partitions

Receipt and inventory sit in two different logical partitions. Why doesn't a transactional batch solve atomicity automatically?

### Exercise 23 — Cassandra/ScyllaDB

Read `(available,version)`, compute candidates, run `UPDATE ... IF version=?`; handle LWT failures and contention.

### Exercise 24 — Redis

Extend the Lua script to check a scoped `commandId` receipt and decrement atomically within one slot. State persistence caveats.

### Exercise 25 — Firestore

Write a transaction callback reading, checking, and updating stock and receipt; why must emails never be sent inside the callback?

### Exercise 26 — Java concurrency

Run a `CountDownLatch` test where two distinct `commandId`s race for one seat. Prove at most one succeeds.

### Exercise 27 — Java idempotency

Run 100 threads with the same `commandId=K`; assert `remaining` drops only once and all receive the same `reservationId`.

### Exercise 28 — Multi-process

A `synchronized` fake passes unit tests. Replace it with two Spring pods sharing MongoDB; what tests prove distributed correctness?

### Exercise 29 — Lost ACKs

Inject a fault dropping the HTTP response after the database commits. Retry with the same `K` and verify receipts, stock, and outbox.

### Exercise 30 — Restart mid-transaction

Kill the service after commit before responding; verify on restart that retries replay the right result without mutating state again.

### Exercise 31 — Multi-region

Two regions accept reservations for the same seat during a network partition. Why does LWW fail zero double booking? Propose a single authority.

### Exercise 32 — Lock expiration

Worker A holds a 10-second lease, pauses 15 seconds, and Worker B acquires a new lease. Show how fencing tokens block stale Worker A.

### Exercise 33 — Backoff

1,000 writers contend on one SKU. Propose bounded retries/jitter or queuing and metrics to evaluate improvement.

### Exercise 34 — Oracle reconciliation

Initial stock is 10; after testing, 8 reservations succeeded and `available=3`. Which invariant failed? Design a way to pinpoint the missing/extra record.

### Exercise 35 — Transaction isolation

Give an example where snapshot isolation prevents single-document lost updates yet fails to protect a two-document invariant.

### Exercise 36 — Batch reservations

One command reserves two SKUs needing all-or-nothing semantics on an engine without cross-partition transactions. Design `PENDING/CONFIRMED/COMPENSATED` states and when clients see success.

### Exercise 37 — Retry logic

Build a handling table for `VERSION_CONFLICT`, `INSUFFICIENT`, `THROTTLED`, `UNKNOWN_COMMIT`, and `KEY_REUSE_CONFLICT`; specify which should stop, reload, resolve, or retry.

### Exercise 38 — Production checklist

Prepare a booking service runbook covering invariants, schemas, transaction scope, idempotency TTL, failover/durability, outbox, metrics, fault injection, and reconciliation.

### Exercise 39 — Complete implementation

Pick a NoSQL engine, implement `reserveOrReplay` in Java using supported conditional writes/transactions, tenant namespaces, receipts, and outbox. Build integration tests covering two concurrent distinct requests, 100 duplicate requests, same-key payload mismatches, post-commit timeouts, process restarts, delayed cancellations, and sandbox failover.

---

**Conclusion:** **Protecting concurrent updates with conditional writes or appropriate transactions** is not merely adding `synchronized`, turning on strong reads, or wrapping random calls in transactions. Start from **business invariants and authoritative write paths**. For one item, enforce predicates at commit time with atomic conditions, CAS, versions, or ETags; for multiple items, use properly scoped/isolated transactions or a single authority with a clear recovery protocol. **Idempotency** protects retries of the same intent, while **concurrency control** arbitrates distinct intents competing for shared resources—you need both whenever timeouts and concurrency coexist. Verify outcomes against **authoritative stock, reservations, receipts, versions, and outbox records** across lost ACKs, failovers, multiple processes, and write skew rather than trusting HTTP status codes or handler counts alone. A sound NoSQL design preserves invariants **across every concurrent write schedule the system promises to support**, even under network, process, and database failures.
