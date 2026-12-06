# Preserving Order When Removing Duplicate Records

> **Chapter:** Deduplication  
> **Module:** `DATA_PROCESSING` — Designing data processing pipelines through normalization, filtering, transformation, grouping, join, and aggregation using Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing while addressing state, time windows, backpressure, failures, and result verification.

## 1. Learning Objectives

After this lesson, learners can:

1. State precisely what constitutes **duplicate records**, **input order**, **retained records**, and **output order**.
2. Distinguish three policies: keeping the **first occurrence**, keeping the **last occurrence**, and using the **last value at the first position**.
3. Choose the right Java Collections (`LinkedHashSet`, `LinkedHashMap`) or Stream API `distinct()` to remove duplicates while preserving committed order.
4. Implement keyed deduplication in Java 17 and verify results as well as edge cases such as matching keys with differing payloads.
5. Understand the limitations of `HashSet`, `HashMap`, `unordered()`, parallel streams, and deduplicating within isolated chunks.
6. Design deduplication state across batch, streaming, and distributed processing with clear ordering rules, checkpoints, TTL, late data, and reconciliation.

## 2. Why Does Deduplication Also Need to Care About Order?

An order-event source can redeliver records due to retries, lost acknowledgments, or file rereads. There can also be multiple valid updates for **the same order**. Both situations create multiple rows sharing a key, yet they are not necessarily handled the same way.

Suppose updates arrive in this source order:

| Source Position | `orderId` | `status` | `amountVnd` |
|---:|---|---|---:|
| 1 | `o-01` | PAID | 100 |
| 2 | `o-02` | PAID | 80 |
| 3 | `o-01` | PAID | 130 |
| 4 | `o-03` | PENDING | 20 |
| 5 | `o-02` | PAID | 90 |

With `orderId` as the duplicate key, outputs differ depending on policy:

| Policy | Retained Records, in Output Order | Interpretation |
|---|---|---|
| **First wins** | `o-01@1:100` → `o-02@2:80` → `o-03@4:20` | Picks first occurrence, preserves order of first occurrences |
| **Last wins, last-position order** | `o-01@3:130` → `o-03@4:20` → `o-02@5:90` | Picks last occurrence, emits in order of last occurrence |
| **Last value, first-position order** | `o-01@3:130` → `o-02@5:90` → `o-03@4:20` | Value updated from last occurrence, keys remain in first-appearance order |

Notation `o-01@3:130` denotes the record for order `o-01` at source position 3 with amount 130. All three result rows contain **three keys**, yet differ in values or ordering.

If a UI displays orders in their first-appearance order, `first-position order` makes sense. If a report wants final updates ordered by update sequence, `last-position order` fits better. If these are **independent payment events**, never merge by `orderId` when business rules allow multiple payments per order; `paymentId` or `eventId` may be required.

Thus, proper deduplication begins with a **data contract**, not with picking `HashSet`.

## 3. Four Decisions Before Writing Code

### 3.1. Which Key Defines a Duplicate?

Commonly confused concepts:

| Duplicate Rule | Two Records Are Duplicates When | Use Case |
|---|---|---|
| Full-record duplicate | All fields participating in `equals` match | Removing unchanged data copies |
| `eventId` duplicate | Same event ID | Preventing reprocessing **one event** when source redelivers |
| `paymentId` duplicate | Same payment transaction ID | Avoiding double-adding the same payment |
| `orderId` duplicate | Same order | Picking one representative or current version of an order |
| Composite-key duplicate | Same `(customerId, orderId)` or defined key tuple | Key is unique only within a scope |

If a source contains `(customerId=A, orderId=001)` and `(customerId=B, orderId=001)`, comparing only `orderId` drops one record by mistake. Use a `record Key(String customerId, String orderId)` or equivalent typed key; avoid arbitrary string concatenation when components can contain the delimiter.

### 3.2. “First” and “Last” By What Order?

**Encounter order** is the order elements are encountered while traversing a source: in a `List` it is element order, in a file usually line order, in a Kafka partition increasing offset. It **does not automatically equal** `eventTime`, `ingestionTime`, or business version.

