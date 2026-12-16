# Keyed Joins and Record Matching Conditions

## 1. Why Join Streams by Key?

In **DATAFLOW_PROGRAMMING**, data flows through processing nodes along dependency relationships. When a pipeline has multiple independent event sources, we often need to pair related records to produce a richer result. For example, an e-commerce system receives order details from one stream and payment details from another. Two related records can arrive at different times, out of order, or be processed on different workers.

If paired by **arrival order**, the first record of the orders stream could be paired with the first record of the payments stream even though they belong to different orders. The right approach is to identify a **correlation key** such as `orderId`, and pair only records satisfying both the key and relevant business conditions.

```mermaid
flowchart LR
    O["Orders stream"] --> K1["Normalize orderId"]
    P["Payments stream"] --> K2["Normalize orderId"]
    K1 --> J["Join by orderId"]
    K2 --> J
    J --> R["Order + payment"]
```

This topic belongs to the **Stream Composition** chapter of the **DATAFLOW_PROGRAMMING** module. It builds on graphs, firing conditions, data contracts, and transformations to solve data pairing across pipelines, asynchronous processing, Reactive Streams, and distributed systems.

After this lesson, you will be able to:

- Choose appropriate join keys, including single keys, composite keys, and versioned keys.
- Distinguish inner join, left/right/full outer join, semi join, and anti join in stream processing.
- Define additional matching predicates such as time, state, or value ranges.
- Handle duplicate keys, late-arriving data, time windows, and waiting state.
- Design partitioning, memory bounds, error handling, and duplicate-match prevention in distributed execution.

## 2. Join Keys and Matching Conditions

A **join key** is an attribute or set of attributes used to identify related records. For example:

| Stream | Record | Key |
|---|---|---|
| `orders` | `{orderId: "O-17", customerId: "C-2", total: 125}` | `orderId = O-17` |
| `payments` | `{paymentId: "P-8", orderId: "O-17", amount: 125}` | `orderId = O-17` |
| `shipments` | `{shipmentId: "S-3", orderId: "O-17", carrier: "VNPost"}` | `orderId = O-17` |

Joining all three streams by `orderId` produces a consolidated record for the same order. Keys should have these properties:

- **Stable:** does not vary with formatting, time, or processing location.
- **Consistent:** producers use the same normalization rules and semantics.
- **Sufficiently distinct:** does not accidentally pair two separate entities.
- **Traceable:** preserved across transformation nodes for joining and observability.

### 2.1. Single Keys and Composite Keys

A single key uses one field, such as `orderId`. When a value is unique only within a tenant or system scope, include the scope in the key:

\[
K=(tenantId, orderId).
\]

For instance, `orderId = 1001` may appear in two tenants. Joining solely on `orderId` would mix data across two organizational customers. A composite key can be represented by a tuple or a type with consistent `equals`/`hashCode`:

```java
record OrderKey(String tenantId, String orderId) {}

OrderKey key = new OrderKey("tenant-a", "1001");
```

Avoid naively concatenating strings like `tenantId + orderId` without an unambiguous delimiter or encoding: `("ab", "c")` and `("a", "bc")` both produce `"abc"`. Tuples or structured serialization avoid such collisions.

### 2.2. Matching Conditions Beyond Key Equality

A general join can be described by a predicate:

\[
match(a,b)=key(a)=key(b)\land P(a,b),
\]

where `P(a,b)` is an additional condition. For example, pair transactions with the same `orderId` only if:

- payment status is `SETTLED`;
- payment timestamp falls within an allowed interval around order creation time;
- currencies of both records match;
- payment amount equals the total due.

These conditions filter out records that share a key but do not belong to the same business match. However, distinguish **matching conditions** from **post-join output filters**: filtering only after joining allows invalid pairs to occupy memory and generate unnecessary intermediate pairs.

### 2.3. Null Keys, Normalization, and Versioning

Missing or null keys need an explicit policy. In SQL, `NULL = NULL` does not evaluate to `TRUE`; it evaluates to `UNKNOWN`. Other APIs or libraries may treat null differently. Never assume records missing keys will automatically match one another. Usually, they should be routed to an error/invalid branch or governed by an explicit rule.

