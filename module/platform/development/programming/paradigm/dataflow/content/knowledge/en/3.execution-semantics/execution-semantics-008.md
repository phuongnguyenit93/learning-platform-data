# Single Firing, Multiple Firings, and Duplicate Data Handling

In **dataflow** programming, a task typically fires once required data and dependencies are ready. However, saying "a task runs when data is available" leaves many questions open: **does it run once for the whole pipeline, once per record, or rerun after failure?** If the same event is delivered twice, does the program credit the balance twice?

To operate pipelines correctly, distinguish three things:

1. **Firing / activation:** what condition causes a processing node to start one unit of work?
2. **Replay / retry / delivery:** why might the same data pass through a node multiple times?
3. **State effect:** how many times is a single logical event allowed to mutate a database, counter, or external service?

This lesson belongs to the **Execution Semantics** section of `DATAFLOW_PROGRAMMING`: moving from dependency graphs, pipelines, and execution schedules to controlling duplicates when using `CompletableFuture`, Reactive Streams, or distributed engines.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why "single firing" **must be tied to a scope**: one graph run, one input set, one key/window, or one logical event.
- Distinguish **multiple legitimate firings** from **reprocessing the same event due to retry/replay**.
- Differentiate `at-most-once`, `at-least-once`, and `exactly-once` by **guarantee scope**.
- Design stable identifiers, deduplication mechanisms, and idempotent operations to curb duplicate effects.
- Analyze crashes, timeouts, lost acks, checkpoints, and external side effects.
- Write a Java example illustrating a single logical event delivered multiple times yet updating state once within **in-process memory scope**.

## 2. Concepts to Separate Clearly

| Concept | Meaning | Example |
| --- | --- | --- |
| **Logical event** | A business occurrence identified by a stable ID | `paymentId = PAY-42` for a payment |
| **Delivery** | One copy of an event arriving at a consumer | Broker delivers `PAY-42` once, then redelivers after timeout |
| **Firing** | One execution of a node on a concrete input set/condition | Operator invoked upon receiving a delivery |
| **Attempt** | One execution try for work; may succeed or fail | Retry attempt #2 after worker crash |
| **Effect** | Observable change to state or the outside world | Add 100 to balance, insert DB row, send email |
| **Idempotency** | Repeating the operation causes no extra business effect beyond the first | Recording `PAY-42` repeatedly still credits once |
| **Deduplication** | Recognizing duplicate copies by key/rule to apply logic once | Ignoring second delivery sharing the same `paymentId` |

**An event may be delivered twice and cause the operator to run twice, yet the business effect still occurs only once.** Conversely, even without retries, an operator can legitimately fire many times for many **distinct** events: that is normal stream behavior.

> Whenever someone says "exactly once," ask: **exactly once of what, over what scope?** A callback, an internal state update, an emitted output, or an external transaction are different guarantee targets.

## 3. When Does a Dataflow Node Fire?

### 3.1. Finite Dataflow: Once per Graph Instance

In a finite DAG, suppose task `C` needs results from both `A` and `B`:

```mermaid
flowchart LR
    I[Inputs for run R1] --> A[Task A]
    I --> B[Task B]
    A -->|a| C[Task C: combine]
    B -->|b| C
    C --> O[Output R1]
```

If both `A` and `B` complete normally, the scheduler can let `C` run **once for the result set of run `R1`**. This is common semantics for one-shot job graphs. However:

- Rerunning the pipeline with new inputs `R2` can create **a new firing of `C`**.
- A retry-capable runtime can **attempt `C` multiple times** even inside `R1` if a prior attempt fails; that does not mean `C` may apply duplicate effects.
- If the graph is **dynamic dataflow** or nodes support multiple input versions, the same logical operator can spawn multiple activations.

Hence, "node runs exactly once" is not a universal property of all dataflow. It must be defined by the **execution model and the scope of a job instance**.

### 3.2. Streaming: Multiple Firings Are Normal Behavior

In `source → filter → map → sink`, the stream may continuously receive `E1`, `E2`, `E3`:

```mermaid
flowchart LR
    E1["E1: order #101"] --> V[Validate]
    E2["E2: order #102"] --> V
    E3["E3: order #103"] --> V
    V --> M[Map: compute amount]
    M --> S[Sink]
```

