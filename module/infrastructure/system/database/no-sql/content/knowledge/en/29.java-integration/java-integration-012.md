# Timeouts, Retries, and Per-Command Idempotency Verification

A Java program connecting to NoSQL must cope with everyday failures in distributed systems: dropped TCP connections, slow replica responses, node role changes, database throttling, or users re-submitting requests after the application reports a timeout. The danger does not lie in the exception itself, but in **what the program does next**.

For example, an `INCR` or `UPDATE balance = balance + 1` command executes on the server, yet the ACK is lost. Java catches `SocketTimeoutException` and invokes the command again. Result: the counter increments twice. Conversely, for a read-only `GET` query, retrying under the same consistency contract typically introduces no write side effect, though it still must be time-bounded and avoid overloading the database.

In **NoSQL Database → Java Integration**, we establish a systematic methodology for **timeouts, retries, and per-command idempotency verification**. The goal is that when looking at any statement issued via the MongoDB Java Driver, AWS SDK for Java for DynamoDB, Java Driver for Cassandra/ScyllaDB, or a Redis client, you can answer:

1. Was the command even sent to the server?
2. Could the server have committed before Java received the timeout?
3. If the command runs multiple times, do state and **business effects** stay intact?
4. Can concurrent writers change the meaning of a retry?
5. Has the driver already retried automatically, and is the application multiplying attempt counts?
6. Is there an operation ID, write condition, transaction, or ledger enabling safe replay?
7. Should the caller receive `APPLIED`, `REJECTED`, `PENDING`, or `UNKNOWN`?
8. How should attempt caps, backoff intervals, deadlines, and recovery be bounded?

> Most important rule: **a timeout does not mean a command did not execute**; **a command that appears idempotent in stored value is not automatically idempotent in business effects**. Exception names, retryable labels, default timeouts, and retry mechanics depend on the client/driver version and configuration. Always verify examples against the exact SDK version deployed before going to production.

---

## 1. What Is Idempotency?

A state transformation \(f\) is called **idempotent** if:

\[
f(f(s)) = f(s)
\]

for every state \(s\) in its defined domain.

Some intuitive examples:

```text
SET user.status = ACTIVE
    Attempt 1: ACTIVE
    Attempt 2: ACTIVE
    Attempt 3: ACTIVE

INCREMENT user.loginCount by 1
    Attempt 1: 11
    Attempt 2: 12
    Attempt 3: 13
```

Considering only a single field with no concurrent writers, assigning the same value is idempotent in **final state**; incrementing a counter is not.

However, distinguish three scopes:

- **Idempotency of a storage operation:** Does re-running the command leave the field with the same result?
- **Idempotency of a business command:** Does re-running the entire operation send another email, charge, log, reservation, or event?
- **Idempotency under concurrency/failover:** When other writers mutate state or replicas change roles, does a retry overwrite newer data, resurrect a deleted record, or reapply effects?

A command can only be called “safe to retry” **within a specific contract**, never merely from a method name like `save()`, `update()`, `put()`, or `execute()`.

## 2. Timeouts in Java: What Do They Tell You?

A timeout signals that **a layer did not finish work within its observed time limit**. It does not describe the full command history at lower layers.

```text
Java Client         Driver        Coordinator        Storage replicas
     |                |                |                   |
     |-- command ---->|                |                   |
     |                |--- request --->|                   |
     |                |                |--- write -------> |
     |                |                |<-- ACK? --------- |
     |                |<-- response? --|                   |
     |<-- timeout ----|                |                   |
```

At least four distinct histories produce the same timeout:

```text
A. Request never left the client.
B. Request reached the coordinator but never committed.
C. Some replicas applied the mutation without enough commits/ACKs under policy.
D. Commit completed; response was lost or arrived after the deadline.
```

In case D, blindly retrying a non-idempotent command can produce **duplicate effects**.

Therefore, **for write commands that may have been dispatched**, when lacking evidence of the outcome, model **commit outcome = UNKNOWN**. Then look up the operation ID or retry under the same identity using a guaranteed protocol, instead of asserting `FAILED`.

## 3. Distinguishing Timeout Layers

| Layer | Example | What You Can Infer | What You Cannot Infer |
| --- | --- | --- | --- |
| **Pool acquire** | Driver cannot borrow a connection | This attempt may not have dispatched | Database is definitely down |
| **DNS/connect** | DNS error, TCP connect timeout | New connection was not established | No prior attempt occurred |
| **TLS/authentication** | TLS handshake timeout | Channel is not ready | All nodes are broken |
| **Server selection** | No suitable server found | Driver could not pick a qualifying authority | Weakening consistency is safe |
| **Socket read** | Response not received in time | Request may have been sent | Mutation did not commit |
| **Request execution** | Coordinator timed out | Operation did not finish from observer’s view | No replica wrote |
| **Quorum/consistency** | Insufficient replica ACKs | Request contract was not met | Silently switching to weaker consistency is okay |
| **Transaction commit** | Commit response lost | Client does not know the decision | Transaction definitely rolled back |
| **HTTP/API deadline** | Gateway 504 | Caller ran out of wait budget | Backend stopped processing |
| **Job deadline** | Worker exceeded budget | Workflow needs recovery/escalation | Operation ledger can be discarded |

Setting names differ across SDKs; never lump everything into a single `socketTimeout=3000` and assume all layers are governed.

## 4. Distinguishing Connect Timeout and Read Timeout

A **connect timeout** occurs before a new connection is established:

```text
Client --TCP SYN--> endpoint
Client waits...
Connect timeout
```

If you are certain no request payload was sent on that attempt, retrying can be safer. However, a single SDK call may encompass **multiple internal attempts** or have used another connection earlier.

A **read timeout** occurs after the command may already have reached the server:

```text
Client --UPDATE--> DB
DB commit
Response lost
Client read timeout
```

The command may already have been applied. For writes, verify the outcome via operation ID, session/transaction protocol, or idempotency strategy.

**Takeaway:** timeout type helps narrow down the stage, yet **cannot substitute for dispatch-phase tracking and commit receipts**.

## 5. Cancellation Does Not Automatically Abort a Dispatched Mutation

In Java:

```java
future.cancel(true);
```

or an HTTP client hitting its deadline may only cancel **waiting on the application side**. The backend may still execute and commit after the caller exits.

Verify:

- Does the driver support server-side cancellation for this API?
- Does the server acknowledge cancellation?
- If unacknowledged by the server, can the transaction or write still finish late?
- Is there an operation ID to look up the outcome later?
- Can stale attempts be fenced using an epoch/fencing token when ownership changes?

Never use `InterruptedException` or `CancellationException` to conclude a write definitely never happened.

## 6. “Retryable” Differs from “Should Retry”

Suppose `GET order by id` causes no state change:

```text
GET -> timeout
GET -> timeout
GET -> success
```

In terms of write side effects, retrying may be safe. Yet if 10,000 clients retry immediately at once, the cluster can suffer a **retry storm**.

A valid retry requires all of the following simultaneously:

1. The operation is replayable under the required semantics.
2. The error is recoverable, or permitted by the recovery protocol.
3. **Overall deadline** remains.
4. Remaining attempt count and **retry budget** allow it.
5. Additional requests will not push the dependency into overload.
6. Switching endpoints does not violate the read/write consistency contract.
7. The caller has not cancelled and the workflow still needs the result.
8. For writes with uncertain outcomes, deduplication/commit lookup guarantees are strong enough.

**Idempotency is a critical safety prerequisite, not justification for unbounded retries.**

## 7. An Idempotency Matrix for Common Commands

| Command or Intent | Idempotent in State Under Simple Conditions? | Retry Risk | Safeguard |
| --- | --- | --- | --- |
| `GET key` | Yes, no writes | Higher load, stale read if replica changes | Deadline, bounded retry, preserve consistency |
| `QUERY` with filter | Usually read-only | Expensive scan/fan-out, results shift over time | Bounded retry, cursor/snapshot contract |
| `SET key=value` | Yes for that field value | Overwrites newer update from another writer | Version guard/CAS |
| `PUT same document` | Possibly | Overwrites fields/version; triggers/audit | Conditional revision, idempotency key |
| `INSERT` with stable ID | May see duplicate key | After timeout, unclear if prior insert committed | Unique identity and authoritative lookup |
| `INSERT` generating new ID per attempt | No | Duplicate records | Stable business ID |
| `UPDATE field = constant` | Usually on the field | Side effects, stale overwrite | CAS + operation ledger |
| `INCREMENT counter` | No | Double increment | Atomic dedup + increment, or recompute |
| `APPEND item` to list | No | Duplicate elements | Set semantics / unique element ID |
| `ADD member` to set | Yes by membership | TTL, event side effects, concurrency | Stable identity, check lifecycle |
| `DELETE key` | Possibly in absent state | Deletes newer generation, duplicate events | Conditional delete, tombstone/generation |
| `CAS(expectedVersion)` | Conditional | Timeout then CAS failure does not prove prior miss | OperationId + re-read/reconcile |
| `BATCH` multiple writes | Depends on ops and atomic boundary | Partial failures, duplicated effects | Transaction/protocol, per-item receipt |
| `TRANSACTION` | Depends on contract/driver | Commit outcome unknown, repeated callbacks | Retry per transaction protocol, stable ID |
| `CALL payment provider` | Not by default | Duplicate charge | Provider idempotency key + status lookup |

