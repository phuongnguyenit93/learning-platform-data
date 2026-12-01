# Bounded Retries, Backoff, and Avoiding Amplified Contention

In a NoSQL system with heavy concurrent writes, **retrying** is a necessary mechanism that can also make incidents dramatically worse. An update failing because the version changed, a transaction hitting a conflict, a throttled partition, or a disconnected request can all trigger a "retry." If every client immediately retries in lockstep, they read the same version together, contend on the same record, fail again, and repeat at even higher load than before.

For example, 100 workers all read a document at `version = 20`. Only one worker wins the **compare-and-set (CAS)**; the remaining 99 receive a conflict. If all 99 retry immediately, they may all read `version = 21`, only one wins again, and 98 keep retrying. A mechanism built to protect data turns into a **retry storm**, driving up CPU, I/O, latency, and overload risk.

This lesson belongs to **NoSQL Database → Concurrent Updates** and focuses on three decisions:

1. **Should you retry?** Distinguish conflicts requiring recomputation, transient faults, permanent business errors, and unknown write outcomes.
2. **How many times and for how long?** Set attempt caps, deadlines, retry budgets, and cost limits.
3. **When and how to retry without amplifying contention?** Apply exponential backoff, jitter, backpressure, retry dispersion, and hot-key redesign.

All numeric examples in this lesson are **illustrative hypotheticals**, not mandatory configurations or performance guarantees for MongoDB, DynamoDB, Cassandra, ScyllaDB, Redis, or any specific cloud service.

## 1. Why Do Retries Matter for Concurrent Updates?

Consider an order:

```json
{
  "tenantId": "T1",
  "orderId": "O-100",
  "status": "PENDING",
  "availableUnits": 12,
  "version": 7
}
```

Two threads want to reserve stock:

```text
Thread A                             Thread B
---------------------------------   ---------------------------------
READ order version 7                READ order version 7
Compute remaining = 11              Compute remaining = 10
CAS WHERE version = 7               CAS WHERE version = 7
Write succeeds -> version 8         Write fails because version is now 8
```

If B **overwrites unconditionally**, data loses A's change. If B **merely bumps `expectedVersion` from 7 to 8 while keeping the payload computed from version 7**, B still writes a wrong result. The right approach when business logic permits retrying is:

```text
B receives VERSION_CONFLICT.
B re-reads order version 8.
B recomputes the reservation against the new quantity.
B verifies quantity is still sufficient.
B attempts CAS expectedVersion = 8.
```

When the request is no longer valid (e.g., insufficient stock, order cancelled), B must **stop with a business error**, never retrying to force success.

**Retries must never bypass data-protection conditions.** Retrying is an opportunity to re-evaluate an action against fresh state or recover from a justified transient fault—not a license to overwrite.

## 2. Classify Four Outcome Groups Before Retrying

Not every non-success error code deserves a retry.

| Outcome Group | Examples | Typically Appropriate Decision |
|---|---|---|
| **State-change conflict** | OCC version mismatch, Redis WATCH abort, CAS not applied | Re-read, recompute, and retry boundedly **if** still valid |
| **Transient infrastructure fault** | Throttling, temporary unavailability, leader election, some pre-commit timeouts | May retry idempotently with backoff/jitter and deadline |
| **Business / permanent error** | Insufficient stock, unauthorized, bad schema, deleted entity, disallowed state | Do not auto-retry; return error or adjust input |
| **Unknown write outcome** | Server committed but response dropped; timeout after sending request | Never assume failure; check `operationId`/readback before deciding |

A condition expression can contain multiple checks:

```text
version = 7
AND status = PENDING
AND stock >= 2
```

If the database returns **condition failed**, the cause may be stale `version`, changed `status`, or insufficient `stock`. Never label every condition failure a **transient conflict** and loop endlessly.

### Classification Principles

- First determine **whether the operation already committed**.
- Identify **which condition failed** if the database exposes that safely.
- Separate **resolvable on fresh state** from **impossible without changing business inputs**.
- Retry only when **replay safety**, budgets, deadlines, and recomputation are defined.

## 3. Retrying a Read Differs from Retrying a Write

Reading an item with `GET` usually mutates no source data, making retries simpler despite adding load. A write, however, can produce irreversible effects.

Examples:

```text
GET document:
    timeout -> retry generally acceptable if deadline remains.

SET shippingAddress = "A":
    retryable if proper idempotency and conditions exist.

INCREMENT counter by 1:
    timeout -> blind retry can increment twice.

Charge payment:
    timeout -> never blindly call again unconditionally;
               must query transaction/idempotency status.
```

**Idempotency** means repeating the same operation creates no business effect beyond once per contract. Assigning a fixed value may be idempotent in final field value, yet if each call also emits emails, bumps versions, or writes outbox records, the whole workflow is not automatically idempotent.

In particular, **"retryable writes" in driver documentation** does not mean every application workflow is safe to rerun from the start. Drivers provide scoped guarantees for specific commands; external business effects remain the application's responsibility.

## 4. Retries Must Always Be Bounded

A retry policy should state at minimum:

```yaml
retryPolicy:
  maxAttempts: 4
  deadlineMs: 1500
  baseDelayMs: 40
  maxDelayMs: 400
  jitter: full
  retryableReasons:
    - TRANSIENT_CONTENTION
    - THROTTLED
  businessConflict:
    requireReRead: true
    requireRevalidation: true
  unknownOutcome:
    action: CHECK_IDEMPOTENCY_STATUS
```

This is an **illustrative policy template**, not a one-size-fits-all configuration.

### Distinguishing "Attempts" and "Retries"

With `maxAttempts = 4`:

```text
Attempt 1: initial attempt
Attempt 2: 1st retry
Attempt 3: 2nd retry
Attempt 4: 3rd retry

Total: 4 attempts = 1 initial attempt + 3 retries.
```

Some SDKs specify "max retries" instead of "max attempts"; double-check so you do not inadvertently inflate load. Reject `maxAttempts <= 0` during config validation.

### Time Limits

Four attempts are not always affordable. If an API has a 500 ms deadline and attempt 1 took 480 ms, three more attempts will likely only burn resources and fail late.

Rule:

```text
Do not start a new attempt if insufficient time remains
for that attempt or for outcome verification.
```

Each attempt may need its own timeout shorter than the **overall deadline**. Once the deadline expires, stop and propagate cancellation if the protocol supports it.

## 5. Why Do Immediate Retries Usually Amplify Contention?

A conflict loop unfolds like this:

```mermaid
flowchart TD
    A[Many requests read same version] --> B[Concurrent CAS on a hot key]
    B --> C[Only one request wins]
    C --> D[Many requests receive conflict]
    D --> E{Retry immediately?}
    E -->|Yes| F[All re-read the new version at once]
    F --> B
    E -->|No| G[Disperse retry times]
    G --> H[Re-read / recompute / check deadline]
    H --> I[Fewer collisions in next wave]
```

**Immediate retries** may be fine for rare isolated conflicts, but under high load clients synchronize in waves. There is no breathing room for the winning request to finish, caches/replicas to catch up, or other workers to clear the contention zone.

Consequences:

- More failed **conditional writes**.
- Higher **read amplification** as every retry re-reads the same entity.
- Extra WAL/transaction coordinator overhead from storage-touching retries.
- Longer queues and higher p95/p99 latency.
- Increased throttling, timeouts, and deadline misses.
- One hot key degrades unrelated tenants sharing infrastructure.

A failed retry does not merely pay its own cost; it consumes shared resources, slowing down other requests and causing **even more retries**.

## 6. What Is Backoff?

**Backoff** is the waiting interval before retrying. Without backoff, clients retry immediately, creating dense collision loops.

Common policies:

| Policy | Conceptual Formula | Characteristics |
|---|---|---|
| **Immediate** | 0 ms | Fast on ultra-rare conflicts; dangerous in waves |
| **Fixed delay** | `d` | Simple, yet clients easily stay synchronized |
| **Linear backoff** | `d × attemptIndex` | Grows slowly; can still collide under heavy load |
| **Exponential backoff** | `min(cap, base × 2^n)` | Drops retry frequency rapidly across failures |
| **Exponential + jitter** | Random value in range up to/around delay | Desynchronizes retries across clients |
| **Server-directed** | Uses `Retry-After` or equivalent hints | Honors load signals when provided |

`n` is typically the **0-based retry index**, not total attempts. With `base = 100 ms`, `cap = 1600 ms`:

```text
Retry 1, n=0: 100 ms before jitter
Retry 2, n=1: 200 ms
Retry 3, n=2: 400 ms
Retry 4, n=3: 800 ms
Retry 5, n=4: 1600 ms
Retry 6, n=5: 1600 ms (capped)
```

These numbers are **ceilings/baselines for delay calculation**, not necessarily actual sleep times once jitter applies.

## 7. Capped Exponential Backoff

Formula:

\[
B_n = \min(B_{\max}, B_0 \cdot 2^n)
\]

Where:

- \(B_0\): base delay.
- \(n\): retry index starting at 0.
- \(B_{\max}\): delay cap.
- \(B_n\): pre-jitter delay ceiling for that retry.

Example:

\[
B_0 = 50\text{ ms},\quad B_{\max} = 800\text{ ms}
\]

gives the cap sequence:

```text
50, 100, 200, 400, 800, 800, ...
```

**You still need `maxAttempts` and deadlines.** Capping delay alone without bounding attempts creates clients that retry forever, consuming unbounded resources.

### Avoid Overflow When Computing Delays

Never compute `base * 2^n` with unbounded `int`/`long` shifts/multiplies for large `n`. Instead:

- Bound `n` by a sensible `maxAttempts`.
- Saturate at `cap` before multiplying further.
- Use saturating arithmetic.
- Never allow overflow to produce negative delays.

A misconfigured delay of billions of seconds can hang workers; validate configuration with strict **upper bounds**.

## 8. Jitter: Breaking Lockstep Retry Waves

**Jitter** adds randomness to the wait interval. If 1,000 clients all fail at T0 and each sleeps exactly 100 ms, all 1,000 slam the server together at T0+100 ms. Jitter spreads attempts out.

### Full Jitter

Given backoff ceiling \(B_n\):

\[
D_n \sim U(0,B_n)
\]

Each retry picks a random delay uniformly between 0 and \(B_n\).

Example with ceiling 400 ms:

```text
Client A:  34 ms
Client B: 287 ms
Client C: 141 ms
Client D: 361 ms
Client E:  92 ms
```

These numbers are illustrative, not fixed outputs.

### Equal Jitter

A variant:

\[
D_n = \frac{B_n}{2} + U(0,\frac{B_n}{2})
\]

With ceiling 400 ms, delays fall in 200–400 ms. This avoids near-zero sleeps, producing different load curves than full jitter.

### Decorrelated Jitter

Another variant computes the next delay from the previous one:

\[
D_{n+1} =
\min(B_{\max}, U(B_0, 3D_n))
\]

This requires handling small `D_n`, overflow, and initialization. It is not automatically optimal for every workload; measure fairness, latency, and stability.

**Do not overcomplicate upfront.** Full jitter with an exponential cap, low retry count, and clear deadline is usually an easy-to-implement, easy-to-test baseline.

## 9. Load Distribution Example: Same Attempt Count, Different Timing

Suppose 200 clients all hit throttling:

```text
No backoff:
    200 attempts at T0.
    200 retries almost immediately after.
    Next 200 retries also fire together.

Fixed 100 ms delay:
    200 attempts at T0.
    200 retries at T0 + 100 ms.
    200 retries at T0 + 200 ms.

Backoff + full jitter:
    200 attempts at T0.
    Retries spread across [0,100] ms.
    Later waves spread across wider intervals.
```

Total attempts **do not drop automatically** from jitter alone if all keep failing. The key win is **lowering peak concurrency**, giving winners room to complete and resources time to recover. Retry budgets and `maxAttempts` are what cap total work.

### Distinguish Throughput from Arrival Rate

A queue processing 100 writes/s cannot magically speed up when clients send 1,000 retries/s. If retries keep arriving seconds later, backlogs keep growing. When capacity is insufficient, beyond backoff you need **admission control, rate limiting, queuing, and load shedding**.

## 10. Retry Budgets: Capping Retry-Induced Load

`maxAttempts` stops one request from retrying forever, yet is insufficient system-wide. Suppose 10,000 new requests/s, each allowed 3 retries:

```text
Original requests:      10,000 / s
Potential retries:      30,000 / s
Potential total:        40,000 attempts / s
```

If infrastructure handles only 12,000 attempts/s, that policy amplifies overload several-fold.

A **retry budget** caps retries at client, service, or cluster level—for example limiting retries to a maximum fraction of recent new requests, or issuing retry **tokens** over time.

Conceptual model:

```text
New request:
    passes through normal admission control.

Retry:
    must have remaining deadline;
    must be retryable;
    must have attempt budget;
    must acquire a client/service-wide retry token;
    then sleep with jitter and resend.
```

Avoid designs where retries starve new incoming requests. Giving **retries lower priority than fresh work** is often worth considering under load.

