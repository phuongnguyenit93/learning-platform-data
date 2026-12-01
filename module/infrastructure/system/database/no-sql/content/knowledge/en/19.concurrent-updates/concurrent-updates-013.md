# Verifying Concurrent Execution Histories with Concrete Data and Timestamps

When a NoSQL application has multiple requests updating the same data concurrently, asking "Does the database support atomic writes?" is not enough to conclude the system is correct. A write on a single item may be atomic, yet two **read–compute–write** requests still lose an update; two transactions may never overwrite each other directly yet together break a constraint; or a replica may return stale values after the source confirmed a write.

To pinpoint the issue, reconstruct the **concurrent execution history**: **who sent what operation, which data was read, at what time, what value was written, which response arrived, and whether the final state satisfies the contract**. This evidence must rely on observable data or controlled experiments rather than guessing order from scattered log lines.

This lesson walks through concrete examples with exact numbers and timestamps. We will:

- Construct a lost-update history using two counter increments.
- Construct a CAS/version history with a conflict that still preserves both intents.
- Distinguish **linearizable** histories from **non-linearizable** ones.
- Analyze **write skew** across two records and the limits of single-item checks.
- Collect requests/responses, versions, mutation IDs, and final states for empirical verification.
- Understand why node clocks, read replicas, retries, and unanswered operations complicate history analysis.
- Apply verification across MongoDB, DynamoDB, Cassandra/CQL, Redis, and Java/Python.

> **Scope:** This lesson teaches **how to build and verify a concrete history**, not to claim every database guarantees identical linearizability, serializability, or isolation. Actual guarantees depend on the operation, consistency configuration, topology, and version. Timestamps in examples are **synthetic data for reasoning**, unless explicitly noted as experimental measurements to capture.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **request invocation**, **database application**, and **response receipt** timestamps.
2. Represent a history with timeline tables, time axes, and operation lists with inputs/outputs.
3. Use **happens-before** ordering and overlapping operations to find valid serializations.
4. Verify outcomes against a **sequential specification** and a **business invariant**.
5. Separate **business-intent lost updates** from atomicity of individual database GET/SET commands.
6. Avoid inferring ordering erroneously from timestamps across machines with skewed clocks.
7. Use CAS/version/conditional writes and response histories to explain why a request succeeded or failed.
8. Design race-reproduction tests, fault-injection drills, and duplicate/out-of-order event checks.
9. Recognize the limits of a tiny history checker and when stricter models or analysis tools are needed.

## 2. What Is an Execution History?

An **operation** can be represented as:

~~~text
Operation = (
    operationId,
    clientId,
    method,
    arguments,
    invokedAt,
    completedAt,
    response,
    targetKey
)
~~~

Example:

~~~json
{
  "operationId": "inc-A",
  "clientId": "client-A",
  "method": "incrementAndGet",
  "arguments": {
    "counterId": "visits:shop-12",
    "delta": 1
  },
  "invokedAt": "2026-11-14T09:00:00.000Z",
  "completedAt": "2026-11-14T09:00:00.023Z",
  "response": {
    "status": "SUCCESS",
    "newValue": 6
  }
}
~~~

Here **invokedAt** is when the client initiated the operation, and **completedAt** is when the client received a final response. Together they form the **operation's time interval**, without telling the exact millisecond the database applied the command.

### 2.1. A History Is More Than a Sequence of Writes

A verifiable history typically requires:

- **Invocations** of reads/writes/CAS.
- **Completions** (responses), including read values, successes, conflicts, or timeouts.
- **Values** read prior to computation.
- **Write conditions** sent and **values** proposed.
- **Version IDs**, operation IDs, request IDs, transaction IDs.
- **Verification reads** after the target requests finish.

If logs say only:

~~~text
09:00:00 Request A started
09:00:00 Request B started
09:00:00 Request A completed
09:00:00 Request B completed
~~~

we **do not know** which values A/B read, whether conflicts occurred, whether writes succeeded, or whether stock was deducted once or twice.

### 2.2. Three Milestones in One Write

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Service
    participant D as Database
    C->>S: Invoke reserve (t0)
    S->>D: Conditional write
    Note over D: Logical instant/boundary applying mutation
    D-->>S: Commit acknowledgment
    S-->>C: Response (t1)
~~~

When an operation behaves atomically, analysts look for a **linearization point** inside the interval from invocation to response. That point is a **logical model explaining the operation as occurring instantaneously**; it need not be readable directly as a single log timestamp.

## 3. Real-Time Ordering: Before, After, and Overlapping

Assume a single controlled clock in an experiment:

~~~text
A:  |--------- invoke A --------- response A |
B:       |------ invoke B ------ response B |
C:                                                  |--- invoke C --- response C |
~~~

A and B **overlap**: from client-side history alone, we cannot prove whether A linearized before B or vice versa. Yet both completed **before C started**, so if the system promises linearizability on that object, C must observe state consistent with both successful operations.

Notation:

\[
A \prec B \quad\text{when response(A) occurs before invocation(B)}
\]

The relation \(\prec\) captures **provable real-time ordering**. When operations overlap, no \(\prec\) edge exists from invocation order alone.

### 3.1. Example of Mandatory Ordering

| Operation | Start (ms) | End (ms) | Relationship |
| --- | ---: | ---: | --- |
| A | 0 | 10 | Completes before C |
| B | 5 | 15 | Overlaps A and also C if C starts at 12 |
| C | 12 | 20 | A must precede C; B/C can reorder |

Never look at "B started before C" and conclude B finished before C. **Start order differs from effect order**.

### 3.2. What Does Concurrent Mean?

In this reasoning, two operations are *concurrent/overlapping* when their invocation–completion intervals intersect and the observed history **imposes no response-before-invocation edge** between them.

That does not mean the CPU ran both instructions **in the exact same nanosecond**. On a database serializing mutations one by one, two requests can still overlap at the client layer while waiting in line.

## 4. History H1: Two Increments Yielding Only +1

Business specification:

> There is an integer counter initially equal to **5**. Each `incrementAndGet(counter, +1)` confirmed as successful must increment the counter by **exactly one** and return the post-increment value.

Two clients A/B call increment concurrently. The app implements it wrongly as **GET → compute +1 → SET**.

### 4.1. Timeline with Concrete UTC Timestamps

All timestamps below are assumed captured on **a single reliable timeline** in a test environment:

| UTC Time | Actor | Action | Data and Outcome |
| --- | --- | --- | --- |
| 09:00:00.000 | A | Call `incrementAndGet` | Operation A begins |
| 09:00:00.003 | B | Call `incrementAndGet` | Operation B begins |
| 09:00:00.008 | A | GET counter | Returns `5` |
| 09:00:00.010 | B | GET counter | Returns `5` |
| 09:00:00.015 | A | Compute new value | `5 + 1 = 6` |
| 09:00:00.017 | B | Compute new value | `5 + 1 = 6` |
| 09:00:00.020 | A | SET counter = 6 | Database accepts |
| 09:00:00.023 | A | Return success | Result A = `6` |
| 09:00:00.026 | B | SET counter = 6 | Database accepts |
| 09:00:00.030 | B | Return success | Result B = `6` |
| 09:00:00.040 | R | Verification read | Call GET counter |
| 09:00:00.044 | R | GET counter | Returns `6` |
| 09:00:00.050 | R | Return result | Result R = `6` |

Compact notation:

~~~text
09:00:00.000  A.invoke INC
09:00:00.003  B.invoke INC
09:00:00.008  A.GET -> 5
09:00:00.010  B.GET -> 5
09:00:00.020  A.SET(6) -> OK
09:00:00.023  A.response INC(6)
09:00:00.026  B.SET(6) -> OK
09:00:00.030  B.response INC(6)
09:00:00.040  R.invoke READ
09:00:00.050  R.response READ(6)
~~~

