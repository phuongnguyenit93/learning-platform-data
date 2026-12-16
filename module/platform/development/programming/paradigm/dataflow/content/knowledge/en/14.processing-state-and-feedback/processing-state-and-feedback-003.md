# Accumulating Values Across a Record Sequence in Dataflow

Many pipelines cannot process each record as an independent transformation. The result of the current record also depends on records that arrived earlier. For example, an account balance depends on prior transactions, total revenue increases with each order, an error counter accumulates across requests, and inventory quantity changes across a sequence of stock receipts and shipments. In such cases, the pipeline must maintain **accumulated state** and update that state after each record.

This lesson belongs to the **Processing State and Feedback** chapter of the **DATAFLOW_PROGRAMMING** module. We will analyze fold/reduce, scan/running aggregate, record ordering, keyed and time-windowed state, associativity of combine operations, handling duplicate or late records, checkpointing, and recovery. The examples use Java 17 and connect with `CompletableFuture`, Reactive Streams, backpressure, and distributed processing.

## 1. What is state accumulation?

A stateless operation requires only the current record:

\[
y_i = f(x_i)
\]

For example, converting temperature from Celsius to Fahrenheit does not require knowing prior records.

With stateful processing, the result also depends on prior state:

\[
s_i = g(s_{i-1}, x_i)
\]

Where:
- \(x_i\) is the i-th record.
- \(s_{i-1}\) is the state after processing the previous record.
- \(g\) is the state update function.
- \(s_i\) is the new state.

If state must be emitted after every record, we have:

\[
y_i = h(s_i, x_i)
\]

Example with an account balance:
- Initial state: 10,000,000 VND.
- First transaction: subtract 2,000,000 VND.
- Second transaction: add 500,000 VND.
- Third transaction: subtract 1,000,000 VND.

The balance after each transaction is 8,000,000, 8,500,000, and 7,500,000 VND. The third record cannot be computed correctly if the state after the first two records is ignored.

~~~mermaid
flowchart LR
    X1["Transaction 1: -2,000,000"] --> A1["Update balance"]
    S0["Initial balance: 10,000,000"] --> A1
    A1 --> S1["Balance: 8,000,000"]
    X2["Transaction 2: +500,000"] --> A2["Update balance"]
    S1 --> A2
    A2 --> S2["Balance: 8,500,000"]
    X3["Transaction 3: -1,000,000"] --> A3["Update balance"]
    S2 --> A3
    A3 --> S3["Balance: 7,500,000"]
~~~

This is a feedback loop in dataflow: the output state of the previous step becomes part of the input for the next step.

## 2. How do fold, reduce, and scan differ?

Three concepts commonly appear when accumulating data:

- **Fold:** starts from an initial state and updates it sequentially with each element.
- **Reduce:** combines a collection of elements into a single aggregated result. In many APIs, reduce requires an associative combine operation to support parallel processing.
- **Scan:** emits the accumulated value after every element, rather than returning only the final result.

Example input sequence:

~~~text
[5, 3, 7, 2]
~~~

With addition:

| Record | Value | Running total |
| ---: | ---: | ---: |
| 1 | 5 | 5 |
| 2 | 3 | 8 |
| 3 | 7 | 15 |
| 4 | 2 | 17 |

The reduce or fold result is 17. The scan result is [5, 8, 15, 17].

### 2.1. Fold has an initial state

Fold has the general form:

\[
s_0 = initial
\]

\[
s_i = accumulator(s_{i-1}, x_i)
\]

Pseudocode:

~~~text
state = initialState

for each record in input order:
    state = update(state, record)
    emit(state)
~~~

The initial state is critical. A sum starting from 0 has a different meaning from an account balance starting from a balance already stored in a database. Without a valid initial state, the accumulated result can be wrong from the very first record.

### 2.2. Reduce only needs the final result

If only the final total is needed, emitting every prefix is unnecessary:

~~~text
total = reduce(records, identity = 0, combine = addition)
emit(total)
~~~

For instance, computing daily total revenue may only need one result after the window closes. Meanwhile, a dashboard displaying rising revenue needs a running aggregate after every order.

### 2.3. Scan emits step-by-step state

~~~text
state = 0

for record in records:
    state = state + record.amount
    emit(state)