“Idempotent” in the second column is always **conditional**. For instance, two `DELETE`s leave a key absent only if nobody recreates that key in between; in a system permitting recreation, the second delete can wipe out the **newly created record**.

## 8. GET Looks Easy, Yet Consistency Still Matters

Suppose an application expects to see the version it just wrote:

```text
Client A:
    write order status=PAID -> committed.

Client A:
    GET order status -> timeout.
```

If the driver retries the `GET` against an eventual replica that has not caught up, it may receive:

```text
status=PENDING
```

`GET` creates no duplicate write, yet it **violates the read-your-writes / strong-read contract** if the application promised the latest state.

On read retries, preserve:

- Required read concern / consistency level.
- Routing to leader/authority where needed.
- Session / causal consistency tokens if used.
- Minimum revision or read barrier if supported by the API.
- Cursor semantics for paginated queries.

**Side-effect safety on read retries does not guarantee freshness correctness.**

## 9. SET Is Idempotent, Yet Blind Overwrites Are Unsafe Under Concurrency

Suppose:

```text
Initial: user.status = PENDING, version=7.

Writer A:
    SET status=ACTIVE
    timeout after commit.

Writer B:
    SET status=SUSPENDED
    commit.

Writer A:
    retry SET status=ACTIVE.
```

The final state becomes `ACTIVE`, erasing B’s newer decision.

The issue is not whether `SET x=ACTIVE` is idempotent when run twice sequentially; the issue is **interleaving with another writer**.

One mitigation:

```text
UPDATE user
SET status=ACTIVE, version=8
WHERE version=7
```

When A retries after B changed the version, CAS fails to match. A must **check the operation ID or version history** to learn whether its original write committed; a CAS failure alone does not prove A’s first attempt failed.

## 10. INSERT: Stabilize IDs Before Retrying

**Avoid:**

```java
// Each attempt generates a new ID.
String orderId = UUID.randomUUID().toString();
repository.insert(orderId, order);
```

If the caller retries the whole method, each attempt can create another order.

**Consider instead:**

```java
// ID is generated when the intent starts and preserved across retries.
String orderId = command.orderId();
String operationId = command.operationId();

repository.insertIfAbsent(orderId, operationId, order);
```

Things to verify:

- The unique key is truly enforced within the tenant/business scope.
- `insertIfAbsent` is an atomic engine operation, not GET followed by PUT.
- On duplicate/condition-failed responses, distinguish **same operationId** from **business conflict with another intent**.
- IDs are not reused after deletion if late retries can still arrive.
- A receipt exists to return the same result from the prior attempt.

A duplicate-key error after timeout **may indicate the prior attempt succeeded**, or may come from another writer. Never return success blindly without checking identity/fingerprint.

## 11. INCREMENT: The Classic Non-Idempotent Example

Initially:

```text
viewCount = 100
```

Client sends:

```text
INCRBY viewCount 1
```

The server increments to `101` but the ACK is lost; the client retries and the counter becomes `102`.

To ensure one business event increments at most once, consider:

- An operation marker inside the same atomic boundary as the increment.
- An eventId with consumer deduplication.
- Unique contribution records aggregated later.
- A ledger/transaction when values are financial.
- Recomputing counters from source events when business rules permit.

You cannot solve this fundamentally by raising `socketTimeout` or adding `sleep(100)`.

## 12. APPEND, PUSH, and Commands with Side Effects

An append command:

```text
PUSH notificationLog "OrderPaid"
```

retried can create two entries.

An **add-to-set** operation can keep membership duplicate-free if elements have stable IDs, yet you must still examine:

- Are events/emails emitted every time, or only when the record actually changes?
- Does element equality depend on stable identity or a per-attempt timestamp?
- Could TTL expiry or removal happen between attempts?
- Can concurrent writers mutate the same collection?
- Are external side effects outside the database deduplicated separately?

Idempotency assessment must encompass **secondary data, messages, counters, audits, and external calls**, not just one primary field.

## 13. DELETE: Looks Safe, Yet Requires Generation Guards

Timeline:

```text
T0: Entity X generation=3 exists.
T1: Client sends DELETE X generation=3.
T2: DELETE commits; response lost.
T3: Another workflow recreates X generation=4.
T4: Client retries unconditional DELETE X.
```

The retry at T4 can delete the **new entity**.

A safer command:

```text
DELETE X IF generation=3 AND expectedRevision=...
```

Or record a tombstone/versioned deletion plus an operation receipt. Also guard against late CDC/replay events so old generations are not resurrected.

**Idempotency in the absent state is insufficient when IDs can be reused or recreated.**

## 14. CAS and Optimistic Locking: Safer, Yet Still Ambiguous After Timeout

Suppose:

```text
UPDATE order
SET status=PAID, version=8
WHERE version=7
```

Attempt 1 commits, response lost. Attempt 2 sees `version != 7` and returns `CONDITION_FAILED`.

Two possibilities exist:

1. Client’s own Attempt 1 bumped version to 8.
2. Another writer changed version earlier.

Therefore:

```text
CONDITION_FAILED != PROOF_OF_PRIOR_SUCCESS
```

Re-read state and operation receipt, inspect status transitions, and revalidate business intent.

If a caller wants `PENDING → PAID`, it cannot blindly bump expectedVersion and retry without reading the current state. Another workflow may have already transitioned the order to `CANCELLED`.

## 15. Transaction Bodies Can Be Re-Executed

Some drivers provide transaction callbacks and **re-execute the transaction body** on transient protocol errors.

Wrong:

```java
transactionRunner.run(() -> {
    orderRepository.markPaid(orderId);
    paymentProvider.capture(paymentIntentId);
});
```

If the callback retries, `paymentProvider.capture()` can be called multiple times. Even though the database transaction rolls back/commits cleanly, external side effects lie outside that atomic boundary.

A sounder approach:

```text
Database transaction:
    validate order
    update source state
    store outbox PaymentCaptureRequested
    commit

Outbox worker:
    call provider with stable paymentIntentId
    reconcile result
```

**Retrying a database transaction** and **retrying a business action with external side effects** are separate scopes.

## 16. Idempotency Does Not Mean Zero Duplicate Network Attempts

A client may transmit the same request multiple times:

```text
Attempt 1 --> Server
Attempt 2 --> Server
Attempt 3 --> Server
```

The practical goal is usually an **at-most-once business effect** within a defined scope, not “only one packet ever traverses the network”.

Systems can combine at-least-once delivery for resilience with:

- Stable operation IDs.
- Atomic deduplication.
- Business commands and receipts.
- Reconciliation when outcomes are unknown.
- Consumer idempotency for outbox/CDC.
- Sufficient retention for late retries.

Never claim end-to-end exactly-once merely because a broker or SDK advertises retryable commands.

## 17. Per-Command Verification Checklist

Before enabling retries on a method, fill out a card:

```yaml
operation:
  name: "reserveInventory"
  type: "write"
  businessIntentId: "reserve-O501-L1"
  command:
    effect: "available -= quantity"
    precondition: "available >= quantity"
  identity:
    stableAcrossAttempts: true
    requestFingerprint: true
  atomicity:
    dedupAndEffectSameCommit: true
  possibleUnknownCommit: true
  safeRetry:
    withoutIdempotency: false
    withSameIdempotencyKey: true
  readback:
    authoritativeLookupByOperationId: true
  errorPolicy:
    validation: "STOP"
    conflict: "REVALIDATE"
    throttled: "BACKOFF"
    timeoutAfterSend: "RECONCILE"
  budget:
    maxAttempts: 3
    totalDeadlineMs: 1500
```

These values and thresholds are illustrative, not config for any specific SDK. What matters is **proving idempotency per concrete operation**.

## 18. Classify Outcome States Instead of Booleans

Limitation of an API like:

```java
boolean executeCommand();
```

When it returns `false`, callers cannot tell apart:

- Validation rejection.
- Failed business precondition.
- Database overload.
- Timeout after commit.
- Background job still running.
- Commit applied while projection has not caught up.

A better model:

```text
APPLIED(receipt)
REJECTED(reason)
PENDING(jobId)
UNKNOWN(operationId)
RETRYABLE_TRANSIENT(errorCategory)
```

`RETRYABLE_TRANSIENT` should only be emitted when **the adapter knows retrying is safe by contract**. A write timeout after dispatch normally belongs in `UNKNOWN` unless guaranteed otherwise.