Without a deterministic source order, “keep first record” is not a deterministic selection. For instance, iterating directly over a `HashSet`/`HashMap` or gathering data from multiple workers without a merge rule does not establish a system-wide first appearance.

### 3.3. Which Representative Is Kept, and Where Is It Placed?

Choosing **the value** (first/last/latest version) and **output position** (by first appearance, last appearance, time, or key) are two separate decisions. `LinkedHashMap.put(k, newValue)` updates the value yet **does not move the key's position** under default insertion order. Moving a key to its last-occurrence position requires explicit handling.

### 3.4. Scope and Lifetime of State?

Deduplicating within **one file**, **one day**, **one partition**, **a 5-minute window**, or **all history** are distinct contracts. A `Set` knows only keys seen in current memory; once a job restarts or TTL evicts a key, old copies can be accepted again.

## 4. Preserving Order With Java Collections

### `HashSet` and `HashMap` Do Not Guarantee Iteration Order

`HashSet` and `HashMap` support efficient hash-based lookup, yet **do not guarantee iteration order matches insertion order**. Do not rely on `new ArrayList<>(hashSet)` or `hashMap.values()` to produce source-ordered output.

However, you can use `HashSet` **solely for membership checks** while appending retained records to an `ArrayList` as they are read:

```java
Set<String> seen = new HashSet<>();
List<Order> kept = new ArrayList<>();
for (Order order : source) {
    if (seen.add(order.orderId())) {
        kept.add(order); // This List preserves first-appearance order.
    }
}
```

Here output order comes from **the sequentially appended `List`**, not from `HashSet`. `seen.add(key)` returns `true` when the key was absent and has been added. This snippet assumes `Order` and `source` exist and are traversed sequentially; the full Java example in the next section uses concrete record types.

### `LinkedHashSet`: Insertion-Order Iteration, Deduplication by `equals/hashCode`

`LinkedHashSet` preserves insertion order of unique elements:

```java
List<String> rawIds = List.of("o-01", "o-02", "o-01", "o-03", "o-02");
List<String> firstIds = new ArrayList<>(new LinkedHashSet<>(rawIds));
System.out.println(firstIds); // [o-01, o-02, o-03]
```

Re-adding a duplicate element does not move it to the end in `LinkedHashSet`. Thus this structure fits when **the element to keep is itself the key**, or when you only want unique IDs in first-appearance order.

If you place full objects into `LinkedHashSet<Order>`, Java uses `Order`'s `equals/hashCode`. With `record Order(String orderId, BigDecimal amount)`, two objects sharing an ID with different amounts **are not equal**. When deduplication targets a single field, store keys in a `Set` or use `Map<Key, Order>`.

### `LinkedHashMap`: Selecting Records by Key While Preserving Order

`LinkedHashMap` in default insertion-order mode supports three policies:

| Policy | Operation for Key `k`, Record `v` | Iteration Order of `values()` |
|---|---|---|
| First wins | `putIfAbsent(k, v)` | By first appearance |
| Last value, first-position order | `put(k, v)` | By first appearance; value is final record |
| Last wins, last-position order | `remove(k)` then `put(k, v)` | By last appearance |

These operations assume **no `null` values** are stored as representative data. `putIfAbsent` can overwrite an existing `null` value, so validate the data contract first if strict “first wins” is desired.

Do not configure `LinkedHashMap` with `accessOrder=true` for these policies. Otherwise even `get` calls alter iteration order, easily turning input order into access order by accident.

## 5. Complete Java 17 Example: Three Policies, Three Outcomes

The following program uses **an update set with deterministic order**, selects representatives by `orderId`, and prints all three policies. The input is small for clarity; the algorithm can stream records from a file or cursor instead of holding a full `List` in memory.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Objects;

public class StableDedupExample {
    enum Policy {
        FIRST_VALUE_FIRST_POSITION,
        LAST_VALUE_FIRST_POSITION,
        LAST_VALUE_LAST_POSITION
    }

    record OrderUpdate(
        long sourcePosition,
        String orderId,
        String status,
        BigDecimal amountVnd
    ) {}