~~~

Scan is suitable for:
- Balance after every transaction.
- Real-time total requests.
- Error counter.
- Inventory after every stock receipt/shipment order.
- Cumulative totals in dashboards.
- Moving averages or continuously updated statistics.

## 3. Accumulation depends on record order

Not every accumulation can reorder its inputs.

Ordinary integer addition is mathematically commutative and associative, but many other state updates depend on order:

~~~text
balance = balance + amount
text = text + fragment
status = transition(status, event)
inventory = inventory + received - shipped
~~~

For a balance, if there are no limit checks or transaction rejection rules, the final sum might remain identical when reordered. However, if each transaction must enforce a non-negative balance, order can determine whether a transaction is accepted or rejected.

Example:
- Starting balance: 100.
- Transaction A: subtract 120.
- Transaction B: add 50.

If A arrives first, A is rejected for insufficient funds, then B is accepted; the final balance is 150. If B arrives first, the balance becomes 150 and then A is accepted; the final balance is 30. The same set of transactions yields different business outcomes.

Therefore, it must be specified whether order is preserved per:
- A global stream.
- A partition.
- A business key such as `accountId` or `productId`.
- A time window.
- A source-assigned version or sequence.

### 3.1. Per-key sequence numbers

In a multi-account system, a global counter is unnecessary if ordering is only required per account.

Example:

| Account | Sequence | Amount |
| --- | ---: | ---: |
| A | 1 | +100 |
| B | 1 | +500 |
| A | 2 | -30 |
| B | 2 | -100 |
| A | 3 | +20 |

Account A's transactions must be applied in order 1, 2, 3; Account B's in order 1, 2. The two accounts can be processed in parallel because their states are independent.

### 3.2. Out-of-order records

If A/sequence 3 arrives before sequence 2, there are several approaches:
- Buffer sequence 3 until sequence 2 arrives.
- Request the source to replay the missing portion.
- Pause/reject the partition or key until order is restored.
- Apply event-time/watermark if ordering is defined by event time.
- Accept late updates and emit a correction if business rules allow.

Do not immediately update state with sequence 3 and then apply sequence 2 as if they arrived in order, unless the update function has semantics permitting out-of-order execution.

## 4. Types of accumulated state

State scope determines storage location, partitioning, and data retention duration.

| Scope | Example | Lifecycle |
| --- | --- | --- |
| Pipeline-wide | Total records processed | From pipeline startup until termination |
| Keyed | Balance per account, stock per SKU | Follows key lifecycle or TTL |
| Per-partition | Total records in each partition | Follows partition lifecycle |
| Per-window | Revenue per minute/hour/day | Closes after watermark and allowed lateness |
| Per-session | Action count within a user session | Ends when session gap exceeds threshold |
| Per-workflow | Completed steps in a request | When workflow completes |

For example, a single transaction record might update simultaneously:
- System-wide transaction count.
- Balance per `accountId`.
- Daily transaction total.
- Transaction total by currency.

One event can update multiple state stores, but atomicity must be defined if those updates must remain mutually consistent.

## 5. Common accumulation operations

### 5.1. Sum and count

These are two fundamental states:

\[
sum_i = sum_{i-1} + x_i
\]

\[
count_i = count_{i-1} + 1
\]

The average is computed from sum and count:

\[
average = \frac{sum}{count}
\]

Do not directly average group averages if groups have different element counts. For example, the average of a 2-element group and a 100-element group must be weighted by count.

### 5.2. Min and max

\[
min_i = \min(min_{i-1}, x_i)
\]

\[
max_i = \max(max_{i-1}, x_i)
\]

These states only need to store one current value. They are useful for min/max temperature, min/max price, or peak latency.

### 5.3. Weighted average

A weighted average must accumulate both the sum of weights and the sum of weight-multiplied values:

\[
weightedAverage =
\frac{\sum_i x_i w_i}{\sum_i w_i}
\]

Never take a simple average of per-batch weighted averages if batch weights differ.

### 5.4. Running variance

If variance is required, do not simply store the sum of squares and subtract two very large numbers when values are closely clustered; floating-point precision can be lost.