### Token Bucket for Retries

```text
retryTokens:
    capacity = 100 tokens
    refill = 10 tokens per second

Each retry:
    consumes 1 token;
    if empty: stop retrying or return explicit overload.
```

Numbers are illustrative. Tune to QPS, tenants, and capacity; a single global bucket lets one noisy tenant drain retry tokens for small tenants, so **per-tenant budgets/fairness** are often needed.

## 11. Multi-Layer Retries Multiply Attempts Exponentially

A very common architectural mistake:

```text
HTTP client retries up to 3 attempts.
    |
Service A retries up to 3 attempts.
    |
Repository layer retries up to 3 attempts.
    |
Database driver also has its own retry policy.
```

With 3 attempts per layer nested together, **one incoming request** can trigger up to:

\[
3 \times 3 \times 3 = 27
\]

calls at the deepest layer **across just three layers**, before even counting driver retries. Exact counts vary with error paths and SDK behavior, yet **retry amplification** is a real hazard.

### Assigning Responsibility

- **One layer should own the primary retry policy** for an operation.
- Count automatic driver/SDK retries inside the **total attempt budget**.
- Propagate deadlines downward.
- Have repositories return classified errors rather than retrying secretly.
- HTTP gateways should not retry unsafe write POSTs on 502 without idempotency.
- Instrument tracing to record attempt counts per layer to spot amplification loops.

Published contract example:

```text
API request budget: 1500 ms.
Business service: max 3 conditional attempts.
Database SDK: known internal retries for documented transient errors.
HTTP gateway: no retries on this write endpoint.
```

You need not disable all SDK retries; what matters is **knowing the combined multiplier and avoiding duplicate loops**.

## 12. Overall Deadlines vs. Per-Attempt Timeouts

An attempt **timeout** and an operation **deadline** are two different things.

Example:

```text
Client request deadline:        1200 ms
Attempt 1 timeout:               250 ms
Backoff 1:                        80 ms
Attempt 2 timeout:               250 ms
Backoff 2:                       160 ms
Attempt 3 timeout:               250 ms
Planned worst-case total:        990 ms
```

Reserve margin for serialization, networking, and returning the response. Track deadlines by **elapsed time** rather than summing static budgets blindly and overrunning.

### Monotonic Clocks

Within a single process, use a **monotonic clock** such as `System.nanoTime()` (Java) to measure durations. Wall clocks like `currentTimeMillis()` can jump during NTP syncs and should not govern elapsed budgets.

Logic sketch:

```text
deadlineNanos = monotonicNow() + operationBudget

Before each attempt:
    remaining = deadlineNanos - monotonicNow()
    if remaining is insufficient: stop.

Before sleep:
    delay = min(backoffWithJitter, remainingBudget)
    if cancelled: stop.

After attempt:
    check outcome and remaining time.
```

Propagate remaining deadlines across service calls. Never let downstream services reset a full fresh deadline when the caller is nearly out of time.

## 13. Respect Cancellation and Thread Interruption

A disconnected client, cancelled user action, or shutting-down node makes a request obsolete. Continuing retries wastes capacity.

In synchronous Java code:

```java
if (Thread.currentThread().isInterrupted()) {
    throw new InterruptedException("Operation cancelled");
}
```

When using `Thread.sleep`, propagate `InterruptedException` or **restore the interrupt flag** per contract—never swallow it and keep retrying.

In reactive/async pipelines, never block event loops with `Thread.sleep`; use non-blocking timers/schedulers and cancel pending retries when the subscriber/request cancels.

**Client-side cancellation does not prove the server never committed.** If the operation already reached the database, handle outcome classification and idempotency if the client comes back.

## 14. Optimistic Locking Retries Must Re-Read and Recompute

A version conflict is usually not a transient timeout. It signals that **source state changed**.

Workflow:

```mermaid
flowchart TD
    A[Read current version and data] --> B[Compute command on current state]
    B --> C[Conditional write on expectedVersion]
    C -->|Applied| D[Return success / new version]
    C -->|Conflict| E{Retry budget and deadline left?}
    E -->|No| F[Return VERSION_CONFLICT]
    E -->|Yes| G[Backoff + jitter]
    G --> H[Re-read fresh state]
    H --> I{Business rules still valid?}
    I -->|No| J[Business rejection]
    I -->|Yes| B
```

**Never** merely swap `expectedVersion = latestVersion` while keeping a full object computed from stale state. That bypasses OCC protection and causes lost updates.

### Stock Check Example

```text
Business input:
    reserve(orderId=R1, quantity=3)

First attempt:
    available=5, version=10
    wants available=2
    conflicts due to another writer.

Re-read:
    available=2, version=11

Business validation:
    2 < 3 -> insufficient stock.
    Stop and return OUT_OF_STOCK.
```

If a "retry" blindly wrote `available=2` from the old computation, it would erase the other writer's deduction. Fresh state must be re-validated.

## 15. Java Code: Bounded OCC Retry with Full Jitter

Below is a **service-layer orchestration pattern**. Domain interfaces (`OrderRepository`, `OrderSnapshot`, `Change`, `Result`, `WriteOutcome`) must be implemented for your business logic and database. The key ideas are **each attempt re-reads state**, **bounded attempts and time**, **recomputing changes**, and **never retrying unknown outcomes**.

```java
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class BoundedOrderRetry {
    private static final int MAX_ATTEMPTS = 4;
    private static final long BUDGET_NANOS =
            TimeUnit.MILLISECONDS.toNanos(1500);
    private static final long BASE_DELAY_MS = 40;
    private static final long MAX_DELAY_MS = 400;

    public Result apply(
            OrderRepository repo,
            String tenantId,
            String orderId,
            Command command) throws InterruptedException {

        long start = System.nanoTime();

        for (int attempt = 0; attempt < MAX_ATTEMPTS; attempt++) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Cancelled");
            }

            long remaining =
                    BUDGET_NANOS - (System.nanoTime() - start);

            if (remaining <= 0) {
                return Result.deadlineExceeded();
            }

            OrderSnapshot latest = repo.read(tenantId, orderId);

            if (latest == null) {
                return Result.notFound();
            }

            if (!command.isStillValid(latest)) {
                return Result.businessRejected();
            }

            Change change = command.recalculate(latest);

            WriteOutcome outcome = repo.compareAndUpdate(
                    tenantId,
                    orderId,
                    latest.version(),
                    change,
                    remaining);

            if (outcome.isApplied()) {
                return Result.applied(outcome.newVersion());
            }

            if (outcome.isUnknownCommitOutcome()) {
                return Result.needsIdempotencyCheck();
            }

            if (!outcome.isVersionConflict()) {
                return Result.otherFailure();
            }

            if (attempt == MAX_ATTEMPTS - 1) {
                break;
            }

            long ceilingMs = Math.min(
                    MAX_DELAY_MS,
                    BASE_DELAY_MS << attempt);

            long jitterMs =
                    ThreadLocalRandom.current()
                            .nextLong(ceilingMs + 1);

            long leftAfterWrite = BUDGET_NANOS
                    - (System.nanoTime() - start);

            long leftMs = TimeUnit.NANOSECONDS.toMillis(
                    Math.max(0, leftAfterWrite));

            if (leftMs == 0) {
                return Result.deadlineExceeded();
            }

            Thread.sleep(Math.min(jitterMs, leftMs));
        }

        return Result.versionConflict();
    }
}
```