## 19. Error-Handling Decision Table in Java

| Result / Error | Typical Action | Why? |
| --- | --- | --- |
| Invalid input / schema | Stop | Retrying will not fix the payload |
| Unauthorized / forbidden | Stop | Do not bypass auth to make calls succeed |
| Duplicate key same operationId | Read verified receipt | Prior attempt may have committed |
| Duplicate key different command | Business conflict | Must not return false success |
| CAS version mismatch | Re-read and revalidate intent | State has already moved |
| Throttling / rate limit | Backoff + jitter within budget | Load may be temporarily high |
| Certain connect failure before dispatch | Conditional retry | This attempt was not sent |
| Read timeout after write | Reconcile / SDK-safe retry with same ID | Commit may have occurred |
| Unknown transaction commit | Transaction commit recovery protocol | Do not start a new business transaction |
| Node/leader unavailable | Discovery/failover per protocol | Never silently downgrade consistency |
| Stale replica on strong read | Switch to authoritative read path | Retrying the same eventual replica may still lag |
| Pool acquire timeout | Backpressure / fast-fail, diagnose pool | More retries can fill the queue further |
| Client deadline expired | Stop new attempts | Out of budget; preserve operation outcome if UNKNOWN |
| Permanent config/TLS error | Stop and investigate | Infinite retries will not fix configuration |

Exception names differ across MongoDB, DynamoDB, Cassandra, and Redis. Adapters should normalize **error semantics**, not match substrings in exception messages.

## 20. Only One Retry Owner per Logical Layer

Suppose:

```text
API gateway:   3 attempts
Service:       3 attempts
Repository:    3 attempts
Driver:        2 attempts
```

If every layer exhausts its attempts:

\[
3 \times 3 \times 3 \times 2 = 54
\]

attempts reach the dependency for **a single incoming request**.

During an outage, these combine into a **retry storm** that worsens database saturation.

Recommendations:

- Let the driver handle protocol-level retries guaranteed by the SDK.
- Let the service own business-level retry/reconciliation keyed by operationId.
- Prevent API gateways from blindly retrying non-idempotent POSTs solely on HTTP 5xx.
- Enforce an **overall retry budget** and propagate deadlines across layers.
- Log/trace each attempt to reveal true amplification.
- Never let independent layers run uncoordinated `maxAttempts`.

## 21. Retries with Exponential Backoff and Jitter

A backoff schedule:

\[
B_n = \min(B_{\max}, B_0 \times 2^n)
\]

Where:

- \(B_0\): base delay.
- \(B_{\max}\): delay cap.
- \(n\): number of retries performed so far.
- `full jitter`: pick a random delay uniformly in \([0, B_n]\).

Example:

```text
base=50 ms
max=800 ms

Retry 1: random 0..50 ms
Retry 2: random 0..100 ms
Retry 3: random 0..200 ms
Retry 4: random 0..400 ms
```

Jitter lowers the chance of thousands of clients retrying on the exact same beat. Under heavy load, pair it with a **retry budget / token bucket**, since backoff alone does not bound aggregate caller volume.

**Never use backoff to retry past a permanent business conflict**; on a version mismatch, re-read and recompute the command if the domain allows.

## 22. Overall Deadlines Matter More Than Per-Attempt Timeouts

Example:

```text
HTTP request deadline:   1200 ms
Driver per-attempt:      1000 ms
Max attempts:            3
Backoff:                 100..200 ms
```

If all three attempts execute, total latency can exceed 3 seconds even though the API budget is 1.2 seconds.

Enforce an **overall deadline**:

```text
remaining = deadline - elapsed
if remaining <= 0:
    stop new attempts
else:
    configure next attempt within remaining
```

When the caller’s deadline expires:

- For reads, return timeout and stop.
- For dispatched writes, retain `UNKNOWN` when outcome is uncertain.
- Durable reconciliation can continue **beyond** the HTTP deadline.
- Do not let HTTP requests hang indefinitely.
- Never delete an operation marker merely because the client closed its socket.

## 23. Use a Monotonic Clock for Elapsed Time

In Java:

```java
long started = System.nanoTime();

long elapsedNanos = System.nanoTime() - started;

long remainingNanos =
        budgetNanos - elapsedNanos;
```

`System.nanoTime()` is suited for measuring **relative elapsed duration** within a single process. Do not rely on `System.currentTimeMillis()` for precise wait budgets because NTP adjustments can shift wall-clock time.

When a deadline must survive restarts or cross a network boundary, you cannot pass raw `nanoTime()` from one host to another. Pass an explicit timeout budget or clearly specified timestamp accounting for clock uncertainty.

## 24. Java 17: Small Standalone Demo of Lost Responses

The following standalone Java 17+ program simulates **a server storing operation receipts by operationId**, committing, and losing the first response; the client queries by the same ID to verify application. This is a **single-JVM toy model** and does not replace real NoSQL transactions or durability.

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public class LostResponseDemo {
    record Command(String operationId, int delta) {}
    record Receipt(String operationId, int resultingCounter) {}

    static final class ToyServer {
        private final Map<String, Receipt> receipts =
                new ConcurrentHashMap<>();
        private int counter = 0;

        synchronized Receipt apply(Command command) {
            Receipt old = receipts.get(command.operationId());
            if (old != null) {
                return old;
            }

            counter += command.delta();
            Receipt result =
                    new Receipt(command.operationId(), counter);
            receipts.put(command.operationId(), result);
            return result;
        }

        synchronized Receipt lookup(String operationId) {
            return receipts.get(operationId);
        }

        synchronized int counter() {
            return counter;
        }
    }

    public static void main(String[] args) {
        ToyServer server = new ToyServer();
        Command command = new Command("increment-op-42", 1);

        // Server applied it; simulate client losing ACK.
        server.apply(command);
        System.out.println("Client: TIMEOUT / UNKNOWN");

        // Look up by stable operation ID.
        Receipt receipt = server.lookup(command.operationId());
        System.out.println("Recovered: " + receipt);

        // Even if re-sent with the same ID, it does not increment again.
        server.apply(command);
        System.out.println("Counter = " + server.counter());
    }
}
```

Expected output:

```text
Client: TIMEOUT / UNKNOWN
Recovered: Receipt[operationId=increment-op-42, resultingCounter=1]
Counter = 1
```

### Important Limitations

- `synchronized` only coordinates within one JVM instance, **not across pods/nodes**.
- `ConcurrentHashMap` is not durable across crashes.
- The demo does not check for same operationId with a mismatched payload.
- Production NoSQL systems need **atomic effect + dedup receipt** or an explicit transaction/recovery protocol.
- Retention must be long enough and identity must be tenant-scoped.
- If a command calls a payment provider, idempotency must also live at **the provider or payment authority**.

## 25. Fingerprints to Prevent Reusing a Key with a Different Payload

If a client sends:

```json
{
  "operationId": "op-42",
  "sku": "SKU-A",
  "quantity": 1
}
```

and later sends the same ID with:

```json
{
  "operationId": "op-42",
  "sku": "SKU-B",
  "quantity": 5
}
```

The server must neither return the old receipt unconditionally nor apply the new payload.

Contract:

```text
same (tenantId, operationId) + same semantic fingerprint
    -> return old receipt

same (tenantId, operationId) + different fingerprint
    -> IDEMPOTENCY_KEY_REUSE_CONFLICT
```

Compute fingerprints over **canonicalized semantic inputs**, not raw JSON bytes sensitive to field ordering. When API schemas evolve, define compatibility rules and record schema versions.

## 26. Operation Ledgers and Atomic Effects

Sample record:

```json
{
  "tenantId": "T1",
  "operationId": "reserve-O501-L1",
  "fingerprint": "sha256:...",
  "status": "APPLIED",
  "result": {
    "reservationId": "RSV-501"
  },
  "sourceRevision": 18,
  "createdAt": "2026-11-14T08:00:00Z"
}
```

Common design flaw:

```text
1. Decrement stock -> COMMITTED.
2. Insert ledger marker -> CRASH.
```

A subsequent lookup sees operationId `NOT_FOUND` even though stock already decreased.

For true idempotency, apply one of the appropriate mechanisms:

- Store marker and effect inside the **same atomic document/item**.
- Wrap source record and marker in a database transaction where supported.
- Use a ledger-first protocol with durable command state and conditional processing.
- Use an append-only ledger as the authority and materialize projections.
- Implement operation-specific recovery with state machines, fencing, and audits.

**A `GET` missing the marker on an eventual replica never proves a command did not commit.**

## 27. OperationId Retention Must Be Long Enough

Suppose:

```text
Marker TTL:    1 hour
Queue replay:  3 days
Client retry:  up to 2 days
```

After two days, the marker expires; an old message with the same operationId looks brand new and can duplicate effects.

Verify alignment across:

- Maximum client retry window.
- Queue/DLQ retention and replay schedules.
- Provider webhook retry schedules.
- Multi-day paused jobs that resume later.
- Regulatory audit/retention needs.
- Domain business uniqueness keys.
- Entity deletion/recreation and generations.

Do not pick a short TTL just to trim storage while ignoring the **late retry** window. Certain financial actions need permanent ledgers or uniqueness constraints beyond short-lived marker TTLs.

## 28. Java: Classify Operations Before Calling the Driver

Encode semantics in a descriptor instead of applying one uniform retry policy across every repository method:

```java
public enum CommandSemantics {
    READ_ONLY,
    IDEMPOTENT_STATE_WRITE,
    CONDITIONAL_STATE_WRITE,
    DEDUPLICATED_BUSINESS_WRITE,
    NON_IDEMPOTENT_WRITE,
    MULTI_STEP_WORKFLOW
}