An online algorithm such as Welford's can be used, maintaining:
- `count`: number of observations.
- `mean`: current mean.
- `M2`: sum of squared deviations from the mean.

For a new value \(x\):

\[
n' = n + 1
\]

\[
\delta = x - mean
\]

\[
mean' = mean + \frac{\delta}{n'}
\]

\[
\delta_2 = x - mean'
\]

\[
M2' = M2 + \delta \cdot \delta_2
\]

Sample variance after `n` observations is \(M2/(n-1)\) when \(n>1\). This is an example of an accumulator with multiple state fields, not just a single scalar.

## 6. Keyed accumulation: maintaining separate state per entity

In practice, many pipelines handle millions of independent keys. A state store typically maps keys to accumulators:

~~~mermaid
flowchart LR
    I["Record stream"] --> P["Partition by key"]
    P --> A["Accumulator A"]
    P --> B["Accumulator B"]
    P --> C["Accumulator C"]
    A --> O["Updated state"]
    B --> O
    C --> O
~~~

Examples:
- `accountId` → balance, transaction count.
- `productId` → inventory, sales count.
- `customerId` → total spend, order count.
- `deviceId` → alert count, latest sensor reading.

### 6.1. Updating keyed state

~~~text
onRecord(record):
    key = record.entityId
    state = stateStore.get(key, initialState)

    newState = update(state, record)

    stateStore.put(key, newState)
    emit(key, newState)
~~~

If two workers update the same key concurrently, serialization or atomic updates must be guaranteed. If each worker keeps a separate copy of state without proper merging, one update may be overwritten.

Common strategies:
- Partition by key so one worker owns a key's state at a time.
- Use locks or compare-and-set when state resides in a shared store.
- Use transactions when updating state and checkpoints together.
- Use an associative merge operation if distributed updates are acceptable.

### 6.2. State cardinality and TTL

If every user/device creates a new key and state is never deleted, entry counts grow indefinitely. You need:
- Inactivity TTL.
- State deletion when a key completes its lifecycle.
- Caps on key count or store capacity.
- Spilling state to disk or an external store.
- Monitoring key count, state size, and key creation rate.

TTL is only suitable if business logic permits forgetting state after a period. Do not delete active account balances or valid transaction state merely because a key was idle for a long time.

## 7. Time-windowed accumulation

Some values are meaningful only within a time span, such as requests per minute or hourly revenue. The accumulator is then bound to both key and window.

### 7.1. Tumbling window

Tumbling windows have fixed, non-overlapping length:

~~~mermaid
flowchart LR
    A["00:00-00:01"] --> B["00:01-00:02"]
    B --> C["00:02-00:03"]
    C --> D["00:03-00:04"]
~~~

Each event belongs to exactly one window based on the chosen timestamp.

One-minute window example:
- Event 10:00:10 → window 10:00–10:01.
- Event 10:00:50 → same window.
- Event 10:01:03 → next window.

### 7.2. Sliding window

Sliding windows can overlap. One event can belong to multiple windows, such as total requests over the last 5 minutes updated every minute.

This requires storing multiple buckets or time structures like ring buffers, deques, and timestamps. As the window slides, old data is evicted from the aggregate per defined rules.

### 7.3. Session window

Session windows group events by activity for a key. If no new events arrive within a gap duration, the session may close. Events arriving after the gap may start a new session, depending on semantics.

### 7.4. Event time vs. processing time

- **Event time:** the timestamp when the event actually occurred according to the record.
- **Processing time:** the timestamp when the system processes the record.

If events arrive late, the two windowing modes can yield different results. Analytics pipelines typically use event time and watermarks to decide when a window is sufficiently complete to emit results.

A watermark does not guarantee all older events have arrived; it is a progress signal based on system assumptions and policies. Events arriving after the watermark may be dropped, routed to a side output, or trigger corrections within allowed lateness.

## 8. Java 17 example: running total over a record sequence

The first example demonstrates scan over a value sequence. Integers are used to avoid floating-point rounding errors when summing money.

~~~java
import java.util.List;

public class RunningTotal {
    public static void main(String[] args) {
        List<Long> amountsMinor = List.of(500L, 300L, -100L, 250L);

        long total = 0L;
        for (int i = 0; i < amountsMinor.size(); i++) {
            total = Math.addExact(total, amountsMinor.get(i));
            System.out.printf(
                "record=%d amount=%d runningTotal=%d%n",
                i + 1, amountsMinor.get(i), total
            );
        }
    }
}
~~~