### 4.2. Expected Outcome Under Sequential Specification

If both increment operations **truly succeeded**, regardless of whether A or B ran first:

~~~text
Initial: 5
After 1st increment: 6
After 2nd increment: 7
R reads after both finish: 7
~~~

The observed `R=6` **violates** "two successful increments yield 7."

Furthermore, if `incrementAndGet` must return the updated value, **two consecutive increments** starting from 5 can never both return 6 in any serial schedule.

### 4.3. Subtle Point: GET and SET Can Still Each Be Atomic

Separate two layers:

**Database layer:**

~~~text
A.GET -> 5
B.GET -> 5
A.SET(6) -> OK
B.SET(6) -> OK
R.GET -> 6
~~~

This GET/SET sequence is completely consistent with **a register whose individual GET and SET commands are atomic**. There is no evidence the database executed any GET or SET improperly.

**Business API layer:**

~~~text
A.incrementAndGet(+1) -> 6, SUCCESS
B.incrementAndGet(+1) -> 6, SUCCESS
R.read() -> 6
~~~

This history cannot be explained by **two successful atomic increments**. The bug lies in **composing multiple separate atomic commands into one logical operation** without an atomic boundary covering the whole increment.

That is why when verifying a history, first define **the object and operation specification**: are you checking raw GET/SET, or the `incrementAndGet` API promised to callers?

### 4.4. Is Checking Only the Final Value Enough?

In this controlled example, knowing initial=5, **two confirmed independent increment intents**, and zero other writers, final=6 proves an invariant violation.

In production, seeing `counter=6` alone is **not enough** to conclude:

- One request might have failed.
- Another valid decrement might have happened.
- Both requests might share the same `requestId`, meaning one retried intent.
- The final read might have hit a stale replica.
- Data might have been reset by an authorized action.

You need **the complete history, per-operation outcomes, and authoritative verification reads**.

## 5. History H2: Using CAS/Version to Preserve Both Increments

Suppose initial state:

~~~json
{
  "counterId": "visits:shop-12",
  "value": 5,
  "version": 9
}
~~~

The app uses optimistic concurrency control (OCC): read both `value` and `version`; on write, require `version` **still equals the read version**; on success, increment version **in the same mutation**.

### 5.1. Concrete CAS Timeline

| UTC Time | Actor | Action | Data / Outcome |
| --- | --- | --- | --- |
| 09:01:00.000 | A | Invoke increment | — |
| 09:01:00.003 | B | Invoke increment | — |
| 09:01:00.005 | A | Read | `value=5, version=9` |
| 09:01:00.007 | B | Read | `value=5, version=9` |
| 09:01:00.011 | A | CAS expected v9 → value6/v10 | **Success** |
| 09:01:00.013 | A | Response | `incrementAndGet -> 6` |
| 09:01:00.016 | B | CAS expected v9 → value6/v10 | **Conflict**, not written |
| 09:01:00.019 | B | Re-read | `value=6, version=10` |
| 09:01:00.025 | B | CAS expected v10 → value7/v11 | **Success** |
| 09:01:00.028 | B | Response | `incrementAndGet -> 7` |
| 09:01:00.040 | R | Verification read | `value=7, version=11` |

Valid result:

~~~text
initial: value=5, version=9
A commits: value=6, version=10
B CAS v9: rejected
B retries using v10
B commits: value=7, version=11
final read: value=7, version=11
~~~

### 5.2. Why Is This Linearizable?

API operations A and B overlap. One valid serial order:

~~~text
A.incrementAndGet -> 6
B.incrementAndGet -> 7
R.read -> 7
~~~

This order satisfies the specification and timing constraints: R begins after A and B complete. The logical effect points of the two operations are the **successful CAS writes**.

**B's failed CAS was not a successful increment**, so it does not add to the applied-intent count. B represents **one business operation** attempting multiple writes; only one successful CAS mutation counts as effective.

### 5.3. Atomic Increments Can Be Simpler Than CAS

When the task is strictly "add 1 regardless of old value," an **atomic increment** like MongoDB `$inc` is cleaner than reading versions, racing on CAS, and retrying.

When decisions depend on **conditions from a snapshot** (e.g., transition READY to SHIPPED only from the exact copy inspected), CAS/versions detect changes that plain atomic increments cannot express.

## 6. Four Questions to Verify a History

For any history, ask in order:

1. **What is the sequential specification?** After a valid operation, how must data transition and what must it return?
2. **Which operations completed and were confirmed?** Which timed out, stayed pending, or conditionally failed?
3. **Which orders are forced by real time?** If A finished before B began, can B precede A?
4. **Does a serial order exist satisfying both the specification and those timing constraints?**

If yes, the history **is consistent with linearizability** under the available model and evidence. If not, **the history violates linearizability** for the defined object/operations, assuming logs and outcomes are accurate.

Note: finding one valid order verifies **the observed history**, not that every future history of the system is bug-free.

## 7. Linearizability: Stricter Than "Operations Ran Serially"

**Linearizability** is a property of concurrent-object histories. Intuitively, each completed operation takes effect at **one point** between its invocation and response, and non-overlapping operations preserve real-time order.

For a register with:

~~~text
write(x) -> OK
read()   -> x
~~~

assuming no hidden writers, simple schedules can be checked with a timing table.

### 7.1. History H3: Two Overlapping Writes, Read Returns Earlier-Started Write's Value

Initially `x=0`:

| Operation | Invoke (ms) | Response (ms) | Outcome |
| --- | ---: | ---: | --- |
| W1: `write(1)` | 0 | 30 | OK |
| W2: `write(2)` | 10 | 20 | OK |
| R: `read()` | 40 | 50 | 1 |

W2 **started after** W1 yet **finished before** W1. Both writes overlap. A valid serial order is:

~~~text
W2.write(2) -> OK
W1.write(1) -> OK
R.read() -> 1
~~~

This **does not violate linearizability**, even though W2 returned earlier. Never infer effect order solely from **invocation time** or **response time** when operations overlap.

### 7.2. History H4: Completed Write, Subsequent Read Sees Stale Value

Initially `x=0`, no other writes:

| Operation | Invoke (ms) | Response (ms) | Outcome |
| --- | ---: | ---: | --- |
| W: `write(1)` | 0 | 10 | OK |
| R: `read()` | 20 | 30 | 0 |

W completed **before** R started. Any linearization must put W before R, requiring R to return 1. Returning 0 **is inconsistent with linearizability** for that single register model.

However, if R read from an **eventually consistent replica** and the system contract only promises eventual consistency, this schedule **may be allowed behavior** for that configuration. The right conclusion is not "every database returning 0 is broken," but:

> "History H4 does not satisfy **linearizable read-after-write**; verify the consistency level the API actually guarantees."

### 7.3. Reading from Another Replica Is Not Full Proof About Commit

If W was accepted by one coordinator without meeting required ack/commit rules, or R used a weaker read mode, document explicitly:

- Write consistency level of W.
- Commit/ack stage W returned at.
- Read consistency level of R.
- Whether R hit primary, quorum, or read replica.
- Whether failover, split-brain, partitions, or retries were occurring.

Never apply linearizability criteria across two API paths with differing consistency contracts without stating assumptions.

## 8. Serializability, Strict Serializability, and Linearizability

These concepts relate closely yet are **not synonymous**.

| Concept | Primary Subject | Key Constraint |
|---|---|---|
| **Linearizability** | Operations on concurrent objects | Equivalent to atomic execution **and** respects real-time order of non-overlapping ops |
| **Serializability** | Transactions | Equivalent to some serial transaction order, **not necessarily preserving real-time order** |
| **Strict serializability** | Transactions | Serializability plus real-time ordering constraints |
| **Snapshot isolation** | Snapshot-based transactions | Prevents many conflicts, yet **can still allow write skew** |
| **Eventual consistency** | Replicas / read models | Replicas may temporarily diverge; converge once writes cease, per system assumptions |

