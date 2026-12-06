# Handling Timeouts, Retries, and Duplicate Writes with Reproducible Fault Scenarios

A timed-out write operation does not tell you whether the database actually persisted the change. The server may never have received the request, may still be executing it, may have committed without replying, or may have sent a reply lost on a dropped client connection. If the Java app treats every timeout as "not written" and submits a brand-new request, retries can create duplicate orders, deduct stock twice, or corrupt counters.

This lab uses inventory reservation to examine three distinct concerns: timeout budgets, retry decisions, and protecting business effects against repeated requests. Examples connect to MongoDB, Redis, Cassandra, and Neo4j without assuming all four share identical transaction or retry semantics.

The goal is injecting faults with deterministic placement and schedules, recording before/after state, and proving invariants hold. Do not just assert that the API eventually returned success; count how many times the business effect actually applied.

## 1. Business Scope and Invariants to Protect

A Java application receives requests to reserve two units from an initial stock of 10. In this simplified lab, each request targets one product. The system returns a receipt holding the stored outcome ID.

Each request carries:

```text
tenantId: business unit scope
customerId: acting user
operationId: stable identifier for one business intent
productId: product to reserve
quantity: requested count
```

`operationId` is generated once at operation start and reused across every attempt for that operation. Each send can carry a distinct `attemptId` for observability. When a user deliberately places a second order, that is a new intent requiring a new `operationId`.

Invariants:

1. One valid operation decrements inventory at most once.
2. Re-sending the same `operationId` with identical payload returns the stored receipt or defined equivalent.
3. Same `operationId` with a different payload must be rejected.
4. Stock never goes negative; quantity check and deduction must share the required atomic boundary.
5. Deduplication marker, business effect, and stored outcome must coordinate without crash gaps.
6. Retries must stop within budget; client timeout never means server-side work automatically rolled back.

Supporting multi-product orders, multi-warehouse stock, or external payment calls widens transactional boundaries. Never stretch this single-product example's guarantees to those cases without dedicated design.

## 2. Separating Known Non-Application from Unknown Outcomes

One way to model outcomes:

| Category | What is known | Candidate action |
|---|---|---|
| Confirmed success | Outcome meets configured write acknowledgment | Return result; persist receipt for lookup |
| Business rejection | Input or state forbids the operation | Return business error; do not auto-retry identical input |
| Definitely not sent / not applied | Evidence at the right layer proves execution never reached side effects | Safe to retry within budget for transient errors |
| Unknown outcome | May have applied, caller cannot know | Look up outcome by `operationId` or retry with deduplication key |

These categories rely on driver, protocol, and fault-location evidence. Never deduce from a generic exception name that a write never ran. For instance, timing out waiting for a pool connection prior to dispatch differs from timing out awaiting a reply on a dispatched command. Lacking proof, treat writes as potentially applied.

Reads can also consume server resources after a client times out, yet typically leave no business mutation. Conversely, an endpoint named "read" that increments view counts or extends TTLs has side effects and must be analyzed like a write.

### Timeout Is Not a Rollback Message

```mermaid
sequenceDiagram
    participant C as Calling App
    participant A as Java Service
    participant D as Data Store
    C->>A: Reserve stock, operationId = op-1
    A->>D: Write business effect and dedup outcome
    D-->>A: Commit succeeds
    Note over A,C: Reply dropped or delayed past deadline
    C->>A: Retry op-1, same payload
    A->>D: Look up outcome or apply deduplicated write
    D-->>A: Receipt exists, do not deduct stock twice
    A-->>C: Identical business outcome
```

An API returning a timeout error must communicate an unknown outcome rather than claiming "order cancelled" without proof. If the system keeps durable operation records, expose a status-lookup endpoint. Return "accepted for processing" only when durable queuing and tracking actually back that promise.

## 3. Deduplication Is a Business Contract

Idempotency does not mean a request executes once. It means receiving the same intent again produces no extra side effects beyond the contract.

A deduplication table or collection can store:

```text
Key: (tenantId, customerId, operationId)
Canonicalized content or fingerprint
Business status
Result identifier
Stored receipt or facts sufficient to reconstruct it
Version and timestamps needed for recovery
```

`tenantId` and `customerId` must come from authenticated authoritative context. Never let a caller-supplied `operationId` expose someone else's outcome. Even if APIs use global random UUIDs, enforce ownership checks on lookups.

Fingerprints must cover every field affecting business meaning: product, quantity, accepted price version, and warehouse if applicable. Canonicalize types and field ordering before hashing; never compare arbitrary JSON strings whose field orders vary.

### Two Common Crash Gaps

**Mark first, write later:**

```text
SETNX operationId
decrement stock
```

If the process dies between steps, retries think the operation finished while inventory never changed. A bare `operationId` marker never proves business completion.

**Write business effect first, store receipt later:**

```text
decrement stock
save operationId and receipt
```

Crashing mid-way leaves no receipt, causing retries to deduct stock again. Use transactions, atomic operations, or a recoverable state machine fitting your store.

Deduplication record TTL is part of the contract. Deleting records while clients may still retry turns an old request into a brand-new order. Retain receipts long enough for retry windows, queues, reconciliation jobs, and business lifecycles.

## 4. Retry Policies Must Fit Within an Overall Budget

Retries should start only when all conditions hold simultaneously:

- Error is classified as transient/recoverable or an unknown outcome guarded by deduplication.
- Remaining time exists within the overall deadline.
- Attempt count stays within max attempts, counting the initial try.
- The task was not cancelled and the thread is not interrupted.
- Downstream systems remain within load-shedding policies.

Use a monotonic clock like `System.nanoTime()` to track elapsed intervals inside a process. Never compute deadlines with wall-clock time that NTP or manual jumps can shift. Before each call, recompute remaining budget and propagate bounds to lower layers where drivers support them.

```text
request budget
  = resource wait
  + driver attempts
  + backoff delays
  + result processing and fallback
```

If drivers retry 3 times, services retry 3 times, and HTTP clients retry 3 times, downstream call counts multiply explosively. Never give each layer independent retry loops ignoring the overall deadline. Built-in driver retries may cover supported transport glitches; business retries still matter for stable intents across full requests.

Use capped backoff with jitter in production to avoid synchronized retry storms. In labs, deterministic backoff schedules help reproduce faults cleanly. Clearly mark deterministic schedules as test configs rather than advising against jitter in production.

Never auto-retry auth failures, invalid inputs, confirmed insufficient stock, or `operationId` payload mismatches. Repeating fixed failures wastes capacity. Preserve interrupt status properly; never catch broad `Exception`, sleep, and keep retrying.

## 5. Deterministic Java Simulation with Scheduled Faults

The following standalone simulation runs on JDK 17+. It uses a virtual clock, an in-memory store, and two fault-injection points to test retry contracts without network flakiness.

- `BEFORE_WRITE`: operation never entered the write step; guaranteed unapplied.
- `AFTER_COMMIT`: atomic write finished yet the reply was hidden from the caller.
- The simulated store wraps business effect and receipt inside one `synchronized` method.

This in-memory store does not survive process restarts and does not model replicas, failovers, drivers, or distributed transactions. It verifies contract logic within the defined model. Later sections apply the same scenarios to real databases.

Save as `RetryLab.java` in your practice directory:

```java
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;

public class RetryLab {
    record Request(String tenantId, String customerId, String operationId,
                   String productId, int quantity) {}
    record Key(String tenantId, String customerId, String operationId) {}
    record Receipt(String orderId, int quantity) {}
    record Stored(Request request, Receipt receipt) {}

    enum Fault { NONE, BEFORE_WRITE, AFTER_COMMIT }

    static final class BeforeWrite extends RuntimeException {
        BeforeWrite(String message) { super(message); }
    }

    static final class OutcomeUnknown extends RuntimeException {
        OutcomeUnknown(String message) { super(message); }
    }

    static final class Rejected extends RuntimeException {
        Rejected(String message) { super(message); }
    }

    static final class RetryStopped extends RuntimeException {
        final boolean mayHaveApplied;
        RetryStopped(boolean mayHaveApplied, String message) {
            super(message);
            this.mayHaveApplied = mayHaveApplied;
        }
    }

    static final class VirtualClock {
        long millis;
        long now() { return millis; }
        void advance(long delta) {
            if (delta < 0) throw new IllegalArgumentException("negative time");
            millis += delta;
        }
    }

    static Key key(Request r) {
        return new Key(r.tenantId(), r.customerId(), r.operationId());
    }

    static final class Store {
        private final Map<Key, Stored> operations = new HashMap<>();
        private int available = 10;
        private int effects;

        synchronized Receipt place(Request r) {
            if (r.quantity() <= 0 || !r.productId().equals("p-1")) {
                throw new Rejected("invalid product or quantity");
            }
            Stored old = operations.get(key(r));
            if (old != null) {
                if (!old.request().equals(r)) {
                    throw new Rejected("operationId reused with another payload");
                }
                return old.receipt();
            }
            if (available < r.quantity()) {
                throw new Rejected("not enough stock");
            }
            available -= r.quantity();
            effects++;
            Receipt receipt = new Receipt("order-" + effects, r.quantity());
            operations.put(key(r), new Stored(r, receipt));
            return receipt;
        }

        synchronized Receipt lookup(Request r) {
            Stored stored = operations.get(key(r));
            return stored == null ? null : stored.receipt();
        }

        synchronized int available() { return available; }
        synchronized int effects() { return effects; }
    }

    static final class Adapter {
        private final Store store;
        private final VirtualClock clock;
        private final ArrayDeque<Fault> faults;
        int calls;

        Adapter(Store store, VirtualClock clock, Fault... plan) {
            this.store = store;
            this.clock = clock;
            this.faults = new ArrayDeque<>(Arrays.asList(plan));
        }

        Receipt call(Request request, long remainingMillis) {
            calls++;
            // In this model, do not dispatch if under 10 ms budget remains.
            if (remainingMillis < 10) {
                clock.advance(Math.max(0, remainingMillis));
                throw new BeforeWrite("deadline before dispatch");
            }
            clock.advance(10);
            Fault fault = faults.isEmpty() ? Fault.NONE : faults.removeFirst();
            if (fault == Fault.BEFORE_WRITE) {
                throw new BeforeWrite("injected before write");
            }
            Receipt result = store.place(request);
            if (fault == Fault.AFTER_COMMIT) {
                throw new OutcomeUnknown("reply hidden after commit");
            }
            return result;
        }
    }

    static Receipt execute(Request request, Adapter adapter, VirtualClock clock,
                           int maxAttempts, long budgetMillis) {
        if (maxAttempts < 1 || budgetMillis < 1) {
            throw new IllegalArgumentException("invalid retry policy");
        }
        long deadline = clock.now() + budgetMillis;
        boolean sawUnknown = false;
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            long remaining = deadline - clock.now();
            if (remaining <= 0) {
                throw new RetryStopped(sawUnknown, "deadline exhausted");
            }
            try {
                return adapter.call(request, remaining);
            } catch (BeforeWrite | OutcomeUnknown failure) {
                sawUnknown |= failure instanceof OutcomeUnknown;
                if (attempt == maxAttempts) {
                    throw new RetryStopped(sawUnknown, "attempt limit reached");
                }
                // Fixed schedule for testing; production needs jitter policy.
                long delay = 10L << Math.min(attempt - 1, 6);
                if (delay >= deadline - clock.now()) {
                    throw new RetryStopped(sawUnknown, "no budget for backoff");
                }
                clock.advance(delay);
            }
        }
        throw new AssertionError("unreachable");
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static Request request(String operationId, int quantity) {
        return new Request("shop-a", "c-1", operationId, "p-1", quantity);
    }

    public static void main(String[] args) {
        Store a = new Store();
        VirtualClock ca = new VirtualClock();
        Adapter aa = new Adapter(a, ca, Fault.BEFORE_WRITE, Fault.NONE);
        execute(request("op-before", 2), aa, ca, 3, 100);
        check(aa.calls == 2 && a.effects() == 1 && a.available() == 8,
              "before-write retry invariant");
        System.out.println("PASS before-write");

        Store b = new Store();
        VirtualClock cb = new VirtualClock();
        Request rb = request("op-unknown", 2);
        Adapter ab = new Adapter(b, cb, Fault.AFTER_COMMIT, Fault.NONE);
        Receipt receipt = execute(rb, ab, cb, 3, 100);
        check(ab.calls == 2 && b.effects() == 1 && b.available() == 8,
              "unknown-outcome duplicate effect");
        check(receipt.equals(b.lookup(rb)), "receipt must be stable");
        System.out.println("PASS after-commit");

        Adapter conflict = new Adapter(b, cb, Fault.NONE);
        try {
            execute(request("op-unknown", 3), conflict, cb, 3, 100);
            throw new AssertionError("expected payload conflict");
        } catch (Rejected expected) {
            check(conflict.calls == 1 && b.effects() == 1 && b.available() == 8,
                  "permanent error must not be retried");
        }
        System.out.println("PASS payload-conflict");

        Store c = new Store();
        VirtualClock cc = new VirtualClock();
        Request rc = request("op-exhausted", 2);
        Adapter ac = new Adapter(c, cc, Fault.AFTER_COMMIT, Fault.BEFORE_WRITE);
        try {
            execute(rc, ac, cc, 2, 100);
            throw new AssertionError("expected retry stop");
        } catch (RetryStopped stopped) {
            check(stopped.mayHaveApplied, "unknown must remain unknown");
            check(c.effects() == 1 && c.lookup(rc) != null,
                  "committed result must remain queryable");
        }
        System.out.println("PASS exhausted-unknown");

        Store d = new Store();
        VirtualClock cd = new VirtualClock();
        Adapter ad = new Adapter(d, cd, Fault.BEFORE_WRITE, Fault.BEFORE_WRITE);
        try {
            execute(request("op-budget", 2), ad, cd, 5, 25);
            throw new AssertionError("expected budget stop");
        } catch (RetryStopped stopped) {
            check(!stopped.mayHaveApplied && d.effects() == 0,
                  "known non-application must remain unchanged");
            check(ad.calls == 2 && cd.now() == 25, "virtual budget exceeded");
        }
        System.out.println("PASS deadline-budget");
    }
}
```