Output:

~~~text
record=1 amount=500 runningTotal=500
record=2 amount=300 runningTotal=800
record=3 amount=-100 runningTotal=700
record=4 amount=250 runningTotal=950
~~~

`Math.addExact` throws `ArithmeticException` if addition overflows `long`. This detects arithmetic errors instead of silently wrapping around. For money, store minor units as integers (`long` cents/VND) or use `BigDecimal` with an explicit scale and rounding policy.

### 8.1. Final reduce vs. step-by-step scan

With the same data, the final total is 950. If only the final result is needed, you can use:

~~~java
long total = amountsMinor.stream()
    .reduce(0L, Math::addExact);
~~~

Whereas if state after each record is needed, you must iterate and emit each prefix as in the prior example. `Stream.reduce` is not a scan API; do not use side effects inside a parallel stream's accumulator to try emitting a running total.

## 9. Java 17 example: accumulating balances per account

The following example uses a separate sequence per account. It assumes:
- Sequences start at 1 and are contiguous per account.
- Inputs are already ordered by per-account sequence.
- Each sequence represents an immutable transaction.
- Old or duplicate records are ignored; missing sequences throw an error to await replay/reordering.

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class AccountAccumulator {
    record Transaction(
        String accountId,
        long sequence,
        long amountMinor
    ) {}

    record AccountState(
        long lastSequence,
        long balanceMinor,
        long transactionCount
    ) {}

    static final class StateStore {
        private final Map<String, AccountState> states = new TreeMap<>();

        public synchronized AccountState apply(Transaction tx) {
            AccountState current = states.getOrDefault(
                tx.accountId(),
                new AccountState(0L, 0L, 0L)
            );

            // Only valid if a sequence always represents the exact same event.
            if (tx.sequence() <= current.lastSequence()) {
                return current; // duplicate or stale event already processed
            }

            if (tx.sequence() != current.lastSequence() + 1) {
                throw new IllegalStateException(
                    "Sequence gap for " + tx.accountId()
                        + ": expected " + (current.lastSequence() + 1)
                        + " but got " + tx.sequence()
                );
            }

            long newBalance = Math.addExact(
                current.balanceMinor(), tx.amountMinor()
            );
            long newCount = Math.addExact(
                current.transactionCount(), 1L
            );

            AccountState updated = new AccountState(
                tx.sequence(), newBalance, newCount
            );
            states.put(tx.accountId(), updated);
            return updated;
        }

        public synchronized Map<String, AccountState> snapshot() {
            return Map.copyOf(states);
        }
    }

    public static void main(String[] args) {
        List<Transaction> transactions = List.of(
            new Transaction("A", 1, 10_000),
            new Transaction("B", 1, 5_000),
            new Transaction("A", 2, -2_500),
            new Transaction("B", 2, -1_000),
            new Transaction("A", 3, 4_000)
        );

        StateStore store = new StateStore();

        for (Transaction tx : transactions) {
            AccountState state = store.apply(tx);
            System.out.printf(
                "account=%s seq=%d balance=%d count=%d%n",
                tx.accountId(), state.lastSequence(),
                state.balanceMinor(), state.transactionCount()
            );
        }

        System.out.println("Final states: " + store.snapshot());
    }
}
~~~

Output updated in arrival order:

~~~text
account=A seq=1 balance=10000 count=1
account=B seq=1 balance=5000 count=1
account=A seq=2 balance=7500 count=2
account=B seq=2 balance=4000 count=2
account=A seq=3 balance=11500 count=3
~~~

### 9.1. Why detect sequence gaps?

If account A receives sequence 3 while state is only at sequence 1, the system cannot tell whether transaction 2 was lost or merely delayed. Applying 3 before 2 can violate credit limits, minimum balance rules, or business state.

In a real system, you can:
- Hold sequence 3 in a pending buffer.
- Request replay of sequence 2.
- Put key A into a paused state.
- Time out and emit an alert or quarantine the partition.

The code example uses `synchronized` to illustrate atomic updates within one JVM. It does not replace transactions or partition ownership in a cluster.