Never infer:

~~~text
Every document update is atomic
=> whole multi-document workflow is serializable
~~~

or:

~~~text
Transaction commit succeeded
=> every read on every replica is immediately linearizable
~~~

Inspect **object/transaction boundaries, read/write modes, and exact isolation**.

### 8.1. Why Scope Specifications Accurately?

If the DBMS promises only **atomic conditional writes on one item**, check invariants of that item. If business rules promise **stock hold + reservation creation always stay synchronized**, inspect multi-entity histories and corresponding transactions/workflows.

Proof of single-key linearizability **never automatically protects invariants spanning two keys**.

## 9. History H5: Write Skew Across Two Records

On-call scheduling system:

~~~text
Doctor A: ON_DUTY
Doctor B: ON_DUTY

Invariant: A or B must be ON_DUTY.
~~~

Two doctors independently request off-duty, each allowed off only if the other remains on duty. Transactions:

~~~text
TA: reads A/B, sees B=ON_DUTY -> writes A=OFF_DUTY.
TB: reads A/B, sees A=ON_DUTY -> writes B=OFF_DUTY.
~~~

### 9.1. Concrete Schedule

| UTC Time | Transaction | Action | Observation |
| --- | --- | --- | --- |
| 09:03:00.000 | TA | BEGIN | — |
| 09:03:00.002 | TB | BEGIN | — |
| 09:03:00.006 | TA | READ(A,B) | (ON, ON) |
| 09:03:00.008 | TB | READ(A,B) | (ON, ON) |
| 09:03:00.013 | TA | WRITE A=OFF | In transaction |
| 09:03:00.015 | TB | WRITE B=OFF | In transaction |
| 09:03:00.021 | TA | COMMIT | SUCCESS |
| 09:03:00.024 | TB | COMMIT | SUCCESS |
| 09:03:00.032 | R | READ(A,B) | (OFF, OFF) |

No two transactions wrote the same record, so **CAS scoped only to each modified record** detects no conflict.

### 9.2. Why No Valid Serial Transaction Order Exists

If TA runs first:

~~~text
TA sees B=ON -> A=OFF
TB runs next, sees A=OFF -> TB cannot turn B off
~~~

If TB runs first:

~~~text
TB sees A=ON -> B=OFF
TA runs next, sees B=OFF -> TA cannot turn A off
~~~

Neither order permits **both** to go off duty under the rules. This is **write skew**, a violation of serializability for that transaction logic.

### 9.3. Ways to Protect the Invariant

Options:

- Consolidate the rule into **one authoritative entity** (e.g., a conditionally updated `onDutyCount` record).
- Use transaction isolation capable of **detecting read–write conflicts** or force a write conflict for the invariant.
- Use appropriate **conditional transactions** across related items with guarded reads/conditions.
- Route off-duty decisions through a coordinating service or lock with explicit guarantees.

Wrapping two reads and two writes in a "transaction" is insufficient if **isolation** still permits write skew. Check specifications and behavior of your actual engine.

## 10. History H6: Timeouts Do Not Tell Whether a Mutation Executed

A customer sends a stock reservation request:

~~~json
{
  "requestId": "reserve-42",
  "sku": "SKU-7",
  "quantity": 1
}
~~~

Suppose initial stock is 5:

| UTC Time | Actor | Event |
| --- | --- | --- |
| 09:04:00.000 | Client | Sends `reserve-42` |
| 09:04:00.006 | Database | Accepts decrement 5 → 4 |
| 09:04:00.009 | Network | Response dropped |
| 09:04:00.050 | Client | Times out |
| 09:04:00.060 | Client | Retries **same `requestId`** |
| 09:04:00.067 | Database | Without dedup: decrements 4 → 3 |
| 09:04:00.072 | Client | Receives SUCCESS |

The client thinks "one request succeeded," yet stock dropped by **2**. Atomic decrements cannot tell that these two decrements came from **one retried intent**.

### 10.1. Distinguish Logical Operations from Attempts

One business request can span multiple attempts:

~~~text
logicalRequestId = reserve-42
    attemptId = reserve-42-attempt-1  -> timeout/unknown
    attemptId = reserve-42-attempt-2  -> success
~~~

Logs must capture both layers:

- **Logical request ID** stable across retries, identifying **one intent**.
- **Attempt ID** unique per send to reconstruct network/driver timelines.
- **Mutation/transaction ID** or source evidence sufficient to know whether the intent applied.

### 10.2. Idempotency Ledger

Example record:

~~~json
{
  "requestId": "reserve-42",
  "payloadHash": "canonical-request-hash",
  "state": "SUCCEEDED",
  "reservationId": "R42",
  "appliedStockDelta": -1
}
~~~

Upon receiving a retry:

- If ID and payload match, return the stored result without deducting again.
- If ID matches but payload differs, reject ID reuse.
- If still processing, return `PENDING`/reconciliation path.
- Ledger and mutation must coordinate **inside one transaction boundary or recoverable workflow**; writing the ledger separately after deducting stock leaves a double-apply crash window.

### 10.3. Never Label Every Timeout "FAILED"

At 09:04:00.050, the client only knows **it received no response**. Without independent evidence, it does not know whether the database committed. In the history table, record:

~~~text
result = UNKNOWN_OUTCOME
~~~

Never convert it to:

~~~text
result = WRITE_NOT_APPLIED
~~~

without proof.

## 11. Which Fields Should a Good History Log Capture?

For each operation, capture:

| Group | Example Fields | Purpose |
|---|---|---|
| Identity | `traceId`, `operationId`, `logicalRequestId`, `attemptId` | Correlate retries and multiple services |
| Target | `tenantId`, `entityId`, `partitionKey` | Tell if two requests contend on the same data |
| Operation | `method`, `arguments`, `expectedVersion` | Express the sequential specification |
| Start / End | `clientInvokedAt`, `clientCompletedAt` | Establish the operation interval |
| Server | `serverReceivedAt`, `serverRespondedAt` | Separate queuing/network from DB execution |
| Read result | `readValue`, `observedVersion` | Know which snapshot fed calculations |
| Write result | `conditionMatched`, `newVersion`, `mutationAck` | Success, conflict, or unknown |
| Routing | `nodeId`, `shardId`, `consistencyMode` | Interpret replicas, leaders, and partitions |
| Transaction | `transactionId`, `commitToken` if available | Tie commits, snapshots, and event logs |
| Retry | `retryReason`, `retryCount` | Avoid counting attempts as distinct intents |
| Correlation | `sourceEventVersion`, `outboxId` | Trace projections and replays |

### 11.1. Structured Log Line Example

~~~json
{
  "traceId": "trace-8f2",
  "logicalRequestId": "reserve-42",
  "attemptId": "reserve-42-1",
  "entityKey": "merchant-a/SKU-7",
  "operation": "reserve",
  "quantity": 1,
  "clientInvokedAt": "2026-11-14T09:04:00.000Z",
  "serverReceivedAt": "2026-11-14T09:04:00.002Z",
  "sourceVersionBefore": 13,
  "sourceVersionAfter": 14,
  "databaseOutcome": "APPLIED",
  "clientOutcome": "TIMEOUT",
  "readConsistency": "specified-by-service",
  "writeConsistency": "specified-by-service"
}
~~~

This is an **illustrative structured log**, not a mandatory vendor format. Record `databaseOutcome=APPLIED` only when server/system **evidence reliably confirms it**, never guessed from client timeouts.

### 11.2. Protect Logs

Never log passwords, access tokens, sensitive payment details, or full customer documents purely to reconstruct histories. Use:

- Pseudonymized/hashed entity IDs with proper access controls.
- Permitted versions, quantities, statuses, and deltas.
- Payload hashes instead of raw payloads when comparing intents.
- Dedicated log retention and access permissions.

Concurrency observability must never leak sensitive data outside retention policies.

## 12. Clocks Across Nodes Are Not an Absolute Ruler

Suppose:

~~~text
Node A: clock runs 200 ms fast vs. true UTC
Node B: clock runs 150 ms slow vs. true UTC
~~~

Actual events:

~~~text
True UTC 09:05:00.100: A sends write.
True UTC 09:05:00.150: B receives message from A.
~~~

Logged timestamps:

~~~text
A log: 09:05:00.300
B log: 09:05:00.000
~~~

Sorting logs by timestamp makes it look like B received **300 ms before** A sent, even though true causality is **A sent before B received**.

### 12.1. Use Monotonic Clocks for Durations Inside One Process

To measure elapsed time:

~~~java
long startNs = System.nanoTime();
// Execute request.
long elapsedNs = System.nanoTime() - startNs;
~~~

`System.nanoTime()` measures **elapsed duration within one JVM under appropriate conditions**, not UTC wall time, and `nanoTime` values from different JVMs/machines must never be compared directly on a global axis.

### 12.2. UTC Wall Clocks Still Help, With Uncertainty Bounds

UTC timestamps help correlate logs, provided you know:

- Are clocks synchronized via NTP/PTP?
- What is the estimated drift and **uncertainty** bound?
- Was the clock stepped near the test window?
- Was the log stamped when the event occurred or later on queue/buffer flush?
- Are untrusted client-sent timestamps excluded?

Without tight clock-error bounds, **never prove a cross-node response-before-invocation edge solely by sorting timestamps**.

### 12.3. Causal Relationships Are More Reliable Than Unsynchronized Milliseconds

Some orderings follow directly from messages:

~~~text
A sends message M
    -> B receives exact message M
    -> B triggers operation X from M
~~~

This is a *happens-before* relation established by causal links and message IDs, independent of whether wall-clock timestamps appear inverted.

Lamport clocks, vector clocks, or hybrid logical clocks record **logical/causal order** in systems supporting them, yet **do not turn read/write APIs into linearizable or serializable ones**. Moreover, logical order does not replace all real-time ordering requirements of linearizability.

### 12.4. Never Assign Arbitrary Order to Overlapping Operations

If evidence shows A and B overlap:

~~~text
A: [invoke ---------------- response]
B:       [invoke ----- response]
~~~

the system **may** linearize B before A. Concluding "B definitely preceded A" requires stronger proof than skewed log timestamps—such as an authoritative commit order from a single sequencer or explicit transaction evidence.

## 13. How to Take Verification Snapshots Without Misreading

A post-test verification query must state:

1. **Where did it read from?** Primary, leader, quorum, replica, or read model?
2. **With what read consistency?**
3. **Had all target operations finished?**
4. **Were any background writers active?**
5. **Is it the same entity generation/version?**
6. **If reading multiple keys, do they belong to one logical snapshot?**

### 13.1. Single-Key Verification Read

Example after two successful CAS updates:

~~~text
expected: value=7, version=11
observed: value=7, version=11
~~~

This matches history H2, though a final snapshot alone never proves **all intermediate operations** obeyed conditions; operation logs and outcomes still matter.

### 13.2. Multi-Key Verification Read

Suppose:

~~~text
Order.status = CONFIRMED
Inventory.available = 0
Reservation.status = ACTIVE
~~~

Reading three keys from three services at three different instants yields **three separate observations**, not automatically one transactional snapshot. Data can change mid-inspection.

For multi-entity invariants, use an appropriate transactional/snapshot source or **versions/checkpoints with reconciliation** proving they belong to the same logical point.

### 13.3. An Entity Can Be Deleted and Recreated

If `SKU-7` is deleted and recreated with the same key, the new `version=1` is not the old `version=1`. When recreation is possible, track **generation/epoch**, unique entity IDs, or deletion markers so histories from two distinct entity lifetimes never mix.

## 14. MongoDB: Recording Conditional Versioned Update Histories

Suppose collection:

~~~javascript
db.counters.insertOne({
  _id: "visits:shop-12",
  value: 5,
  version: 9
});
~~~

Request A reads:

~~~javascript
const old = db.counters.findOne({
  _id: "visits:shop-12"
});

// old.value = 5, old.version = 9
~~~

Instead of overwriting from `old.value` filtering only by ID, use:

~~~javascript
const result = db.counters.updateOne(
  {
    _id: "visits:shop-12",
    version: old.version
  },
  {
    $set: { value: old.value + 1 },
    $inc: { version: 1 }
  }
);

if (result.modifiedCount === 1) {
  print("CAS_APPLIED");
} else {
  print("CAS_CONFLICT_OR_NOT_FOUND");
}
~~~

If A updated v9→v10 before B, B still passing `expectedVersion=9` fails to match. **Log `expectedVersion`, `modifiedCount`, errors/timeouts, and re-read versions**.

### 14.1. Atomic Increment Is Better for Simple Counters

If the intent is solely incrementing `value` by 1 without snapshot-based math:

~~~javascript
db.counters.updateOne(
  { _id: "visits:shop-12" },
  { $inc: { value: 1, version: 1 } }
);
~~~

Two successful `$inc` mutations on **the same document** never lose increments like two `$set` commands computed from the same stale snapshot. Still, if a logical request can resend, idempotency is needed to avoid double-counting.

### 14.2. What to Record During Analysis?

| Field | Example |
|---|---|
| `operationId` | inc-A |
| `readValue/version` | 5 / 9 |
| `updateFilter` | `_id + version=9` |
| `proposedValue` | 6 |
| `modifiedCount` | 1 |
| `postVersion` | 10 |
| `clientStart/end` | Timestamps from a common observer clock |
| `writeConcern/readConcern` | Actual configuration |
| `retryableWrite/idempotency` | Actual rules |

Never claim a read from any replica always sees a mutation right after ack. MongoDB read guarantees depend on **read concern, write concern, causal session context, and cluster configuration**.

### 14.3. Two Documents and Transactions

If an invariant couples Order and Inventory, single-document atomicity on **each document separately** does not make the whole workflow atomic. Use multi-document transactions or another workflow matching engine guarantees. When verifying, histories must capture **transaction begin/read/write/commit outcomes** and post-commit reads.

## 15. DynamoDB: Histories with ConditionExpression

DynamoDB supports conditional writes on single items. Example item:

~~~json
{
  "PK": "COUNTER#visits:shop-12",
  "value": 5,
  "version": 9
}
~~~

Conditional mutation in Python/boto3:

~~~python
import boto3
from botocore.exceptions import ClientError

table = boto3.resource("dynamodb").Table("CounterLab")
expected_version = 9
new_value = 6

try:
    result = table.update_item(
        Key={"PK": "COUNTER#visits:shop-12"},
        UpdateExpression="SET #value = :new, #ver = #ver + :one",
        ConditionExpression="#ver = :expected",
        ExpressionAttributeNames={
            "#value": "value",
            "#ver": "version",
        },
        ExpressionAttributeValues={
            ":new": new_value,
            ":one": 1,
            ":expected": expected_version,
        },
        ReturnValues="ALL_NEW",
    )
    print("APPLIED", result["Attributes"])
except ClientError as exc:
    if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
        print("CONFLICT")
    else:
        raise
~~~

Here each client computes `new_value` from its read `value` and `expected_version`. Client B reading v9 and sending after A receives **ConditionalCheckFailedException** rather than overwriting 6.

### 15.1. Eventually Consistent Reads and CAS