public record OperationDescriptor(
        String operationName,
        CommandSemantics semantics,
        String operationId,
        boolean authoritativeResultLookupSupported
) {}
```

Examples:

```text
getProductById
    -> READ_ONLY

replaceProfileIfVersion
    -> CONDITIONAL_STATE_WRITE

reserveStockWithOperationLedger
    -> DEDUPLICATED_BUSINESS_WRITE

incrementRawCounter
    -> NON_IDEMPOTENT_WRITE

capturePaymentAndConfirmOrder
    -> MULTI_STEP_WORKFLOW
```

Caution: a descriptor is **declarative metadata**. Tagging a method `DEDUPLICATED_BUSINESS_WRITE` does not create deduplication on its own. Write integration tests against the adapter and data store proving atomicity or recovery.

## 29. Java: Never Retry by Catching Generic `Exception`

Dangerous example:

```java
for (int attempt = 0; attempt < 5; attempt++) {
    try {
        inventoryRepository.decrement(sku, 1);
        return;
    } catch (Exception ignored) {
        Thread.sleep(100);
    }
}
```

Flaws at multiple levels:

- Fails to separate validation, auth, conflicts, throttling, and timeouts.
- Lacks an operation ID.
- Ignores whether the command already committed.
- Has no overall deadline.
- Uses fixed sleep, inviting synchronized retries.
- Swallows exceptions, destroying diagnostic evidence.
- Ignores whether the repository/driver already retried internally.
- Mishandles cancellation if the thread is interrupted.

A sound retry layer consumes **classified outcomes from a driver adapter**, not `catch(Exception)`.

## 30. Java: A Structured Retry Policy

Pseudo-interfaces:

```java
public sealed interface AttemptResult
        permits Applied, Rejected, TransientNoApply, Unknown {
}

public record Applied(String receipt) implements AttemptResult {}
public record Rejected(String reason) implements AttemptResult {}
public record TransientNoApply(String reason)
        implements AttemptResult {}
public record Unknown(String operationId)
        implements AttemptResult {}

@FunctionalInterface
public interface Attempt {
    AttemptResult execute(long remainingNanos) throws Exception;
}
```

Meanings:

- `Applied`: confirmed commit evidence per contract.
- `Rejected`: definitively rejected with no state mutation.
- `TransientNoApply`: used only when the adapter **can prove** the attempt did not apply or retry is guaranteed safe.
- `Unknown`: commit may have occurred without definitive proof.

Never map every `SocketTimeoutException` to `TransientNoApply`. Once a write may have dispatched, timeouts normally belong in `Unknown`.

## 31. Java: Retry Loop with Deadline and Full Jitter

Below is an **algorithmic pattern** assuming the interfaces above and a service-level `lookupByOperationId`. Production high-throughput paths should use non-blocking scheduling where appropriate.

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class RetryCoordinator {
    private final int maxAttempts = 4;
    private final long baseDelayMs = 40L;
    private final long maxDelayMs = 400L;

    public AttemptResult run(
            Attempt action,
            String operationId,
            Duration budget) throws Exception {

        long started = System.nanoTime();
        long budgetNanos = budget.toNanos();

        for (int attemptNumber = 0;
             attemptNumber < maxAttempts;
             attemptNumber++) {

            long remaining =
                    budgetNanos - (System.nanoTime() - started);

            if (remaining <= 0) {
                return new Unknown(operationId);
            }

            AttemptResult result = action.execute(remaining);

            if (result instanceof Applied
                    || result instanceof Rejected) {
                return result;
            }

            if (result instanceof Unknown) {
                // Do not start a new business operation.
                // Look up authoritative operationId per service protocol.
                return result;
            }

            // Retry only when the adapter verified it is safe.
            if (!(result instanceof TransientNoApply)) {
                return new Unknown(operationId);
            }

            if (attemptNumber == maxAttempts - 1) {
                return new Unknown(operationId);
            }

            long cap = Math.min(
                    maxDelayMs,
                    baseDelayMs * (1L << attemptNumber));

            long delay = ThreadLocalRandom.current()
                    .nextLong(cap + 1);

            long left =
                    budgetNanos - (System.nanoTime() - started);

            long delayNanos =
                    Math.min(TimeUnit.MILLISECONDS.toNanos(delay), left);

            if (delayNanos > 0) {
                TimeUnit.NANOSECONDS.sleep(delayNanos);
            }
        }

        return new Unknown(operationId);
    }
}
```

### Caveats to Note

- `TimeUnit.NANOSECONDS.sleep()` can be interrupted; callers must handle `InterruptedException` cleanly.
- If `action.execute()` throws, the adapter must map **known errors** to `AttemptResult` or propagate appropriately; never pass arbitrary exceptions blindly through this pattern.
- `maxAttempts` here represents **total attempts**, including the first try.
- There is no cross-caller shared retry budget here.
- Callers must stop retrying if business intent was cancelled; backend writes may still commit after cancellation.
- `UNKNOWN` requires a **durable reconciliation workflow**, not fire-and-forget returns.
- If the protocol verifies a write completed despite a lost response, return the saved receipt; otherwise keep UNKNOWN.

## 32. The Retry Loop Must Account for What the SDK Already Did

An adapter might effectively run:

```text
SDK retries internally: max 3 attempts
Application retries:    max 4 attempts
```

A single operation can then dispatch up to 12 requests to the backend.

Log/record:

```text
app.operationId
app.logicalAttempt
sdk.attemptNumber
targetEndpoint
retryReason
outcome
```

When the SDK **automatically retries transaction commits or protocol-retryable writes**, wrapping another application retry loop from scratch can break idempotency or session identity.

Practical governance:

- Use official SDK retries for operations they explicitly cover.
- Enforce one overall retry budget and deadline in the application.
- Restrict business-level retries to policy-approved errors.
- Handle unknown outcomes separately via reconciliation.
- Prevent gateways from retrying non-idempotent POSTs on 502/504.

## 33. Backpressure and Connection Pools

An overloaded system often enters a vicious cycle:

```text
Slow queries
    -> connections held longer
    -> pool pending queue grows
    -> acquire timeout
    -> app retries
    -> even more waiting queries
```

Increasing retry counts never cures pool starvation.

Key metrics:

```text
connection_pool_active
connection_pool_idle
connection_pool_pending
connection_acquire_latency
inflight_requests
db_query_latency_p99
db_throttled_requests
retry_attempts_per_operation
request_queue_wait
```

Mitigations include:

- Bounded concurrency.
- Admission control or load shedding.
- Reducing query fan-out and full index scans.
- Cutting retry amplification.
- Sizing pools to actual backend capacity.
- Isolating background jobs from foreground traffic.
- Fixing connection and cursor leaks.

**A Java pool timeout does not prove the NoSQL node is dead.**

## 34. MongoDB Java Driver: Which Commands Are Retryable?

The MongoDB Java Driver supports retryable reads and writes depending on **topology, server/driver versions, sessions, and supported operation types**. Never assume every write shares identical retry semantics.

Check:

1. Are `retryReads`/`retryWrites` enabled on the active connection?
2. Is the specific operation documented as retryable?
3. Are appropriate read/write concerns configured?
4. Did the error happen inside the transaction body or at commit?
5. Does the SDK retry using session/statement identity to prevent double application?
6. Does the business command trigger side effects outside MongoDB?

Illustrative connection string:

```text
mongodb://db1.example:27017,db2.example:27017/mydb?retryWrites=true&retryReads=true
```

Do not use example hostnames in production; configure topology, TLS, credentials, server selection, and timeouts separately. A `retryWrites` flag does not convert a **multi-step business workflow** into exactly-once execution.

## 35. MongoDB: `updateOne` with CAS and Operation ID

MongoDB Java Driver API-style sketch:

```java
Bson filter = Filters.and(
    Filters.eq("_id", orderId),
    Filters.eq("version", expectedVersion),
    Filters.eq("status", "PENDING")
);

Bson update = Updates.combine(
    Updates.set("status", "PAID"),
    Updates.inc("version", 1),
    Updates.set("lastOperationId", operationId)
);

UpdateResult result =
        orders.updateOne(filter, update);

if (result.getMatchedCount() == 0) {
    // Version or status may have changed.
    // Authoritative lookup and business revalidation required.
}
```