## 10. Associativity and parallel accumulation

A combine operation is associative if:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

If an identity element \(e\) exists:

\[
e \oplus a = a \oplus e = a
\]

For example, non-overflowing integer addition, min/max, and string concatenation are associative. Subtraction and division are not associative.

### 10.1. Map then combine

If the combine operation is associative, data can be partitioned, partial aggregates computed, and then combined:

~~~mermaid
flowchart TD
    I["Input records"] --> P{"Partition"}
    P --> A["Partial aggregate A"]
    P --> B["Partial aggregate B"]
    P --> C["Partial aggregate C"]
    A --> M["Combine"]
    B --> M
    C --> M
    M --> O["Final aggregate"]
~~~

Example total revenue:
- Worker A computes sum of partition A.
- Worker B computes sum of partition B.
- Worker C computes sum of partition C.
- Coordinator sums the three totals.

This improves scalability, but is only valid when combining preserves semantics.

### 10.2. Associative is not synonymous with commutative

String concatenation is associative:

\[
("a" + "b") + "c" = "a" + ("b" + "c")
\]

But not commutative:

\[
"a" + "b" \ne "b" + "a"
\]

Therefore, batches can be split and concatenated provided batch order is preserved. Results cannot be arbitrarily merged in completion order if output must preserve input order.

### 10.3. Floating-point is not strictly associative

Floating-point numbers suffer rounding errors. For example:

\[
(10^{16} + (-10^{16})) + 1 = 1
\]

but:

\[
10^{16} + ((-10^{16}) + 1) \approx 0
\]

Consequently, parallel reduction can yield slightly different results from sequential reduction. If reproducible financial or scientific results are required, choose an appropriate numeric representation and rounding policy.

### 10.4. Running prefix in distributed computing

A final total can combine partial sums. However, to produce a running total for each record in global order, partial sums alone are insufficient.

One approach:
1. Split input into ordered partitions.
2. Compute the sum of each partition.
3. Compute the prefix offset from preceding partitions.
4. Within each partition, perform a local scan and add the partition's offset.

This is a parallel prefix scan. It enables speedup, but requires preserving partition order and handling data boundaries consistently.

## 11. Accumulation with CompletableFuture and Reactive Streams

### 11.1. CompletableFuture

`CompletableFuture` fits when an asynchronous result updates an accumulator after a dependency finishes. However, if multiple callbacks mutate shared state concurrently, updates must be serialized per key or synchronized.

A structurally safe pattern chains dependent futures:

~~~java
CompletableFuture<Long> total = CompletableFuture.completedFuture(0L);

for (long amount : amountsMinor) {
    total = total.thenApply(previous ->
        Math.addExact(previous, amount)
    );
}
~~~

Each step awaits the previous step's state, preserving order. However, this chain serializes addition; if calculations are independent, they can run in parallel first and then combine with a valid merge operation.

Do not call `join` from a worker inside the same executor to wait for a child task requiring that same worker; this can cause thread-pool starvation. Prefer `thenApply`, `thenCompose`, and asynchronous combinators.

### 11.2. Reactive Streams

A stream can use operators:
- `scan`: emits accumulated state after each element.
- `reduce`: emits final aggregated result upon stream completion.
- `groupBy`/keyed state: accumulates separately per key, depending on the library.
- Window operators: accumulate per window.

Specific operators depend on the library. Java `Flow` in the JDK provides `Publisher`/`Subscriber`/`Subscription` without built-in `scan` or `reduce` operators; you must build a custom processor or use a library like Reactor/RxJava.

### 11.3. Backpressure when state updates are slow

If the state store is slower than upstream speed:
- Limit the number of in-flight updates.
- Request more only when state updates and checkpoints complete.
- Use bounded-capacity queues.
- Batch updates if semantics allow.
- Monitor update latency and per-key backlog.

Do not ingest unbounded events and hold all pending state updates in RAM. Backpressure must be tied to state update capacity, not merely input reading capacity.

## 12. Replay, duplicates, and idempotency

Stateful pipelines often must replay records after crashes or during checkpoint recovery. Adding the same transaction twice corrupts the balance.