A `map` operator can be invoked **once per passing element**, or run in batches/vectors depending on the runtime. Three distinct events can produce three valid outputs: these are **expected multiple firings**, not duplicate data errors.

With **multi-input** operators, firing conditions get more complex:

| Join style | Illustrative output condition |
| --- | --- |
| `zip(A, B)` | Pairs one element from `A` with one corresponding element from `B`; pairing depends on element order. |
| `combineLatest(A, B)` | After each source has at least one value, emitting a new value from either source can emit using the latest values. |
| `join` by key/window | Joins elements matching key and time conditions; one element may emit 0, 1, or many results. |
| Stateful `aggregate` | Updates state on each arrival; when results emit depends on triggers, windows, and emission policy. |

**You cannot count how many times a node emits merely by counting incoming arrows.** You must know the operator's data-matching and firing rules. In streams, upstream and downstream can also run concurrently, so an edge does not necessarily mean downstream waits for upstream **to finish completely**.

### 3.3. Multiple Firings vs. Duplicate Data

Suppose a system receives:

```text
10:00  eventId=PAY-42, amount=100    (delivery #1)
10:01  eventId=PAY-43, amount=100    (delivery #1)
10:02  eventId=PAY-42, amount=100    (delivery #2)
```

Three deliveries may invoke the consumer three times, yet there are only **two logical payment events**: `PAY-42` and `PAY-43`. Two payments with the same amount `100` **are not automatically duplicates**. The third delivery is a deduplication candidate because it shares the same `eventId` as the first.

If the system receives two events with the same `eventId` yet **different** payloads, that indicates a producer bug, an ID contract violation, or an unmodeled version update; never silently pick one arbitrarily.

## 4. Why Is the Same Event Redelivered or Reprocessed?

Suppose a worker receives `PAY-42`, updates the database successfully, yet loses connection **before sending an acknowledgement (ack)** to the broker:

```mermaid
sequenceDiagram
    participant B as Broker
    participant W as Worker
    participant D as Database
    B->>W: Deliver PAY-42
    W->>D: Add 100 to balance
    D-->>W: Commit succeeded
    Note over W,B: Worker loses connection before ack
    B->>W: Redeliver PAY-42
    W->>D: Process same event again?
```

The broker cannot observe the DB transaction solely from the missing ack. When the broker **redelivers** to prevent event loss, the program risks crediting twice if every delivery is handled as a brand-new event.

Other common causes:

1. **Client or HTTP gateway retries** after a timeout, even though the prior request succeeded.
2. **Consumer restarts or rebalances**, re-reading messages whose offsets/checkpoints were not committed.
3. **Task retries** after worker failures; input data is recomputed or re-ingested.
4. **Intentional replay** to rebuild state, fix bugs, or test new algorithms.
5. **Producer duplicate sends** after timeouts or when re-publishing events.

For intentional replays, define the goal: rebuilding **new state** from full history may permit reapplying events into a fresh data store, without accidentally resending real-world emails or double-charging cards.

## 5. Three Common Delivery Semantics

The names below typically describe message **delivery** or a system-defined processing scope, not automatically every side effect in your application.

| Semantics | Meaning within guaranteed scope | Possible failure behavior | Trade-off |
| --- | --- | --- | --- |
| **At-most-once** | A message is delivered at most once within that scope | May **drop messages** on failure before processing | Simple, avoids duplicate delivery, no completeness guarantee |
| **At-least-once** | Under operating conditions and retry rules, a message is delivered at least once | May **receive and reprocess** messages | Requires idempotency/dedup at consumer or sink |
| **Exactly-once** | Each logical event has **one logical effect** within the guaranteed state/output scope | Execution attempts or deliveries may still repeat | Requires coordinating state, checkpoints/transactions, and compatible sinks |

A system can deliver messages **at-least-once** yet deliver **once-only business effects** thanks to an idempotent consumer. Conversely, a framework advertising exactly-once for **internal state** does not mean a non-idempotent payment API will automatically charge only once.

Example with event `PAY-42`:

| Delivery to consumer | Naive `balance += 100` | Proper dedup handling |
| --- | ---: | ---: |
| Delivery #1 | +100 | +100 |
| Redelivery #2 | +100 | +0 |
| **Total effect** | **+200 (wrong)** | **+100 (right)** |