Storing `lastOperationId` on one document is **not a complete ledger** if subsequent operations overwrite it. After a timeout, another writer could update the document and erase evidence of your prior command. Where double charges are unacceptable, use a dedicated idempotency record/transaction or stronger domain identity.

### Retrying After a Network Timeout

Once a write is dispatched, do not simply wrap:

```java
orders.updateOne(filter, update);
```

in another `catch` loop and assume `matchedCount=0` means failure. Account for **MongoDB driver retryable write support** and **operation receipts** per application contract.

## 36. MongoDB: Counter Increments and `$inc`

An update:

```java
orders.updateOne(
    Filters.eq("_id", orderId),
    Updates.inc("retryCount", 1)
);
```

Mathematically, `$inc` is not idempotent if executed twice. MongoDB’s retryable-write protocol can guard against double execution **for supported operations under qualifying conditions**, yet **a fresh application-level call under a different session/operation identity is not automatically deduplicated**.

Therefore:

- Separate driver-level protocol retries of the same operation from application-level business retries.
- Never assume `$inc` can be blindly retried.
- If a counter carries critical business impact, use a stable eventId and operation ledger.
- If it is purely approximate telemetry, document acceptable error margins in the contract.
- Never ignore `UnknownTransactionCommitResult` inside transactions.

## 37. MongoDB: Uncertain Transaction Commit Outcomes

In MongoDB, handle driver/transaction error labels distinctly, for example:

```text
TransientTransactionError
UnknownTransactionCommitResult
```

An error inside the transaction body may require retrying the transaction per protocol; an error during commit may require **commit recovery/retry** rather than re-running business logic blindly.

Dangerous example:

```text
MongoDB transaction:
    Update order
    Call external payment
    Insert operation receipt
```

If the transaction callback retries, payment can be charged twice.

Sounder design:

```text
Source transaction:
    validate state
    update order
    insert outbox event with stable eventId
COMMIT

Worker:
    call payment with stable paymentIntentId
    reconcile unknown response
```

Use the exact `ClientSession`, transaction APIs, and error labels of the **deployed driver version**, instead of writing an ad-hoc generic loop.

## 38. DynamoDB: Conditional Writes and AWS SDK for Java

Key APIs:

```text
GetItem
PutItem
UpdateItem
DeleteItem
TransactWriteItems
TransactGetItems
```

`GetItem` is read-only, though **read consistency** must match requirements. `UpdateItem` with `ADD counter :delta` is additive and not state-idempotent. `PutItem` with fixed attributes can be idempotent on one item in simple cases, yet can overwrite concurrent edits.

Conceptual conditional write:

```text
UpdateItem:
    Key = inventory item
    ConditionExpression:
        available >= :quantity
        AND attribute_not_exists(appliedOperationId)
    UpdateExpression:
        SET available = available - :quantity
            appliedOperationId = :operationId
```

This **pseudo-expression** illustrates atomic compare-and-write, not a complete multi-operation dedup design. `attribute_not_exists(appliedOperationId)` protects only a single marker field and cannot track multiple historical operations if overwritten. Use an operation ledger or transactions for recurring mutations.

## 39. DynamoDB: `TransactWriteItems` and Idempotency Tokens

DynamoDB transaction APIs accept a **client request token** offering idempotency within a documented time window. When retrying a transaction request:

- Keep the token identical.
- Keep the payload identical per contract.
- Check the token expiration window.
- Never treat short-lived tokens as a substitute for durable business operation ledgers.
- Never mint a fresh token blindly after a post-dispatch timeout.
- Query the authoritative base item or status ledger if available.
- Never treat an eventual GSI `NOT_FOUND` as proof the write did not commit.

AWS SDK retry strategies and modes evolve across versions. Configure **max attempts, standard/adaptive behavior, and timeouts** coherently; SDK retries do not mean the application should restart the whole workflow.

## 40. DynamoDB: Throttling Differs from Conditional Failure

Two distinct outcomes:

```text
ConditionalCheckFailedException
```

and:

```text
ProvisionedThroughputExceeded /
Throttling-related error
```

mean very different things.

- Condition failed: the request failed its condition against current state; re-read and revalidate.
- Throttling: service or partition capacity is saturated; bounded retries with jitter may be tried if the operation is safe.
- Post-dispatch timeout: outcome may be unknown; rely on idempotency and receipts.

A table with plenty of total provisioned capacity can still throttle on a hot partition key; **increasing app retries** makes the hot key worse. Inspect partition-key distribution and consumed capacity.

## 41. Cassandra/ScyllaDB Java Driver: Idempotence Flags Must Be Grounded in Fact

CQL Java drivers attach **idempotence metadata** to statements so retry policies know which statements may be retried.

Java Driver 4.x API-style example:

```java
SimpleStatement select = SimpleStatement.builder(
        "SELECT * FROM orders_by_id " +
        "WHERE tenant_id = ? AND order_id = ?")
    .addPositionalValues(tenantId, orderId)
    .setIdempotent(true)
    .build();

ResultSet result = session.execute(select);
```

This snippet demonstrates the API pattern; include proper imports and match your driver version.

A delta mutation:

```java
SimpleStatement increment = SimpleStatement.builder(
        "UPDATE counters SET value = value + 1 " +
        "WHERE tenant_id = ? AND counter_id = ?")
    .addPositionalValues(tenantId, counterId)
    .setIdempotent(false)
    .build();
```

**Technical note:** CQL does not generally support `value = value + 1` on arbitrary regular columns; counter columns follow specific rules and syntax. The snippet illustrates **marking a mutation non-idempotent**, not generic DDL across tables. Never feed cumulative mutations to driver retry policies as if they were safe.

### What Truly Matters

`.setIdempotent(true)` is merely **declarative metadata for the driver**—it does not make a query idempotent. Mislabeling a non-idempotent statement causes the driver to retry and double-apply mutations on timeouts or dropped sockets.

## 42. CQL: `INSERT`, `UPDATE`, `DELETE` Must Consider Timestamps, TTLs, and Concurrency

In Cassandra/ScyllaDB, many *upsert*-style mutations converge to similar final state when repeated under controlled conditions. Still check:

- Write timestamps and last-write-wins (LWW) conflict resolution.
- Client-generated vs server-generated timestamps.
- TTL recalculation shifting expiration when retried later.
- Counter updates, which are special and non-idempotent.
- Collection append/prepend list mutations.
- LWT / conditional writes.
- Concurrent writers targeting the same partition.
- Tombstones and delete resurrection hazards.
- Consistency levels and partial ACK timeouts.
- Batch semantics, which are not arbitrary multi-partition ACID transactions.

Never assume `INSERT` is safe solely because CQL uses the `INSERT` keyword without relational unique constraints.

## 43. CQL LWT: `[applied] = false` Is Not a Timeout

Example:

```sql
UPDATE inventory_by_sku
SET reserved = ?, revision = ?
WHERE tenant_id = ? AND sku = ?
IF revision = ?;
```

If it returns:

```text
[applied] = false
```

this is a protocol-level condition failure; the caller should re-read and re-evaluate intent.

If the client hits a timeout during LWT execution, the outcome may be **unknown**. Retries must respect driver/consistency/idempotency rules and business deduplication—never assume CAS failed to apply.

When batches span multiple partitions, do not assume single-partition LWT protects invariants across separate entities.

## 44. Redis Java Clients: `SET` vs `INCR`

Using Lettuce/Jedis or an equivalent Redis client:

```text
SET product:42:name "Example"
```

can be state-idempotent on that key when free of concurrency and extra side effects.

```text
INCR product:42:views
```

is not idempotent. If a timeout occurs after Redis applies it, replaying `INCR` increments twice.

Redis also involves:

- `SET ... NX/XX` conditional mutations.
- `HSET` per hash field.
- `LPUSH/RPUSH` appending elements.
- `SADD` membership semantics.
- `ZADD` depending on flags and scores.
- `DEL` with key-recreation hazards.
- Lua scripts executing atomically within Redis command processing.
- Redis Cluster `MOVED/ASK` redirects.
- Replication, failover, and persistence guarantees depending on config.

**Auto-reconnect does not turn an in-flight command into an exactly-once operation.** Understand how your client handles pending commands and replays.

## 45. Redis Lua: Atomic Dedup + Counter Increment

Conceptual two-key script:

```lua
-- KEYS[1]: counter key
-- KEYS[2]: operation dedup key
-- ARGV[1]: delta
-- ARGV[2]: dedup TTL seconds
-- ARGV[3]: fingerprint

local marker = redis.call("GET", KEYS[2])
if marker then
    if marker ~= ARGV[3] then
        return { "REUSE_CONFLICT" }
    end
    return { "ALREADY_APPLIED" }
end

local delta = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
if not delta or delta <= 0 or not ttl or ttl <= 0 then
    return { "INVALID_ARGUMENT" }
end

redis.call("INCRBY", KEYS[1], delta)
redis.call("SET", KEYS[2], ARGV[3], "EX", ttl)
return { "APPLIED" }
```

