# Speculative Execution and the Risk of Multiple Nodes Applying an Operation

## 1. One request, two executions: how does the incident start?

A ticketing application uses a distributed NoSQL database. When a buyer confirms payment, the API sends a request to a coordinator node. After 800 ms with no response, the client retries via another node hoping for a faster reply.

~~~text
t=000 ms  Client sends CHARGE(order=O101, amount=500000) to Node A
t=700 ms  Node A records the transaction, has not sent the result yet
t=800 ms  Client times out, resends CHARGE to Node B
t=900 ms  Node B also accepts the request
t=950 ms  Client receives success from B
t=980 ms  Response from A arrives late or is lost entirely
~~~

If the application treats both requests as two independent transactions, the buyer can be charged twice. Not because NoSQL "duplicated data" in the sense of replica copying, but because **two executions of the same business intent** were accepted.

To curb *tail latency*, distributed systems sometimes send **multiple copies of a request** or retry after a wait threshold. This technique can be very effective for suitable reads, yet dangerous if receiving one response is taken as proof that the other executions stopped.

This is the lesson **"Speculative Execution and the Risk of Multiple Nodes Applying an Operation,"** in the **Distributed Failures and Retries** chapter of the **Database No SQL** module.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **speculative execution**, **hedged requests**, **retries**, **parallel replica reads**, and **replication**.
2. Trace races between timeouts, commits, responses, and cancellations.
3. Explain why **receiving the earliest response does not prove other executions were cancelled**.
4. Choose which operations can safely use speculative execution and which need special guards.
5. Design idempotency keys, conditional mutations, dedup records, fencing epochs, and reconciliation.
6. Identify duplicates caused by clients, drivers, load balancers, queues, failovers, and workers.
7. Evaluate the impact of speculative reads/writes on consistency, throughput, and cost.
8. Read and understand examples involving Cassandra/ScyllaDB, MongoDB, DynamoDB, Redis, and leader/quorum systems.
9. Design metrics, benchmarks, alerts, and test exercises for distributed races.

## 2. Closely related terms that are not synonymous

### 2.1. Retry

The client sends attempt 1, sees a timeout or transient error, and sends another attempt:

~~~text
Client -> A: Request #1
         ...
         Timeout
Client -> B: Request #2
~~~

A retry can occur after the first request already committed. A timeout only shows **the client received no result within its deadline**—it never confirms the server did not execute it.

### 2.2. Hedged request — delayed backup request

Send one request first; if no result arrives quickly enough, fire an extra copy along another execution path:

~~~text
Client --------> Replica A: GET K
       80 ms -> Replica B: GET K
                |
             take first valid result
~~~

The goal is usually to bypass an unusually slow replica. The second attempt can run **concurrently** with the first, not necessarily replacing it.

### 2.3. Speculative execution

A broader concept: the system proactively runs an extra computation, query, or request before knowing for sure whether the first one will succeed. In NoSQL drivers, this term often specifically refers to **speculative retries / query execution** to cut tail latency.

Not every product using the phrase *speculative execution* shares the same policy, defaults, or operation scope.

### 2.4. Parallel reads / quorum reads

A read protocol may need to contact multiple replicas and **combine results** to satisfy a consistency level:

~~~text
Read coordinator -> Replica A
                 -> Replica B
Read requires consistent quorum/merge
~~~

This differs from **"take the fastest response and discard the rest."** When a contract demands quorum, picking the very first response can be wrong.

### 2.5. Replication

Replication copies state across replicas per the database's protocol:

~~~text
One logical write -> replicated to A, B, C
~~~

This does not count as three business transactions. Conversely:

~~~text
Client sends INSERT twice as two logical operations
~~~

can genuinely create two side effects, even though each one gets replicated multiple times.

### 2.6. Duplicate delivery vs. duplicate execution

**Duplicate delivery:** the same message is sent/delivered to a consumer multiple times.

**Duplicate execution:** the same intent is processed multiple times.

**Duplicate effect:** the operation creates extra business consequences such as double charges, double increments, two emails, or two reservations.

A system may tolerate duplicate delivery while preventing duplicate effects via idempotency and atomic deduplication.

## 3. Why send speculative requests?

### 3.1. Tail latency

Suppose most `GET`s finish in 15 ms, yet a few take 1,000 ms due to:

- GC pauses.
- Disk compaction or page cache misses.
- CPU throttling.
- Network jitter.
- Connection queues.
- A replica catching up.
- One machine experiencing abnormal I/O.

With a 200 ms API deadline, a small percentage of slow requests can ruin user experience even when mean latency looks great.

### 3.2. Taking an alternate path

If Replica A is locally slow while Replica B is healthy, a hedged `GET` to B can return faster.

~~~text
A: finishes after 800 ms
B: finishes after 20 ms

Hedge sent to B at t=100 ms
Client gets result from B around t=120 ms
~~~

This example assumes both responses **satisfy the consistency contract**.

### 3.3. When both share the same fault

If the root cause is a hot partition, shared storage bottleneck, or network congestion on the same link, sending extra requests can:

- Pile extra load onto the already-overloaded component.
- Lengthen queues.
- Trigger even more timeouts.
- Spark a retry storm.

Hedging only helps with **path diversity and spare capacity**; never assume "turning it on always lowers p99."

## 4. Timeline: a lost response does not mean a failed commit

A write request passes through distinct milestones:

~~~text
Client send
   |
   v
Server receive
   |
   v
Validate condition
   |
   v
Commit / durable decision
   |
   v
Apply / trigger downstream work
   |
   v
Send response
   |
   v
Client receive response
~~~

### 4.1. Timeout between commit and response receipt

~~~text
t1  Server commits reservation.
t2  Server sends success.
t3  Network drops response.
t4  Client times out.
~~~

The client only knows **the outcome is unknown**, not that the request failed.

### 4.2. Hedged request racing the original request

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Node A
    participant B as Node B
    C->>A: Operation K, attempt 1
    Note over A: Processing
    C->>B: Operation K, hedge attempt 2
    B-->>C: Success
    Note over C: Client picks B's response
    Note over A: A may still continue and commit
    A-->>C: Success arrives late or is lost
~~~

If A and B can each apply the same effect independently, **picking B's response** does not undo A's side effect.

### 4.3. Cancelling a network request is not a rollback

When a client calls cancel, closes a socket, or stops awaiting a future:

~~~text
Client cancel -> stops receiving response
~~~

that does not mean:

~~~text
Server rollback -> operation never happened
~~~

The server may already have committed, be about to commit, or keep processing after the client disconnects. Cancellation is a best-effort resource-control signal depending on protocol, not a transaction primitive.

### 4.4. One success response does not shut down every attempt

A winning response only tells you that attempt satisfied success criteria per contract. If other attempts used different `operationId`s, consequences can still follow.

Applications must track **logical operations**, never counting completed futures as business transactions.

## 5. One logical operation and multiple physical attempts

An accurate model:

~~~text
Logical operation:
    opId = RESERVE-2026-0001
    businessKey = EVENT#E01#SEAT#S101
    requestedOwner = U17

Physical attempts:
    attempt 1 -> Node A
    attempt 2 -> Node B
    attempt 3 -> Node C
~~~

Attempts may carry separate transport `requestId`s for tracing, yet must preserve **the same intent identifier** and validated payload.

### 5.1. Count successes per logical operation

If one user clicks reserve seat once:

~~~text
1 logical operation
3 network attempts
1 business outcome
~~~

Never record three successful orders just because three attempts received ACKs.

### 5.2. Attempt identifiers differ from `operationId`

| Field | Purpose | Changes across retry/hedge? |
|---|---|---|
| `operationId` / idempotency key | Identifies one business intent | **No** |
| `attemptId` | Identifies an individual transmission | Yes |
| `traceId` | Correlates tracing flow | Usually kept or linked under same logical trace |
| `businessKey` | Constrained resource such as seat/username | Constant for the intent |
| `payloadHash` | Prevents reusing `operationId` with a different payload | No |
| `leaderEpoch` | Protects current ownership authority | May increment after failover |

### 5.3. Random request IDs per attempt can cause harm

If the server deduplicates using a `requestId` newly generated by the client on each retry, every attempt looks like a brand-new request.

Deduplication must bind to a **stable business intent**, not just the current HTTP request's ID.

## 6. Classifying operations before speculative execution

### 6.1. Decision table