    static List<OrderUpdate> dedup(
            Iterable<OrderUpdate> source, Policy policy) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(policy, "policy");

        // Default: preserves insertion order of KEYS.
        LinkedHashMap<String, OrderUpdate> chosen = new LinkedHashMap<>();

        for (OrderUpdate item : source) {
            Objects.requireNonNull(item, "item");
            if (item.orderId() == null || item.orderId().isBlank()
                    || item.status() == null || item.amountVnd() == null
                    || item.amountVnd().signum() < 0) {
                throw new IllegalArgumentException("INVALID_ORDER_UPDATE");
            }

            String key = item.orderId();
            switch (policy) {
                case FIRST_VALUE_FIRST_POSITION ->
                    chosen.putIfAbsent(key, item);

                case LAST_VALUE_FIRST_POSITION ->
                    chosen.put(key, item); // Replaces value; key stays at original slot.

                case LAST_VALUE_LAST_POSITION -> {
                    chosen.remove(key);   // Drops previous position of key.
                    chosen.put(key, item); // Reinserts key at the end.
                }
            }
        }

        // values() iterates in the key order maintained by LinkedHashMap.
        return List.copyOf(chosen.values());
    }

    static List<String> describe(List<OrderUpdate> rows) {
        return rows.stream()
            .map(r -> r.orderId() + "@" + r.sourcePosition()
                + ":" + r.amountVnd().toPlainString())
            .toList();
    }

    public static void main(String[] args) {
        List<OrderUpdate> input = List.of(
            new OrderUpdate(1, "o-01", "PAID", new BigDecimal("100")),
            new OrderUpdate(2, "o-02", "PAID", new BigDecimal("80")),
            new OrderUpdate(3, "o-01", "PAID", new BigDecimal("130")),
            new OrderUpdate(4, "o-03", "PENDING", new BigDecimal("20")),
            new OrderUpdate(5, "o-02", "PAID", new BigDecimal("90"))
        );

        List<OrderUpdate> first = dedup(
            input, Policy.FIRST_VALUE_FIRST_POSITION);
        List<OrderUpdate> lastInFirstOrder = dedup(
            input, Policy.LAST_VALUE_FIRST_POSITION);
        List<OrderUpdate> lastInLastOrder = dedup(
            input, Policy.LAST_VALUE_LAST_POSITION);

        System.out.println("First: " + describe(first));
        System.out.println("Last values, first order: "
            + describe(lastInFirstOrder));
        System.out.println("Last values, last order: "
            + describe(lastInLastOrder));
    }
}
```

Expected output:

```text
First: [o-01@1:100, o-02@2:80, o-03@4:20]
Last values, first order: [o-01@3:130, o-02@5:90, o-03@4:20]
Last values, last order: [o-01@3:130, o-03@4:20, o-02@5:90]
```

Here `OrderUpdate` records are **updates to the same order**, not independent events whose amounts should be summed. Before applying `first wins` or `last wins` to actual payment transactions, verify whether an order can have multiple payments. Deduplicating by `orderId` can drop valid revenue if the wrong key is chosen.

### Why Does `put` Not Turn “Last Wins” Into “Last-Position Order”?

After seeing `o-01` and `o-02` for the first time, the key order is `[o-01, o-02]`. Updating `o-01` via `put` only replaces the value of the existing key; the key remains in the first slot. To make order reflect **last appearance**, remove the key from its current slot and reinsert it.

If you want to keep the record with the **highest version**, never substitute “last arrived” for version rules: an older update may arrive late. The contract must specify comparisons by `version`, event time, per-key sequence, and tie-breakers for equal versions.

## 6. Java Stream API: `distinct()` and Its Limitations

On an **ordered stream**, `Stream.distinct()` retains the **first-appearing** element in each `equals` equivalence class. For example:

```java
List<String> ids = List.of("o-01", "o-02", "o-01", "o-03", "o-02");
List<String> stable = ids.stream().distinct().toList();
System.out.println(stable); // [o-01, o-02, o-03]
```

The **ordered stream** condition matters: `List.stream()` has encounter order, whereas streaming an unordered source like `HashSet` does not guarantee “first” per the original source. Calling `unordered()` drops ordering guarantees; `findAny()`, `Collectors.toSet()`, and `HashMap` traversal are likewise unsuitable when deterministic order is required.

### `distinct()` Uses the Object's Full `equals/hashCode`

Suppose:

```java
record PaymentEvent(String eventId, String status) {}
var events = List.of(
    new PaymentEvent("e-01", "PENDING"),
    new PaymentEvent("e-01", "PAID")
);
System.out.println(events.stream().distinct().count()); // 2
```

Both `record`s differ in `status`, so `equals` returns `false`; `distinct()` **does not** deduplicate by `eventId` alone. If you only want first-appearing IDs, `map(PaymentEvent::eventId).distinct()` works, yet discards the remaining fields. To retain one representative record per business key, use `LinkedHashMap` or a selector with an explicit contract.

A concise collector form **for an ordered sequential stream**:

```java
LinkedHashMap<String, PaymentEvent> firstById =
    events.stream().collect(
        LinkedHashMap::new,
        (map, event) -> map.putIfAbsent(event.eventId(), event),
        LinkedHashMap::putAll
    );