**Limitations of this example:**

- Bit-shifting is safe here only because `MAX_ATTEMPTS` is small and fixed; dynamically configured code must guard against shift overflow.
- `read` and `compareAndUpdate` must actually **enforce timeouts/deadlines**, not accept and ignore `remaining`.
- `Thread.sleep` fits synchronous examples, not reactive event loops.
- Write outcomes must be classified accurately by the repository; a post-write timeout must not masquerade as a version conflict.
- `Command` must be a business intent that can **recompute on fresh state**, not a stale snapshot to overwrite.
- Under heavy hot-key contention where every attempt conflicts, four attempts cannot guarantee success.
- Shared retry budgets, tenant admission control, tracing, metrics, and `operationId` are left to production infrastructure.

## 16. Difference Between Version Conflicts and Storage Transaction Conflicts

Distinguish at least two kinds of "conflict."

**Application-level optimistic version conflict:** writer sends `expectedVersion=7` while the source is already at 8. Usually a **business signal**, not a network glitch. Retry only after re-reading, recomputing, and re-validating.

**Storage-engine transaction/write conflict:** concurrent transactions touch the same resource or abort due to isolation conflicts. Some engine errors are **transient** and transactions can rerun per driver protocol, still minding idempotency and side effects.

Example transaction:

```text
Begin transaction
Read A, B
Apply update A
Apply update B
Commit
```

If the transaction aborts, proper retry requires **re-executing the entire transaction body** on a fresh snapshot per product mechanics—never merely resending COMMIT or one isolated update.

**Never send emails or charge payments inside a transaction callback** that the driver may invoke multiple times. Use outboxes/idempotency to separate side effects from internal retries.

## 17. MongoDB: OCC Conflicts vs. Transaction Retries

Single-document conditional update example:

```javascript
const result = db.orders.updateOne(
  {
    tenantId: "T1",
    orderId: "O-100",
    version: NumberLong("7")
  },
  {
    $set: { status: "PAID" },
    $inc: { version: NumberLong("1") }
  }
);

if (result.matchedCount === 0) {
  // Could be version conflict, missing document, or tenant mismatch.
  // Never blindly replay the exact payload on the new version.
}
```

If `matchedCount=0`, classify by identity/authorization and fresh state. Apply a retry loop only if the operation can validly recompute.

### Transaction Retries Follow Their Own Protocol

In MongoDB, transaction APIs/drivers surface error labels such as:

- **TransientTransactionError:** indicates the transaction attempt can be retried per driver/API guidance.
- **UnknownTransactionCommitResult:** commit outcome is ambiguous; handle per commit protocol—**never assume uncommitted and replay all external side effects**.

Exact labels, retryable writes, and driver methods vary by version. **Never write a blanket retry catching all exceptions.** With auto-retrying transaction callbacks, remember callbacks can run multiple times; external side effects need idempotency.

### Query Plan Bugs Are Not Conflict Retries

If an update is slow because of a collection scan or poor index, adding retries does not fix the cause. Fix the access path and resource budget. Retrying an operation that consistently times out only loads storage harder.

## 18. DynamoDB: Condition Failures, Throttling, and SDK Retries

An UpdateItem might use:

```text
Key:
    PK = TENANT#T1
    SK = ORDER#O-100

ConditionExpression:
    version = :expected
    AND status = :pending

UpdateExpression:
    SET status = :paid,
        version = version + :one
```

Separate two branches:

- **ConditionalCheckFailedException** or equivalent condition failure: state no longer matches; usually **do not retry the exact command as-is**. Re-read and check business rules.
- **Throttling / transient service errors:** retryable via SDK backoff/jitter within the deadline.

Never treat every `TransactionCanceledException` or HTTP 4xx identically. A transaction can cancel due to conditions, conflicts, capacity, or other causes; inspect cancellation reasons and SDK contracts.

### Avoid Double-Layered Retries

When the AWS SDK already applies a retry strategy, avoid accidentally wrapping it in unbounded exponential loops in the service. When adding business-level OCC retries, calculate **how many SDK calls each business attempt can produce**.

### Hot Partitions Cannot Be Fixed by Backoff Alone

If heavy updates pour into one partition key, backoff flattens peaks yet physical limits and contention remain. Revisit key design, distribute load, or cap per-key concurrency. Never respond to conditional errors by scanning/re-reading the whole table.

## 19. Cassandra/ScyllaDB: LWT and Conditional Retries

A CQL update using a lightweight transaction:

```sql
UPDATE profiles_by_id
SET display_name = ?, version = ?
WHERE tenant_id = ?
  AND profile_id = ?
IF version = ?;
```

Receiving `[applied] = false` tells you the condition failed when LWT evaluated it. This is usually a **conflict or unmet business condition**, not a cue to resend the exact same statement blindly.

Sensible path:

```text
LWT not applied
    -> read latest state with appropriate consistency
    -> recompute change
    -> validate business predicate
    -> jittered backoff if budget remains
    -> LWT with new expectedVersion
```

**LWT carries consensus overhead** and higher latency than normal writes in many workloads. Ten requests contending on one row may perform poorly if all loop on LWT. Under sustained contention, consider:

- A single writer/service processing sequentially per key.
- Splitting aggregates if business rules permit.
- Partitioning/queuing by entity for ordering.
- Using other primitives or models instead of whole-row CAS for independent operations.

LWT timeouts produce **unknown outcomes**; verify state and idempotency before retrying business mutations. Never assume timeout proves LWT wasn't applied.

## 20. Redis: WATCH Aborts and Backoff Retries

Redis supports OCC via `WATCH`:

```text
WATCH inventory:SKU-A
available = GET inventory:SKU-A

if available < requested:
    UNWATCH
    return INSUFFICIENT

MULTI
DECRBY inventory:SKU-A requested
EXEC
```