Key values must also be normalized consistently: `"o-17"` vs. `"O-17"`, leading/trailing whitespace, Unicode normalization, or case-sensitive IDs. If producer and consumer normalize differently, valid records may fail to find their counterparts. When key rules change, consider adding a `keyVersion` or a compatible migration so old and new streams do not mispair.

## 3. Join Types and Output Semantics

Suppose the left stream is `orders`, the right stream is `payments`, and the key condition is `orders.orderId = payments.orderId`.

| Join type | Result |
|---|---|
| **Inner join** | Emits only pairs with matching records in both streams |
| **Left outer join** | Keeps all left records; right fields are absent when no partner exists per completion policy |
| **Right outer join** | Keeps all right records; left fields are absent when no partner exists |
| **Full outer join** | Keeps records from both sides, pairing matches and representing unmatched sides |
| **Semi join** | Emits a left record if at least one matching right record exists; typically does not multiply left records by partner count |
| **Anti join** | Emits a left record if no matching right record has arrived within the defined scope and deadline |

Sample data:

```text
orders:   O-1, O-2, O-3
payments: O-1, O-3, O-4
```

| Type | Illustrative keys/results |
|---|---|
| Inner | `O-1`, `O-3` |
| Left outer | `O-1`, `O-2 (payment absent)`, `O-3` |
| Right outer | `O-1`, `O-3`, `O-4 (order absent)` |
| Full outer | `O-1`, `O-2 (payment absent)`, `O-3`, `O-4 (order absent)` |
| Left semi | `O-1`, `O-3` |
| Left anti | `O-2` once determined that the window to receive a valid payment has expired |

For **unbounded streams**, left/full/anti joins face a harder question than finite tables: when can you conclude that a record will never have a partner? Not seeing a payment right now does not mean a payment will not arrive in the future. Therefore, contractual deadlines, windows, watermarks, or completion signals are required.

## 4. Cardinality: One-to-One, One-to-Many, and Many-to-Many

Sharing a key does not imply each side has only one record. **Cardinality** describes how many records can match per key:

| Relationship | Example | Consequence in join |
|---|---|---|
| One-to-one (1:1) | One order has one final payment record | At most one pair per order |
| One-to-many (1:N) | One order has multiple payment attempts | One order can produce multiple pairs across attempts |
| Many-to-one (N:1) | Many line items reference one product | Each line item can join with the same product record |
| Many-to-many (N:M) | One customer has many orders, one campaign targets many customers | Result count can grow as the product of record counts on each side |

If a key has \(m\) records on the left and \(n\) records on the right, a standard equijoin can emit up to:

\[
N_{out}=m\times n.
\]

For instance, `O-17` has 2 payment attempts and 3 shipment updates with the same key. A direct join can produce 6 pairs. That is not necessarily an engine bug—it is the consequence of many-to-many semantics. If business logic needs only **the last successful payment**, filter/select the appropriate record before joining or tighten the predicate.

To avoid unintended multiplication:

- Determine unique keys and expected cardinality of each stream.
- If you only need existence checks, use a semi join instead of joining and deduplicating.
- If you need the latest record, define ordering using `eventTime` and a deterministic tie-breaker.
- If one record can match many, bound outputs or aggregate beforehand.
- Measure matches per key to detect hot keys or anomalous data.

## 5. Keyed Joins on Two Finite Streams

With two complete datasets, a **hash join** works by building a lookup table for one side by key and then scanning the other side for matches. Simple pseudocode:

```text
hashTable = map key -> list of right records

for each rightRecord in rightInput:
    hashTable[rightRecord.key].append(rightRecord)

for each leftRecord in leftInput:
    matches = hashTable[leftRecord.key]
    for each rightRecord in matches:
        if predicate(leftRecord, rightRecord):
            emit(join(leftRecord, rightRecord))
```

If the right side has \(N\) records, the left side has \(M\) records, and hashing behaves well on average, expected time is roughly \(O(N+M+R)\), where \(R\) is the number of emitted result pairs. Hash-table memory scales with the number of retained right-side records. If keys are skewed, a single bucket can become very large and raise real costs.

### 5.1. Choosing Build and Probe Sides