Even if B read stale state, conditional CAS checks at the mutation authority per DynamoDB guarantees; B conflicts instead of overwriting from an old version. Yet a test checking **read-after-write** must configure the right read consistency:

- Distinguishing base table/LSI from GSI?
- Using strongly consistent reads where supported?
- Are Global Tables / cross-region replication involved?
- Are timestamps and outcomes from the same region/authority?

Never declare "DynamoDB is broken" when reading from an eventually consistent index whose contract explicitly allows lag.

### 15.2. Multi-Item Invariants

When both Inventory and Reservation must change together, use `TransactWriteItems` within supported scope or a workflow. Histories must record **transaction-level outcomes** instead of treating two separate `UpdateItem` calls as one commit.

## 16. Cassandra: Verifying Per-Partition CAS/LWT

Cassandra/CQL supports conditional mutations via **lightweight transactions (LWT)** in supported engine scopes and versions.

~~~sql
CREATE TABLE counter_by_id (
    counter_id text PRIMARY KEY,
    value int,
    version bigint
);
~~~

Initialize once in the lab environment:

~~~sql
INSERT INTO counter_by_id (counter_id, value, version)
VALUES ('visits:shop-12', 5, 9)
IF NOT EXISTS;
~~~

Read:

~~~sql
SELECT value, version
FROM counter_by_id
WHERE counter_id = 'visits:shop-12';
~~~

Conditional update:

~~~sql
UPDATE counter_by_id
SET value = 6,
    version = 10
WHERE counter_id = 'visits:shop-12'
IF version = 9 AND value = 5;
~~~

In CQL, conditional results typically include an `[applied]` column:

~~~text
Request A: [applied] = true
Request B: [applied] = false (changed concurrently)
~~~

If B still wants to increment once, it **re-reads**, computes `value=7, version=11`, and sends the updated CAS. Never count a failed LWT as an applied increment.

### 16.1. LWT Is Not Just a Normal UPDATE

Conditional writes involve consensus/coordination within Cassandra's supported scope, generally adding latency compared to unconditional writes. In tests, record:

- Consistency level and serial consistency used.
- Pre-mutation read value and version.
- `[applied]` outcomes, timeouts, and retries.
- Contention rates when many clients hit one partition.
- Whether any other writer uses unconditional UPDATEs breaking version rules.

Never assume a regular `BATCH` or CQL counter column automatically provides LWT guarantees, or that a single-partition LWT protects invariants across multiple partitions.

### 16.2. Never Confuse CAS Status with Read Row Counts

`[applied] = false` means **the CAS condition failed** for that operation, not that the query itself was malformed or infrastructure crashed. On timeout, log **unknown outcome**, never forcing `[applied] = false`.

## 17. Redis: Single-Key Commands Can Be Atomic, Separate GET/SET Are Not

In Redis:

~~~text
GET counter
  -> 5
SET counter 6
~~~

two clients can both read 5 and SET 6. Individual commands run sequentially on the server, yet **the application's two-command sequence is not atomic**.

### 17.1. Atomic INCR

~~~text
SET visits:shop-12 5
INCR visits:shop-12
INCR visits:shop-12
GET visits:shop-12
~~~

In an experiment with no other writers and no duplicate retries:

~~~text
1st successful INCR -> 6
2nd successful INCR -> 7
GET -> 7
~~~

This expresses the "add one" intent at the store itself. Still, persistence/failover and request replays **are not solved** by single-command atomicity alone; if strong durability/idempotency are required, review full configuration and design.

### 17.2. WATCH/MULTI/EXEC

When computing from previously read state:

~~~text
WATCH visits:shop-12
GET visits:shop-12      -> 5
MULTI
SET visits:shop-12 6
EXEC
~~~

If the key changes after `WATCH` and before `EXEC`, Redis aborts the transaction per `WATCH` semantics. Logs must record **whether `EXEC` applied**, not merely "SET was queued."

A Lua script reads, checks, and updates in one execution without interleaving commands. Yet scripts do not coordinate transactions with MongoDB or external APIs, and provide no automatic rollback for mutations run prior to a runtime error.

### 17.3. Key Expiration Is Also a State Change

If a key's TTL expires between `WATCH` and `EXEC`, that affects `WATCH`/transaction outcomes per Redis key-change rules. A Redis CAS experiment must record:

- Is TTL/expiration enabled?
- Can keys be evicted under memory pressure?
- Are failovers or replica reads involved?
- Could partial mutations from a script persist after an error?

Without these facts, histories suffer from "invisible writers" caused by expiration or background tasks.

## 18. Using a State Table to Reconstruct Histories

Alongside operation logs, maintain a table of **authoritative state after each confirmed mutation** when lab instrumentation permits.

Example for history H2:

| Logical Seq | Operation | Before | Condition | Applied? | After |
| ---: | --- | --- | --- | --- | --- |
| 0 | Init | — | — | — | value=5, v9 |
| 1 | A CAS | value=5,v9 | expected v9 | Yes | value=6,v10 |
| 2 | B stale CAS | value=6,v10 | expected v9 | No | value=6,v10 |
| 3 | B fresh CAS | value=6,v10 | expected v10 | Yes | value=7,v11 |
| 4 | R read | value=7,v11 | — | Read | value=7,v11 |

This table visually proves:

- Zero **double-applies** from failed CAS attempts.
- Each successful increment adds exactly one delta.
- B uses the updated version after conflict.
- The final verification read sees the expected state.

However, `Logical Seq` must come from **trustworthy evidence** (such as verifiable lab commit order or a deliberately constructed valid linearization), never invented by sorting logs across skewed-clock nodes.

## 19. Using Python to Check Small Histories Against a Sequential Spec

A simple program can search valid linearizations for a **counter over completed operations**. This is an educational illustration to clarify the concept, **not a production checker**.

Define:

- `inc()` adds 1 and returns the **new value**.
- `read()` returns the current value.
- Counter starts at 5.
- Every operation has `start` and `end` on **one reliable common timeline**.
- If `end(A) <= start(B)`, A must precede B.
- When overlapping, either order may be tried provided other constraints hold.

~~~python
from functools import lru_cache


def is_linearizable(history, initial_value):
    """
    For small, completed histories only.
    kind: "inc" returns value AFTER increment; "read" returns current value.
    start/end: timestamps on one common timeline, any consistent unit.
    """
    n = len(history)
    full_mask = (1 << n) - 1

    # predecessors[i] holds bitmask of operations that must precede i.
    predecessors = []
    for i, op in enumerate(history):
        mask = 0
        for j, other in enumerate(history):
            if i != j and other["end"] <= op["start"]:
                mask |= 1 << j
        predecessors.append(mask)

    @lru_cache(maxsize=None)
    def search(completed_mask, current_value):
        if completed_mask == full_mask:
            return True

        for i, op in enumerate(history):
            bit = 1 << i
            if completed_mask & bit:
                continue
            if predecessors[i] & completed_mask != predecessors[i]:
                continue

            if op["kind"] == "inc":
                next_value = current_value + 1
                if op["result"] != next_value:
                    continue
            elif op["kind"] == "read":
                next_value = current_value
                if op["result"] != current_value:
                    continue
            else:
                raise ValueError("unsupported kind")

            if search(completed_mask | bit, next_value):
                return True

        return False

    return search(0, initial_value)


bad = [
    {"id": "A", "kind": "inc",  "start": 0,  "end": 7,  "result": 6},
    {"id": "B", "kind": "inc",  "start": 2,  "end": 9,  "result": 6},
    {"id": "R", "kind": "read", "start": 10, "end": 11, "result": 6},
]

good = [
    {"id": "A", "kind": "inc",  "start": 0,  "end": 7,  "result": 6},
    {"id": "B", "kind": "inc",  "start": 2,  "end": 9,  "result": 7},
    {"id": "R", "kind": "read", "start": 10, "end": 11, "result": 7},
]