If a watched key changed before `EXEC`, the transaction aborts. The client must:

1. Exit the watch/transaction state cleanly per API.
2. Sleep with backoff/jitter if budget remains.
3. Re-read state.
4. Recompute the operation.
5. `WATCH` and try a fresh round.

Never do:

```text
while true:
    WATCH key
    READ key
    MULTI ...
    EXEC
```

without timeouts or caps, especially on hot counters.

### Lua Scripts and Contention

A script performs version checks and updates in one atomic step:

```lua
local v = redis.call("HGET", KEYS[1], "version")
if v ~= ARGV[1] then
    return {0, "VERSION_CONFLICT"}
end
redis.call("HSET", KEYS[1], "name", ARGV[2])
local n = redis.call("HINCRBY", KEYS[1], "version", 1)
return {1, tostring(n)}
```

The script eliminates TOCTOU on that key within Redis's execution model, yet **does not cure hot-key write load**: clients can still spam the script, hit conflicts, and retry. Pair with rate limits, per-key concurrency limits, and proper retry policies. Also remember atomic script execution differs from post-crash persistence/replication durability.

## 21. HTTP 429, 503, and Retry-After

At the HTTP/API layer, servers signal overload with:

- **429 Too Many Requests:** rate or quota limit exceeded.
- **503 Service Unavailable:** service temporarily unavailable.
- **Retry-After:** hint for how long the client should wait before retrying per HTTP semantics.

Example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Content-Type: application/json

{
  "error": "RATE_LIMITED"
}
```

`Retry-After: 2` means **two seconds** in delta-seconds format; the header can also use an HTTP-date. Clients must parse safely and check against the **overall deadline**. With 300 ms left in the budget, do not sleep two seconds holding an expired HTTP request open.

**Do not apply `Retry-After` to version conflicts.** HTTP 409/412 means the precondition failed; waiting two seconds and resending the exact same stale `expectedVersion` will keep failing.

If using custom retry-hint headers, document them and avoid leaking sensitive tenant/system internals in responses.

## 22. Backpressure, Admission Control, and Load Shedding

Client backoff lowers retry rates, yet once the server saturates, server-side defenses are needed.

### Backpressure

**Backpressure** slows or pauses upstream ingestion when downstream falls behind.

```text
Incoming requests
    |
    v
Admission controller
    |
    +-- capacity available -> process
    |
    +-- over capacity -> bounded delay / reject
```

### Bounded Queues

Bounding queue items and wait time prevents running out of RAM when producers outpace consumers. Oversized queues trap near-deadline requests waiting only to time out and trigger needless retries.

Monitor:

- Queue depth.
- Queue age.
- Requests rejected due to full queues.
- Remaining deadlines of queued items.
- Rate of requests completing within deadline.
- Per-tenant fairness.

### Load Shedding

When past capacity, rejecting a fraction of requests early beats accepting everything and timing out globally. Return clear error codes and retry guidance—remembering **not every rejected write can be auto-retried by clients** without idempotency.

## 23. Circuit Breakers Are Not Retries

A **circuit breaker** temporarily stops calling a failing dependency to avoid piling on load and to fail fast.

Model:

```text
CLOSED:
    normal requests.

OPEN:
    fail fast or fallback;
    stop sending requests to dependency during cooldown.

HALF_OPEN:
    allow limited probe requests;
    close if healthy, reopen if still failing.
```

Circuit breakers do not make a **business-invalid** operation succeed. They belong to infrastructure/dependency outages, not OCC conflicts.

When multiple service instances run independent breakers, avoid all flipping to `HALF_OPEN` simultaneously and causing a **recovery thundering herd**. Jitter probe timings and bound probe concurrency.

## 24. Rate Limiting, Retry Budgets, and Concurrency Limits Differ

Three resource-protection mechanisms:

| Mechanism | What Does It Cap? | Example |
|---|---|---|
| **Rate limit** | Requests per unit time | 100 writes/s for tenant T1 |
| **Concurrency limit** | Operations executing simultaneously | Max 4 in-flight writes on one hot key |
| **Retry budget** | Extra load from retries | Retries <= 10% of fresh requests in a window |

A system receiving 100 req/s where each takes 5 seconds holds hundreds of concurrent requests. Rate limits alone do not control concurrency contention. Conversely, an overly tight concurrency limit throttles throughput when requests are tiny.

For hot keys, capping **per-key in-flight writes** or serializing updates cuts CAS conflicts dramatically. In multi-tenant systems, ensure one large tenant cannot hog all concurrency slots.

## 25. Per-Key Serialization: Replacing Retry Storms with Order

Consider:

```text
10,000 req/s all updating product P1's counter.
Each request:
    READ version
    CAS UPDATE
    Conflict -> retry
```

When thousands constantly contend on one key, backoff only shaves peaks without fixing the **single hotspot**.

Options:

1. **Atomic increment:** when additions commute and need no logic over stale snapshots.
2. **Per-entity/key queue:** partition messages by key with one consumer/owner updating sequentially.
3. **Actor/single-writer model:** one process or ownership protocol serializes mutations for the key.
4. **Sharded counters:** distribute increments when approximate reads and reconciliation are acceptable.
5. **Split aggregates:** separate independent state to shrink version scope.
6. **Batch/coalesce:** fold multiple compatible updates into fewer writes.

Never apply these blindly to payments, inventory, or strict invariants without analysis. Sharded counters work well for view stats, not for **exact non-negative inventory** when independent partitions add/subtract concurrently.

## 26. Thundering Herds When TTLs or Outages End

Thundering herds do not come solely from version conflicts.

Sources include:

- Thousands of cache entries expiring at the exact same TTL timestamp.
- A database failover completing and all clients reconnecting/retrying together.
- Circuit breakers flipping half-open in unison.
- Cron schedulers firing at `:00` for every tenant at once.
- A paused queue resuming and workers dumping the backlog simultaneously.
- A fresh deployment starting with cold caches spiking GET and write load.

Mitigations:

- **Jitter TTLs** when business rules permit.
- Stagger scheduled jobs by tenant/partition.
- Rate-limit and bound concurrency on resume.
- Exponential backoff on reconnects instead of reconnecting all at once.
- Request coalescing/singleflight for identical key reads.
- Controlled warm-up before shifting full traffic.
- Prioritize stable recovery over "retry as fast as possible."

**Jitter is not valid for every business TTL**. When data must expire strictly per policy, jitter only cache refresh/cleanup timing, never extending stale data visibility past policy limits.

## 27. Fairness and Starvation Among Writers

Randomized backoff cuts collisions, yet **does not guarantee fairness**. An unlucky request can lose repeatedly and hit its deadline while newer arrivals keep jumping ahead.

For critical workloads:

- Track **retry attempts** and latency percentiles.
- Cap in-flight requests per entity.
- Use per-key FIFO queues when ordering matters and queue latency is acceptable.
- Prioritize business traffic so background tasks cannot starve user transactions.
- Enforce **max age** on queued commands; drop expired commands.
- Prevent lower-priority queues from starving completely when using priorities.

A system with high average throughput where 1% of requests consistently starve fails SLOs. **p99, fairness, and correctness matter alongside average attempts.**

## 28. Retries, Transactions, and External Side Effects

Suppose a workflow:

```text
1. Read order.
2. Update status to PAID.
3. Charge payment.
4. Send email.
```

Retrying the whole function when step 2 conflicts can duplicate side effects if coded in the wrong order or if step 3 times out.

A safer structure:

```text
Command with unique operationId.
    |
    v