List<PaymentEvent> firstEvents =
    new ArrayList<>(firstById.values());
```

This is an example of a sequential mutable reduction, not advice to drop the same collector into a parallel stream. Under parallel execution, splitting elements, combining maps, and handling duplicate-key policies must be explicitly designed to preserve global “first” semantics; simple combiner expressions cannot automatically prove that across arbitrary collectors or runtime changes.

### Parallel Streams and `unordered()`

`distinct()` on an **ordered parallel stream** still preserves stability per Stream API encounter-order guarantees, yet may require buffering/synchronization and extra overhead. Adding `unordered()` removes the guarantee of keeping the first representative. A shared `HashSet` inside `filter(e -> seen.add(key))` is also unsafe in parallel execution and introduces side effects tied to execution scheduling.

Therefore, do not enable `parallel()` or `unordered()` solely for speed when **business requirements demand first/last order**. To distribute, define a global position key and a deterministic way to merge representatives.

## 7. “Last Observed” Differs From “Latest Version”

In the `LinkedHashMap` example, “last” meant **the record encountered later in the traversed source**. In distributed systems, networks can deliver older updates after newer ones:

| Receive Position | `orderId` | `version` | `status` |
|---:|---|---:|---|
| 1 | `o-01` | 7 | PAID |
| 2 | `o-01` | 5 | PENDING |

Using `put` in arrival order produces final status `PENDING` (version 5), which is **wrong** if the requirement is highest version. When selecting highest version:

- Compare `version` with valid ascending semantics and uniqueness scope per key.
- Define handling for two records sharing a version with conflicting payloads: report conflict or use a published tie-breaker.
- Lock down **output order** separately: by first arrival, version, event time, or last position.
- Persist chosen state and version metadata so replays, backfills, and retries produce the same outcome.

`last observed` and `latest logical version` coincide only when the source guarantees ordering by version and no late records violate that order.

## 8. Deduplication Must Sit at the Right Place in the Pipeline

A `DATA_PROCESSING` pipeline can include decoding, normalization, filtering, transformation, joins, grouping, and aggregation. Where deduplication sits directly affects output:

```mermaid
flowchart LR
    S[(Source)] --> V["Decode / validate"]
    V --> N["Normalize keys"]
    N --> D["Dedup per contract"]
    D --> F["Business filter"]
    F --> G["Join / groupBy / aggregate"]
    G --> O[(Output sink)]
    V -->|Invalid| Q[(Quarantine)]
    D --> A[(Duplicates / audit)]