Checks to verify:

- In Redis Cluster, all keys accessed by the script must satisfy the hash-slot constraint.
- Marker TTL must outlive the full replay window.
- Same operationId with a different payload must be rejected.
- Lua execution atomicity in Redis **does not imply durable exactly-once across crash/failover**.
- Strict financial or inventory authorities require appropriate durability guarantees.
- Once the marker expires, late retries still risk double incrementing.

Do not deploy this script as a production financial solution without evaluating durability, failover, and business auditing.

## 46. Driver-Level Retries and Business-Level Idempotency Are Two Layers

A Java driver handles:

```text
Retry same network operation / session identity.
```

The application handles:

```text
Retry business command with operationId.
```

Differences:

- Drivers may provide **protocol-level deduplication** for supported operations.
- Applications coordinate multi-step flows across databases, brokers, emails, and providers.
- Transaction callbacks can re-run.
- A command after timeout may be retried by a completely different API pod.
- Webhook/event redelivery can arrive hours or days later.

Never rely solely on driver retries to replace **stable business operation identity and auditing** where duplicate effects are forbidden.

## 47. Status Lookups After UNKNOWN Must Query the Right Authority

A command may commit to the source store while an eventual read model still lags:

```text
Authoritative source:
    order O-501 status=PAID.

Search/GSI/read projection:
    order O-501 status=PENDING.
```

If Java checks the projection and sees PENDING, it must not conclude payment never occurred and charge the provider again.

Status queries require:

- Stable operationId.
- Tenant/user authorization scope.
- Suitable authority and read consistency.
- Revision, receipt, or provider reference.
- Clear distinction between `NOT_FOUND`, `UNAVAILABLE`, `STALE`, and `PENDING`.
- Operation ledger retention.
- Zero reliance on asynchronous search indexes to verify commits.

**Issuing multiple `GET`s against the same stale replica never strengthens its evidence.**

## 48. Never Infer Success from Current State When Concurrent Writers Exist

Counter example:

```text
Before: balance=100.

My increment +1 -> timeout.

After: balance=101.
```

`101` does not prove *your* operation committed; another writer may have added 1 while yours never ran.

You need:

- An operation ledger.
- A transaction or commit receipt.
- A unique event, charge, or reservation ID.
- Source revisions linked to operation IDs.
- Reconciliation with the authoritative external provider when external effects occur.

**State equality is not operation identity.**

## 49. Sample Retry Policies Grouped by API

| API | Contract | Sample Policy |
| --- | --- | --- |
| `GET /products/{id}` | Eventual read permitted | Retry transient failures with deadline and backoff |
| `GET /payments/{id}` | Authoritative status | Retry while preserving read consistency and scope |
| `POST /orders` | Create order once per intent | Stable operationId + conditional insert |
| `PATCH /orders/{id}/status` | Versioned transition | CAS + re-read and revalidate |
| `POST /inventory/reserve` | Never deduct stock twice | Atomic dedup + source receipt |
| `POST /payments/capture` | Never double-charge | Provider idempotency + reconciliation |
| `POST /notifications/send` | Avoid spamming users | Delivery key/dedup or explicit at-least-once policy |
| `POST /counters/increment` | Increment per event | EventId + dedup; or bounded error tolerance for telemetry |
| `DELETE /users/{id}` | Never delete newer generation | Generation guard + tombstone |
| `POST /batch-import` | Partial completion possible | Per-row stable identity and progress ledger |

This table is illustrative. A product might tolerate approximate page-view counts while **never tolerating approximate payments**. Base retry policies on business correctness contracts.

## 50. Distinguishing HTTP 429, 409, 500, 503, and 504

HTTP status codes reflect **API-layer symptoms** and do not replace database error semantics:

- `400`: invalid payload; fix the request.
- `401/403`: auth/authorization error; never retry blindly.
- `409/412`: business/version conflict; revalidate state.
- `429`: throttling/quota exceeded; backoff if safe.
- `500`: broad server error; writes may have committed before the error returned.
- `503`: service/authority unavailable; preserve unknown outcome semantics.
- `504`: gateway timeout; backend execution may continue.

Never write:

```java
if (status >= 500) {
    retryPaymentWithNewId();
}
```

A `504` does not prove the provider failed to charge. Telling the UI “payment failed” merely on timeout encourages users to trigger duplicate charges.

## 51. Retries Can Turn Small Hiccups into Cascading Failures

Example:

```text
Normal traffic:       10,000 ops/s.
Server slows down.
60% requests timeout.
Every client retries 3 times.
```

In the worst case where every failed request runs all retries, extra load adds:

\[
10{,}000 \times 0{,}6 \times 3 = 18{,}000
\]

requests/second, totaling roughly 28,000 attempts/second—before counting secondary failures, other layers, or queued backlog. These figures are illustrative.

Countermeasures:

- Shared retry budgets.
- Jitter.
- Bounded concurrency.
- Queue and worker capacity limits.
- Load shedding and circuit breakers.
- Per-tenant throttling.
- Fixing expensive scans or compaction-induced timeouts.
- Failing fast when quorum is missing instead of hammering immediately.

**Retries do not restore a dead node or missing quorum; they only multiply attempts.**

## 52. Circuit Breakers Do Not Resolve UNKNOWN Commits

A typical circuit breaker cycles:

```text
CLOSED -> OPEN -> HALF_OPEN -> CLOSED
```

It prevents hammering an impaired dependency. Yet:

- An OPEN breaker does not prove prior in-flight writes failed to commit.
- Version conflicts should not count as database outages.
- Cache fallbacks are inappropriate for authoritative payments or inventory.
- HALF_OPEN probing must cap concurrency.
- If the breaker opens after a timeout, operation ledgers and reconciliation must still run.

Circuit breakers protect **availability and capacity**; operationIds and commit protocols protect **correctness**.

## 53. Retrying After Leader Failover

Timeline:

```text
T0: Java sends write to leader L1.
T1: L1 may commit per protocol.
T2: L1 steps down or crashes; socket closes.
T3: Driver discovers new leader L2.
T4: Application retries.
```

Verify:

- Write concern / commit durability of the prior attempt.
- Whether session/operation identity was preserved.
- Whether L2 holds the committed data.
- Whether stale-leader writes are properly fenced.
- Whether official retryable-write or transaction APIs are supported.
- Whether external side effects exist outside the DB.

Never route writes to any arbitrary node simply because its TCP port answers. **Write authority and consistency contracts** belong to database consensus protocols, not socket health checks.

## 54. Retries During Partial Network Partitions

A client in AZ A may lose connectivity to the primary while a client in AZ B remains connected.

```text
Client A ----X----> Primary
Client B ---------> Primary
```

Or a coordinator might lose contact with a subset of replicas while the client reaches the coordinator normally.

Avoid:

- Declaring the whole cluster dead from a single client’s timeouts.
- Downgrading `QUORUM` to `ONE` against contract just to push writes through.
- Silently redirecting strong reads to stale replicas.
- Letting two Regions accept conflicting authoritative writes when uniqueness is required.
- Continuously hammering the same broken network path.

When authority cannot be verified, critical operations must surface `UNKNOWN`, evidenced `PENDING`, or fail-closed/`UNAVAILABLE`.

## 55. Logging Structured Evidence for Every Attempt

A useful Java trace event:

```text
traceId: req-781
operationId: reserve-O501-L1
logicalAttempt: 2
sdkAttempt: 1
dbOperation: conditionalReserve
targetGroup: write-primary
dispatchStarted: true
responseReceived: false
errorCategory: SOCKET_READ_TIMEOUT
elapsedMs: 550
commitOutcome: UNKNOWN
nextAction: STATUS_LOOKUP
```

Never log passwords, tokens, or sensitive payloads. Trace spans under access controls can carry specific IDs, yet **never use operationId as a metric label** with unbounded cardinality.

Record driver-level attempts as well so you can observe cases like:

```text
one HTTP request -> multiple SDK attempts -> one unknown outcome
```

## 56. Metrics to Evaluate Retry Policies

```text
java_db_requests_total
java_db_attempts_total
java_db_attempts_per_operation
java_db_timeout_connect_total
java_db_timeout_read_total
java_db_pool_acquire_timeout_total
java_db_server_selection_failures_total

java_db_write_conflicts_total
java_db_throttling_total
java_db_retry_attempts_total
java_db_retry_budget_exhausted_total
java_db_deadline_exceeded_total

operation_applied_total
operation_rejected_total
operation_unknown_total
operation_reconciled_total
operation_reconcile_oldest_age_seconds
idempotency_duplicate_suppressed_total
idempotency_key_reuse_conflicts_total
duplicate_business_effect_detected_total

driver_pool_active
driver_pool_pending
node_or_partition_hotspot_ratio
replica_lag_seconds
end_to_end_request_latency_p95_p99
```