Example:
- Current state: 1,000.
- Event deposit-42: +100.
- First time: state becomes 1,100.
- Replayed event: state becomes 1,200 without duplicate protection.

### 12.1. Idempotency key

Each event needs a stable ID or partition/offset pair to detect prior processing:

~~~text
process(event):
    if processed(event.id):
        return currentState

    newState = update(currentState, event)
    atomically:
        save(newState)
        markProcessed(event.id)
~~~

Updating state and marking the event processed must share a transaction or equivalent recovery protocol. If state is saved without persisting the dedup marker and a crash occurs, replayed events can still be added again.

### 12.2. Exactly-once is an end-to-end guarantee

Deduplicating only at the consumer does not automatically ensure exactly-once for external side effects. Consider:
- Input offset/ack.
- State update.
- Database transaction.
- Output event.
- External API side effect.

Transactional outbox, idempotent sinks, or integrated transactions help align boundaries. Otherwise, accept at-least-once and design idempotent side effects.

### 12.3. Snapshots and changelogs

For large state, replaying the entire history on every restart can be too slow. You can:
- Write a state snapshot at checkpoints.
- Write a changelog of updates after the snapshot.
- On recovery, load the snapshot and replay the changelog.
- Delete old logs only after the snapshot/checkpoint is durable and no consumer needs replay.

Snapshots must match the corresponding input offset/version; if a state snapshot is at offset 100 while the checkpoint claims processing reached 120, events can be skipped or replayed.

## 13. Handling late, out-of-order events, and corrections

In event-time aggregation, a window may already have emitted results before a late event arrives. The system must choose:
- **Drop late event:** discard if beyond allowed lateness.
- **Side output:** route late events to a separate stream for handling.
- **Update/retraction:** emit a correction or a replacement result.
- **Reopen window:** retain state longer to accept late events.

If the sink is append-only, emitting corrections requires a schema indicating which result is superseded. If the sink supports upserts by key and window, a newer aggregate version can be written.

For sequential transaction streams, a late event can invalidate all subsequent states. If inserting older events is permitted, replaying from that sequence or using event sourcing to rebuild state may be required.

## 14. Checkpointing and state recovery

A checkpoint typically must store:
- Current accumulator state.
- Processed input offset/sequence.
- Dedup state or high-water mark.
- Windows and watermarks, if applicable.
- Schema and update logic version.
- Partition/key ownership metadata.

~~~mermaid
sequenceDiagram
    participant I as Input log
    participant P as Processor
    participant S as State store
    participant C as Checkpoint

    I->>P: Event offset 120
    P->>S: Update accumulator
    S-->>P: State committed
    P->>C: Commit offset 120
    Note over S,C: State and offset must share a consistent boundary
~~~

If the offset is checkpointed before state commits, a crash can lose events because recovery will skip that offset. If state commits before the offset, a crash can replay events; transactions or idempotency are then needed to avoid double counting.

Some systems commit state and offsets in the same transaction; others use a write-ahead log or checkpoint barriers. Regardless of mechanism, commit order and replayability must be well-defined.

## 15. Errors during accumulation

An event may fail to update state due to:
- Malformed schema payload.
- Null values or missing fields.
- Arithmetic overflow.
- Sequence gap.
- Invalid key.
- State store unavailable.
- Event violating a business invariant.
- New update logic incompatible with old state.

Policies:
- **Fail-fast:** halt the partition/workflow if continuing is unsafe.
- **Quarantine/dead-letter:** isolate bad events for investigation.
- **Audited skip:** only if business rules permit dropping the event.
- **Retry:** for transient errors like timeouts or storage unavailability.
- **Correction:** emit compensating events if business logic supports it.

Do not coerce every exception to 0 or silently drop events; a single dropped event can corrupt the entire downstream accumulator.

## 16. Observing state and accumulation

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `records_processed_total` | Total records processed |
| `state_updates_total` | Total state updates |
| `state_keys` | Number of keys currently holding state |
| `state_bytes` | Size of the state store |
| `state_update_latency_seconds` | Latency to update the accumulator |
| `state_checkpoint_age_seconds` | Age of the latest checkpoint |
| `state_restore_duration_seconds` | Time to restore state |
| `duplicate_events_total` | Events identified as duplicates |
| `sequence_gap_total` | Count of detected sequence gaps |
| `late_events_total` | Events arriving late |
| `window_state_count` | Number of open windows |
| `state_update_failures_total` | Number of failed updates |