print(is_linearizable(bad, initial_value=5))   # False
print(is_linearizable(good, initial_value=5))  # True
~~~

### 19.1. How the Checker Works

The program:

1. Builds **must-precede** constraints from time intervals.
2. Picks an unplaced operation whose predecessors are all placed.
3. Checks whether the operation's output matches the counter's current state.
4. Returns `True` if any valid ordering covers all operations.
5. Returns `False` if every valid topological ordering fails.

For `bad`, both increments returned 6, so no valid serial order exists. For `good`, placing A before B then R yields 6, 7, 7.

### 19.2. Crucial Limitations

This code **does not**:

- Handle pending/timed-out operations lacking responses.
- Handle failed CAS attempts or uncertain outcomes.
- Model multi-key transactions, nested operations, or external side effects.
- Account for cross-machine clock skew.
- Simulate replica lag, partitions, or crash/recovery.
- Prove the system is correct for all future histories.
- Scale to large histories: permutation search grows quickly.

Serious verification requires accurate specification models, incomplete-operation handling, error/transaction modeling, and runtime bounds—often combining model-based testing, property-based testing, or dedicated history checkers. **Never run this toy script to certify production without satisfying its assumptions.**

## 20. Reproducing a Lost Update History Using a Java Barrier

To observe a race deterministically rather than waiting for luck, **force two threads to read before either writes**.

Java example simulating an **in-memory** register:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