| Operation | Hedging/retry potentially safe? | Conditions and risks |
|---|---|---|
| `GET` immutable data | Usually suitable | Same snapshot/version, zero side effects |
| `GET` eventual data | Potentially suitable | Staleness permitted per contract |
| `GET` requiring linearizability | Only if backup read path obeys protocol | Fastest stale replica may be wrong |
| `PUT K=V` with identical value | Often idempotent at key level | Must not clobber concurrent updates or trigger side effects |
| `DELETE` one key | Potentially state-idempotent | Watch audits/notifications, tombstones/versions |
| `INCREMENT` counter | **Not by default** | Two executions can increment twice |
| `APPEND` event | **Not by default** | Two records/event IDs without dedup |
| `CREATE` with server-generated ID | **Not by default** | Retries can mint two IDs |
| Conditional create with business key | Possible under proper contract | Condition protects resource; handle unknown outcomes |
| Money transfer / charge | **Not by default** | Requires idempotency and TX/provider semantics |
| Send email / SMS | Not by default | May double-send; outbox + dedup |
| Reserve last seat | Only with one authoritative decider | Must never grant two owners |
| Schema/admin DDL ops | Usually do not hedge casually | Migrations/DDL may leave intermediate states |

### 6.2. Idempotent does not mean read-only

A `PUT` writing the exact same value can be state-idempotent:

~~~text
PUT K=42
PUT K=42
~~~

Final state stays `K=42`. Yet triggers, `updatedAt`, audit logs, CDC, or emails can fire twice if implemented that way.

### 6.3. Reads can also carry side effects

`GET` is sometimes misused as:

~~~text
GET /report -> generates a new report
GET /view   -> mandatory view-count increment
~~~

This is no longer a pure read in business effects. Hedging requests can generate multiple reports or double-count views.

### 6.4. Commutative does not mean duplicate-safe

Addition is commutative:

\[
2+3=3+2.
\]

Yet executing "+3" twice changes the result:

\[
x+3+3\ne x+3.
\]

Commutativity helps with reordering; **idempotency** handles repeating the same operation. They are two distinct properties.

## 7. Speculative execution for READs: "fastest" is not always "most accurate"

### 7.1. Two replicas at different freshness levels

~~~text
Primary:   profile version 12
Replica B: profile version 11
~~~

A client just updated a profile to version 12. It hedges a `GET` to B because the primary is slow. B returns version 11 in 3 ms.

If the API promises **read-your-writes**, picking the fastest reply from B violates the contract.

### 7.2. Fastest valid response, not fastest bytes

A read policy may require:

- Replica has reached a minimum revision.
- Query routes via a valid leader/read-index.
- Result belongs to the required snapshot.
- Enough quorum responses arrived to reconcile.
- Never accept replies from a deposed node.

If unmet, a fast reply must still be rejected or waited past.

### 7.3. Hedged quorum reads

Suppose the app needs a 2/3 quorum. It queries A and B; B is too slow, so after a hedge delay it queries C to **substitute for the slow member**.

~~~text
Initial: A + B
Hedge:   C
Read completes when contract's quorum is satisfied.
~~~

The system must still reconcile versions/values per protocol rather than picking any arbitrary single ACK.

### 7.4. Non-idempotent read triggers

A storage read query can trigger cache refreshes or internal read repairs. While usually not independent business side effects, they still consume resources.

Speculative execution increases network, CPU, disk seeks, and read-repair work. Measure **resource amplification** even when business outcomes stay intact.

## 8. Distinguishing speculative reads from speculative writes

### 8.1. Reads

For pure reads:

~~~text
send GET to A
after hedgeDelay, send GET to B
accept first valid response according to consistency requirements
best-effort cancel loser
~~~

Extra cost is mainly resources, read consistency guarantees, and implicit query work.

### 8.2. Writes

For side effects:

~~~text
send INCREMENT to A
after hedgeDelay, send INCREMENT to B
~~~

If two coordinators treat these as two logical commands, the counter increments twice.

### 8.3. "The driver supports speculative execution" is not enough

Check:

1. Does the driver hedge only queries marked idempotent?
2. Must the application explicitly flag queries as idempotent?
3. Can speculative attempts hit different replicas within the same consistency context?
4. What is the maximum number of speculative attempts?
5. How are failures/timeouts surfaced to the client?
6. Could concurrent attempts produce duplicate side effects?

Never assume safety solely from a configuration option's name.

## 9. At-most-once, at-least-once, and exactly-once effects

### 9.1. At-most-once attempt

Do not resend a command after losing a response:

~~~text
Send once -> if response lost, client accepts UNKNOWN
~~~

Prevents the client from deliberately creating extra attempts, yet the operation may or may not have committed. It does not guarantee business success.

### 9.2. At-least-once delivery

Retry until acknowledged or a policy cap is reached:

~~~text
Same message can be delivered more than once.
~~~

Reduces lost work under transient errors, yet requires duplicate handling.

### 9.3. Exactly-once effect

A more useful goal for transactions is:

> One **logical operation** produces its side effect exactly once, even if sent or processed multiple times.

Achieving this typically requires:

- Idempotency key / operation ID.
- Durable dedup state.
- Atomic conditional/transaction with the effect.
- Replay / reconciliation.
- Clear scope and retention.

Never conclude a system provides end-to-end exactly-once merely because a message broker, Raft log, or database advertises a feature called "exactly once."

### 9.4. Boundaries across independent systems

If database mutations and external payment provider calls do not share a single transaction, end-to-end exactly-once requires provider idempotency, outboxes/inboxes, or domain protocols.

## 10. Foundational solution: business-intent idempotency keys

### 10.1. Request example

~~~http
POST /reservations
Idempotency-Key: reserve-T17-O101
Content-Type: application/json

{"eventId":"E01","seatId":"S101","userId":"U17"}
~~~

The client preserves this exact key across all retries/hedges of **the same booking action**.

### 10.2. Key scoping

Keys should be namespaced by context, e.g.:

~~~text
(tenantId, operationType, idempotencyKey)
~~~

Never allow one tenant to use another tenant's key to read back results or interfere with requests.

### 10.3. Payload fingerprint

If the same key arrives with a different payload:

~~~text
opId=R101, seat=S101
opId=R101, seat=S102
~~~

the server must never silently treat the second request as a valid retry of the first.

Persist a canonical payload hash/fingerprint and return a conflict on mismatch. Canonicalization must standardize numeric types, JSON field order, Unicode, optional fields, and all semantically significant fields.

### 10.4. Storing the final outcome

A ledger:

~~~text
Key: (tenantId, opType, operationId)
PayloadHash: H
State: SUCCEEDED
Result: reservationId=R901
~~~

When a later attempt arrives, return the recorded outcome per contract instead of creating a second reservation.

### 10.5. Retention

If a dedup record expires after 24 hours and the client retries at hour 25, the request can be processed as brand new.

Size retention around:

- Real retry lifecycles.
- Business criticality.
- Reconciliation windows.
- Very-late-event risks.
- Privacy/retention policies.

Never pick an arbitrary short TTL for payment idempotency without weighing the cost of late duplicates.

### 10.6. One key must represent one intent

Never reuse one idempotency key across all bookings by the same user. Otherwise, legitimate new intents get mistaken for retries of old actions.

## 11. Idempotency ledger: states and races

### 11.1. State machine for an operation

~~~mermaid
flowchart TD
    A["NOT_SEEN"] -->|"Atomic claim"| B["IN_PROGRESS"]
    B -->|"Commit success"| C["SUCCEEDED"]
    B -->|"Business reject"| D["REJECTED"]
    B -->|"Worker crash / uncertain outcome"| E["RECOVERY_REQUIRED"]
    E -->|"Reconcile committed effect"| C
    E -->|"Verified absent / resume safely"| B
~~~

State names are illustrative. Many systems perform the mutation and store the idempotency result inside **one atomic transaction**, removing the need for a separate persisted `IN_PROGRESS` step.

### 11.2. "SELECT then INSERT" is not enough

Two nodes A and B concurrently:

~~~text
A: GET opId=R101 -> not found
B: GET opId=R101 -> not found
A: process reservation
B: process reservation
~~~

Checking before writing independently creates a **time-of-check/time-of-use race**.

### 11.3. Claims must be atomic

Instead of read-then-write:

~~~text
Conditional INSERT opId=R101 IF ABSENT
~~~

At most one attempt wins the claim per the storage consistency contract. Other attempts read the operation state or wait for the result.

**Yet a claim is not the effect.** If A wins the claim and dies before creating the reservation, the operation can stay stuck `IN_PROGRESS` forever. You need a lease/recovery protocol and a way to verify whether the effect ran.

### 11.4. Atomic ledger + effect

In the ideal case, one transaction can simultaneously:

1. Verify business invariants.
2. Create the reservation.
3. Record `operationId` and terminal outcome.

~~~text
TRANSACTION:
    require seat not owned
    require opId not already completed
    create reservation R901 owned by U17
    mark opId=R101 SUCCEEDED(result=R901)
COMMIT
~~~

Two attempts sharing `operationId` cannot create two reservations when the store genuinely enforces transaction/conditional semantics across that scope.

### 11.5. Idempotency and invariants are two distinct layers

Two different users carry different operation IDs while wanting the same seat `S101`:

~~~text
opId=R101 -> user X -> seat S101
opId=R102 -> user Y -> seat S101
~~~

Deduplication by `opId` **does not prevent double-booking the seat**. You still need a uniqueness/ownership guard on `seatId`.

Conversely, a seat-level uniqueness guard prevents double booking, yet may not handle retries smoothly for the winning user if attempt 1 timed out and attempt 2 hits a conflict without returning the saved outcome.

### 11.6. Terminal outcomes must stay stable

When the same `opId` retries, the service must return the same logical result without inventing a new ID:

~~~text
Attempt 1 -> committed reservation R901, response lost
Attempt 2 -> lookup opId R101 -> returns R901
~~~

### 11.7. Terminal failures differ from transient failures

If the business rejects because the seat is sold, store terminal `REJECTED` per policy. If the database is unavailable, never permanently store `FAILED` as a business outcome when you do not know whether it committed.

## 12. Resources outside transactions: inboxes, outboxes, and reconciliation

### 12.1. The dual-write problem

A service wants to:

~~~text
1. Commit order to NoSQL.
2. Charge payment provider.
3. Send email.
~~~

These run across three distinct systems. A local NoSQL transaction cannot span all three.

### 12.2. Outbox

Inside the order-creation transaction, also write an outbox event:

~~~text
TRANSACTION:
  create Order O101 state=PENDING_PAYMENT
  record operationId=CREATE-O101
  write OutboxEvent EVT-PAY-O101
COMMIT
~~~

A worker picks up the outbox event, calls the payment provider with a stable idempotency key, and updates state. If the worker dies after the provider charges and before checkpointing, retries reuse **the exact same provider idempotency key** or a supported reconciliation API.

### 12.3. Consumer inbox / deduplication

~~~text
Consumer receives eventId=EVT-PAY-O101
IF eventId already handled:
    skip or return stored result
ELSE:
    process and record eventId atomically when possible
~~~

If the inbox marker and effect are written to two separate stores, reconciliation is needed because you cannot assume both commit together.

### 12.4. An event delivered twice can still produce a single correct outcome

~~~text
Message broker: at-least-once delivery
Consumer: idempotent business handling
External provider: stable idempotency key
~~~

This is generally a far more practical architecture than demanding networks and brokers never redeliver messages.

### 12.5. Do not confuse emitting an event with executing a command

If a consumer sees the same **event sharing an identical `eventId`** twice, deduplicate it.

If a user genuinely performs two separate actions—even with identical payloads—they may be **two valid operations**. Never deduplicate purely on payload and silently drop real user actions.

## 13. Conditional writes and compare-and-set protect resources

### 13.1. Principle

An operation like:

~~~text
UPDATE seat=S101
SET owner=U17
ONLY IF owner is absent
~~~

requires storage to evaluate the condition and write as a **single atomic action within supported scope**.

### 13.2. Two-user race

~~~text
Node A -> IF owner absent, claim S101 for X
Node B -> IF owner absent, claim S101 for Y
~~~

If both reach one authoritative source with proper atomicity, at most one request wins the condition. This is vital safety independent of idempotency keys.

### 13.3. Optimistic concurrency

With versions:

~~~text
Read document version=17
Update IF version=17 SET value=newValue, version=18
~~~

Two writers both targeting `version=17` cannot both succeed on a store with true CAS semantics.

### 13.4. Versions/epochs are not plain wall-clock timestamps

Monotonically controlled versions or fencing epochs detect stale owners. Client-supplied wall-clock timestamps can skew or collide, making them unreliable fencing tokens.

### 13.5. LWW does not undo external side effects

Two nodes concurrently write:

~~~text
X claims S101, sends success email
Y claims S101, sends success email
Conflict resolution LWW keeps Y
~~~

The database converging on Y cannot unsend X's email or refund X's charge. Never rely on last-write-wins instead of exclusive reservation locks when invariants demand one winner.

## 14. Fencing epochs: blocking lingering old workers or leaders

### 14.1. Lease scenario

~~~text
t1 Worker A acquires lease for job J101, epoch=41
t2 A hits a 60-second GC pause
t3 Lease expires
t4 Worker B acquires new lease, epoch=42
t5 B starts executing
t6 A wakes up and resumes writing
~~~

With only a TTL lock and no owner check at the target resource, **both A and B can mutate state**.

### 14.2. Fencing tokens

A protocol can attach:

~~~text
WRITE resource J101
ownerEpoch = 42
~~~

The target resource rejects any write with an epoch older than the active epoch and must check authority atomically alongside the mutation.

### 14.3. Execution authority differs from deduplication

- **Idempotency:** prevents the same logical operation from applying its effect twice.
- **Fencing:** prevents an actor holding expired authority from writing.
- **CAS/version:** prevents mutating stale state that already changed.

A workflow may require all three.

### 14.4. Do not overextend Raft's guarantees

A Raft-backed database may elect a single clean leader, yet a deposed worker can still call object storage or a payment provider outside that replication group.

Database consensus **does not automatically fence side effects in external systems**.

### 14.5. Resources that do not support fencing

If a payment provider lacks `ownerEpoch` checks, use provider idempotency keys, durable order state, and reconciliation. Never pretend a local lease turns external APIs into distributed transactions.

## 15. Java: illustrating a threshold-triggered hedged read

Goal: query two **pure-read `GET`** sources; dispatch source B if A has not finished after 80 ms. This is a conceptual sketch, not a production retry library.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

public final class HedgedRead {
    public static <T> CompletableFuture<T> query(
            Supplier<T> replicaA,
            Supplier<T> replicaB,
            Executor ioExecutor,
            ScheduledExecutorService scheduler
    ) {
        CompletableFuture<T> result = new CompletableFuture<>();

        CompletableFuture<T> first =
                CompletableFuture.supplyAsync(replicaA, ioExecutor);

        first.whenComplete((value, error) -> {
            if (error == null) {
                result.complete(value);
            }
            // A's failure does not automatically mean B will fail.
        });

        scheduler.schedule(() -> {
            if (result.isDone()) {
                return;
            }
            CompletableFuture<T> second =
                    CompletableFuture.supplyAsync(replicaB, ioExecutor);
            second.whenComplete((value, error) -> {
                if (error == null) {
                    result.complete(value);
                } else if (first.isCompletedExceptionally()) {
                    result.completeExceptionally(error);
                }
            });
        }, 80, TimeUnit.MILLISECONDS);

        // Caller MUST enforce an overall deadline:
        // result.orTimeout(300, TimeUnit.MILLISECONDS);
        return result;
    }
}
~~~

### 15.1. Intentional limitations of this example

This only demonstrates **scheduling a second attempt and picking the first success**. Production code needs to:

1. Handle all dual-failure races properly; the sketch above can hang if A fails *after* B already failed because A's callback never completes `result` exceptionally.
2. Propagate deadlines and cancellation to underlying network clients.
3. Accept results only if they meet consistency/minimum-revision rules, not just `error == null`.
4. Cap speculative attempts and concurrency.
5. Ensure I/O calls never block indefinitely by using driver timeouts.
6. Measure extra requests and adapt hedge thresholds.
7. Handle executor/scheduler shutdown cleanly.
8. Never use as-is for `POST`/`INCREMENT`/charges.

### 15.2. Why not rely on cancelling `first` for safety?

Even calling:

~~~java
first.cancel(true);
~~~

**`CompletableFuture` cancellation does not reliably halt in-flight I/O or server-side work**. It never rolls back anything committed. For reads, cancellation mainly saves client resources when supported by the driver and transport.

### 15.3. A better option

When your database driver already supports speculative execution with policies, timeouts, idempotence flags, and topology awareness, prefer the official driver mechanism over hand-rolling quorum-unaware hedging routers.

## 16. Java: separating logical commands from transport attempts

A data model passed across attempts:

~~~java
public record ReservationCommand(
        String operationId,
        String tenantId,
        String eventId,
        String seatId,
        String userId
) {
}

public record TransportAttempt(
        String attemptId,
        String targetNode,
        ReservationCommand command
) {
}
~~~