Compile and run in PowerShell:

```powershell
javac .\RetryLab.java
if ($LASTEXITCODE -eq 0) { java RetryLab }
```

Expected output lines:

```text
PASS before-write
PASS after-commit
PASS payload-conflict
PASS exhausted-unknown
PASS deadline-budget
```

### What to Observe in the Model

In `after-commit`, adapter calls equal two while business effects equal one. The store returns the same receipt from the deduplication record. More calls do not mean more orders.

In `exhausted-unknown`, a later confirmed unapplied attempt does not erase uncertainty from an earlier attempt. `mayHaveApplied` stays `true`. Never conclude total non-application solely from the final error.

The virtual clock does not actually sleep. The 10 ms per-call cost is a simulation rule, not a model of drivers cancelling server work. In real integrations, deadlines and cancellation have distinct semantics; never assume closing a future or socket rolls back an already-started database transaction.

## 6. Moving from Simulation to a Real Database

Build a real adapter with the same business contract, placing fault hooks outside the atomic write. A key point sits right after the driver reports commit success and before the service returns its response:

```text
receipt = write_effect_and_dedup_record_in_same_transaction()

if faultPlan requests AFTER_COMMIT_BEFORE_REPLY:
    hide receipt or throw simulated fault once for this operationId

return receipt
```