**Specifically:** `exactly-once` does not necessarily mean "handler code runs physically once." Rather, it usually guarantees **observable outcomes** equivalent to applying each logical event once, despite internal retries.

## 6. Idempotency and Deduplication

### 6.1. Two Related Yet Distinct Techniques

A transformation `f` is idempotent if repeating it does not change the result beyond the first application:

\[
f(f(S,e),e)=f(S,e)
\]

With `S` as state and `e` as an event:

- `setStatus(orderId, "PAID")` *can* be idempotent if it triggers no extra side effects per call.
- `balance += 100` is **not idempotent**: a second call adds money again.
- `append(event)` is also **not idempotent** if each call inserts a new row without a uniqueness constraint.

**Deduplication** inspects identity to decide whether an event has already been applied:

```text
receive event e
    |
    v
check eventId key + consumer scope
    |
    +-- already processed --> return prior result / skip duplicate effect
    |
    +-- not yet processed --> apply change + record processed
```

With dedup, an **inherently non-idempotent** operation like crediting money can be placed inside a workflow with an **idempotent logical effect**. However, the "apply change + record processed" block must be coordinated **atomically** within the relevant data scope.

### 6.2. Choosing the Right Duplicate-Detection Key

**Never deduplicate solely on `amount`, `timestamp`, or identical payload contents.** Two valid transactions can share the exact same amount and timestamp. Dedup keys should derive from stable business or event identities:

| Case | Candidate key | Notes |
| --- | --- | --- |
| Payment event | `paymentId` or guaranteed-unique `eventId` | Verify whether one payment can emit multiple distinct valid events |
| HTTP command creating a resource | Client-supplied `idempotencyKey` | Often scoped by tenant/client with payload comparison |
| Messages from multiple sources | `(source, eventId)` | Avoids ID collisions across sources |
| One event consumed by multiple consumers | `(consumerName, source, eventId)` | Each consumer tracks its own effect and ledger |
| Versioned aggregation | `(entityId, version)` or `(key, window, version)` | Distinguishes valid updates from duplicate deliveries |

**Dedup key retention (TTL)** must at least cover the retry and replay window the system commits to. Purging records after 24 hours while an old event redelivers after 7 days still allows duplicate effects. For financial domains, design retention and auditing around real data requirements; do not use arbitrary TTLs as an exactly-once guarantee.

### 6.3. Three Common Implementation Mistakes

**Mistake 1: Splitting check and write into two separate operations.**

```text
Worker A: sees eventId does not exist
Worker B: sees eventId does not exist
Worker A: credits balance
Worker B: credits balance
```

Both workers pass `if (!seen)`, causing a **race condition**. Use a **UNIQUE** constraint combined with a DB transaction, atomic operation, or per-key serialization.

**Mistake 2: Marking "processed" before updating the result.** If a worker writes `processed=true` and crashes before updating the balance, a retry may skip the event and **lose the effect**.

**Mistake 3: Updating the result before marking "processed."** If committing the balance succeeds and the worker crashes before writing `processed=true`, a retry can **reapply the effect**. Commit both the event marker and the business mutation in the same transaction, or use an equivalent atomic protocol.

## 7. Safe Processing Pattern with a Database

When a consumer updates data inside **a transactional database**, one pattern stores the processed event key in the same transaction as the business mutation.

```mermaid
flowchart TD
    A[Receive event PAY-42] --> B[Begin DB transaction]
    B --> C{Insert unique eventId key}
    C -->|Already exists| D[Verify payload, do not credit]
    C -->|Insert succeeded| E[Update balance]
    E --> F[Commit both key and balance]
    D --> G[Finish without duplicate effect]
    F --> H[Ack / commit offset after commit]
```

Example PostgreSQL table schema:

```sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id      TEXT NOT NULL,
    payload_hash  TEXT NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE account_balances (
    account_id TEXT PRIMARY KEY,
    balance    BIGINT NOT NULL
);
```

Flow for **one message** (pseudocode using PostgreSQL SQL syntax):