```

### Normalize Keys Before Comparing Duplicates

If `" C-01 "` and `"c-01"` denote the same customer under the contract, apply `strip()`, `toLowerCase(Locale.ROOT)`, or the agreed identifier rule **before** deduplicating. Never change case arbitrarily if `"A1"` and `"a1"` are distinct keys. The same applies to timezones, Unicode normalization, and composite keys.

### Deduplicate Before or After Filtering?

Suppose for the same `orderId`:

```text
1. o-01, PENDING
2. o-01, PAID
```

If you **keep first by `orderId` then filter `PAID`**, zero records remain. If you **filter `PAID` first then keep first by `orderId`**, the second record is kept. Both make sense under different goals:

- “Accept only the first event per order, then classify status” → dedup before filter.
- “Fetch the first successful payment event per order” → filter before dedup, if the contract allows and each order has only one payment to count.

Never swap `filter` and stateful dedup merely because one order shrinks row counts earlier.

### Deduplicate Before Aggregation When Copies Inflate Numbers

If a 100,000 VND payment appears twice due to replay, summing both produces 200,000 VND. When the dedup key accurately identifies the same **payment**, deduplicate before `groupBy`/`sum`. Yet if one order has two valid payments, deduplicating by `orderId` loses money; use a payment transaction key or a mechanism identifying adjustment entries.

### Deduplication and Joins

A one-to-many join can emit multiple output rows sharing the left-side ID that **are not duplicates**. Deduplicating by `orderId` after the join drops valid joined rows. Choose the right data grain to dedup before or after joins, and define which components form the key.

## 9. Memory and Complexity

For `N` records and `U` unique keys:

| Method | Expected Time | Auxiliary Memory | Output Order |
|---|---|---|---|
| `HashSet` + `ArrayList` (first wins) | Roughly `O(N)` with well-distributed hash | `O(U)` for keys + result list | By first appearance in `List` |
| `LinkedHashSet` | Roughly `O(N)` with well-distributed hash | `O(U)` | By first appearance |
| `LinkedHashMap` + `putIfAbsent` | Roughly `O(N)` average | `O(U)` | First record in first-position order |
| `LinkedHashMap` + `put` | Roughly `O(N)` average | `O(U)` | Last record in first-position order |
| `LinkedHashMap` + `remove/put` | Roughly `O(N)` average | `O(U)` | Last record in last-position order |
| `Stream.distinct()` on ordered stream | Implementation- and data-dependent; typically hash/state-based | Can grow with `U` | Keeps first representative by `equals` |
| `sort(key, position)` + pick representative | Typically `O(N log N)` | May need to store/spill entire source | Can restore source order by sorting on `position` |

Hash-structure complexity is **average-case**, not an absolute time guarantee for every key distribution and `hashCode`. `LinkedHashMap` also retains references to `U` representative records; at hundreds of millions of keys, it can exceed RAM even when streaming the input row by row.

If the source already sits in an `N`-element `List`, memory for the input itself is still `O(N)`. Using `BufferedReader` or `Files.lines` reduces **read** memory, yet you still must manage **dedup state** memory growing with key count.

### Why Is Hashing Payloads Alone Insufficient?

A hash can collide: two distinct records can produce the same hash. `HashSet`/`HashMap` obey Java's contract using both `hashCode` and `equals`; never replace `equals` with comparing `hashCode()` alone. When using hash fingerprints to save memory, define collision policies or explicitly accept the error probability.

## 10. Reading in Batches: Avoid Deduplicating Only Within Each Batch

Suppose the 5-record source from Section 2 is split into two batches:

```text
Batch 1: o-01@1, o-02@2, o-01@3
Batch 2: o-03@4, o-02@5
```

If you create `new LinkedHashSet/LinkedHashMap` **per batch**, batch 2 does not know `o-02` already appeared in batch 1. Combining the two batches still leaves duplicate `o-02`. Chunking to bound read memory is reasonable, yet **dedup scope** must persist across batches per business requirements.

A large-batch design might:

1. Read the source line by line or chunk by chunk; maintain `seenKeys` or a shared durable state table for the job scope.
2. Emit representatives only once policy allows: `first wins` can emit immediately upon seeing a key first; `last wins` typically waits until the scope finishes, buffers interim state, or emits replaceable updates.
3. Checkpoint read boundaries consistently with dedup/sink state. On restart, never drop `seenKeys` while keeping already-written outputs.
4. Reconcile read counts, errors, new keys, repeats, and final representatives.

If a job writes the first record to the sink and fails **before committing progress**, replay can resend the same key. The sink must support upsert/idempotency or appropriate transaction/checkpoint protocols; using `LinkedHashSet` during a single run does not guarantee end-to-end exactly-once.

## 11. Streaming: State, TTL, and Late Data

In a continuous event stream, retaining every seen `eventId` forever makes `seen` grow without bound. Streaming systems typically apply a **retention horizon** (TTL or window) or a durable key store with a retention policy.

| Rule | Minimum State | Limitations and Consequences |
|---|---|---|
| Dedup forever by `eventId` | Set of seen keys or sink with unique key | Grows with all historical keys |
| Dedup for 24 hours | Key + expiration timestamp | Copies arriving after 24 hours may be re-accepted |
| Dedup within event-time window | Key + window/time info | Requires watermarks and late-event rules |
| Pick highest version per `orderId` | Version + representative record | Must handle updates, deletes, and version conflicts |
| First wins per partition | Key + partition's first representative | Does not guarantee uniqueness across other partitions |

**TTL is a semantic change:** the same record may be dropped as a duplicate while state exists, yet accepted once state expires. Therefore, align TTL with source redelivery guarantees and business rules rather than picking it merely to save RAM.

### “First” by Event Time Differs From “First Received”

If an event has an earlier `eventTime` yet arrives late, **first by arrival** still keeps the previously encountered record. **First by event time** may have to wait until a time/watermark threshold passes, then select the record with the minimum timestamp. If an output was already emitted and an earlier record arrives later, the sink may need to update/retract the old record.

For determinism, `eventTime` alone is not enough when two events share the exact timestamp. Add a stable tie-breaker such as sequence, partition+offset (if scope allows), or ID with consistent comparison rules.

### Sliding Windows and Expired State

If the requirement is “one record per key in the last 10 minutes,” once the old representative exits the window, a previously dropped record **can become the valid representative**. Retaining only a single representative while discarding all others may not suffice to compute sliding windows accurately. Design state around window definitions, close times, and output-update policies.

## 12. Distributed Execution: Global Order Does Not Emerge Automatically

In Kafka, message order is typically guaranteed **within each partition**, with no meaningful global encounter order across multiple partitions unless extra rules are added. When workers receive different subsets, each worker can pick “first wins” in local order while the same key still appears in other partitions.

```mermaid
flowchart LR
    P1[(Partition A)] --> D1["Local dedup"]
    P2[(Partition B)] --> D2["Local dedup"]
    D1 --> M["Merge by key + ordering rule"]
    D2 --> M
    M --> O[(Unique result sink)]