An application retrying properly:

~~~java
ReservationCommand cmd = new ReservationCommand(
        "RESERVE-REQ-101",
        "T17", "E01", "S101", "U17"
);

TransportAttempt first = new TransportAttempt(
        "attempt-a", "node-A", cmd
);
TransportAttempt retry = new TransportAttempt(
        "attempt-b", "node-B", cmd
);
~~~

Here `operationId` and business fields stay constant; `attemptId` and target node vary.

**However**, merely carrying the same `operationId` in Java does not create idempotency. The server must enforce deduplication and business invariants on appropriately consistent storage.

## 17. Pseudocode: an idempotent reservation handler

Suppose storage supports **an atomic transaction** over the operation ledger and seat-ownership record within the chosen key scope:

~~~text
handle(command):
    assert authenticatedPrincipal can reserve command.seatId
    namespace = (command.tenantId, "reserve", command.operationId)
    fingerprint = canonicalHash(command)

    TRANSACTION:
        previous = readOperation(namespace)

        if previous exists:
            if previous.fingerprint != fingerprint:
                return IDEMPOTENCY_KEY_CONFLICT
            return previous.terminalResult

        seat = readSeatForUpdate(command.eventId, command.seatId)

        if seat.owner exists:
            storeOperation(namespace, fingerprint, REJECTED_ALREADY_OWNED)
            return REJECTED_ALREADY_OWNED

        reservationId = deterministicOrAllocatedReservationId()
        updateSeatOwnerAtomically(command.userId, reservationId)
        storeOperation(namespace, fingerprint, SUCCEEDED(reservationId))

    COMMIT
    return storedTerminalResult
~~~

### 17.1. Requires a real transaction scope

Never turn this pseudocode into:

~~~text
GET operation
GET seat
PUT seat
PUT operation
~~~

as four separate calls and claim it is race-free.

If the database lacks atomic transactions across these records, reshape the data model to put the invariant inside one conditional item or build a reconcilable workflow.

### 17.2. One attempt wins, the other reads back

Two attempts sharing `opId`, properly serialized:

~~~text
Attempt A: writes seat+ledger, commits
Attempt B: sees matching ledger, returns same result
~~~

Two attempts with **different `opId`s targeting the same seat**:

~~~text
Attempt X: wins condition, owns seat
Attempt Y: business rejection
~~~

### 17.3. Unknown outcome after a transaction

Even an atomic transaction can commit and lose its response. Clients must retry with the same `opId` or poll status.

### 17.4. Idempotency never replaces authorization

Do not let another user guess an `operationId` and read sensitive outcomes. Dedup lookups must enforce tenant/user scoping and authorization before returning results.

## 18. Cassandra/ScyllaDB: driver speculative execution

### 18.1. Context

Cassandra/ScyllaDB clusters have multiple coordinators and replicas. A client sends queries through a coordinator, which coordinates with required replicas per consistency level and topology.

Drivers can support a **speculative execution policy**: if a query exceeds a latency threshold, the driver fires another execution attempt to a different coordinator. This is a tail-latency optimization—it does not change the underlying semantics of a CQL mutation.

### 18.2. Per-query configuration and policies

Key questions:

- Is the query marked **idempotent**?
- Is speculative execution disabled or enabled by default in your driver version and config?
- Is the delay static or percentile-driven?
- Is the number of speculative executions capped?
- Which coordinator does the driver pick, and does it avoid slow nodes?
- Are consistency level and serial consistency preserved?

Never copy a config snippet without knowing its version and assume defaults match across drivers.

### 18.3. An `UPDATE` setting the same value

~~~sql
UPDATE profiles
SET display_name = 'An'
WHERE tenant_id = 'T17'
  AND user_id = 'U101';
~~~

This **may** be state-idempotent for that field, yet note:

- CQL timestamp semantics, writetime, and reconciliation.
- TTLs if specified or computed.
- Concurrent reads/queries.
- Application/CDC side effects.

Never blindly mark a statement idempotent just because it starts with `UPDATE`.

### 18.4. Counter updates

~~~sql
UPDATE page_views
SET view_count = view_count + 1
WHERE page_id = 'P101';
~~~

A counter increment is **not idempotent**: two executions increment twice. Never enable speculative execution or blind retries for counters.

### 18.5. List append/prepend

Appending an element to a list can create duplicate entries on retry. Using a collection type does not automatically make mutations safe to send multiple times.

### 18.6. LWT / conditional mutations

~~~sql
INSERT INTO username_claims (
    tenant_id, username, owner_id
) VALUES (
    'T17', 'alice', 'U101'
) IF NOT EXISTS;
~~~

LWT ensures at most one value wins under conditional semantics within its scope. Yet if attempt 1 won and lost its response, attempt 2 will see the condition fail.

The application must still check **who won** and whether it matches the retrying operation. Conditional rejection does not automatically equal an idempotent response replay.

### 18.7. Application-level risk

If a service receives three success responses for one command and calls a webhook three times, storage conditional semantics will not save the external side effect. Bind external effects to a deduplicated operation ledger/outbox.

## 19. MongoDB: retryable writes are not a license to send writes twice casually

### 19.1. Driver retryable writes

MongoDB supports **retryable writes** for eligible operations and topologies. Drivers attach session and statement/transaction identifiers so the server recognizes a driver retry of the same logical write.

That differs from application code explicitly calling:

~~~javascript
await db.collection("counters").updateOne(
  { _id: "P101" },
  { $inc: { value: 1 } }
);

// Application treats timeout as failure
// and fires a second independent updateOne.
await db.collection("counters").updateOne(
  { _id: "P101" },
  { $inc: { value: 1 } }
);
~~~

Because these are two distinct commands lacking a logical-operation contract, the counter can increment twice.

### 19.2. Do not conflate retries across two layers

~~~text
Driver retries within retryable-write/session semantics
    is different from
Application calling an API a second time as a new business operation
~~~

If an application wraps multiple retry layers, know whether the driver already retried internally when assessing amplification and unknown outcomes.

### 19.3. Transaction callbacks can re-run

Driver helpers retry transaction callbacks on eligible transient errors. If the callback mutates MongoDB and also calls email/payment APIs:

~~~text
transaction callback:
    update order
    charge external provider
~~~

re-running the callback repeats external side effects. Never put non-rollbackable side effects inside callbacks just because they appear "inside a transaction."

### 19.4. Unique indices and idempotency

A unique index on `(tenantId, operationId)` can back dedup storage. Still, you need atomicity between ledger and business mutation, or a recoverable workflow if the two writes live in separate transaction boundaries.

### 19.5. Sharded clusters

When mutations and ledgers span shards, transaction, retry, and failover behavior differs from single-document operations. Check transaction scope, write concern, read concern, and session rules for your deployment.

## 20. DynamoDB: conditional writes, transactions, and multi-Region

### 20.1. Conditional `PutItem`

An item:

~~~text
PK = IDEMPOTENCY#T17#RESERVE-101
~~~

created with:

~~~text
ConditionExpression: attribute_not_exists(PK)
~~~

is atomic for that single item within API bounds, ensuring two attempts cannot both create the marker.

### 20.2. A marker alone is not enough

~~~text
Attempt A creates marker.
Attempt A crashes before writing reservation.
Attempt B sees marker, refuses to process.
~~~

Without a recovery protocol, the logical operation hangs permanently despite never applying its effect.

### 20.3. `TransactWriteItems`

Within DynamoDB's supported scope, use a transaction to:

~~~text
Put idempotency result/claim with condition
Update seat if unowned
Put reservation
~~~

Verify API limits and constraints, as not every item group or deployment mode supports identical semantics.

### 20.4. `ClientRequestToken`

DynamoDB's transactional APIs support a **client request token** for idempotency within a **service-defined time window**.

Never treat that token as eternal business deduplication. If retries occur past the window or across distinct transactions, keep a domain operation ledger when required.

### 20.5. GSIs cannot arbitrate uniqueness

GSIs are eventually consistent, so two attempts querying a GSI concurrently can both observe no claim. Perform conditional writes on the authoritative base key instead of read-before-write via a GSI.

### 20.6. Global Tables

Under eventual multi-Region modes, a conditional write succeeding in Region A does not stop Region B from simultaneously accepting a conflicting claim on its local replica.

If one global winner is required, choose a consistency mode/architecture with matching guarantees, a single authority, or an escrow/quota model. LWW conflict resolution cannot undo external side effects already sent to two winners.

## 21. Redis: `SET NX`, `INCR`, Lua, and lock TTLs