```sql
BEGIN;

INSERT INTO processed_events (consumer_name, event_id, payload_hash)
VALUES (:consumer, :event_id, :payload_hash)
ON CONFLICT (consumer_name, event_id) DO NOTHING
RETURNING event_id;

-- ONLY IF INSERT returned one row:
UPDATE account_balances
SET balance = balance + :amount
WHERE account_id = :account_id;

-- If INSERT returned no row: compare stored hash/identity;
-- if same event, skip UPDATE; if payload differs, raise error.

COMMIT;
-- Acknowledge message/offset after transaction commits successfully.
```

**Mandatory condition of this example:** the application layer must check the `INSERT` result and run `UPDATE` only on that branch; this is not a raw SQL script meant to execute straight through blindly. Ensure the account exists or check updated row counts; if the update fails, **rollback** so the event is not marked processed. If the worker crashes before commit, the transaction rolls back and retries can try again. If it crashes **after commit but before ack**, the event redelivers, yet the unique constraint blocks a second update.

`processed_events` rows are stateful data requiring durable storage, backups, and retention management. If a consumer produces multiple kinds of effects, keys and transactions must reflect the exact **business unit to protect**.

**Important exception:** the DB transaction above does not automatically make external non-DB operations atomic. If the same handler calls `sendEmail()` or `chargeCard()` via HTTP, a DB transaction cannot roll back an already-sent email or captured charge.

For external effects, combine:

- **Target-system idempotency keys**, e.g., a payment API handling the same key idempotently per its contract.
- **Transactional outbox:** write business changes and outbound event records in the same DB transaction; a separate process relays events with retries, while target consumers still handle duplicates.
- **Per-consumer inbox/processed-event ledger**, paired with unique keys and local effect transactions.
- **Compensating actions** when effects cannot roll back in the same transaction; requires explicit state, retry, and business workflow design.

Avoid claiming "end-to-end exactly-once" without proving the scope covers producer, broker, consumer, state store, and every relevant sink/side effect.

## 8. Java 17 Example: In-Process Consumer Tolerating Duplicate Deliveries

The example below simulates a stream with three deliveries yet only two logical events. Each event increases an account balance by `amount` and carries a stable `eventId`. `synchronized` protects check-and-update inside the object; `processedEvents` records history to prevent double crediting. To keep the code runnable, data structures stay completely in memory.

```java
import java.util.HashMap;
import java.util.Map;

public class DeduplicatingDataflow {
    record Event(String eventId, String accountId, long amount) {}

    static class Consumer {
        private final Map<String, Event> processedEvents = new HashMap<>();
        private final Map<String, Long> balances = new HashMap<>();

        // Returns true if this call modified the balance.
        public synchronized boolean onEvent(Event event) {
            Event previous = processedEvents.get(event.eventId());
            if (previous != null) {
                if (!previous.equals(event)) {
                    throw new IllegalArgumentException(
                        "Same eventId with different payload: " + event.eventId()
                    );
                }
                return false; // Redelivery: do not credit twice.
            }

            long current = balances.getOrDefault(event.accountId(), 0L);
            long updated = Math.addExact(current, event.amount());
            balances.put(event.accountId(), updated);
            processedEvents.put(event.eventId(), event);
            return true;
        }

        public synchronized long balanceOf(String accountId) {
            return balances.getOrDefault(accountId, 0L);
        }
    }

    public static void main(String[] args) {
        Consumer consumer = new Consumer();
        Event pay42 = new Event("PAY-42", "A-1", 100);
        Event pay43 = new Event("PAY-43", "A-1", 50);

        System.out.println(consumer.onEvent(pay42)); // true
        System.out.println(consumer.onEvent(pay43)); // true
        System.out.println(consumer.onEvent(pay42)); // false: duplicate
        System.out.println(consumer.balanceOf("A-1")); // 150
    }
}
```

Reading the example by execution semantics:

- `onEvent` **fires three times** because there are three deliveries.
- Only two distinct `eventId`s are **applied to the balance**; the final balance is `150` rather than `250`.
- Two events with the same `amount` are still processed separately if they have different `eventId`s.
- If an event reuses an ID with a different payload, the program **throws an error** to avoid hiding inconsistent data.

**Serious yet intentional limitation:** this is an **in-memory** example, not a durable exactly-once design. If the process restarts, both `Map`s are lost; with multiple instances, each holds a separate ledger; if you must update a database and call HTTP together, `synchronized` does not provide cross-system transactions. To achieve guarantees across crashes or workers, use durable state and transaction/key mechanisms as in Section 7.