This is a service-boundary simulated fault, not a genuine timeout exception thrown by MongoDB or its driver. It reproduces the exact state under test: data committed while the caller lost the receipt.

Place the hook after the callback and after the transaction API returns success. Throwing inside the callback before commit can abort the transaction, testing a different scenario. If drivers can retry callbacks, scope hook counters carefully so unintended retries aren't injected.

Every fault plan must specify:

- Target `operationId` and injection layer.
- Injection point: before dispatch, before commit, after commit, or before HTTP reply.
- Activation count, usually once per single scenario.
- Open/block timing and auto-release deadline.
- Observed error codes or caller behavior.
- Cleanup steps for fixtures and disabling hooks afterward.

Enable hooks only in isolated lab configurations. Note clearly that service hooks do not verify specific transport-driver error semantics. Testing real driver timeouts or failovers requires network/cluster fault tests capturing real exceptions from your exact driver version.

## 7. Reproducible Fault Scenarios on Real Adapters

Prepare isolated fixtures per case: stock 10, no pre-existing operation, one authorized tenant and customer. Never let one case pollute the next. Prefix `operationId` with the case ID to correlate logs and database records.

### 7.1. Failure Before Dispatch

Schedule:

1. First attempt hits `BEFORE_DISPATCH` and returns a transient error classified as definitely unsent.
2. Second attempt injects no fault, keeping identical `operationId` and payload.
3. Wait for adapter completion within budget.

Expectation: two attempts, one successful operation, final stock 8. Logs must show the first attempt never called the write driver. Never use an ambiguous network timeout to pretend you tested "never sent".

### 7.2. Commit Succeeds Yet Caller Misses Reply

Schedule:

1. Service creates reservation inside a transaction.
2. Right after transaction API reports success, a one-shot hook hides the reply.
3. Caller hits timeout or simulated fault and retries with the same `operationId`.
4. Service resolves stored outcome or executes deduplicated write path.

Expectation: identical receipt returned, final stock 8, no second reservation. Verify initial commit directly from fixtures or authoritative source, not just a "write started" log.

### 7.3. Two Concurrent Requests with Same Operation ID

Use `CountDownLatch`, barriers, or test coordinators so two requests align deterministically instead of hoping two `sleep` calls collide.

1. Prepare two separate connections/sessions; never share one transaction object across threads.
2. Both A and B submit identical `operationId` and payload.
3. Align both right before the transaction boundary.
4. Let both complete or follow the defined retry path.

Expectation: one business effect, both receive the same outcome or one receives a lookup-able transient status. Unique/constraint errors on the losing side must follow contract rather than minting a new `operationId`.

### 7.4. Old Request Continues Running After Caller Timeout

Controlled schedule:

1. A begins transaction and reaches a one-shot `BEFORE_COMMIT` hook, signaling the barrier.
2. Test coordinator expires A's caller deadline without assuming server work aborted.
3. B retries the same `operationId` on an independent request.
4. After confirming B started, coordinator releases A's barrier.
5. Wait bounded time for all server tasks to finish, then reconcile the source.

Do not wait for B to finish before releasing A, because locks or transaction conflicts can make B block on A. Hooks must auto-release and clean up in `finally` so failed assertions never hang the suite. If callbacks retry, ensure one-shot hooks do not re-lock retried executions.

Final expectation: one operation, one effect, stock 8. You need not predict which request "wins"; prove final state is valid across tested schedules.

### 7.5. Same Key with Different Payload

After reserving two units successfully, submit the same `operationId` with quantity three.

Expectation: payload conflict error, no auto-retry, stock stays 8, and stored receipt stays unchanged. Also test changing `productId` or price version if covered by your contract. Deduplication keys must stay invariant across payload changes; never construct keys so changing payload fields quietly mints a fresh key.

### 7.6. Two Different Operations Compete for Remaining Stock

Stock 10; A and B carry distinct `operationId`s, each requesting 7. Align them to race.