These metric names are illustrative observability designs, not claims of built-in SDK exports.

Group metrics by operation class, error class, client region, tenant tier, and backend pool; individual operationIds belong in logs, traces, and ledgers, never per-ID metric series.

## 57. Java: Passing Deadlines Down to the Driver While Sharing One Budget

Calling pattern:

```java
Duration remaining = deadline.remaining();

if (remaining.isZero() || remaining.isNegative()) {
    return OperationStatus.unknown(operationId);
}

DriverRequest request = requestFactory.create(
        command,
        remaining);
```

This is pseudocode because driver APIs differ. Ensure:

- Per-attempt timeouts never exceed remaining deadline.
- Cancellation propagates properly.
- Negative or overflowing `Duration` values are prevented.
- Retry sleep delays stay within the remaining budget.
- Request timeouts remain distinct from background reconciliation deadlines.
- Driver pool, connect, socket, and server-selection timeouts do not conflict.

If the HTTP deadline expires after backend dispatch, idempotency and reconciliation workflows must still be able to finish.

## 58. Retrying Paginated and Cursor Reads

A query:

```text
LIST orders WHERE customerId=C1
ORDER BY createdAt DESC
LIMIT 20
```

returns page 1, then page 2 times out. Retrying with the same cursor introduces no write side effect, yet data may mutate between pages.

Hazards:

- A newly inserted order shifts offset pagination, duplicating or skipping rows.
- An order updates its sort field.
- A read replica lags.
- The cursor expires.
- Fan-out queries inflate p99 latency.
- Client retries append duplicate rows to UI state.

Use stable cursor/keyset pagination or snapshot semantics as guaranteed by the contract; clients should also deduplicate UI lists by entity identity.

**Read idempotency does not guarantee multi-request snapshot consistency.**

## 59. Batch Writes: Track Per-Item Outcomes

A batch request can encounter:

```text
Item A: committed
Item B: committed
Item C: not applied
Response: timeout
```

Some APIs support atomic batches within narrow boundaries, some return **unprocessed items**, and others commit items independently.

If you blindly retry the whole batch with increments or appends:

```text
A: applied twice
B: applied twice
C: applied once
```

Required safeguards:

- Verify true batch/transaction atomicity semantics.
- Assign stable per-item/operation IDs.
- Track per-item receipts or progress ledgers for partial batches.
- Retry only unprocessed items when the API guarantees safety.
- Separate batch-level timeouts from per-item rejections.
- Never assume a batch acts as a serializable cross-partition transaction.

## 60. Java Async APIs and Overlapping Retries

With `CompletableFuture` or reactive streams, a response or failure can arrive **after** the caller has moved on.

Example:

```text
Attempt A sent.
Client deadline expires.
Attempt B triggered by another layer.
Attempt A later commits.
Attempt B also commits.
```

You must pair **the same operationId with atomic deduplication**. Additionally:

- Avoid overlapping retries unless specifically warranted.
- Distinguish hedged read requests from write operations.
- Never issue speculative writes across nodes unless protocol semantics guarantee safety.
- Cancelling a future alone does not fence the server-side request.
- Trace every attempt under a shared business operation ID.
- Fence worker leases so a stale worker cannot overwrite a newer lease holder.

A clean async pattern combines **a completion stage for the immediate call** with **durable operation state** for longer-lived reconciliation.

## 61. A Test Proving Non-Idempotency

Initial data:

```text
counter=10
operationId=op-1
```

Scenario:

```text
1. Server executes INCR counter.
2. Server commits.
3. Fault proxy drops response.
4. Java receives timeout.
5. Java retries command.
```

**If `counter=12`**, the retry policy produced a duplicate effect.

**If `counter=11` with a valid operation receipt**, the system applied the operation once within test scope.

Never merely mock a method to throw an exception *before* mutation executes—such tests **fail to simulate post-commit failures**.

## 62. A Test for CAS Timeout

```text
Initial order version=7, PENDING.

Attempt A:
    CAS version 7 -> PAID version 8.
    Commit ACK lost.

Attempt B:
    Retry same CAS version 7.
    Returns applied=false.
```

Test questions:

- Is there an operationId/receipt proving A committed?
- If another writer C can also bump version, how do you distinguish C from A?
- Does the system return `APPLIED` for A based on real evidence?
- Were payment side effects duplicated?
- Is a version conflict mistaken for “A never ran”?

A strong test asserts **operation identity** and business workflow state, not merely `version==8`.

## 63. Fault Injection: Minimum Test Suite

| Code | Injected Fault | What Must Be Verified |
| --- | --- | --- |
| F01 | Pool acquire timeout before dispatch | Do not misclassify guaranteed un-sent calls as commit unknown |
| F02 | Connect refused | Retry/failover follows authority policy |
| F03 | Response dropped after write commit | No duplicate effect |
| F04 | Database write rejected, response dropped | Unknown reconciles instead of false success |
| F05 | Sustained throttling | Bounded attempts, backoff + jitter |
| F06 | Version mismatch | Re-read/revalidate; no blind retry |
| F07 | Increment timeout | Idempotency marker or documented tolerance per contract |
| F08 | Insert response lost | No new ID generated |
| F09 | Delete/recreate followed by delete retry | Newer generation is not deleted |
| F10 | Transaction commit timeout | Driver commit recovery protocol works |
| F11 | Leader failover immediately after dispatch | No stale-owner writes; traceable outcome |
| F12 | Partial network partition | Consistency is never silently downgraded |
| F13 | Driver retries + app retries | Total attempts stay within budget |
| F14 | Worker crashes after side effect before queue ACK | Redelivery is idempotent |
| F15 | Provider charge succeeds, response lost | Same intent ID and status lookup |
| F16 | Status lookup hits stale eventual replica | Does not conclude absent falsely |
| F17 | Marker TTL expires before queue replay | Duplicate risk detected/handled |
| F18 | Two concurrent attempts share operationId | Atomic dedup produces one business effect |
| F19 | Same operationId, mismatched payload | Fingerprint reuse conflict raised |
| F20 | Client deadline/cancel after dispatch | Does not assume server rolled back |
| F21 | Partial batch success | Per-item retry/reconciliation |
| F22 | Redis failover after Lua script | Matches durability/receipt contract |
| F23 | CQL timeout at specific consistency level | Does not assert non-application |
| F24 | GSI/search lag | Authoritative lookup still returns truth |

Run tests in staging, CI, or an approved fault harness—never intentionally disrupt live customer transactions.

## 64. Acceptance Criteria Table

| Code | Criterion | Evidence |
| --- | --- | --- |
| AC-01 | Every command has an explicit idempotency assessment | Command semantics inventory |
| AC-02 | Validation/auth rejections are never retried | Negative tests |
| AC-03 | CAS conflicts are not blindly retried | Concurrent update test |
| AC-04 | Post-commit timeouts cause zero duplicate effects | Response-drop test |
| AC-05 | Same operationId / different payload is blocked | Fingerprint conflict test |
| AC-06 | OperationId persists across retries and restarts | Integration test |
| AC-07 | Ledger/marker commits atomically with effects | Crash boundary test |
| AC-08 | Unknown commits have reconciliation | Status lookup/recovery test |
| AC-09 | Missing data on eventual reads does not emit REJECTED | Stale replica test |
| AC-10 | SDK retries are counted inside total attempt budget | Instrumentation test |
| AC-11 | Max attempts and overall deadline enforced | Retry exhaustion test |
| AC-12 | Retries use jitter and bounded concurrency | Load test |
| AC-13 | Throttling never triggers a retry storm | Fault/load test |
| AC-14 | Leader changes produce no stale-authority writes | Failover/fencing test |
| AC-15 | Read retries honor consistency contracts | Read-after-write test |
| AC-16 | Delete retries never erase recreated generations | Delete/recreate test |
| AC-17 | Partial batch outcomes are handled individually | Partial batch test |
| AC-18 | Provider timeouts cause zero duplicate payments | Provider sandbox receipt audit |
| AC-19 | Worker redeliveries never duplicate events/side effects | Queue crash test |
| AC-20 | Idempotency retention covers the replay window | Delayed replay test |
| AC-21 | Metrics separate connect/read/pool/commit-unknown errors | Observability drill |
| AC-22 | UNKNOWN errors are never displayed as certain FAILED | API/UI contract test |
| AC-23 | Operation lookups never leak cross-tenant data | Authorization test |
| AC-24 | Timeout configuration docs match deployed driver versions | Configuration review |
| AC-25 | Runbooks exist for unknown/reconcile backlogs | Incident drill |

Set concrete latency thresholds and retention windows according to your SLOs, workload, and product durability guarantees.