### 21.1. `SET NX` as a claim

~~~text
SET op:RESERVE-101 IN_PROGRESS NX PX 30000
~~~

One process wins the claim inside Redis at that instant, yet you cannot infer the whole downstream effect ran exactly once.

### 21.2. TTL expires before work completes

~~~text
t1 A succeeds SET NX, takes 40 seconds
t2 30-second TTL expires
t3 B also succeeds SET NX
t4 Both A and B continue executing
~~~

This is why TTL locks **do not replace fencing**.

### 21.3. Lua atomically updates state inside Redis

A Lua script can check a marker and update a counter in **one atomic execution within a single Redis node/hash slot**:

~~~lua
-- KEYS[1] = dedup marker
-- KEYS[2] = counter
-- ARGV[1] = operationId, for auditing if needed
if redis.call("EXISTS", KEYS[1]) == 1 then
    return 0
end
redis.call("SET", KEYS[1], ARGV[1])
redis.call("INCR", KEYS[2])
return 1
~~~

This can prevent duplicate updates within one Redis primary executing scripts sequentially. Still watch out for:

- Hash-slot rules for multi-key scripts in Redis Cluster.
- Marker retention and eviction policies.
- Redis durability, replication, and failover potentially affecting persisted state.
- Lua atomicity never extending to external payment providers or other databases.

### 21.4. Redlock/leases are not business transactions

Redis-based distributed locks carry specific assumptions and limitations. Critical effects still demand fencing, idempotency, and reconciliation.

## 22. Consensus/leader-based NoSQL: only one owner may commit

### 22.1. Split-brain perception

Network partition:

~~~text
Old leader A (epoch 41) | New leader B (epoch 42)
~~~

A may not realize it lost leadership yet, but if the protocol demands a quorum, A cannot commit new entries without a majority.

### 22.2. Speculative execution must never bypass the leader

If a client sends the same mutation to A and B hoping "whichever responds faster wins," drivers/routers must ensure only the authoritative path commits per protocol.

Never call physical replicas directly and pick a winner by response time.

### 22.3. Operation IDs inside replicated logs

Even though Raft/Paxos commits a single consistent log order, two commands:

~~~text
index 101: INCREMENT counter
index 102: INCREMENT counter
~~~

can both commit validly. Consensus protects log agreement—**it does not automatically know both entries came from one user action**.

### 22.4. Deduplication is a state-machine concern

If the state machine records processed operation IDs and checks them on apply, two log entries sharing an `opId` produce one effect within durable dedup state.

If deduplication lives only on the client, failover can make the client resend to a new leader and commit a duplicate command.

### 22.5. Stale follower reads

A hedged read hitting a lagging follower can return stale data. Evaluate `ReadIndex`, leases, read quorums, and session guarantees before using "first response wins."

## 23. Multi-layer retries: attempt amplification

A request may be retried by:

~~~text
Mobile SDK
   |
   v
API Gateway / Proxy
   |
   v
Backend service
   |
   v
Database driver
   |
   v
Database coordinator
~~~

If each of the first four layers tries up to three times, leaf attempts **in the worst case** can hit:

\[
3^4=81.
\]

This is an upper bound in a simple model assuming full nested retries, not a default of any framework.

### 23.1. Total deadline

~~~text
Client overall deadline = 2 seconds
Gateway remaining budget -> Backend
Backend remaining budget -> DB driver
~~~

Never give every layer its own 2-second timeout and three retries, stretching the total experience to tens of seconds.

### 23.2. Who owns retries?

For each operation, specify:

- Does the driver auto-retry?
- Does the service retry at the application layer?
- Does the gateway retry `POST`?
- Does the mobile client retry after resuming from background?
- Could late retries fire after the user left the page?

Avoid letting every layer decide independently to hedge/retry without sharing budgets.

### 23.3. Retry amplification

A key metric:

\[
\text{AttemptAmplification}=
\frac{\text{physical attempts}}
{\text{logical operations}}.
\]

For example, 10,000 intents generating 12,000 network attempts:

\[
12,000/10,000=1.2.
\]

The system adds 20% extra attempts on average. Watch this alongside p99 and request failure rates.

### 23.4. Retry storms

When the database slows down, many clients retrying at exactly 100 ms:

~~~text
DB slow -> client timeout -> synchronized retry -> DB slower
~~~

Exponential backoff with jitter, token retry budgets, circuit breakers, and admission control prevent amplification loops.

### 23.5. Hedging and retries both enabled

A query allowing three retries where each attempt hedges across two replicas can fire many physical queries for one intent. Bound **the combined attempt budget** rather than configuring each policy in isolation.

## 24. Picking hedging thresholds: latency vs. cost

### 24.1. Never hedge every `GET` immediately

Always sending every `GET` to two replicas at `t=0`:

~~~text
10,000 logical GETs
20,000 physical GET attempts
~~~

nearly doubles read workload even when most requests were already fast.

### 24.2. Hedge after a threshold

Example:

~~~text
Request A starts at t=0
If no valid response at t=100 ms:
    start B
When one response satisfies read contract:
    finish logical request
~~~

If only 5% of `GET`s are still pending at 100 ms and each fires one hedge, extra attempts stay around 5% under steady state, before factoring other conditions.

### 24.3. Static thresholds vs. dynamic percentiles

- **Fixed delay:** easy to explain, yet does not adapt when environment latency shifts.
- **Percentile-based delay:** uses endpoint/cluster p95/p99 to hedge only outlier slow requests.
- **Adaptive:** accounts for current load, request type, replica health, and extra-attempt caps.

Never use one 100 ms threshold for both a 2 ms cache `GET` and a 3-second analytics query.

### 24.4. Pick independent destinations

Hedging works better when the second path avoids the slow source:

~~~text
Attempt A -> Replica in AZ1
Attempt B -> Another replica in AZ2
~~~

Cross-AZ/Region hops carry their own cost and consistency implications. Never route to a Region barred by data residency solely for speed.

### 24.5. Cap attempt counts

Illustrative policy:

~~~text
Operation type: eligible pure read
Hedge threshold: endpoint-specific p95
Maximum hedges: 1
Overall deadline: 500 ms
Extra load budget: <= 5% normal traffic
Disable on overload / unhealthy replica pool
~~~

Thresholds are illustrative; benchmark against your system's capacity.

### 24.6. Probabilities are not independent

Suppose one replica is slow with probability \(p\). Only under an **ideal independence** model does the probability of both paths being slow approximate \(p^2\).

In production, slowdowns correlate: shared hot data, shared storage, shared network, or regional incidents. Never rely on \(p^2\) math to promise hedged SLOs.

### 24.7. Do not let hedging hurt other requests

Hedging can lower p99 for hedged calls while raising QPS and stretching p99 for everything else. Measure the entire service and all tenant groups, not just winning-request latency.

## 25. Characteristic race conditions

### 25.1. Race: first attempt commits, second also commits

~~~text
A: commits INCR K
B: commits INCR K
Client sees B success
~~~

If `K` is an un-deduplicated counter, it increments twice. Picking B at the client fixes nothing.

### 25.2. Race: cancellation arrives after commit

~~~text
A: commits
Client: cancel A
A: receives cancel too late
~~~

Cancellation never rewinds a committed log.

### 25.3. Race: idempotency marker written before effect

~~~text
A: claim operationId
A: crashes
B: sees claim, refuses
~~~

No duplicate effect occurs, yet the operation can stall forever. You need recovery and a `PENDING` state with deadlines or an idempotent workflow.

### 25.4. Race: effect written before idempotency marker

~~~text
A: charges payment
A: crashes before writing marker
B: marker absent, charges again
~~~

This is a severe bug; marker and effect must share a transaction or use provider idempotency, outboxes, and reconciliation.

### 25.5. Race: owner lease expires

~~~text
A: processing with old lease
B: acquires new lease
A and B: write to downstream
~~~

Fencing/epochs at the target resource must block the stale owner from mutating further.

### 25.6. Race: read from stale replica wins

~~~text
GET replica B -> version 9 in 3 ms
GET leader A  -> version 10 in 40 ms
Client chooses B
~~~

If `minimumVersion=10`, the fastest reply is invalid.

### 25.7. Race: duplicate event with different IDs

A producer bug re-emits the same business event while generating a new `eventId`:

~~~text
eventId=E1001, order=O101, action=CHARGE
eventId=E1002, order=O101, action=CHARGE
~~~

Deduplicating by `eventId` misses the duplicate logical operation. Add a stable business operation ID and explicitly define which events may repeat.

## 26. Proper behavior when outcomes are unknown