Transaction/conditional write:
    verify state, version, and idempotency;
    update order;
    write outbox event (if atomically supported).
    |
    v
Worker reads outbox:
    execute side effect with idempotency key;
    update delivery state.
```

An **outbox** does not give automatic exactly-once side effects; consumers and external services still need deduplication or idempotency. Yet it cleanly separates **data-update retries** from **external side-effect retries** and records durable proof of commit.

### Post-Commit Timeouts

If the database committed and the response dropped, client retries carrying the same `operationId` must retrieve the stored result or look up status rather than creating a new order/payment. A version conflict alone is insufficient to tell whether the prior request succeeded.

## 29. Restrict Retries on Non-Commutative Operations

Two updates carry very different semantics:

```text
A: SET shippingAddress = "A"
B: SET shippingAddress = "B"
```

These cannot merge automatically while keeping both users' intents. Auto-retrying after conflict turns into "whoever retries longest wins"—wrong UX.

Conversely:

```text
A: INCREMENT viewCount by 1
B: INCREMENT viewCount by 1
```

Increments combine cleanly when each operation applies once.

Classification table:

| Operation | Auto-retry after OCC conflict? | Conditions |
|---|---|---|
| Updating user address | Usually needs user review | Do not overwrite another's intent |
| Incrementing analytics counter | Prefer atomic primitive | Guard against duplicate increments on timeout |
| Reserving inventory | Retry with recomputation | Check available stock and idempotency |
| Transitioning PENDING→PAID | Verify fresh state | Never charge twice |
| Changing security roles | Avoid arbitrary auto-merge | Authorization and auditing |
| Adding item to set | Possible if set/idempotency clear | Avoid re-adding deleted items |
| Deleting data on request | Guard deletion intent | Prevent resurrection from replay |
| Updating summary tables | Possible via idempotent events | Checkpoints and duplicate handling |

Business semantics always decide **whether an operation is retryable**, not exception types alone.

## 30. Active-Active and Multi-Region Retries

A multi-primary system may accept writes concurrently in two Regions:

```text
Region A:
    reads version=10
    writes version=11A

Region B:
    reads version=10
    writes version=11B
```

If each Region checks CAS against its local replica, both writes can "succeed" before replication reconciles. **Retries and backoff do not create a global commit order.**

Evaluate:

- Is there a **single-writer authority** per entity?
- Are version tokens valid **cluster-wide** or only within one Region?
- How does the system resolve conflicts: last-writer-wins, vector clocks, CRDTs, or another protocol?
- Can a client switching Regions see versions go backward?
- On failover retries, are idempotency records available in the new Region?
- Is strong consistency required or eventual consistency with reconciliation?

When business rules demand strict invariants, pick an appropriate data model and authority. Never bump attempt counts to hide missing consistency guarantees.

## 31. Handling Stale Reads and Cache Lag

A client reads `version=20` from cache while the source is already at 21:

```text
Read cache:     version 20
Source current: version 21
CAS expected=20 -> conflict
```

OCC did its job: preventing overwriting newer data. Yet if every retry reads from the **same stale cache**, retries keep failing.

Therefore the retry path must:

- Re-read from the **source of truth** or a read path with sufficient freshness/consistency.
- Never keep polling the same stale cache.
- Invalidate/version caches cleanly post-commit.
- Return the new version to the client after a successful write.
- Monitor replica lag, cache hit ratios, and cache age.
- For read-your-writes, carry appropriate session/version tokens.

**Backoff cannot fix a cache returning stale data.** It only postpones when you read stale data again.

## 32. Retry Decision Matrix Across NoSQL Systems

| System | Outcome / Error | Retry exact request as-is? | Main Direction |
|---|---|---|---|
| **MongoDB** | `updateOne` `matchedCount=0` on version filter | No | Re-read, classify, recompute if valid |
| **MongoDB** | Driver-labeled transient transaction error | Yes per protocol | Safely rerun transaction body; avoid side effects |
| **MongoDB** | Unknown commit result | Never assume uncommitted | Check commit/operation status |
| **DynamoDB** | ConditionalCheckFailed | Not by default | Check version and business predicates |
| **DynamoDB** | Temporary throttling/capacity | Yes | SDK backoff/jitter and budget |
| **Cassandra/ScyllaDB** | LWT `[applied] = false` | Never repeat blindly | Re-read, recompute, bound retries |
| **Cassandra/ScyllaDB** | LWT timeout | Never assume failure | Verify state/`operationId` |
| **Redis** | WATCH/EXEC abort | Yes | Re-read, recompute, backoff |
| **Redis** | Script returns VERSION_CONFLICT | No blind retry | Inspect fresh state |
| **HTTP API** | 409 or 412 | Not by default | User/service resolves conflict |
| **HTTP API** | 429 with Retry-After | Yes if safe | Honor hint, deadline, budget |
| **HTTP API** | 503/timeout | Check safety first | Idempotency/unknown outcome before retrying |

Exact error codes, retry labels, and SDK behavior depend on versions. **Official documentation for your exact driver is authoritative** for identifying retryable exceptions, while business contracts must still be evaluated separately.

## 33. Observability and Metrics to Catch Retry Storms

Useful metrics:

```text
# Total requests and attempts
requests_started_total
attempts_total
retry_attempts_total
attempts_per_request_histogram
retry_budget_exhausted_total
retry_suppressed_total

# Conflicts and outcomes
version_conflicts_total
business_rejections_total
conditional_write_failures_total
unknown_commit_outcomes_total
idempotency_duplicates_total

# Timing
first_attempt_latency_ms
total_operation_latency_ms_p50_p95_p99
backoff_delay_ms_histogram
time_remaining_at_retry_ms
queue_wait_ms