Avoid using `accountId`, `customerId`, or `deviceId` as metric labels when cardinality is high. Use structured traces/logs to trace individual keys.

Also monitor:
- Producer rate vs. state update rate.
- Pending events per key/partition.
- Lag between input offset and checkpoint.
- Replay/duplicate rate.
- Age of oldest state.
- Windows past watermark awaiting cleanup.

## 17. Common mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using stateless processing for history-dependent data | Results fail to reflect record sequence | Build an accumulator with explicit state |
| Confusing reduce with scan | Only final total available, no step-by-step values | Use scan/running aggregate |
| Concurrent unsynchronized updates to same key | Lost updates or overwritten state | Partition by key or atomic updates |
| Applying events out of order | Wrong balance or business status | Sequencing, reorder buffers, or replay |
| Missing duplicate protection | Adding an event multiple times | Idempotency keys and transactions |
| Averaging averages | Wrong result when batch sizes differ | Combine sums and counts |
| Parallelizing non-associative combines | Results depend on batch splitting | Prove associativity or preserve order |
| Using floating point for money | Rounding errors | Integer minor units or `BigDecimal` |
| Retaining all key state indefinitely | Unbounded state store growth | TTL, lifecycle, and quotas |
| Deleting state too early | Subsequent events lose context | Business-aligned TTL and watermarks |
| Checkpointing offset before state commit | Lost events after crash | Transactions or safe commit ordering |
| Silently dropping bad events | Corrupted aggregates, hard to trace | Quarantine, auditing, and clear policy |

## 18. Self-practice exercises

**Exercise 1 — Running total.**

The input sequence is [4, -2, 7, 3]. Compute the running total after each record and the final sum.

*Hint:* [4, 2, 9, 12]; final sum is 12.

**Exercise 2 — Batch average.**

Batch A has 2 values with average 10; Batch B has 8 values with average 20. What is the average of all 10 values?

*Hint:* (2×10 + 8×20)/10 = 18. Not the simple average of 10 and 20.

**Exercise 3 — Sequence gap.**

Account A's state has processed up to sequence 5. Event sequence 7 arrives before sequence 6. Should event 7 be applied immediately?

*Hint:* No, if semantics require sequential order. Buffer 7, wait/replay 6, or apply the gap-handling policy.

**Exercise 4 — Duplicate.**

A +500 deposit event was already added to state, but the broker redelivers the same event after a restart. What mechanism prevents adding it a second time?

*Hint:* Event ID/idempotency key or committed offset; state update and dedup marker need a consistent transaction boundary.

**Exercise 5 — Associative or not?**

How can addition, subtraction, and string concatenation be combined in parallel?

*Hint:* Addition is associative; subtraction is not. String concatenation is associative but not commutative, so part order must still be preserved.

**Exercise 6 — Windowed state.**

A system counts requests per minute by `serviceName`. An event arrives 30 seconds late after the window was emitted. Name two policies that can be used.

*Hint:* Allowed lateness and re-emit updated aggregate; or route the event to a side output/drop per contract.

**Exercise 7 — Checkpointing.**

State has updated event offset 100, but the checkpoint only saved offset 99. After a restart, event 100 is replayed. How do you avoid double counting?

*Hint:* Deduplication/transactions or persist state and offset in the same checkpoint commit. If replay is expected by design, updates must be idempotent by event identity.

## Conclusion

**Accumulating values across a record sequence** is the process of maintaining an accumulator and updating it per event. Fold/reduce typically yields a final aggregated result; scan produces a running value after each record. When state depends on order, sequences and rules for late events belong in the data contract.

To accumulate accurately and scalably, define state scope (global, keyed, partitioned, or windowed), whether combine operations are associative, handling for duplicates/gaps/errors, quotas and TTLs, and checkpoint boundaries against input offsets. Java `CompletableFuture` can chain dependent updates; Reactive Streams can use `scan`/`reduce` and backpressure for flow control. In distributed environments, partition ownership, idempotency, and consistent state recovery keep accumulated results accurate after retries or crashes.