Hash joins typically pick the **smaller** side as the lookup table (*build side*) to minimize memory, scanning the other side (*probe side*). However, for a left outer join, the system must track which left records matched; for a full outer join, it must track both sides to emit unmatched records. When data exceeds memory, partitioned hash joins, disk spilling, or distributed engines are required.

### 5.2. SQL Example

```sql
SELECT
    o.order_id,
    o.customer_id,
    p.payment_id,
    p.status,
    p.amount
FROM orders AS o
INNER JOIN payments AS p
    ON p.order_id = o.order_id
   AND p.currency = o.currency
WHERE p.status = 'SETTLED';
```

Here the key is `order_id`, and `currency` is an additional matching condition. `status` is filtered after the join in this query. If you want to pair only with `SETTLED` payments, placing the status predicate inside `ON` preserves intended semantics when switching to an outer join; placing conditions in `ON` vs. `WHERE` can change outer-join outputs.

The SQL above illustrates joining stored finite datasets. For streams, a time policy is needed to define which records are still eligible to match and when state can be purged.

## 6. Joining Two Unbounded Streams: State, Time, and Windows

In stream processing, two streams may never end. The engine cannot retain every observed record forever waiting for a partner. It typically stores per-key state and bounds matching scope using a **time window**, **TTL**, or another completion rule.

For example, pair `OrderCreated` with `PaymentSettled` if they share `orderId` and occur within 30 minutes:

\[
match(o,p)\iff o.orderId=p.orderId
\land 0\le p.eventTime-o.eventTime\le 30\text{ minutes}.
\]

```mermaid
flowchart LR
    O["OrderCreated"] --> S["State by orderId"]
    P["PaymentSettled"] --> S
    S --> W{"Same key and within 30 min?"}
    W -->|"Yes"| J["Emit OrderPayment"]
    W -->|"No / expired"| U["Unmatched / separate branch"]
```

### 6.1. Event Time vs. Processing Time

- **Event time:** when the event actually occurred according to the timestamp in the data.
- **Processing time:** when the system receives/processes the event.

The two values can diverge due to slow networks, retries, source clock skew, or delayed batches. If business logic specifies "payment within 30 minutes after order creation," event time is usually needed. Using processing time could mistakenly reject a timely payment delivered late.

### 6.2. Tumbling, Sliding, and Session Windows

| Window type | Definition | Use case |
|---|---|---|
| **Tumbling** | Fixed-size, non-overlapping intervals | Joining data per minute or per hour |
| **Sliding** | Fixed-length intervals advancing by a step smaller than the length | Analyzing the trailing 10 minutes, updated every minute |
| **Session** | Groups events separated by inactivity gaps | Grouping user activity until no interaction occurs for a threshold duration |

Choose window types based on business semantics and event frequency. Long windows capture more late records but retain state longer and may emit more pairs. Short windows save resources but risk missing valid partners.

### 6.3. Watermarks and Late Records

A **watermark** estimates the event-time progress of a stream: the system uses it to infer that most events with timestamps earlier than a threshold have arrived. Watermarks do not strictly prove that no older records remain; events can still arrive later than assumed.

When a watermark passes a window's close boundary, the engine can emit final results, emit unmatched records for outer joins, and clean up state. For events arriving after the watermark, the system needs a policy:

- drop and record late-event metrics;
- route to a side output or dead-letter stream;
- allow updating results within an additional allowed-lateness interval;
- emit corrective outputs (*retraction/update*) if the sink supports them.

Do not interpret a watermark as an exact timer. Latency, clock skew, and source distribution must be factored into configuration.

## 7. Join State and Key Lifecycle

A keyed stream join typically maintains state resembling:

```text
state[key] = {
    leftRecords:  [...],
    rightRecords: [...],
    timers:       [...],
    matchedIds:   [...]
}
```

When a record arrives:

1. Normalize and extract the key.
2. Look up the key's state or initialize new state.
3. Search opposite-side records satisfying matching conditions (key, time, predicate).
4. Emit results for each valid pair according to defined cardinality.
5. Store the new record and update matched status.
6. Register a timer/TTL to handle unmatched records and release state.

Pseudo-implementation:

```text
onLeft(left):
    key = keyOf(left)
    expireOldState(key, currentWatermark)
    matches = state[key].rightRecords.filter(
        right -> withinWindow(left, right) && predicate(left, right))
    for right in matches:
        emit(combine(left, right))
    state[key].leftRecords.add(left)
    scheduleCleanup(key, expiryOf(left))

onRight(right):
    key = keyOf(right)
    expireOldState(key, currentWatermark)
    matches = state[key].leftRecords.filter(
        left -> withinWindow(left, right) && predicate(left, right))
    for left in matches:
        emit(combine(left, right))
    state[key].rightRecords.add(right)
    scheduleCleanup(key, expiryOf(right))
```

This pseudocode illustrates inner-join logic; it does not cover concurrency synchronization, duplicates, outer joins, concrete watermark mechanics, or checkpointing. A production runtime must perform state updates and output emission under the platform's consistency guarantees.

### 7.1. TTL and State Cleanup

If a key appears only once, state can be deleted after matching and all required emissions finish. If either side can have multiple records, you cannot clear the entire bucket right after the first pair. You must know when no more valid records can arrive, such as when a window closes or a TTL expires.

TTL limits **state retention by processing time** in some systems; it is not automatically equivalent to an event-time window. If a source stalls, a short TTL can evict state before its partner arrives. Therefore, state cleanup choices must align with the time model, watermarks, and source SLAs.

## 8. Composite Matching Conditions and Temporal Joins

Many business domains cannot rely solely on key equality. Common predicate forms include:

| Condition | Example | Notes |
|---|---|---|
| Key + time interval | Same `deviceId`, within 5 seconds | Choose event time vs. processing time |
| Key + state | Same `orderId`, payment has status `SETTLED` | Status can evolve over time |
| Key + numeric range | Same `productId`, temperature within threshold | Define units and inclusive/exclusive bounds |
| Composite key | `(tenantId, accountId)` | Normalize each component |
| Temporal/as-of join | Pair with profile version valid at event time | Must retain version history and validity intervals |

### 8.1. Temporal / As-Of Join

Suppose a transaction stream needs the exchange rate active **at transaction time**. The rate stream emits versions:

```text
USD/EUR = 0.91, validFrom = 09:00
USD/EUR = 0.92, validFrom = 10:30
```

A transaction at `10:10` must join with rate `0.91`, while a transaction at `10:45` joins with `0.92`. The typical condition is:

\[
rate.validFrom\le transaction.eventTime
\]

selecting the record with the greatest `validFrom` not exceeding transaction time, for the same currency pair. This is an **as-of join**, not an exact-timestamp equality join.

If the rate source emits retroactive corrections, previously emitted results may need updating or retaining the original version used for auditing. Explicitly define whether **event time** or **system-known time** (bitemporal semantics) applies to avoid unexpected historical mutations.

### 8.2. Spatial or Range Matching Conditions

In some problems, the predicate is a distance or range: devices sharing `siteId` and within 100 meters; sensors in the same zone measuring within a window. Not every record with the same key matches. Spatial indexes, bucketing, or a coarse filter followed by exact predicate verification may be required. When using geohashes or buckets for speed, two nearby points on opposite sides of a cell boundary fall into different buckets; check neighboring buckets to avoid missing valid pairs.

## 9. Java Example: In-Memory Keyed Join

The following example illustrates a one-to-one-style inner join (by key lookup) over two finite lists using a `Map`. It helps explain key principles; it is not a distributed streaming engine and does not manage event time or backpressure.

```java
import java.util.*;

public class KeyedJoinDemo {
    record Order(String orderId, String customerId, long totalCents) {}
    record Payment(String paymentId, String orderId, String status,
                   long amountCents) {}
    record OrderPayment(Order order, Payment payment) {}

    static List<OrderPayment> innerJoin(
            List<Order> orders, List<Payment> payments) {
        Map<String, List<Payment>> byOrder = new HashMap<>();
        for (Payment payment : payments) {
            byOrder.computeIfAbsent(payment.orderId(), ignored -> new ArrayList<>())
                    .add(payment);
        }

        List<OrderPayment> result = new ArrayList<>();
        for (Order order : orders) {
            for (Payment payment : byOrder.getOrDefault(
                    order.orderId(), List.of())) {
                // Additional predicate: pair only settled payments
                // whose amount matches the order total.
                if ("SETTLED".equals(payment.status())
                        && payment.amountCents() == order.totalCents()) {
                    result.add(new OrderPayment(order, payment));
                }
            }
        }
        return result;
    }

    public static void main(String[] args) {
        var orders = List.of(
                new Order("O-1", "C-1", 12500),
                new Order("O-2", "C-2", 9000));
        var payments = List.of(
                new Payment("P-1", "O-1", "SETTLED", 12500),
                new Payment("P-2", "O-2", "PENDING", 9000),
                new Payment("P-3", "O-9", "SETTLED", 7000));

        innerJoin(orders, payments).forEach(System.out::println);
        // Only pair O-1 / P-1.
    }
}
```