### 26.1. Three states to separate

~~~text
SUCCEEDED:
    Commit proof exists per contract.

REJECTED:
    Business condition authoritatively rejected.

UNKNOWN / PENDING:
    Cannot determine commit status from available responses.
~~~

### 26.2. Never turn `UNKNOWN` into `FAILED`

If the UI displays "payment failed" when the provider already charged, users will retry with another method and get charged twice.

A safer UX:

~~~text
Payment is being verified.
Do not submit a new payment request.
You can check status using transaction ID O101.
~~~

### 26.3. Status endpoints must read fresh enough data

If `POST` committed yet `GET /operations` hits an eventual search index missing the record, the status endpoint must never assert "does not exist" as a final verdict.

Read from an authoritative source, enforce a minimum revision, or query a transaction status ledger.

### 26.4. Reconciliation

After a timeout, the service can reconcile:

1. Look up `operationId`.
2. Query the business resource by authoritative key.
3. Query the external provider if applicable.
4. Check outbox/inbox and terminal events.
5. Transition to a final state only with proper evidence.

### 26.5. Never sleep indefinitely waiting for outcomes

An operation can stay `PENDING` for hours if a worker stalls. Maintain retry schedules, dead-letter/exception queues, timeout SLAs, and clear human/automated ownership for reconciliation.

## 27. Concurrency protection when one operation runs in parallel

### 27.1. A local lock is insufficient without durable state

A process-local mutex:

~~~java
synchronized (this) {
    process(operationId);
}
~~~

only serializes threads sharing that object in one JVM. It does not lock Node B on another host.

### 27.2. Distributed claims

A conditional item in storage can record which worker owns an operation. It still needs:

- Owner identity.
- Epoch or version.
- Lifecycle state.
- Lease/retry deadline if using leases.
- Protocol-compliant atomic transitions.

### 27.3. Concurrent same-operation attempts

When two attempts carry the same `opId`:

~~~text
A claims IN_PROGRESS epoch 8
B gets ALREADY_IN_PROGRESS
~~~

B need not block synchronously forever; it can return `PENDING`/`Retry-After` or poll status per API.

### 27.4. Claim expiry and takeover

After A loses its lease, B can take over with epoch 9. Still, A may remain alive and keep running. Never rely on "A must be dead" to let B execute side effects without fencing.

### 27.5. Dedup caches vs. authoritative sources

An in-memory cache avoiding ledger lookups on every attempt is just an optimization. Across cache evictions or restarts, **a durable authoritative source** must still guard uniqueness and terminal outcomes.

### 27.6. Hot idempotency keys

An `opId` spammed by thousands of client retries can become a hot item. Use backoff, per-operation rate limits, and status polling/coalescing—never scatter ownership of one `opId` across 16 random owners.

## 28. Reads with indirect side effects and cancellation limits

### 28.1. Queries can burn resources after the client returns

A speculative query abandoned at the client keeps running on the server:

~~~text
Coordinator scans 1 million rows.
Client uses another replica's result.
Server scan continues for some time.
~~~

Client success charts look great while backend I/O doubles.

### 28.2. Cancellation spans multiple layers

- Cancel future at client.
- Tear down HTTP/gRPC stream.
- Driver sends cancel signal to coordinator.
- Coordinator cancels subqueries.
- Storage engine stops scanning.

Layers do not share identical semantics or halt work instantaneously.

### 28.3. Streaming responses

For streaming queries:

~~~text
Attempt A: already streamed 500 items
Attempt B: starts hedge
~~~

You cannot arbitrarily stitch half a stream from A onto B without a snapshot, cursor, or version contract—data can duplicate, skip, or reorder.

### 28.4. Races between query updates and stale reads

Attempt 1 reads an older snapshot; a hedged attempt reads a newer snapshot. Taking the fastest reply can make UI state occasionally jump backward without a minimum-revision or monotonic-reads policy.

### 28.5. Read-only at the API does not guarantee pure read in business logic

An endpoint `/reports/latest` might generate a report if missing. That is **read-or-create** with an implicit mutation; hedging requires deduplicating the creation path, not just trusting the HTTP `GET` verb.

## 29. SLOs/SLIs should measure logical operations

### 29.1. A single successful attempt is not enough

Suppose one logical reservation fires three attempts; two return 200 and create two records. **The logical outcome is wrong**, not two successes.

### 29.2. Metrics

~~~text
logical_operations_total{kind,outcome}
physical_attempts_total{kind,reason,target}
hedged_attempts_total{kind,target}
retries_total{kind,reason}
duplicate_attempts_detected_total{kind}
duplicate_effects_detected_total{kind}
idempotency_conflicts_total{kind}
unknown_outcomes_total{kind}
reconciliation_pending_operations{kind}
request_duration_seconds_bucket{kind,le}
logical_operation_duration_seconds_bucket{kind,le}
~~~

Names are illustrative, not mandatory product standards.

### 29.3. Distinguish four measurements

| Measurement | Question |
|---|---|
| Physical attempt rate | How many requests hit the backend? |
| Logical operation success | How many business intents got the right outcome? |
| End-to-end latency | How long until the user's intent finishes? |
| Effect cardinality | How many side effects did one intent actually produce? |

### 29.4. Quantitative example

~~~text
10,000 logical GET requests.
500 GETs are hedged, each adding one attempt.
All logical GETs succeed per read contract.
~~~

Physical attempts:

\[
10,000+500=10,500.
\]

Attempt amplification:

\[
10,500/10,000=1.05.
\]

That adds 5% physical query volume in this example.

### 29.5. Net efficiency

Evaluate:

- How much did logical p95/p99 latency drop?
- How much did total CPU, I/O, and network rise?
- Did throttling or timeouts rise for other tenants?
- Did extra attempts actually help when a replica was genuinely slow?
- Did any duplicate side effects occur?

Never keep hedging enabled merely because one client p99 chart looks prettier while the cluster is overloading.

## 30. Runbook when duplicate side effects appear

### 30.1. Scope the blast radius

Collect:

~~~text
operationIds affected
business resources affected
time window
clients/regions/tenants
attempt counts
driver retry/hedge settings
downstream effect IDs
~~~

Never dump PII, payment cards, or secrets carelessly into logs.

### 30.2. Stop further duplicates

Depending on the situation:

- Disable or limit speculative writes.
- Block retries on non-idempotent endpoints.
- Rate-limit hot operations.
- Switch sensitive operations to fail-closed when lacking authority.
- Pause consumers emitting duplicate events if a safe plan exists.

### 30.3. Separate duplicate attempts from duplicate effects

Two `GET` requests are rarely an incident. Two `CHARGE` side effects on one order are a critical incident.

### 30.4. Reconcile from authoritative sources

Join logical operations across:

~~~text
operationId -> attempts -> commits -> external effects
~~~

Never rely on an eventual cache or search index to conclude an actual transaction did not happen.

### 30.5. Compensate cleanly

For a double charge, policy may require a refund. A refund is a new operation needing its own idempotency, audit trail, and reconciliation—never erase transaction history and pretend nothing happened.

### 30.6. Find the root cause

Trace whether duplicates came from:

- Client layer.
- Gateway retrying `POST`.
- Service retrying after timeouts.
- Driver speculative execution.
- Queue redelivery.
- Consumer restarts.
- Lease expirations.
- Mismatches between operation IDs and payloads.

### 30.7. Permanent remediation

Add proper atomic dedup, business conditions, fencing, transactions, or outboxes. Write fault-injection tests before re-enabling retry or hedging policies.

## 31. Distributed fault testing for speculative execution

### 31.1. Test topology

Suppose:

~~~text
Client -> Gateway -> Service A/B -> NoSQL cluster
                            |
                            v
                     External provider
~~~

Every logical operation carries an `operationId`, and each attempt carries its own `attemptId` for tracing.

### 31.2. Test matrix

| Scenario | Fault injected | What to verify |
|---|---|---|
| Slow Replica A | Delay A 500 ms | Hedged read to B cuts latency, meets consistency |
| Both A and B slow | Delay both | Extra load causes no retry storm |
| A commits, response lost | Drop response post-commit | Retry with same `opId` creates no duplicate effect |
| B commits faster than A | Launch concurrent attempts | At most one logical outcome |
| Both A and B receive request | Duplicate delivery | CAS/ledger guarantees one winner |
| Cancel after commit | Client aborts socket | Never assume rollback |
| Leader election mid-write | Deliberately fail leader | Unknown outcome reconciled |
| Stale follower | Delay replication | Hedged read never returns below minimum revision |
| Consumer restart | Crash after effect, before checkpoint | Event replay creates no duplicate effect |
| Lease expiry | Pause old worker | Fencing blocks old worker |
| Dedup record near TTL | Late retry | Retention/policy prevents invalid new transaction |
| Stale directory route | Delay owner epoch update | Stale owner rejected |
| Payment provider timeout | Commit succeeds, ACK lost | Reconciliation / provider idempotency handles cleanly |
| 1,000 clients retry together | Synchronized retries | Backoff/jitter, rate limits, and capacity hold |