Expectation: at most one succeeds, stock stays non-negative, and the other gets a deterministic business rejection or resolvable fault outcome. This tests atomicity of the stock invariant, not just deduplication.

### 7.7. Exhausted Budget and Topology Changes

Inject transient faults lasting longer than retry budgets. Verify caller duration, actual dispatch counts, and lingering background work after deadline expiry. Next, in a lab cluster, test link drops or failovers and record real driver exceptions/error labels.

A network proxy helps drop links, add latency, or block replies. However, severing sockets at an estimated instant does not prove whether commit happened. Reconcile source state by `operationId` under chosen consistency settings. Never deduce commit outcomes solely from proxy socket-close logs.

## 8. Applying to MongoDB, Redis, Cassandra, and Neo4j

### 8.1. MongoDB: Distinguish Retryable Writes from Business Deduplication

For reservations, one design uses a transaction containing:

- Operation record with unique constraint on tenant, customer, and `operationId`.
- Conditional inventory update `available >= quantity`.
- Order/receipt and recovery fields.
- Outbox entry if publishing domain events.

When an operation already committed, verify fingerprint and return stored outcome. Under concurrent transactions, unique constraints plus inventory predicates guard data; handle aborted sides per error label and budget.

MongoDB Java Driver supports retries for eligible commands and label-driven transaction retries. That does not replace business-level `operationId`s, because HTTP retries can trigger fresh commands or sessions outside driver retry scope.

Transaction callbacks can re-execute. Never charge payments, send emails, or emit external messages inside callbacks. Write outbox inside the transaction and publish separately with consumer deduplication.

Unknown commit outcomes may warrant driver transaction-commit retries rather than starting a fresh business operation. Align read concern, write concern, topology, and read preference; querying stale secondaries can mislead the app into thinking an operation never existed. When sharding, check unique constraints against shard keys and transaction spans.

### 8.2. Redis: Execution Atomicity Differs from Crash Durability

Commands like `INCRBY` or inventory decrements are not inherently idempotent. If executed before a lost reply, retrying mutates values again.

Deduplication markers and effects can be combined inside Lua scripts or Redis Functions within supported atomic bounds. In Redis Cluster, multi-key operations must share one hash slot. Keep keys scoped solely by `operationId` even if payloads alter products; never embed `productId` inside dedup keys where altered payloads bypass checks.

Pipelining only reduces round trips; it does not make a batch a business transaction. `MULTI/EXEC` also does not roll back every runtime command failure like traditional relational transactions. Lua runs atomically, yet runtime errors mid-script do not undo earlier writes. Validate inputs, key types, and write ordering by design.

After script or `EXEC` timeouts, outcomes remain unknown. Retries must recognize prior operations. Eviction, TTL, and failover can drop dedup markers or acknowledged writes depending on config; verify persistence and replication before treating Redis as authoritative.

If invariants must outlive cache lifecycles, hold them in a suitable authoritative source. Never rely on an evictable Redis key as sole proof that payment or reservation completed.

### 8.3. Cassandra: Timeouts Never Imply Zero Replicas Wrote

Write timeouts or unavailable consistency errors do not mean zero replicas applied the write. Retrying non-idempotent operations can double-apply effects; higher consistency alone does not create business deduplication keys.

Setting a statement's idempotent flag in the Java driver guides retries/speculative execution—it does not make unsafe operations safe. Before enabling it, examine full semantics: counters, appends, timestamps, TTLs, conditions, and observed outputs.

Even re-assigning the same value can regress state if an older event arrives after a newer one. State projections need version ordering or conditional updates. Never treat counter increments/decrements as freely replayable.

With LWT like `INSERT ... IF NOT EXISTS`, receiving `not applied` after a timeout may mean the earlier try succeeded. Re-read authoritatively under matching consistency, check fingerprint and outcome, and resolve. A failed condition never proves the initial write failed.