Save as `KeyedJoinDemo.java`, run with JDK 17+:

```bash
javac KeyedJoinDemo.java
java KeyedJoinDemo
```

In this example:

- `byOrder` is a hash table mapping `orderId` to a list of payments.
- The outer loop iterates over each order; the inner loop inspects all payments sharing that key.
- The additional predicate requires `SETTLED` and `amountCents` matching `totalCents`.
- If multiple payments share the key and satisfy the predicate, the output can contain multiple pairs; the code does not automatically enforce one-to-one.

If business logic requires strictly one payment per order, enforce uniqueness and specify behavior when two valid payments exist: raise a data-quality error, pick the latest by timestamp with a tie-breaker, or aggregate. Avoid picking the first element of a `List` without deterministic ordering.

## 10. Partitioning and Distributed Execution

When two streams are processed across multiple workers, records sharing a key must be routed to the same state owner or have a consistent state lookup mechanism. The standard method is **hash partitioning by key**:

\[
partition(k)=hash(k)\bmod N,
\]

where \(N\) is the partition count. Producers for both streams must use the same rule so records with the same key land on the same partition. When changing partition counts, hashing algorithms, or migrating systems, plan state migration and avoid splitting a key across two workers during transitions.

### 10.1. Hot Keys and Skew

If most records share a single `customerId` or `tenantId`, that partition receives far heavier load than others. This is **data skew / hot key**. Adding workers will not fix it if the same key still routes to one partition.

Options to consider:

- Choose a composite key with finer granularity that still preserves join semantics.
- Split pre-processing/aggregation across sub-shards and merge at a final step if the operation allows.
- Broadcast small reference tables, or cache dimension records under explicit freshness policies.
- Monitor record counts, state size, and latency per partition.

Never inject random salts into a key purely to spread load if the two streams cannot reproduce the exact same salted key; doing so breaks matching.

### 10.2. Retries, Duplicates, and Output Consistency

In distributed systems, an event may be redelivered after a worker failure. If the same record pair is processed twice, the sink can receive duplicate join outputs. Assign deterministic result identifiers, such as `(leftEventId, rightEventId, joinVersion)`, along with appropriate idempotency or transactional policies. State checkpoints and source offsets must also stay consistent with outputs under the system's claimed delivery guarantees.

Do not label a join "exactly once" merely because code checks pairs before emitting. That guarantee also depends on state persistence, checkpoints, offset commits, sink behavior, and crash recovery.

## 11. Backpressure and State Bounds

Joins often hold one side while waiting for the other. If the left stream emits faster than the right stream, or one key accumulates too many records, state grows steadily. Necessary bounds include:

| Bound | Purpose | Action when exceeded |
|---|---|---|
| Pending records per key | Prevent one key from exhausting all memory | Fail, spill, or cap per contract |
| Total state capacity | Keep system resources stable | Backpressure, spill, or reject data |
| TTL/window | Bound age of unmatched records | Emit unmatched/late or clean up per policy |
| Results per key | Prevent output explosion under N:M cardinality | Cap, aggregate, or enforce stricter business rules |
| In-flight tasks | Prevent downstream overload | Adjust demand or worker concurrency |

In Reactive Streams, a subscriber uses `request(n)` to limit upstream emission. However, **backpressure alone does not solve join state**: a received record may have to be retained for minutes waiting for its partner. The engine still needs state caps, TTLs/windows, and rate-mismatch policies.

With two streams, throttling may need to balance both sides. Stopping only the fast stream without letting the slow stream proceed can stall the very data needed to complete pairs. Demand policies must account for state capacity and per-source progress.