```

Two common approaches:

- **Route the same key to the same state owner:** partition by `eventId`/business key, using keyed state stores and checkpoints. Once per-key order is fixed, first/last selection happens in one place. Still, output order **across distinct keys** needs its own rule.
- **Local dedup then global merge:** each worker outputs representatives with global ordering metadata, and the merge stage picks the right representative. If source-ordered output is needed, sort by the defined global position.

To obtain **true** global order, the source must issue a unique sequence meaningful across the entire scope or the system must serialize accordingly. Concatenating offsets from two partitions into an arbitrary string does not create business time order. `eventTime` provides a comparison criterion only if the contract handles concurrency and timestamp ties.

Global sorting carries network and memory/disk costs; in distributed systems, requiring **per-key ordering** alone is usually far more practical than total ordering across all records.

## 13. SQL: Picking a Representative and Re-Sorting by Source Position

`SELECT DISTINCT` or `GROUP BY` does not guarantee output order. If data resides in a table with a `source_sequence` column that is **unique and ordered within the job scope**, you can pick the first record per `order_id` using a window function:

```sql
WITH ranked AS (
    SELECT
        order_id,
        status,
        amount_vnd,
        source_sequence,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY source_sequence ASC
        ) AS rn
    FROM order_updates
)
SELECT
    order_id, status, amount_vnd, source_sequence