## 65. Exercise 1: Classify Idempotency

Given the following commands:

```text
A. GET user by ID
B. SET user.name = "An"
C. INCR loginCount by 1
D. INSERT order with server-generated ID on every attempt
E. INSERT order with stable orderId and unique key
F. DELETE user by ID without generation guard
G. CAS status from PENDING to PAID when version=7
H. SADD "friend:100:group", memberId=42
I. APPEND audit record with new timestamp
J. Capture payment with stable provider idempotency key
```

Classify each by answering:

1. Is the final state idempotent?
2. Are there concurrency hazards?
3. Can a post-commit timeout produce an unknown outcome?
4. What condition, operationId, or ledger is required?
5. Are automatic driver retries sufficient?

**Hints:** A is read-only; B risks stale overwrites; C, D, I are non-idempotent; E requires unique identity and readback; F needs a generation guard; G needs an operation receipt if commit times out; H has conditional set-membership behavior; J needs provider idempotency and reconciliation.

## 66. Exercise 2: Fix a Dangerous Retry Loop

Code:

```java
void increaseStock(String sku) throws Exception {
    for (int i = 0; i < 10; i++) {
        try {
            db.increment(sku, 1);
            return;
        } catch (Exception e) {
            Thread.sleep(50);
        }
    }
}
```

Redesign it to satisfy:

- `operationId` generated upfront and preserved across retries.
- Atomic deduplication and increment.
- Separate handling for validation, throttling, and timeouts.
- Ledger lookup after post-dispatch timeouts.
- Exponential backoff + jitter with overall deadline and maxAttempts.
- Stop retrying upon cancellation.
- Metrics for `attemptsPerOperation` and `unknownOutcome`.
- Do not re-run the entire business workflow if the SDK already retries at protocol level.

**Hint:** replace `increment` with `applyIncrementOnce(operationId, sku, delta)` returning a receipt with explicit repository semantics.

## 67. Exercise 3: Layered Timeouts

A Java API defines:

```text
HTTP deadline:             1000 ms
Driver connect timeout:    2000 ms
Driver request timeout:    1500 ms
Application retry:         3 attempts
Base backoff:              100 ms
```

Analyze:

- Can a request exceed the HTTP deadline?
- Can the backend commit after HTTP returns 504?
- What is the risk if the client retries with a new operationId?
- How should overall budgets and per-attempt timeouts be structured?
- When the client stops waiting, should reconciliation still proceed?

Strong answers distinguish **response deadlines** from **the lifecycle of dispatched commands**.

## 68. Exercise 4: Cassandra Idempotence Metadata

Two CQL statements:

```sql
SELECT * FROM orders_by_id
WHERE tenant_id = ? AND order_id = ?;
```

and:

```sql
UPDATE inventory_counter
SET value = value + 1
WHERE tenant_id = ? AND sku = ?;
```

Tasks:

1. Which statement can be declared semantically idempotent?
2. Why is the second statement unsafe by default?
3. Even with an LWT or transaction wrapper, is an operationId still needed?
4. When using TTLs or timestamps, how can retries alter the outcome?
5. Why is `.setIdempotent(true)` not an automatic data-integrity safeguard?

Also examine your CQL driver version and column types: counter columns carry dedicated rules.

## 69. Exercise 5: MongoDB Transaction Callback

Suppose:

```text
withTransaction callback:
    update order to PAID
    call paymentProvider.capture
    insert outbox
```

Tasks:

- Pinpoint where external side effects can duplicate.
- Propose a source + outbox structure.
- Explain how to handle `UnknownTransactionCommitResult`.
- Define `paymentIntentId` and `operationId`.
- Design a response-drop test right after provider capture.
- Identify where execution must pause to reconcile rather than issue a new command.

## 70. Exercise 6: Redis and Marker TTL

Design:

```text
INCRBY counter 1
SET dedup:op42 1 EX 600
```

Explain:

- Why two separate commands are not atomic.
- What happens on a crash between the two commands.
- Which parts a Lua script solves.
- What risks arise if the marker expires after 10 minutes yet replay arrives a day later.
- Which hash-slot requirement applies in Redis Cluster.
- Why Lua execution atomicity alone does not guarantee durability across failover.

## 71. Runbook When Timeouts and Retries Spike in a Java Service

### Phase A — Protect Data Integrity

1. Identify operations with non-idempotent side effects.
2. Preserve operation IDs, receipts, and idempotency markers.
3. Never treat HTTP timeouts as proof that payment or stock writes failed.
4. Disable or tightly cap unsafe outer retries.
5. Never weaken consistency levels or authentication.
6. Never rotate provider payment intent IDs for the same business intent.

### Phase B — Isolate the Failure

7. Separate connect, read, server-selection, and pool timeouts.
8. Inspect how many attempts the driver issued internally.
9. Check per-node/partition hotspots, throttling, queues, and compaction.
10. Inspect leader elections, replica lag, and network partitions.
11. Break metrics down by operation type and tenant tier.
12. Compare HTTP deadlines against configured driver timeouts.

### Phase C — Contain Retry Storms

13. Enforce bounded attempts + jitter + retry budgets.
14. Lower in-flight concurrency via backpressure.
15. Prioritize read-only/idempotent requests per policy.
16. Fail fast when authorities/quorums are unavailable.
17. Offload unknown-write reconciliation outside synchronous HTTP requests.
18. Monitor retry attempts per logical operation.

### Phase D — Reconcile

19. Query authoritative operation ledgers and provider statuses.
20. Verify matching ID and semantic fingerprint.
21. Never treat absence in eventual indexes as proof.
22. Record `APPLIED/REJECTED/PENDING/UNKNOWN` strictly from evidence.
23. Route conflicting cases to manual review, audit, and compensation where required.
24. Verify zero duplicate charges, reservations, or counters.

### Phase E — Post-Incident Verification

25. Replay post-commit ACK drops in staging.
26. Audit driver versions and default retry policies.
27. Add tests covering each operation category.
28. Track p95/p99 latency, time-to-terminal state, and unknown backlogs.
29. Tune timeouts and deadlines to workloads instead of fixing every error by raising timeouts.
30. Document retry policies in source code and runbooks.

## 72. Implementation Checklist for a Java NoSQL Repository

```text
[ ] Every command has a clear semantic classification.
[ ] Stable operationId is created before first dispatch.
[ ] Same ID / different payload reuse is detected and blocked.
[ ] Driver retry behavior has been verified for the exact version.
[ ] No blind outer retries on non-idempotent writes.
[ ] Connect, pool, read, command, and transaction timeouts are separated.
[ ] Overall deadline and exponential backoff with jitter exist.
[ ] Retry budget and bounded concurrency are enforced.
[ ] Condition failures are not misclassified as network errors.
[ ] CAS conflicts trigger re-read and revalidation.
[ ] Post-commit timeouts surface as UNKNOWN when uncertain.
[ ] Authoritative operation status query is implemented.
[ ] Dedup receipts and business effects have atomic or recovery guarantees.
[ ] Marker retention exceeds the full replay window.
[ ] DELETE is never retried blindly across delete/recreate generations.
[ ] INCREMENT/APPEND are never retried without deduplication.
[ ] Multi-item batches use per-item tracking or transaction contracts.
[ ] Transaction callbacks avoid non-idempotent external side effects.
[ ] Payment/provider calls use provider idempotency and reconciliation.
[ ] Failover never silently weakens consistency or writes to stale authorities.
[ ] Metrics track retries, unknown outcomes, pool usage, and p99.
[ ] Fault tests drop post-commit responses rather than only throwing pre-write mocks.
[ ] UI distinguishes certain FAILED states from UNKNOWN/PENDING.
```

## Conclusion

When Java integrates with NoSQL, configuring **timeouts and retries** cannot be separated from **per-command idempotency**. A read-only `GET`, a constant `SET`, a conditional update, an `$inc`/counter, an insert with a stable ID, a generation-guarded delete, and a transaction invoking a payment provider **do not share the same replay safety**. Adding `try/catch`, bumping `maxAttempts`, or turning on driver retries will not automatically safeguard business effects.

The reliable engineering approach is to **classify semantics per command**, identify the commit/ACK boundary, separate deterministic rejections from **unknown outcomes**, keep a stable `operationId`, and bind **deduplication receipts with business effects inside an atomic authority or sound recovery protocol**. Where retries are permitted, enforce **overall deadlines, capped exponential backoff, jitter, retry budgets, and bounded concurrency**, while accounting for SDK-level retries. When a write times out after dispatch without proof, **reconcile against the authoritative source** instead of issuing a new side-effecting command.

Finally, test the exact failure windows that matter: **lost responses after commit, overlapping retries, failover, throttling, stale status lookups, worker crashes, and markers expiring before replay**. Resilient Java database integration is not code that “keeps retrying forever”, but a system that **continues progressing safely without corrupting data or duplicating business intent**.