## 12. Observability and Testing for Keyed Joins

In operations, track not only output volume, but also **matching quality**:

- record counts received from each stream;
- unique key counts, keys without partners, and keys with multiple partners;
- pairs emitted per key and match rate;
- records dropped due to predicates, out-of-window timestamps, or missing keys;
- late events, duplicates, and retry counts;
- state size, pending record age, timer counts, and cleanup latency;
- per-partition load, hot-key distribution, and in-flight task count.

A useful test suite includes:

1. **Out-of-order arrival:** payment arrives before order and vice versa; final results must match while within matching scope.
2. **Mismatched keys:** no pairs emitted when `orderId` differs.
3. **Null/missing keys:** routed to error or unmatched branch per contract.
4. **Multiple records per key:** verify pair counts per cardinality rather than assuming one-to-one.
5. **Predicate failure:** matching key but wrong status, currency, or time must not pair.
6. **Window boundaries:** test exact boundary equality, just inside, and just outside.
7. **Late events:** verify post-watermark behavior matches policy.
8. **Restart/retry:** no duplicate emissions beyond contract after recovery.
9. **Hot keys and high load:** state remains bounded and latency stays observable.

Test both **safety** (never mispairing, never emitting invalid pairs) and **liveness** (valid pairs eventually emit or terminate on an explicit timeout). A system with a high match rate that mixes tenants is unsafe; a system that never mispairs but holds unmatched records forever cannot run stably.

## 13. Self-Practice Exercises

**Exercise 1 — Choosing the Join Key.** Both `orders` and `payments` have `orderId`, but `orderId` is unique only per `tenantId`. Identify the join key and give an example of what happens if you join only on `orderId`.

**Exercise 2 — Cardinality.** For key `O-17`, the left stream has 3 records and the right stream has 2 records. How many pairs can a keyed inner join emit at most? If you only need to know whether the right side has at least one record, which join type should you use?

**Exercise 3 — Time Condition.** `OrderCreated` occurs at 10:00 and `PaymentSettled` at 10:25. The predicate permits payment from 0 to 30 minutes after order creation. If the payment is received by the system at 11:10, should event time or processing time evaluate the condition? What happens if the watermark has already passed the window?

**Exercise 4 — Outer and Anti Joins on Streams.** An order has not seen a payment after 2 minutes. Why can't you immediately conclude the order is unpaid if payments can arrive late? Propose a mechanism to determine unmatched records.

**Exercise 5 — Joining Multiple Payment Attempts.** An order has two payments: `PENDING` and `SETTLED`. If all records are joined by `orderId`, what happens? Describe a predicate or selection step to produce only one valid invoice.

### Suggested Answers

- **Exercise 1:** Join key `(tenantId, orderId)`. Using `orderId` alone can pair `tenant-A/O-17` with a payment from `tenant-B/O-17`.
- **Exercise 2:** At most \(3\times2=6\) pairs. If only existence is needed, use a semi join so left records are not multiplied.
- **Exercise 3:** Use event time because the business condition refers to when events occurred; the 10:25 payment is within the window despite arriving at 11:10. If the watermark already closed the window, apply the late-event policy (drop, side output, or update results if supported).
- **Exercise 4:** Not seeing a payment yet does not prove none exists; a window/timeout or watermark is needed to bound waiting. Only emit unmatched/anti-join results per contract after the window closes.
- **Exercise 5:** A direct join produces multiple pairs, including with `PENDING`, if no predicate restricts it. Filter `status='SETTLED'` and enforce uniqueness; if multiple `SETTLED` records exist, select by event-time ordering with a tie-breaker or raise a cardinality error.

## 14. Summary

**Keyed joins** pair records sharing a business identifier; **matching conditions** add rules for state, time, units, or ranges. Designing a join requires clarifying join type, cardinality, missing/duplicate key handling, time bounds, and state lifecycle. For unbounded streams, watermarks/windows/TTLs establish when unmatched records can be concluded and memory freed.

In **DATAFLOW_PROGRAMMING**, a keyed join is a crucial merging node for combining asynchronous and distributed sources. Preserve correlation keys throughout the pipeline, partition both streams consistently, bound state and outputs, handle late/duplicate events intentionally, and test both match correctness and progress under realistic load.