public class ControlledLostUpdate {
    public static void main(String[] args) throws InterruptedException {
        AtomicInteger shared = new AtomicInteger(5);
        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch allowWrites = new CountDownLatch(1);

        Runnable unsafeIncrement = () -> {
            int snapshot = shared.get();
            System.out.println(
                Thread.currentThread().getName()
                    + " read " + snapshot
            );
            bothRead.countDown();
            try {
                allowWrites.await();
                shared.set(snapshot + 1);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        };

        Thread a = new Thread(unsafeIncrement, "A");
        Thread b = new Thread(unsafeIncrement, "B");
        a.start();
        b.start();

        bothRead.await();
        allowWrites.countDown();
        a.join();
        b.join();

        System.out.println("final = " + shared.get());
        // final = 6 despite two increment intents.
    }
}
~~~

`AtomicInteger` has thread-safe `get` and `set`, yet `get` followed by `set(snapshot+1)` **is not a single atomic increment**.

Switching to:

~~~java
int result = shared.incrementAndGet();
~~~

executes each `AtomicInteger` increment atomically within one JVM.

**Never confuse `AtomicInteger` with atomicity across multiple services/processes updating a database**. In-JVM locks or counters do not guard writers on other machines. Against real NoSQL, use engine-level atomic mutations or CAS.

### 20.1. Barriers Do Not Prove Every Interleaving

Barriers **reproduce one explainable schedule**. They do not replace randomized testing, load testing, fault injection, or full failure-mode analysis. Always log rich histories showing why a test passed or failed, not merely the final number.

## 21. End-to-End Testing with NoSQL: Empirical Workflow

A lab can target **a real database**, create a unique key per test run, and run independent clients.

### 21.1. Preparation Phase

~~~text
Test run ID: lab-274-2026-11-14-a
Counter key: visits:lab-274-a
Initial value: 5
Initial version: 9
Logical operations: A.inc(+1), B.inc(+1), R.read()
Expected result if both inc succeed: 7
~~~

Rules:

- Zero background writers on the test key.
- Distinct request IDs for A and B.
- Log client invocations/responses and confirmed source mutations.
- Use only the authoritative source with proper consistency for final verification.
- For read–modify–write, place a hook/barrier forcing both to read version 9 before writing.

### 21.2. Running the Broken Version

~~~text
1. Set value=5, version=9.
2. A and B read concurrently.
3. Barrier ensures both hold snapshot=5/v9.
4. Both call unconditional SET(value=6,version=10).
5. Collect each client's response and re-read source.
6. Build the timeline/value table.
~~~

If both reported increment success and final state is 6, you have **captured an API-level lost-update history**.

### 21.3. Running the Conditional Version

~~~text
1. Reset source: value=5, version=9.
2. A and B both read 5/v9.
3. A CAS expected v9 -> 6/v10, succeeds.
4. B CAS expected v9 -> rejected.
5. B re-reads 6/v10 and CAS -> 7/v11, succeeds.
6. R reads and verifies 7/v11.
7. Compare history against valid serial orders.
~~~

If real scheduling lets B win CAS before A, that is **not a bug**; construct the corresponding B-then-A witness. What matters is that both independent intents applied once—neither lost nor doubled.

### 21.4. What to Record After Each Run

Result summary table:

| Run | Mechanism | A Response | B Response | Final | Conclusion Within Test Scope |
| --- | --- | --- | --- | ---: | --- |
| L1 | Read + unconditional SET | SUCCESS(6) | SUCCESS(6) | 6 | Violates two-increment spec |
| L2 | CAS + bounded retry | SUCCESS(6) | SUCCESS(7) | 7 | Matches serial order A→B |
| L3 | Atomic increment, no duplicate retry | SUCCESS(6) | SUCCESS(7) | 7 | Consistent with two increments |
| L4 | Atomic increment with blind same-intent retry | One timeout/unknown | One success | Needs reconciliation | Insufficient proof without `requestId` |

This table shows **illustrative possible outcomes**, not real run logs. In your lab, fill in measured values and explain any deviations.

## 22. Verifying Source, Replicas, and Projections

A system may comprise:

~~~text
Primary / leader / quorum
   | 
   +--> Read replica
   +--> Redis cache
   +--> Search index
   +--> Analytics read model
~~~

A post-write read can observe different versions across tiers:

| Tier Read | Observed Value | Possible Interpretation |
|---|---|---|
| Authoritative source | value=7, v11 | Both increments applied |
| Lagging replica | value=6, v10 | Has not caught up to v11 |
| Redis cache | value=5 | Not yet invalidated/refreshed |
| Read model | value=7 but summary stale | Multi-field projection lag varies |

**Never merge these readings into one single-register linearizable history** when observing distinct systems and consistency boundaries.

### 22.1. Read-After-Write Contracts

If an app promises users **will immediately see their own update**, either:

- Return the updated value/version directly from the mutation response.
- Read from primary/quorum with appropriate consistency.
- Use causal sessions/tokens if supported by the engine.
- Wait until the projection catches up to a specific `sourceVersion`.

If the product tolerates UI lag of a few seconds, state an explicit **freshness SLO**—never call it linearizable reads.

### 22.2. Failover on the Same Logical Key

When leadership changes, a test must record:

- Which operations were acknowledged under the chosen write concern/consistency?
- Which commits did the new leader actually retain?
- Did clients retry across the leader change?
- Do reads and writes share the same generation/epoch/partition mapping?

Never equate "server A replied OK" with "all nodes are durable/linearizable" unless your configuration guarantees it.

## 23. Verifying Out-of-Order Events and Replays

Source Order states:

~~~text
v5 = PAID
v6 = READY_TO_SHIP
v7 = SHIPPED
~~~

Pipeline receives:

| Consumer Time | Event | Buggy Projector Condition | Result |
| --- | --- | --- | --- |
| 09:06:00.005 | v7 | Write status SHIPPED | SHIPPED |
| 09:06:00.011 | v6 | Unconditionally write status READY | READY (wrong, regressed) |

A correct projector enforces **`sourceVersion`** or authoritative event sequence:

~~~text
if event.version <= lastAppliedSourceVersion:
    ignore
else:
    apply update atomically with progress, or use a recoverable strategy
~~~

### 23.1. Sparse Read Models Carry a Special Risk

If a read model holds only `READY` Orders, event v7 may **delete the row**. Deleting the row can also erase `lastAppliedSourceVersion=7`. Then a late v6 event **recreates the `READY` row** if no watermark remains.

Keep an independent deletion/version ledger or durable progress/tombstone tracking. Verification histories must record **applied events**, projection state after each event, and final authoritative source state.

### 23.2. Progress Must Commit Together with the Mutation

If a worker does:

~~~text
1. Update summary/read model.
2. Update event checkpoint.
~~~

and crashes between steps, retries can reapply deltas. Reordering them risks skipping mutations. Use transactions where supported or idempotent/reconcilable designs. **Event versions alone do not make two writes in separate places one transaction.**

## 24. Analyzing History Bugs Using Causal Graphs

A practical technique builds a **dependency graph**:

- Edge from operation A to B if **A completed before B began**.
- Edge from a read to the write **that used that read value**.
- Edge from source event to consumer mutation.
- Edge from commit to its acknowledgment.
- Version edge from `vN` to `vN+1` when the source enforces reliable monotonic versions.

~~~mermaid
flowchart LR
    A["A read value=5 / v9"] --> C["A CAS -> v10 success"]
    B["B read value=5 / v9"] --> D["B CAS v9 conflict"]
    C --> D
    D --> E["B read value=6 / v10"]
    E --> F["B CAS -> v11 success"]
    F --> G["Final read value=7 / v11"]
~~~

Graphs highlight **which data underpinned each decision**. Where logs lack evidence for an edge, mark it "unknown" rather than fabricating order from sorted timestamps.

### 24.1. Document Contradictory Evidence Too

A strong investigation report does not cherry-pick a timeline fitting one hypothesis. Record:

- Which requests lacked responses?
- Were background writers, TTLs, or evictions active?
- Did any read hit another replica?
- Could clock skew invert any two timestamps?
- Do any event/commit logs contradict the proposed timeline?

If evidence is insufficient, conclude **INCONCLUSIVE**, never guessing "pass" or "fail."

## 25. Notes for Multi-Client Tests

### 25.1. Barriers Induce Contention, Not Transactions

Client barriers force overlapping **reads**, without changing database atomicity rules. Prevent tests from hanging forever if one worker crashes before the barrier; set timeouts, clean up resources, and log errors.

### 25.2. Checking Only One Final Metric Misses Bugs

Suppose initial stock = 1. Two orders report confirmed, final stock = 0. Checking only `stock >= 0` misses the **oversell**. Also assert:

~~~text
successfulUniqueReservations <= initialStock
~~~

and verify each reservation maps to a distinct `requestId`, not a retry of the same intent.

### 25.3. Duplicate Tests Differ from Concurrency Tests

| Test | Goal |
|---|---|
| A and B have distinct request IDs | Guard independent concurrent intents |
| Same request ID sent twice | Verify idempotency |
| Request times out after commit | Verify unknown-outcome handling |
| Client reads from lagging replica | Verify CAS against stale snapshots |
| Leader changes mid-commit | Verify acks, retries, and durability |
| Event v7 arrives before v6 | Verify version gating |
| Snapshot restored from before v7 | Verify replay/reconciliation |

Throwing everything into "100 concurrent requests" will not isolate which mechanism failed.

## 26. Sample Execution-History Investigation Report

~~~yaml
experimentId: concurrent-history-274-a
dataModel:
  object: counter
  key: visits:shop-12
  initialValue: 5
  initialVersion: 9
sequentialSpecification:
  method: incrementAndGet(+1)
  returns: newValue
  expectedForTwoIndependentSuccesses: 7
historySource:
  clientClock: monotonic-per-process
  wallClock: UTC-with-measured-uncertainty
  authoritativeCommitOrder: "if available, state real source"
  readConsistency: "state actual mode"
  writeConsistency: "state actual mode"
operations:
  - id: A
    kind: incrementAndGet
    invokedAt: "2026-11-14T09:00:00.000Z"
    completedAt: "2026-11-14T09:00:00.023Z"
    observedValue: 5
    returnedValue: 6
    outcome: SUCCESS
  - id: B
    kind: incrementAndGet
    invokedAt: "2026-11-14T09:00:00.003Z"
    completedAt: "2026-11-14T09:00:00.030Z"
    observedValue: 5
    returnedValue: 6
    outcome: SUCCESS
verification:
  readInvokedAt: "2026-11-14T09:00:00.040Z"
  readReturnedAt: "2026-11-14T09:00:00.050Z"
  finalValue: 6
  source: authoritative-counter-read
assessment:
  modeledObject: logical-increment-counter
  conclusion: NON_LINEARIZABLE_FOR_INCREMENT_SPEC
  reason: both increments reported success but only one delta appears
limitations:
  - all events are a controlled illustrative history
  - no other writers assumed
~~~

This is an **illustrative report**, not real measured output. In practice include evidence links, raw/sanitized traces, engine versions, topology, client/driver versions, time window, and clock-uncertainty bounds.

### 26.1. Appropriate Verdict Levels

| Verdict | When to Use |
|---|---|
| **PASS for observed history** | Valid ordering exists; data/outcomes satisfy chosen model |
| **VIOLATION** | No valid ordering exists under stated evidence assumptions |
| **INCONCLUSIVE** | Missing responses, unreliable clocks, or missing authoritative snapshots |
| **EXPECTED EVENTUAL STALENESS** | Read lag matches documented weak-consistency contract |
| **BUSINESS INVARIANT VIOLATION** | E.g., oversell or write skew despite atomic single-item writes |

Never use "PASS" on one history to prove all schedules are safe. Never use a linearizability "VIOLATION" to accuse an eventually consistent system of breaking its own contract.

## 27. Common Analysis Mistakes

| Mistake | Why It Is Wrong | Right Approach |
|---|---|---|
| Sorting all log lines by timestamp as commit order | Nodes have clock skew and log buffering | Record uncertainty, causal IDs, and authoritative commit order |
| Equating invoke time with linearization point | Overlapping ops can reorder effect points | Analyze the full invocation–response interval |
| Logging only request started/finished | Misses read values, conditions, mutation outcomes | Capture inputs, outputs, and versions |
| Assuming right final value proves correctness | Bad updates may cancel out | Verify full history and invariants |
| Blaming DB on wrong final value | App-side RMW may be the cause | Separate raw GET/SET from increment API |
| Counting attempts as logical operations | Retries look like multiple intents | Separate `requestId` from `attemptId` |
| Recording timeouts as write failed | Commit may have succeeded | Record UNKNOWN and reconcile |
| Reading a stale replica to verify commit | Replica may lag behind source | Pick proper consistency and authority |
| Counting failed CAS as a successful update | Condition rejected the mutation | Count only applied mutations |
| Checking `stock >= 0` is enough | Two orders can succeed on 1 item left | Count distinct confirmed reservations |
| Comparing versions when one writer skips bumping | OCC misses unversioned mutations | Standardize every write path |
| Using per-doctor CAS to guard on-call count | Cross-row invariant, write skew | Use transactions/isolation/invariant authority |
| Reading final states of keys independently | Not one logical snapshot | Use snapshots, checkpoints, or transactions |
| Running one small test with light data | Misses interleavings and timeouts | Use barriers, multiple seeds, fault injection |
| Modeling only completed ops when timeouts exist | Pending ops may have committed | Model incomplete operations |
| Comparing two histories with differing consistency identically | Read/write contracts differ | Document mode per operation |
| Ignoring entity generation after delete/recreate | Old version can match new entity | Use generations/tombstones |

## 28. Practice Exercises

### Exercise 1 — Reconstructing a Lost Update from Evidence

Initially `counter=5`. Two `INC(+1)` requests both return success and value `6`; a read after both complete returns `6`.

1. List the two possible serial orders of A and B.
2. For each order, write the value after each increment.
3. Why can neither order return 6 for both responses?
4. If the underlying DB calls were separate GET/SETs, did the database necessarily violate register linearizability?

### Exercise 2 — Inspecting Two Overlapping Writes

Initially `x=0`:

~~~text
W1 write(1): invoke=0, response=30
W2 write(2): invoke=10, response=20
R read:      invoke=40, response=50, result=1
~~~

Is this history linearizable? If so, give a witness order. If W2 changes to `invoke=31,response=35`, is `read=1` still valid assuming no other writes?

### Exercise 3 — Stale Reads and Consistency Contracts

~~~text
W write(1): invoke=0, response=10
R read():   invoke=20, response=30, result=0
~~~

Initially `x=0`, no other writers. Distinguish conclusions when:

- R is a linearizable read on the same register.
- R reads from an eventually consistent replica.
- W received only an ack that did not prove durability under the tested contract.

### Exercise 4 — CAS with Versions

Initially `value=5, version=9`. A and B both read v9. A succeeds CAS; B fails.

1. What data must B re-read?
2. Which value and `expectedVersion` must B send for the second valid increment?
3. What happens if B retries infinitely using version 9?
4. If B gets a timeout instead of a conflict, may you conclude B did not write?

### Exercise 5 — Constructing Write Skew

Doctors A and B are on duty. Both transactions read `(ON,ON)`, TA turns A off and TB turns B off, and both commit.

1. Write a schedule with at least 8 timestamped events.
2. Try serializing TA before TB, and then TB before TA.
3. Why is the "at least one doctor on duty" invariant violated?
4. Propose a design creating a shared conflict point for both transactions.

### Exercise 6 — Clock Skew

Node A is 200 ms fast; node B is 150 ms slow. A sends a message at true UTC 09:00:00.100 and B receives it at 09:00:00.150.

1. Which timestamps will A and B log?
2. If sorted by timestamp, how is order misread?
3. Which relationship do message IDs or causal edges prove?
4. Can `System.nanoTime()` values from two JVMs be compared directly?

### Exercise 7 — Operation Timeout and Retry

Initial stock is 5; `requestId=R42` deducts 1. The database applies 5→4, the response drops, and the client retries, deducting 4→3.

- How many business intents occurred? How many attempts?
- Why doesn't atomic decrement protect idempotency?
- Design a ledger with `requestId` and `payloadHash`.
- How do you handle a crash between stock mutation and ledger write?

### Exercise 8 — Testing the Python Checker

Using `is_linearizable` from section 19:

1. Verify histories `bad` and `good`.
2. Change timestamps so R starts **before B finishes**; how does witness search change?
3. Try adding a read returning 6 between the two increments.
4. Explain why this checker cannot yet handle a timed-out increment request.

### Exercise 9 — MongoDB or DynamoDB Experiment

Design a lab with:

- Initial counter = 5, version = 9.
- Two writers reading before writing via a barrier.
- Round 1 using unconditional SET.
- Round 2 using CAS / `ConditionExpression`.
- Logging `operationId`, `expectedVersion`, `modifiedCount`/condition result, and timestamps.
- Reading the source after all operations finish.

State the minimum evidence proving Round 1 lost an update while Round 2 admits a valid serial order.

### Exercise 10 — Out-of-Order Events in a Read Model

Source Order has v6 READY and v7 SHIPPED. Consumer applies v7 and then v6.

1. Describe the outcome if the consumer writes status unconditionally.
2. Design `lastAppliedSourceVersion` to ignore stale events.
3. In a sparse read model holding only READY Orders, why can deleting the row on v7 erase the watermark?
4. When replaying an old snapshot, how do you avoid recreating an already SHIPPED Order?

### Exercise 11 — Checking Reservation Count Instead of Final Stock

Initial inventory is 1. History shows two `reserve(1)` API calls returning SUCCESS, final stock = 0.

- Which invariant was violated?
- If one SUCCESS was merely a duplicate response for the same `requestId`, how does intent counting differ?
- Which logs are needed to tell whether one or two independent reservations were accepted?
- Why doesn't CAS on stock atomically create a Reservation if Reservations live in another database?

### Exercise 12 — Designing an Investigation Report

For a system with 3 services and 2 replicas, create a report template covering:

1. Business and consistency contracts.
2. Authoritative source and identity/generation.
3. Invoke/response timestamps, clocks, and uncertainty.
4. Operation ID, request ID, and attempt ID.
5. Read value/version, write condition, and mutation outcome.
6. Verification snapshots/reads in matching scope.
7. A serial witness if valid, or a cycle/invariant violation if invalid.
8. Verdict (`PASS`, `VIOLATION`, or `INCONCLUSIVE`) with evidence limitations.

## 29. Summary Workflow for Resolving an Execution History

~~~mermaid
flowchart TD
    A["Collect operations and source data"] --> B["Fix sequential spec / business invariant"]
    B --> C["Correlate requestId, attemptId, version"]
    C --> D["Determine proven order and overlaps"]
    D --> E["Reconstruct pre/post mutation values"]
    E --> F{"Enough evidence to verify?"}
    F -->|No| G["INCONCLUSIVE, gather traces/snapshots"]
    F -->|Yes| H["Search valid serializations"]
    H --> I{"Witness satisfies spec + real-time?"}
    I -->|Yes| J["PASS for observed history"]
    I -->|No| K["VIOLATION under stated model"]
    J --> L["Test retries, crashes, load, replicas further"]
    K --> M["Identify root cause and fix atomic boundary"]
~~~

Practical steps:

1. **State the spec:** `INC` adds one, `reserve` never oversells, or transactions preserve invariants.
2. **Pick objects and boundaries:** single key, multiple items, transaction, or cross-service workflow?
3. **Collect full histories:** invocations, responses, read values, proposed writes, conditions, versions, retries, errors.
4. **Determine proven orders:** reliable real-time edges, causal events, authoritative commit/version orders.
5. **Find a serialization:** respecting non-overlapping operations and sequential spec outcomes.
6. **Reconcile final data:** read from the right source/consistency; avoid conclusions from stale replicas.
7. **Handle unknowns honestly:** timeouts, pending ops, and clock uncertainty must be recorded as limits.
8. **Test the fix:** CAS, atomic conditional writes, transactions, idempotency, event version gating.
9. **Never stop after one run:** test varied interleavings, fault injection, and realistic concurrency.

## Conclusion

**Verifying a concurrent execution history is not merely sorting logs by timestamp and glancing at the final value.** You must specify the operation promised to users, values read, conditions written, confirmed outcomes, and happens-before relations backed by trustworthy evidence.

Key takeaways:

- **Two overlapping requests need not linearize in start order or end order.** Response-before-invocation edges establish hard real-time constraints.
- **API-level lost updates are not always bugs in raw GET/SET atomicity.** The bug often lies in application-side read–modify–write.
- **Atomic increments and CAS solve different contention patterns.** Failed CAS attempts must never count as applied mutations.
- **Concrete numbers enable verification:** starting at 5, two successful increments must reach 7; CAS v9→v10→v11 explains reaching 7 cleanly.
- **Linearizability differs from serializability.** A single key can be safe while a two-record invariant breaks from write skew.
- **Clock skew, replica lag, and unknown commit outcomes can mislead timelines.** Use IDs, versions, causal edges, consistency modes, and explicit uncertainty bounds.
- **Retries can double effects even when each mutation is atomic.** Separate logical requests from attempts, and design idempotency/reconciliation.
- **A `PASS` history certifies only that history under the chosen model.** Assessing the whole system requires broad concurrency tests, network faults, failovers, and production observability.

A well-engineered NoSQL system does not merely issue syntactically valid updates—it can **explain and prove every update outcome with an execution history consistent with its data, versions, timing, and business invariants**.