### 31.3. Injecting post-commit faults is critical

Testing only "network fails before server receives request" is insufficient. Test at this exact point:

~~~text
Server commit
     |
     X  drop ACK here
     |
Client retry
~~~

This is one of the hardest-to-spot sources of duplicate effects in normal operation.

### 31.4. Test invariants

Examples:

~~~text
For each operationId:
    terminal business result is stable
    no more than one logical charge

For each (eventId, seatId):
    confirmed owner count <= 1

For each lease-controlled resource:
    old epoch cannot commit after new epoch takes authority
~~~

Verify invariants against **authoritative state**, not HTTP 200 counts.

### 31.5. Measure performance and correctness together

Run workloads with:

- No hedging.
- Hedge after p95 with max 1 attempt.
- Hedge at p99 threshold.
- Hedge under overload.

Measure p99 latency, logical success, extra attempts, read/write pressure, timeouts, and duplicate effects. Any policy that runs faster while breaking business outcomes must be rejected.

### 31.6. Testing safety

Fault injection can disrupt systems and trigger real side effects. Use isolated test environments, synthetic data, payment sandboxes, proper authorization/guardrails, and rollback plans. Never break production without approval.

## 32. Design checklist before enabling retries or hedging

### 32.1. Define the operation

- What is the logical operation?
- Does it mutate state or trigger external side effects?
- Can two attempts execute concurrently?
- Does the invariant scope cover a key, partition, shard, Region, or external system?

### 32.2. Define the authoritative source

- Which node/leader/quorum may commit?
- Is there a conditional write or transaction with the right scope?
- Are owner epochs and fencing enforced on failover?
- If multiple Regions accept writes, is there proper global ordering or authority?

### 32.3. Define the duplicate contract

- Does `operationId` stay stable across all attempts?
- Are canonical payloads / fingerprints verified?
- Are dedup results durable and retained long enough?
- Are marking and effect atomic or backed by recovery?
- Do external providers support idempotency keyed by `operationId`?

### 32.4. Define the retry policy

- Which errors are strictly retryable?
- Are post-send timeouts treated as unknown outcomes?
- What is the combined attempt budget?
- What is the user-facing total deadline?
- Are backoff/jitter and overload rate limits configured?

### 32.5. Define the read contract

- Is `GET` truly a pure read?
- Are reads eventual, bounded-staleness, or linearizable?
- Does "fastest response" verify minimum version or quorum?
- Which replicas may serve requests per Region and data residency?

### 32.6. Define observability

- Do logs/traces link logical operations to physical attempts?
- Are duplicate effects and unknown outcomes metered?
- Do dashboards show latency both before and after hedging?
- Do alerts fire when reconciliation queues back up?

## 33. Common misconceptions

| Misconception | Reality |
|---|---|
| Timeout proves server never executed | Server may have committed before response was lost |
| Client cancel triggers server rollback | Cancellation is usually best-effort, not transaction rollback |
| Two replicas holding copies means two business ops | Replication differs from duplicate execution |
| Hedging is only ever for reads | Some systems allow broader speculative attempts, requiring side-effect guards |
| Hedged `GET`s are always safe | `GET`s may hide side effects or return stale data violating contracts |
| Fastest response is always best | Responses must meet consistency / minimum revision rules |
| Identical `PUT` is always safe | Triggers, audits, timestamps, and concurrency alter semantics |
| Commutative means idempotent | Adding twice does not equal adding once |
| Retrying `INCREMENT` is safe because DB has quorum | Quorum happily commits two valid commands |
| Consensus deduplicates all user actions | Two log entries with identical payloads can both apply |
| Driver retryable writes protect app retries | Two independent API calls can be two logical writes |
| Seat CAS replaces `opId` | CAS guards seat ownership, not replaying retry results |
| `opId` dedup replaces unique constraints | Two distinct `opId`s can still contend for the same resource |
| `SET NX` then effect equals an atomic transaction | Worker can crash after claiming and before applying effect |
| Effect before marker then adding marker is safe | Crashing in between causes duplicates |
| Redis lock TTL guarantees old worker stopped | Pause-then-resume creates a stale worker |
| Checking epoch before writing is enough | Non-atomic check-then-write still has a race |
| Two Regions' local conditional writes are globally unique | Eventual multi-Region setups allow concurrent local winners |
| Once one attempt succeeds, all others have stopped | Losers may still be running or already committed |
| Driver speculative execution fits every CQL statement | Must check idempotency, consistency, and query type |
| Enabling hedging always improves p99 safely | Extra load can harm the cluster or other tenants |
| Max 3 retries per layer means 3 attempts total | Nested retries multiply attempt counts |
| Exactly-once message delivery equals exactly-once effect | Still needs transactional dedup and external idempotency |
| Deduplicating by payload is enough | Two genuinely new intents can share identical payloads |
| Short dedup record TTL is always fine | Late retries can trigger fresh duplicate effects |
| 409 on retry proves someone else won | Your own prior attempt may have won the claim |
| Monitoring HTTP 200 is enough | Track logical outcomes and effect cardinality |
| Systems only need HA, not reconciliation | Unknown outcomes and external effects require reconciliation |

## 34. Exercise 1 — Two nodes processing one command

A client sends:

~~~text
INCREMENT viewCount for PAGE#P101
~~~

Network trace:

~~~text
Attempt A reaches Node A at t=0.
Attempt B reaches Node B at t=100 ms.
Node B returns OK at t=120 ms.
Node A returns OK at t=300 ms.
~~~

Answer:

1. Without deduplication, how many times can the counter increment?
2. Does the client ignoring A's response roll A back?
3. If the operation were `PUT viewCount=100`, would the same state risk remain?
4. If `PUT` emits an audit event, what risk remains?
5. What changes are needed so one logical increment produces one effect?

## 35. Exercise 2 — Distinguish retry, hedge, and quorum read

Given three scenarios:

~~~text
A. Client waits for A to time out, then sends to B.
B. Client sends to A, waits 80 ms, then sends to B while A hasn't answered.
C. Coordinator sends to A+B, waiting for enough results to reach R=2.
~~~

1. Which type is each of A, B, and C?
2. Which can have concurrent attempts?
3. In C, can it immediately accept the first reply from A alone?
4. If one replica is stale, how does the consistency contract decide?
5. Which scenarios increase resource amplification?

## 36. Exercise 3 — Computing attempt counts from nested retries

An API traverses four layers; each layer allows up to three attempts (including the first), and each can invoke the next layer multiple times.

1. In the simple worst-case model, how many leaf attempts occur?
2. Why might this worst-case number not occur in normal requests?
3. Design a **shared deadline**.
4. Assign retry ownership to only one or two layers to cut amplification.
5. If the driver also hedges across two replicas per leaf attempt, how does the upper bound change?

**Hint:** Do not add 3 four times when nested retries multiply.

## 37. Exercise 4 — Timeout after commit

~~~text
t0: POST reserve S101, opId=RESERVE-101
t1: Database commits reservation R901
t2: Response lost
t3: Client times out
t4: Client retries with opId=RESERVE-101
~~~

1. At t3, which status is accurate: `REJECTED`, `FAILED`, or `UNKNOWN`?
2. What must the server store in the operation ledger?
3. Which `reservationId` should attempt 2 return?
4. If querying an eventual search index does not show `R901`, may a new reservation be created?
5. If the client generates a new `opId` at t4, what risk arises?

## 38. Exercise 5 — One seat, two distinct intents

~~~text
Client X -> opId=R101, seat=S101, owner=X.
Client Y -> opId=R102, seat=S101, owner=Y.
~~~

1. Does deduplicating by `opId` prevent both from succeeding?
2. Which invariant must be protected on the business key?
3. With conditional write `IF owner absent`, what is the valid outcome?
4. If winner X timed out, retried with `R101`, and saw condition failed, how do we know X won?
5. Why doesn't LWW fix two confirmation emails already sent?

## 39. Exercise 6 — Designing an operation ledger

Define the logical schema:

~~~text
Operation(
  tenantId,
  operationType,
  operationId,
  payloadHash,
  status,
  result,
  ownerEpoch,
  createdAt,
  updatedAt
)
~~~