Cassandra does not offer general-purpose multi-partition transactions. Never split inventory and operation records across independent partitions expecting batches to uphold MongoDB-style multi-document invariants. Pick models with fitting atomic/conditional scopes or route invariants through an authoritative source service.

### 8.4. Neo4j: Managed Transactions Can Re-Run Callbacks

Neo4j Java Driver provides managed transactions with configurable retries for supported transient failures. Callbacks must remain retry-safe within budgets.

For graph effects like creating a business relationship, persist a unique-constrained operation node with fingerprint and receipt inside the same transaction as graph edits. Design identity constraints and prior-operation checks intentionally rather than sprinkling `MERGE` and assuming races vanish.

`MERGE` matches the full declared pattern. If patterns include changing properties like current timestamps or per-attempt IDs, `MERGE` fails to recognize prior intents. A unique constraint on stable identity catches races the app must resolve properly.

Never send emails or make HTTP calls inside retryable callbacks. When a receipt commits yet the reply drops, retries carrying the same `operationId` must fetch the persisted graph outcome. Tests must assert exact node/edge counts, not merely that the final transaction succeeded.

### Guarantee Boundaries Comparison Table

| Store | Mechanisms available | What those mechanisms do not guarantee alone |
|---|---|---|
| MongoDB | Unique constraints, conditional updates, transactions, driver retries | Deduplicating arbitrary HTTP retries or side effects outside transactions |
| Redis | Atomic commands, scripts/functions, Redis-semantic transactions | Rollback on script errors, durability regardless of config, dedup after key eviction |
| Cassandra | Partition modeling, consistency levels, LWT, driver policies | Cross-partition business transactions or safe retries for arbitrary statements |
| Neo4j | Constraints, graph transactions, managed transactions | Once-only external callbacks or `MERGE` recognizing arbitrary business intents |

## 9. Observability to Distinguish Attempts from Business Effects

Each call should emit structured fields under proper data-masking rules:

```text
operationId or safe anonymized token
attemptId and attempt number
tenant or log-permitted scope
operation type and store name
failure phase: admission / dispatch / execute / commit / reply
classification: rejected / not-applied / unknown / confirmed
remaining deadline budget
retry outcome: scheduled / stopped / resolved
necessary driver error code or label
receipt ID once confirmed
```

Never log full payloads, credentials, or PII for reconciliation convenience. Manage fingerprints per sensitivity rules and never substitute them for authorization.

Measure at least:

| Metric | Question answered |
|---|---|
| Attempts per operation | Are retries amplifying traffic? |
| Successful operations vs. applied effects | Are duplicate writes happening? |
| Unknown outcome counts and resolution latency | How long until callers know truth? |
| Retries by failure phase and error code | Are policies retrying permanent errors? |
| Pool wait, driver time, and backoff durations | Where is request budget spent? |
| Work continuing past caller deadline | Do timeouts mask lingering server queues? |
| Payload conflicts and unique conflicts | Are clients misbehaving or races unhandled? |

An endpoint with high final HTTP success can still double-write or multiply DB load. Reconcile directly against source counts: operations, receipts, orders, and stock deltas.

In simple isolated fixtures without other transactions, verify:

```text
initial stock
  = remaining stock
  + total active reserved quantities
```

When cancellations or expirations apply, include released reservation states in reconciliation. Never add a released reservation together with returned stock and miscount totals.

## 10. Lab Sequence and Report Template

### Step 1: Lock Down Retry Boundaries

Diagram every layer capable of retrying: HTTP client, gateway, service, driver, and consumer. For each layer, record retry conditions, max attempts, deadlines, and how `operationId` survives intact.

Disable unnecessary retry layers in baseline runs to observe raw behavior. Then enable layers one by one and count downstream dispatches. Reject vague settings like `retry = 3` without knowing whether that means three total tries or three retries after the first.

### Step 2: Run the Simulation and Explain Every Case

Compile and run the Java simulation and check assertions. Mutate one detail at a time to watch bugs emerge:

- Generate a fresh `operationId` per retry: after lost replies, effects duplicate.
- Skip payload conflict checks: same key returns receipts from a different intent.
- Drop `sawUnknown` across retries: a later unsent error misreports zero effect.
- Remove deadline caps: retries run past caller-permitted budgets.

Keep faulted variants strictly in throwaway test fixtures, restoring the contract before moving to real adapters.

### Step 3: Run the Same Scenarios Against an Authoritative Store

Pick MongoDB or a store suited to your invariants. Provision constraints, conditional/transactional updates, and durable receipts. Execute scenarios 7.1 through 7.6 under fixed fault plans.

If using Redis, Cassandra, or Neo4j, document exact guarantee boundaries explicitly. Never relax invariants mid-experiment and compare latencies as if options were equivalent.

### Step 4: Measure Load Under Faults

Apply moderate background load while injecting scheduled faults on a subset of operations. Measure end-to-end latency, attempt counts, connections, queues, and business effects. Compare with and without backoff, concurrency limits, and jitter.

For randomized tests, save seeds, fault distributions, and schedule traces. Fixed seeds do not lock down OS thread scheduling; critical races still need deterministic barriers or hooks. Keep cleanup timeouts bounded so failed tests never stall sessions.

### Step 5: Collect Evidence Reports

Template for one case:

```text
Case ID:
Java / driver / server versions:
Topology and read/write acknowledgment settings:
Initial fixture state:
Fixture operationId and fingerprint:
Fault plan, hook location, activation count:
Barrier schedule or seed if any:
Per-layer retry policy:
Overall deadline and per-op timeouts:
HTTP / service / driver dispatch counts:
Caller outcome:
Source state after all tasks settle:
Receipt, effect count, and final stock:
How unknown outcomes resolved:
PASS/FAIL verdict against invariants:
```

Clearly label observed run outputs vs. expectations. Code and tables in this guide are lab instructions, not substitutes for run logs from your own environment.

## 11. Common Misconceptions

**"Timeout means failure, so I can create a new request."** Timeouts only report the caller missed an answer on time. Reuse the same `operationId` to look up or continue that exact intent.

**"Enabling driver retries gives business exactly-once."** Driver retries cover bounded transport/protocol scopes. Upstream retries, non-DB side effects in callbacks, and non-idempotent commands still require explicit design.

**"Having a unique operationId prevents lost or duplicate effects."** Uniqueness is only half the story. If receipts and business effects commit in separate non-atomic steps, crash gaps remain.

**"Cancelling a Future cancels the commit."** Stopping client-side waiting in Java does not prove server work rolled back. Check API semantics and reconcile unknown outcomes.

**"More retries always improve reliability."** Against overloaded sources, synchronized retries inflate queues and timeouts. Concurrency caps, deadlines, and load shedding belong in recovery design.

**"Resending the same value is always idempotent."** TTLs can extend, timestamps shift, callbacks trigger external effects, and stale writes can overwrite newer state. Evaluate full observable contracts, not syntax alone.

**"Not seeing the operation on a read means it never wrote."** Reading lagging replicas or mismatched consistency levels invalidates that inference. Design status lookups alongside writes.

## 12. Deliverables

The lab is complete with:

1. Contracts for `operationId`, fingerprints, receipts, and dedup retention windows.
2. Fault classification distinguishing proven non-application from unknown outcomes.
3. Cross-layer retry budget with max attempts, backoff, and stop conditions.
4. Reproducible fault plans for pre-write, post-commit, concurrent duplicates, payload conflicts, and budget exhaustion.
5. Source-state evidence per case: operation count, effect count, receipts, and stock invariants.
6. Explanation of guarantee boundaries in your chosen driver and NoSQL store, covering transaction/constraint/partition limits.
7. Post-timeout unknown-outcome resolution workflow with logs and metrics sufficient for debugging.

A system with solid retry handling accepts duplicate deliveries while honoring original business intent. The real proof lies in final source state after scheduled faults and clear resolution of unknown outcomes—not merely an API call eventually returning success.