# Dependency health
database_throttling_total
database_timeout_total
inflight_writes
per_key_hotspot_conflicts
queue_depth
rejected_due_to_overload_total

# Final results
operations_applied_total
operations_conflict_final_total
operations_deadline_total
side_effect_duplicates_detected_total
```

Group metrics by **operation, tenant bucket, key-hash bucket, and reason**—never put raw entity IDs or PII into time-series labels where they explode cardinality or leak data.

### Key Ratios

\[
\text{Retry ratio} =
\frac{\text{Retry attempts}}
{\text{Initial requests}}
\]

\[
\text{Conflict rate} =
\frac{\text{Attempts rejected due to conflict}}
{\text{Conditional-write attempts}}
\]

\[
\text{Amplification factor} =
\frac{\text{Total attempts sent to database}}
{\text{Initial requests}}
\]

Align numerators and denominators over the same operations and time windows. For in-flight requests spanning window boundaries, inspect tracing and histograms alongside short-window ratios.

## 34. Example: Computing Retry Amplification

A system receives 1,000 business requests per second.

**Case A – Uncontrolled retries:**

```text
1,000 initial attempts.
60% = 600 attempts conflict.
All 600 retry immediately.
50% of retries = 300 attempts conflict again.
300 retry once more.

Total attempts = 1,000 + 600 + 300 = 1,900.
```

In this example:

\[
\text{Amplification} = 1900/1000 = 1.9
\]

The database processes **1.9 attempts per original request** in this illustrative wave, before even counting SDK retries and re-reads.

**Case B – Bounded retries with jitter:**

```text
1,000 initial attempts.
600 conflict.
Policy allows at most 200 retry tokens in the window.
200 retries are dispersed with jitter.
Remaining 400 requests return conflict/retry-later or enter a queue per policy.
```

This reduces database pressure, meaning **some requests do not succeed immediately**. That is a deliberate trade-off to keep the system stable rather than letting every request retry until everything times out.

Never inflate retry budgets purely to report higher success rates if p99 latency and resource exhaustion worsen.

## 35. Business Example: Reserving Stock on a Hot Product

Table/item:

```json
{
  "tenantId": "T1",
  "sku": "SKU-42",
  "available": 5,
  "version": 100
}
```

Five concurrent orders each want two units:

```text
Order A -> reserve 2
Order B -> reserve 2
Order C -> reserve 2
Order D -> reserve 2
Order E -> reserve 2
```

Stock suffices for only **two orders** (four units total); the third and beyond must be rejected per business rules unless restocked.

### Unsafe Approach

```text
Every request reads available=5, version=100.
Every request computes available=3.
Every request retries by calling PUT available=3.
```

This can accept too many orders even though final `available` reads 3.

### Correct Approach with OCC

```text
Attempt:
    READ available, version.
    If available < requested: OUT_OF_STOCK.
    Else conditional update:
        WHERE version = expectedVersion
        AND available >= requested
        SET available = available - requested,
            version = version + 1.
```

If the database supports atomic conditional decrements, external read–write loops are unnecessary for simple invariants. You still need **`operationId`** to stop one order from deducting stock twice on timeout.

### After a Few Conflicts

```text
A wins: available = 3, version = 101.
B re-reads 3, reserves 2 -> available = 1, version = 102.
C, D, E re-read 1 -> OUT_OF_STOCK.
```

Out-of-stock orders must not keep retrying CAS just because version changed: **the business condition no longer holds**.

If the product is truly hot with heavy contention on one key, capping per-SKU in-flight writes, queuing reservations, or using a single authority outperforms every request doing OCC retries.

## 36. Testing Policies: Do Not Test Only When the Database Succeeds

An integration / fault-injection test suite should cover:

| Test | Setup | Expected Outcome |
|---|---|---|
| **T1 – No conflict** | Single request | One attempt, zero sleep |
| **T2 – One OCC conflict** | Another writer commits first | Re-reads state, recomputes, zero lost updates |
| **T3 – Business rule invalid** | Fresh state lacks stock | Stops, sends no more writes |
| **T4 – Retry cap** | All CAS attempts fail | Stops at `maxAttempts`, returns conflict |
| **T5 – Deadline** | First attempt nearly exhausts budget | Never starts an attempt past deadline |
| **T6 – Jitter** | Many workers fail together | Retry timestamps disperse, not fixed lockstep |
| **T7 – Timeout after commit** | Server commits, response drops | No double-apply; looks up idempotency |
| **T8 – SDK nested retry** | Driver has internal policy | Total attempts stay within expectations |
| **T9 – Cancellation** | Request cancelled during sleep | Exits promptly, stops retrying |
| **T10 – Throttling 429** | Server returns Retry-After | Honors hint within deadline |
| **T11 – Hot key** | Thousands of writers on one key | Concurrency limits and overload behavior hold |
| **T12 – Cache stale** | Retry reads stale replica | Switches to fresh source or stops safely |
| **T13 – Multi-region failover** | Writing across another Region | Never assumes local scalar version is global |
| **T14 – Duplicate operationId** | Client sends command twice | Side effect happens once |
| **T15 – Fairness** | One large tenant dominates load | Small tenants do not starve outside policy |
| **T16 – No-op** | Change has no effect | Explicit version/no-op policy followed |

### Two-Writer Barrier Test

```text
Given:
    record K at version=7.

Worker A reads K v7.
Worker B reads K v7.
Use barrier until both workers are ready.

Release:
    A and B both issue conditional update expectedVersion=7.

Expected:
    exactly one writer succeeds;
    the other receives conflict;
    zero lost updates;
    losing writer retries only if domain rules still hold.