## 9. `CompletableFuture` and Reactive Streams Do Not Deduplicate Automatically

### 9.1. `CompletableFuture`: Completes Once, Yet Business Work Can Rerun

A `CompletableFuture<T>` represents **a single completion result** (success or failure) of that future. For example:

```java
CompletableFuture<Long> result = CompletableFuture
    .supplyAsync(() -> calculateAmount(order))
    .thenApply(amount -> amount * 2);
```

Each registered dependent stage triggers upon completion of the prior stage. However:

- **Creating a new future** on retry is a new job that can rerun the entire business logic.
- A task can be invoked by **multiple requests or multiple pipeline runs**.
- Attaching **multiple dependent callbacks** to the same future creates multiple callbacks, each applying its own effect if designed that way.
- If `supplyAsync` calls a database or HTTP endpoint, one future completing once **does not guarantee** the target system received only one logical request over the application's lifetime.

Rely on futures to express **dependencies and async results**, not as a duplicate-event ledger.

### 9.2. Reactive Streams: `request(n)` Is Demand, Not Business Acknowledgement

Reactive Streams (in Java, `java.util.concurrent.Flow` or compatible implementations) uses `Subscription.request(n)` for a subscriber to signal **demand for up to n additional elements** per protocol. That mechanism handles **backpressure**: downstream can throttle emission rate.

`request(n)` does **not** mean message `n` was durably processed, nor does it provide exactly-once delivery guarantees. Retries, replays, redelivery, acknowledgements, and state persistence are **additional contracts** of the library/broker and application.

A stream pipeline can process the same `eventId` twice if the source replays. A consumer may use `distinct`/keyed dedup, yet must evaluate:

- Does the `distinct` operator persist state across restarts, or is it memory-only?
- Is the dedup scope **the entire stream, a time window, or a single subscription**?
- Can duplicates reappear after dedup state expires?
- With multiple partitions, does the same ID always route to the **same dedup state store**?

In continuous streams, infinite dedup retaining every ID forever causes unbounded state growth. Make deliberate trade-offs among **retention, storage cost, and deduplication window**.

## 10. Checkpoints, Replay, and Exactly-Once State in Distributed Dataflow

A streaming runtime can save a **consistent checkpoint** capturing operator state and source read positions. Upon failure, it restores state and rereads data from the matching position. Elements processed after the last checkpoint before crash may be **recomputed**.

Example:

```text
Checkpoint C0: count = 5, sourceOffset = 100
Receive event at offset 101  → in-memory count = 6
Receive event at offset 102  → in-memory count = 7
Worker crashes before checkpoint C1
Restore from C0: count = 5, offset = 100
Replay offset 101, 102       → count = 7
```

Although two events were **re-executed**, final state can still match once-only processing if state checkpoints and source positions align. Yet if the worker sent an email at offset 101 before crashing, replay may **resend the email** unless the sink has idempotency or coordinated commit support.

Conditions to examine when evaluating a runtime's exactly-once claim:

1. Can the **source reliably replay** from checkpointed offsets/indices?
2. Are **operator state and offsets** snapshotted and restored consistently?
3. Does the **sink** support atomic commits or suitable idempotency?
4. Do **external side effects** participate in the guarantee protocol, or do they need separate outbox/inbox/idempotency mechanisms?
5. Do **retries, rescaling, and worker failures** replay events across partitions/instances?

Do not interpret exactly-once as "never seeing duplicate events in logs." Rather, it is a **state/result guarantee** within the declared scope and supported assumptions.

## 11. Distinguishing Duplicates, Late Events, and Out-of-Order Events

These three issues can appear together yet must be handled differently:

| Phenomenon | Symptom | Appropriate resolution |
| --- | --- | --- |
| **Duplicate** | Two deliveries with the same logical event identity | Dedup/idempotency by ID and processing scope |
| **Out-of-order** | Event version `v3` arrives before `v2` | Version/sequence rules, buffering, or conditional updates |
| **Late event** | Event time belongs to an old window arriving after window closed/emitted | Watermarks, allowed lateness, retract/update results, or side outputs |
| **Two valid events with identical payload** | Different IDs yet identical data | Do not drop without a business rule defining duplication |