FROM ranked
WHERE rn = 1
ORDER BY source_sequence ASC;
```

`ROW_NUMBER()` picks **one representative** per key group; `ORDER BY source_sequence` in the outer query restores first-appearance output order. To pick the **last record** and sort by last appearance, change the order **inside** `ROW_NUMBER` to `DESC` while still sorting `source_sequence ASC` outside.

If `source_sequence` is not unique, add a stable secondary key in both selection and outer ordering; otherwise, ties make the chosen representative nondeterministic. When data spans multiple snapshots or concurrent versions, define job scope, snapshot consistency, and handling of new rows arriving during the query.

Remember that relational tables have **no guaranteed natural return order** unless the outer query specifies `ORDER BY`. Avoid treating auto-increment IDs as business timestamps when the source contract does not confirm that relationship.

## 14. Verifying Order and Invariants

Deduplication outputs must be checked for both **record identity** and **record order**. For validated inputs, common invariants:

| Invariant | First Wins | Last Wins in Last-Position Order |
|---|---|---|
| Each key appears at most once | Yes | Yes |
| Output record count equals distinct key count | Yes | Yes |
| Every output record originates from a source record | Yes | Yes |
| Retained record is first / last of the key | First | Last |
| Source positions of outputs strictly increase | By first position | By last position |
| Running dedup again with same policy | Result unchanged | Result unchanged |
| Permuting source order can change result | Yes | Yes |

Under **last value, first-position order**, the retained record carries its **last** position while output order follows its **first** position, so you cannot test by asserting that `sourcePosition` of representatives strictly increases. Verify an independent `firstPositionByKey` map alongside `lastRecordByKey`.

A minimal test suite:

| Case | Input | What to Verify |
|---|---|---|
| Empty source | `[]` | Empty output |
| No duplicates | `[A, B, C]` | Keep A, B, C in same order |
| One key repeated multiple times | `[A1, A2, A3]` | First keeps A1; last keeps A3 |
| Interleaved multiple keys | `[A1, B1, A2, C1, B2]` | All three orderings described in Section 2 |
| Same ID, different payload | `[A(amount=100), A(amount=130)]` | Follows policy, or flags conflict if ID must be immutable |
| Missing/null ID | `[A, null]` | Rejected explicitly; never silently collapse nulls |
| Composite key | `[(x,1), (y,1), (x,1)]` | Never mistakenly merge `(x,1)` with `(y,1)` |
| Duplicate across batch boundary | End of batch 1 = A, start of batch 2 = A | Only one representative across full scope |
| Late record | Older version arrives later | Picks right record when contract is newest version |
| Replay after checkpoint | Repeated event/offset | No duplicate record written at sink |
| Multiple partitions | Duplicate keys across two workers | Global result matches defined rules |

Reconciling a pure dedup step can use:

\[
\text{validRecordsSeen}=\text{uniqueKeys}+\text{duplicateOccurrences}
\]

Here `duplicateOccurrences` is **occurrences beyond the first** per key, not the number of keys that had duplicates. With 5 input records, 3 unique keys, and 2 extra occurrences: `5 = 3 + 2`. If validation rejects exist, count them separately: `recordsRead = recordsRejected + validRecordsSeen` under a consistent boundary.

Under last wins, the exact same dedup counts can still have the right **counts** yet the wrong **order or representative**. Therefore inspect the output sequence of `(key, sourcePosition, value)` rather than comparing only a `Set` of keys.

## 15. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Fix |
|---|---|---|
| Using `HashSet`/`HashMap.values()` as ordered output | Order is not guaranteed | Use a result `List` or `LinkedHashSet/LinkedHashMap` per contract |
| Calling `distinct()` on `record` with varying fields | Fails to deduplicate by business key | Pick an explicit key and use map/set to hold representatives |
| `put(k, lastValue)` expecting key to move to end | Output stays in first-position order despite updated value | `remove` then `put` if last-position order is required |
| Accidental `accessOrder=true` | `get` alters order | Keep default insertion order |
| Deduplicating per batch, clearing `seen` each batch | Cross-batch duplicates slip through | Retain state across batches per required scope |
| Deduplicating by `orderId` when orders have multiple payments | Drops valid payments | Use `paymentId` or matching business rule |
| Using arrival-last instead of newest-version | Late old updates overwrite newer ones | Compare version/event time and tie-breaker |
| Using `unordered()/parallel` when first-by-source is required | Representative or order can change | Preserve ordered semantics or design deterministic merge |
| Forgetting TTL/state in streaming | Out-of-memory or re-accepting duplicates after expiration | Define guaranteed window and appropriate state store |
| Omitting final `ORDER BY` in SQL | Output order is not guaranteed | Select representative via window function then sort in outer query |

If two records share the **same `eventId` yet have different payloads**, decide whether to treat that as a source error. Under an immutable-event contract, this is normally a conflict needing investigation; silently keeping the first or last record can mask data bugs. Similarly, when an event carries a **delete/refund/update**, merely keeping the “most recent” record will not build the right state unless state transitions are modeled.

## 16. Process for Designing Order-Preserving Deduplication

1. **Define entity and duplicate key:** event, payment, order version, or composite key; lock down `null` policy, normalization, and relationship to joins.
2. **Define order:** which source provides encounter order; is there a global sequence/version; is order by first appearance, last appearance, or business timestamp?
3. **Choose representative:** first, last by arrival, max-version, or another conflict-resolution rule; define same-key differing-payload handling.
4. **Decide output order separately:** key insertion order, representative position, timestamp, or another comparator; write a small interleaved-key example.
5. **Choose structure:** `LinkedHashSet` if the element itself is the key; `LinkedHashMap` if storing records by key; state store if key count is large or recovery is needed.
6. **Place correctly in pipeline:** validate/normalize keys first; analyze interaction with filters, joins, `groupBy`, aggregations, routing, and audits.
7. **Lock dedup scope:** per file/job/partition/window or full history, TTL, and replay guarantees; synchronize read progress with sink writes on retries.
8. **Verify and measure:** compare key sets, representatives, ordering, duplicate counts, errors, memory/state size, processing time, late data, and replay outcomes.

Design deliverables should include a key-and-representative table, valid/error/duplicate flow diagram, ordering rules, state scope, interleaved-update examples, and verification invariants.

## 17. Applied Exercises

**Exercise 1 — Distinguish three policies.** Given source `[A@1:10, B@2:20, A@3:30, C@4:40, B@5:50]`, write the results for first wins, last wins in last-position order, and last value in first-position order. Then modify the input so each key appears once and explain why all three policies produce the same output.

**Exercise 2 — Java verification.** Extend `StableDedupExample` to generate 100,000 records with many duplicate keys, permute input order, and run all three policies. Write an independent check based on each key's first/last positions; count unique keys, duplicate records, and assert the invariants in Section 14.

**Exercise 3 — Payment data.** A source has `orderId`, `paymentId`, `eventId`, status, and amount. One order can have two payment installments, and each message can be redelivered. Choose a key that prevents double-adding payments without dropping two valid installments. Design the handling flow when the same `eventId` appears with two conflicting payloads.

**Exercise 4 — Batch, checkpoints, and replay.** A job reads a file in 1,000-row batches. A customer ID appears at the end of batch 1 and the start of batch 3. Design how to retain dedup state across batches, write the sink, and save checkpoints so restarts never re-accept processed records. State what happens if the sink has written yet the checkpoint has not finished.

**Exercise 5 — Streaming and distributed.** Two partitions emit updates for `orderId=o-01`, version 8 and version 7 arriving in reverse order. Choose the representative policy, tie-breaker, state placement, and late-event handling. If **global output order** is required, what additional metadata or source constraint do you need?

**Exercise 6 — SQL.** Write a query using `ROW_NUMBER()` to keep the last occurrence by `source_sequence` and sort outputs by last-occurrence position. Then explain why `SELECT DISTINCT order_id, status, amount_vnd` does not satisfy the same requirement.

### Key Takeaways

Removing duplicate records **does not automatically preserve order**. Separate duplicate key, representative record, and output order before picking an algorithm. For sequential data, `LinkedHashSet` and `LinkedHashMap` preserve order clearly; `Stream.distinct()` keeps the first representative by `equals` when the stream has encounter order. In batch, streaming, and distributed processing, outputs also depend on state scope, source ordering, versions, late data, and failure recovery.