```

Never just mock the repository to always return success. This test requires a real database or environment accurately modeling **atomic CAS semantics**.

## 37. Benchmarking to Pick Non-Amplifying Backoff

A representative benchmark spans multiple contention levels:

| Workload | Characteristics | What to Measure |
|---|---|---|
| **Low contention** | Each request hits a distinct key | Retry policy overhead when uncontended |
| **Medium contention** | Multiple writers, spread across keys | Success/attempts and latency |
| **Hot key** | Many writers on one entity | Conflict rate, queuing, retry storms |
| **Skewed tenants** | One tenant drives 80% of traffic | Isolation and fairness |
| **Burst** | Sudden RPS spike | Backpressure, drops/retry budget |
| **Dependency slowdown** | Rising DB latency | Deadlines, retry amplification |
| **Partial outage** | Timeouts, reconnects, failovers | Jitter and thundering herds |
| **Unknown outcome** | Dropped response after commit | Idempotency, duplicate side effects |

Compare at minimum:

```text
A: No retry
B: Immediate retry (control showing risk in test environment)
C: Fixed delay
D: Exponential backoff
E: Exponential full jitter + maxAttempts + deadline
F: E + per-key concurrency limit / retry budget
```

**Never conclude based solely on success counts.** Measure:

- Business correctness (zero double charges, zero oversells, zero lost updates).
- p50/p95/p99 end-to-end latency.
- DB attempts per request.
- Conflict/throttle/timeout rates.
- Retry-induced traffic.
- CPU, I/O, queue age, connections.
- Percentage of requests finishing within deadline.
- Fairness and error budgets.
- Behavior under cold caches and failovers.

A policy with a higher success rate that topples the dependency under bursts is not a good design.

## 38. Sample Acceptance Criteria for an Application

Hypothetical example for a profile update API:

```yaml
operation: update_customer_profile
concurrency:
  mechanism: version_compare_and_set
  maxAttempts: 3
  totalDeadlineMs: 1000
  jitterPolicy: exponential_full_jitter
  baseDelayMs: 30
  maxDelayMs: 250
  requireFreshReadAfterConflict: true
  requireBusinessRevalidation: true
  idempotency:
    requiredForSideEffects: true
overload:
  perTenantRateLimit: configured
  retriesHaveSeparateBudget: true
observability:
  recordAttempts: true
  recordConflictReasons: true
  recordUnknownOutcomes: true
acceptance:
  lostUpdates: 0
  duplicateBusinessSideEffects: 0
  requestsBeyondDeadline: 0
```

These numbers are **examples of how to specify requirements**. For UI forms editing the same field, the policy may be **no auto-retry**, instead returning a conflict for user review.

### Verifiable Criteria

- Never accept two conditional writes from the same `expectedVersion` and entity generation.
- Never retry when a business predicate fails permanently.
- Never keep reading stale cache copies and writing from them.
- Never execute side effects a second time after a timeout.
- Never exceed `maxAttempts`/deadlines including SDK retries.
- Retry rates stay within configured budgets when dependencies overload.
- Under hot-key load, no unbounded retry storm forms.
- When an outage ends, clients do not retry simultaneously in lockstep.
- Callers can distinguish conflicts, overload, and unknown outcomes via the API contract.

## 39. Common Pitfalls

**"Retry every error three times."** Failed conditions, out-of-stock, permission denials, and validation errors cannot be cured by retrying. Classify first.

**"On version mismatch, bump `expectedVersion` and resend the old payload."** Can lose other updates; reload and recompute intent.

**"With exponential backoff, we don't need `maxAttempts`."** Once capped, clients can retry forever without attempt limits.

**"With `maxAttempts`, we don't need deadlines."** A single slow attempt can push total latency past SLOs.

**"Fixed backoff stops thundering herds."** Clients failing together still hit the server together after the fixed interval. Jitter disperses them.

**"Retrying at every layer improves reliability."** Nested layers multiply attempts, overloading struggling dependencies.

**"Timeout means the write didn't happen."** The server may have committed before the response dropped. Use idempotency/operation status.

**"When throttled, retry faster to succeed sooner."** Adds even more load onto an already overloaded system.

**"Monitor only successful request counts."** Track attempts, conflicts, queues, p99, deadlines, and side effects.

**"Jittered retries guarantee fairness across clients."** Jitter alone does not prevent starvation; hot keys and tenant fairness need dedicated mechanisms.

**"Adding CPU or connections solves single-record contention."** For hot keys with strict invariants, the limit is logical contention, not just hardware.

**"We need high success rates, so skip business preconditions on retry."** Causes oversells, double charges, or forbidden state restorations.

**"Switch Regions and retry to dodge version conflicts."** Multi-primary writes can succeed locally in both Regions and conflict on replication; use proper authority.

**"Circuit breakers and backoff are the same."** Breakers protect dependencies by shedding calls; backoff spaces out retries; they serve distinct purposes.

## 40. Practical Decision Flow

```mermaid
flowchart TD
    A[Attempt fails or outcome unclear] --> B{Is commit outcome known?}
    B -->|No| C[Check operationId/idempotency or readback]
    C --> D{Already committed?}
    D -->|Yes| E[Return already applied result]
    D -->|No or still unclear| F[Apply investigation and recovery policy]
    B -->|Yes| G{Error type?}
    G -->|Business/validation| H[Stop, return proper error]
    G -->|Version conflict| I[Re-read source and recompute]
    G -->|Transient/throttling| J[Evaluate retryability and idempotency]
    I --> K{Intent still valid?}
    K -->|No| H
    K -->|Yes| L[Check maxAttempts, deadline, retry budget]
    J --> L
    L --> M{Budget left?}
    M -->|No| N[Return conflict, overload, or deadline]
    M -->|Yes| O[Backoff + jitter, honor cancellation]
    O --> P[Execute fresh conditional attempt]
    P --> B
```

Step-by-step checklist:

1. Determine whether the operation has side effects, an `operationId`, and idempotency.
2. Classify errors: version conflict, business rejection, transient, throttling, or unknown outcome.
3. For OCC, re-read state **from a sufficiently fresh source**, check business rules, and recompute the update.
4. Centralize retries in one layer while accounting for underlying SDK/driver policies.
5. Enforce `maxAttempts`, per-attempt timeouts, and an **overall deadline**.
6. Add capped exponential backoff with jitter instead of fixed lockstep waits.
7. Add retry budgets, rate limits, and concurrency limits at scale.
8. If a key stays persistently hot, change the access pattern: atomic primitives, queues, or single writers.
9. Honor cancellation, backpressure, and load shedding to protect dependencies.
10. Test concurrency, timeout-after-commit, failover, and track p99/attempts to verify.

## Conclusion

In NoSQL, **retrying is not just a loop resending requests**. Used recklessly, retries multiply failed conditional writes, overheat hot keys, lengthen queues, and escalate minor hiccups into **retry storms**.

Sound design starts with **error classification**: OCC version conflicts require **re-reading, recomputing, and re-validating business intent**; throttling warrants backoff; permanent errors must stop; and timeouts after writes may be **unknown commit outcomes** requiring idempotency and readback. Every retry must stay inside **`maxAttempts`, deadlines, and retry budgets**, dispersed via **capped exponential backoff with jitter**. When contention is chronic on a hot key, reach for **admission control, concurrency caps, queues, or data redesign**, rather than merely raising retry counts.

The ultimate goal is to **keep data accurate under concurrent updates, serve as many valid requests as possible within resource bounds, and never let client recovery efforts turn into traffic that brings the system down**.