For instance, an account receives `balance=120, version=3` and then `balance=100, version=2`. That may be **out-of-order**, not a duplicate. If the sink blindly executes `SET balance=100` in arrival order, data regresses to an older version; conditional version checks or ordering logic solve this.

Conversely, an event `PAY-42` arriving 2 days late is still the **same logical event** if its ID is unchanged. If the dedup ledger expired, a pipeline lacking proper retention risks reapplying that event.

## 12. Failure Cases That Must Be Tested

A duplicate-tolerant design should be verified via **observable state outcomes**, not merely counting "handler called" log lines.

| Scenario | Expectation |
| --- | --- |
| Resend same `eventId` and payload | Only one business effect; duplicates handled per policy |
| Two workers concurrently receive same `eventId` | One worker wins atomic check; no duplicate update |
| Crash before commit | No bogus "processed" marker saved; retry can finish cleanly |
| Crash after commit but before ack | Retry recognizes event already committed; no second apply |
| Same `eventId` with differing payload | Conflict detected and handled; no silent corruption |
| Replay from old checkpoint | Final state and outputs match once-only history within scope |
| Duplicate arriving after TTL | Behavior matches retention policy or documents guarantee boundary |
| Two events with different IDs yet same `amount` | Both processed if legitimately distinct transactions |
| DB update succeeds yet external API fails | Retry/compensation/idempotency state exists for target system |

Operational metrics should include `received_messages_total`, `unique_events_applied_total`, `duplicates_skipped_total`, `retries_total`, `idempotency_conflicts_total`, processing latency, consumer lag, dedup record count, and commit failures. Count by metrics without attaching **`eventId` as a Prometheus label** due to extreme cardinality; keep granular IDs inside controlled logs/traces.

## 13. Applied Exercise

**Scenario:** a pipeline receives order events; each valid order is recorded in revenue exactly once. The broker may redeliver unacknowledged messages. During one shift, the consumer receives in order:

| Delivery | `eventId` | `orderId` | `amount` | Notes |
| --- | --- | --- | ---: | --- |
| 1 | `EV-1` | `O-101` | 80 | First time |
| 2 | `EV-2` | `O-102` | 40 | First time |
| 3 | `EV-1` | `O-101` | 80 | Redelivery |
| 4 | `EV-3` | `O-103` | 80 | Different order, same amount |
| 5 | `EV-2` | `O-102` | 40 | Redelivery after reconnect |

Complete the following:

1. Compute the number of **deliveries**, **logical events**, **actual revenue updates** needed, and final total revenue.
2. Draw the dataflow diagram `broker → validate → dedup → update revenue → ack`, marking where transactions/atomicity are required.
3. Suppose the worker crashes **after crediting `EV-2` revenue yet before ack**; explain why delivery #5 occurs and how to block a second credit.
4. Propose a dedup key when multiple consumers receive the event and when two producers could generate colliding IDs.
5. Describe a test with **two concurrent workers** proving that a separate `containsKey` check is insufficient.
6. Explain why raising Reactive Streams `request(n)` or changing the `CompletableFuture` executor **does not fix** duplicate revenue updates.

**Reference answer:** there are **5 deliveries**, **3 logical events** (`EV-1`, `EV-2`, `EV-3`), **3 valid updates**, and total revenue **200** (`80 + 40 + 80`). Duplicate copies of `EV-1`/`EV-2` must not be added again. However, `EV-1` and `EV-3` sharing `amount=80` remain **two distinct valid events**. If the system records revenue and processed markers inside one transaction, post-commit retries skip duplicate effects.

## 14. Summary

- **Single firing** must always be tied to a concrete scope: an input set, a run, a key/window, or a future.
- **Multiple firings** are normal for continuous data; only some are **retries/replays of the same logical event**.
- **At-most-once** risks message loss; **at-least-once** can redeliver; **exactly-once** must be read within its guaranteed state/effect scope.
- To prevent duplicate effects, use **stable IDs**, **dedup or idempotency**, and **atomic/durable state updates** within the protected boundary.
- `CompletableFuture` coordinates async results and `Reactive Streams` regulates demand; **neither tool automatically guarantees exactly-once external side effects**.

In distributed pipelines, design so **an event can be reprocessed while keeping the business result accurate**; this is the foundation for safe retries, replays, checkpoints, and reliable dataflow operations.