1. Pick the unique key.
2. When `opId` matches yet `payloadHash` differs, what must be returned?
3. When two nodes claim concurrently, which atomic storage primitive is needed?
4. How should an `IN_PROGRESS` record stuck due to a crash be handled?
5. How long must `SUCCEEDED` be retained?
6. If the business effect lives in a separate store, why is a standalone marker insufficient?

## 40. Exercise 7 — Fencing and expired leases

~~~text
Worker A holds job J101 epoch=12, 30-second lease.
A pauses for 40 seconds.
Worker B is granted epoch=13.
Both A and B send UPDATE job status.
~~~

1. Can two workers execute code simultaneously?
2. Why doesn't a Redis lock TTL stop A?
3. What condition does the target resource need to reject epoch 12?
4. What race arises if epoch checking and writing occur in two separate calls?
5. If A calls an external API lacking fencing support, how are idempotency and reconciliation used?

## 41. Exercise 8 — Stale hedged reads

A client just wrote `profile version=12` and requires `GET` to satisfy read-your-writes:

~~~text
Replica A returns version=12 after 80 ms.
Replica B returns version=11 after 5 ms.
~~~

1. Is a "first response wins" policy valid here?
2. What must the minimum revision be?
3. If B answers early below the minimum revision, what should happen?
4. How does a quorum read differ from fastest-success?
5. Should a hedge be routed to a Region violating data residency?

## 42. Exercise 9 — Cassandra counters and speculative execution

A system runs CQL:

~~~sql
UPDATE page_views
SET view_count = view_count + 1
WHERE page_id = 'P101';
~~~

The app enables speculative executions in the driver.

1. Is this operation idempotent?
2. If two coordinators execute it, how many times can the counter increment?
3. Does `QUORUM` consistency automatically deduplicate two logical mutations?
4. Propose an `eventId` + sharded counter or deduplicated aggregate model.
5. Which types of CQL operations require extra caution with retries?

## 43. Exercise 10 — MongoDB retryable writes

A MongoDB driver has retryable writes enabled in a supported configuration. The application catches a timeout and manually calls another `updateOne` with `$inc` as a brand-new command.

1. Why are driver retries and application retries not always equivalent?
2. What role does session/statement identity play in retryable writes?
3. If two `updateOne` calls act as two new logical commands, can the counter increment twice?
4. If a transaction callback calls a payment provider, what risk do callback retries carry?
5. Propose a domain-level operation ledger.

## 44. Exercise 11 — DynamoDB conditional writes

An application creates:

~~~text
PK=IDEMPOTENCY#R101
state=IN_PROGRESS
~~~

via conditional `PutItem`.

1. How does this prevent two attempts from both creating the marker?
2. Why doesn't a standalone marker protect the reservation effect?
3. Design a suitable `TransactWriteItems` if keys sit within supported transaction bounds.
4. If a transaction retries past the API's idempotency window, what mechanism is needed?
5. If eventual Global Tables receive two concurrent conditional writes in different Regions, can global uniqueness be assumed?

## 45. Exercise 12 — Redis locks and Lua scripts

A system runs:

~~~text
SET lock:payment:O101 "A" NX PX 30000
charge provider
DEL lock:payment:O101
~~~

1. What risk arises if Worker A pauses longer than 30 seconds?
2. If A runs `DEL` after B acquired the lock, what bug occurs?
3. Why should a compare-owner token be checked when releasing locks?
4. A Lua script protects atomicity inside Redis, yet does it span the payment provider?
5. Which logical order/payment intent should the provider idempotency key bind to?

## 46. Exercise 13 — Queue redeliveries

A worker receives `eventId=EVT101`:

~~~text
Read event.
Update database.
Crash before acknowledging message.
Broker redelivers EVT101 to another worker.
~~~

1. Why can redelivery be normal broker behavior?
2. If the event creates an audit record with a random ID every time, what is the risk?
3. Design inbox deduplication keyed by `eventId`.
4. How must dedup markers and effects coordinate via transactions or reconciliation?
5. If the same business operation was emitted as both `EVT101` and `EVT102`, is `eventId`-only dedup still enough?

## 47. Exercise 14 — Choosing hedge delays

A `GET` endpoint has:

~~~text
10,000 logical requests/minute.
95% finish before 80 ms.
5% still pending after 80 ms.
Each pending request hedges at most once.
~~~

1. Roughly how many extra attempts occur if this distribution holds steady?
2. Roughly what is the attempt amplification?
3. If two replicas share a storage bottleneck, will hedging reliably lower p99?
4. When QPS nears capacity limits, how should the policy adapt?
5. Why should you measure latency for non-hedged tenants as well?

## 48. Exercise 15 — Testing end-to-end idempotency

An application runs:

~~~text
Create order -> Outbox -> Consumer -> Payment provider -> Email
~~~

Design fault tests for:

1. Order commits, response lost.
2. Outbox event delivered twice.
3. Consumer dies right after charging.
4. Payment provider response times out.
5. Email provider sends successfully, response lost.
6. Old and new workers run concurrently after lease expiry.

For each fault, specify `operationId`/idempotency keys, marker storage, `UNKNOWN` handling, and reconciliation.

## 49. Exercise 16 — Tracing attempts

You observe:

~~~text
operationId=R101
attempt=A status=timeout duration=800ms
attempt=B status=success duration=120ms
attempt=C status=canceled duration=200ms
~~~

1. Can you conclude A did not commit?
2. Can you conclude C created zero effects?
3. Which logs, traces, and ledgers must be checked to confirm?
4. Why doesn't attempt success count substitute for logical outcome?
5. Propose metrics to protect SLOs and track duplicate effects.

## 50. Exercise 17 — Analyzing a duplicate-charge incident

A deployment enables gateway `POST` retries, DB driver speculative execution, and worker retries. Over 10 minutes:

~~~text
Logical payment operations:  25,000
Physical API attempts:       34,000
Provider charge records:     25,170
Duplicate charge candidates:    170
~~~

1. Compute attempt amplification.
2. Why might 25,170 provider charges not equal 25,170 successful logical payments?
3. Can you immediately assume all 170 are genuine duplicates?
4. Write a runbook for scoping and reconciliation.
5. Propose which retry layers to disable or cap.
6. Design a domain idempotency + provider idempotency + outbox solution.
7. List fault-injection tests to pass before re-enabling.

## 51. Summary

**Speculative execution** such as hedged requests or speculative retries cuts the impact of slow paths. Yet **multiple attempts of the same logical operation** can run concurrently, continue past cancellation, and even commit the same side effect multiple times.

Principles to remember:

1. **Timeouts are not proof of failure.** Servers may commit before responses are lost.
2. **Hedging differs from sequential retries and from replication.** A speculative request is an extra client/driver execution, not an internal storage replica copy.
3. **Picking one response at the client does not stop other attempts.** Cancelling futures/sockets is not a rollback.
4. **Speculative reads must honor consistency contracts.** The fastest stale replica returns wrong data when endpoints require read-your-writes, minimum revisions, or linearizability.
5. **Non-idempotent writes need special protection.** Increments, appends, creates with fresh IDs, payments, and emails can duplicate effects.
6. **`operationId` must stay constant across all attempts.** `attemptId` is for tracing; payload fingerprints and tenant scopes prevent idempotency key misuse.
7. **Deduplication must be atomic within the right scope.** Read-then-write or marker-then-effect breaks under crashes.
8. **Business invariants differ from deduplication.** Two users with two operation IDs still require arbitration at one authoritative source when claiming the same seat or username.
9. **Leases do not stop paused workers from waking up.** Fencing epochs and atomic check-and-act block deposed owners from writing.
10. **Consensus protects log order within a group**; it does not automatically deduplicate user commands or fence external systems.
11. **Multi-layer retries amplify load.** Enforce combined attempt budgets, total deadlines, backoff/jitter, and overload controls.
12. **Measure net effectiveness of hedging.** Weigh p99 and logical success against physical attempts, resource usage, stale reads, and duplicate effects.
13. **Outboxes, inboxes, provider idempotency, and reconciliation** handle workflows spanning independent systems.
14. **Post-commit fault injection is essential.** A technique is only truly safe once proven to handle commit-succeeded / ACK-lost cleanly.

The final question before enabling speculative execution is not merely **"Does it lower p99?"**, but:

> **"If two nodes both receive one intent, which side effects can each execute, what mechanism guarantees a single business outcome, and how do we verify that under timeouts, failovers, cancellations, and retries?"**
