# Choosing toList, toSet, or toCollection

> **Chapter:** Collector  
> **Module:** `DATA_PROCESSING` — Design data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while handling state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Choose `Collectors.toList()`, `Collectors.toSet()`, or `Collectors.toCollection(supplier)` based on requirements for **retaining duplicates, ordering, data structure, mutability, and downstream operations**.
2. Distinguish `stream.collect(Collectors.toList())` and `stream.toList()` in Java 17, as well as `toUnmodifiableList()`, `toUnmodifiableSet()`, and `toCollection(ArrayList::new)`.
3. Explain that `Set` determines duplicate elements via `equals/hashCode` (or a comparator for `TreeSet`), not implicitly by a business key such as `eventId`, `paymentId`, or `(paymentId,revision)`.
4. Use `LinkedHashSet` to preserve insertion order, `TreeSet` to sort by comparator, and `ArrayList` for a mutable list, while recognizing the limitations of `HashSet`/`ArrayDeque`.
5. Write Java 17 code comparing the collection of 10 deliveries containing replays: 9 PAID deliveries, 6 unique PAID events; verify per-customer `SUM/COUNT` with an independent loop oracle.
6. Understand the risks of `null`, `BigDecimal.equals`, duplicate IDs with different payloads, ordering in parallel Streams, and collector suppliers returning shared objects.
7. Distinguish **in-memory result collection** from durable deduplication, checkpoints, retries, replays, aggregate correctness, and report publication.
8. Design tests, reconciliation checks, and selection criteria for collectors across batch, streaming, and distributed processing.

## 2. Motivating Problem: Same Stream, Three Different Outcomes

A `DATA_PROCESSING` pipeline reads payment events in source order:

```text
e-01 PAID 100.00
e-02 PAID  20.00
e-01 PAID 100.00   ← redelivery of e-01
e-03 PAID  40.00
e-04 PAID   5.00
e-03 PAID  40.00   ← redelivery of e-03
e-05 PAID  12.50
e-06 PAID   7.50
e-07 PENDING 999.00
e-05 PAID  12.50   ← redelivery of e-05
```

If we only filter for `PAID`:

```java
Stream<Payment> paid = deliveries.stream()
    .filter(p -> p.status() == Status.PAID);
```

and collect into a List, we get **9 elements**: all three redeliveries are kept. If we collect into a Set using `equals/hashCode` of a Java `record Payment`, we get **6 elements** on this sample dataset because the redeliveries here are objects whose fields are completely equivalent. If we use `toCollection(LinkedHashSet::new)`, we still get **6 elements**, but first-encounter order is preserved inside a `LinkedHashSet`.

**Never assume a Set always deduplicates correctly for business logic**: two records sharing the same `eventId` with different amounts will be handled differently depending on element type and comparator. The collector decides the result structure; business deduplication rules must be defined separately.

```mermaid
flowchart TD
    S["Stream<Payment> filtered PAID"] --> T{"Choose Collector"}
    T --> L["Collectors.toList(): keeps 9 deliveries"]
    T --> E["Collectors.toSet(): 6 distinct values by equals/hashCode"]
    T --> C["Collectors.toCollection(LinkedHashSet::new): 6 values, preserves insertion order"]
    L --> A["If summed directly: risk of double counting"]
    E --> B["If equals matches contract: avoids identical copies"]
    C --> D["Stable order from encounter order, but business identity is still needed"]
```

## 3. Initial Decision Table

| Goal | Typical Choice | What Must Not Be Inferred |
|---|---|---|
| Keep all elements, including duplicates | `Collectors.toList()` | No guarantee the returned List is an `ArrayList` or mutable |
| Keep unique elements by type equality | `Collectors.toSet()` | No guarantee on order, Set class, mutability, or right business key |
| Need a specific mutable List | `Collectors.toCollection(ArrayList::new)` | Does not provide dedup or thread safety |
| Need first-seen order and uniqueness by `equals` | `Collectors.toCollection(LinkedHashSet::new)` | Encounter order is meaningful only when the source is ordered |
| Need sorting by a comparator | `Collectors.toCollection(() -> new TreeSet<>(comparator))` | The comparator defines both order **and** which elements count as duplicates |
| Need a queue/deque for further processing | `Collectors.toCollection(ArrayDeque::new)` | `ArrayDeque` rejects `null` and is not a bounded queue |
| Need an unmodifiable List in Java 17 | `stream.toList()` or `Collectors.toUnmodifiableList()` | The two APIs differ in `null` policy/implementation; do not equate them with `Collectors.toList()` |
| Need dedup by `eventId` then aggregation | Collector into `Map<eventId,Payment>` with conflict policy, or ledger | Choosing Set alone fails when records share IDs with different payloads |

## 4. Collectors.toList(): Keeps Elements, No Guarantee on Concrete Type or Mutability

`Collectors.toList()` collects elements from a Stream into a new List in **encounter order** when the source is ordered:

```java
List<String> ids = Stream.of("p-01", "p-02", "p-01")
    .collect(Collectors.toList());
// Three elements, including repeated "p-01".
```

### Important Characteristics

- **Preserves duplicates**: if the Stream has N elements after filtering, the List contains N elements.
- **Preserves encounter order** for ordered Streams; carries no business-order contract if the source itself is unordered.
- **Makes no guarantees** regarding the concrete implementation type, mutability, serializability, or thread safety of the returned List.
- For pipelines that only read the result, `List` can be a suitable abstraction. If subsequent code needs `add/remove/set`, **do not rely on the current JDK returning a mutable ArrayList**.

Example of relying on unguaranteed mutability:

```java
List<String> ids = stream.collect(Collectors.toList());
ids.add("p-03"); // No API guarantee that this operation is permitted.
```

*This snippet illustrates a dangerous assumption; `stream` must be declared.*

If you specifically need a mutable `ArrayList`, choose:

```java
ArrayList<String> ids = Stream.of("p-01", "p-02")
    .collect(Collectors.toCollection(ArrayList::new));
ids.add("p-03"); // Valid on an ArrayList created by our own supplier.
```

### toList Does Not Remove Redeliveries

If `Payment e-01` is delivered twice by a broker, `toList()` keeps both copies. A `SUM(amountUsd)` over the returned List will double-count revenue. **This is not a bug in the Collector**: it fulfills the "keep all elements" contract; the bug is failing to establish the business unit before aggregation.

## 5. Stream.toList() and Collectors.toUnmodifiableList(): Do Not Confuse the Names

Since Java 16, `Stream<T>` provides the terminal operation `toList()`:

```java
List<String> fixed = Stream.of("p-01", "p-02")
    .toList();
// fixed.add("p-03"); // Throws UnsupportedOperationException.
```

`Stream.toList()` returns an **unmodifiable** List. It preserves encounter order when the Stream is ordered. There is no guarantee on concrete class or List identity. Do not treat it as `new ArrayList`.

`Collectors.toUnmodifiableList()` (Java 10+) also returns an unmodifiable List:

```java
List<String> fixed = Stream.of("p-01", "p-02")
    .collect(Collectors.toUnmodifiableList());
```

### Difference When Encountering Null

`Collectors.toUnmodifiableList()` rejects `null` elements by contract and throws `NullPointerException` during collection. `Stream.toList()` may contain `null` elements in its unmodifiable result on Java 17. `Collectors.toList()` **has no general API guarantee on null policy**.

Java 17 example:

```java
List<String> values = Stream.<String>of("a", null, "b").toList();
// Unmodifiable List, can still contain a null element.

// This example must throw NullPointerException:
// Stream.<String>of("a", null, "b")
//     .collect(Collectors.toUnmodifiableList());
```

In real pipelines, do not use a collector's ability to hold nulls as a way to bypass validation. Decide whether `null` is malformed data, a valid missing value, or a record to quarantine **before selecting a collector**.

### Four Result Forms That Are Not Equivalent

| Expression | Promised Mutability | Duplicates | Order (for ordered source) |
|---|---|---|---|
| `collect(Collectors.toList())` | **Not guaranteed** | Kept | Encounter order |
| `stream.toList()` | Unmodifiable | Kept | Encounter order |
| `collect(Collectors.toUnmodifiableList())` | Unmodifiable, rejects null | Kept | Encounter order |
| `collect(Collectors.toCollection(ArrayList::new))` | Mutable per `ArrayList` | Kept | Encounter order |

If you need a **structurally immutable snapshot**, pick the immutable API matching your null policy. If you need a working collection to filter or remove items, choose an explicit supplier or copy via `new ArrayList<>(...)`.

## 6. Collectors.toSet(): Uniqueness by Equality, Does Not Preserve Order

`Collectors.toSet()` collects unique elements into a Set:

```java
Set<String> ids = Stream.of("e-01", "e-02", "e-01")
    .collect(Collectors.toSet());
// Contains two elements: "e-01" and "e-02".
```

With an equality-based `Set`, duplicate detection uses `equals/hashCode`. However, `Collectors.toSet()` **does not guarantee** Set class, mutability, serializability, thread safety, or iteration order; it is an **unordered collector**.

### Why Not Use Set as an Ordered List?

```java
Set<String> ids = Stream.of("c-02", "c-01", "c-03")
    .collect(Collectors.toSet());
for (String id : ids) {
    System.out.println(id);
}
```

Do not write unit tests expecting the exact order `c-02,c-01,c-03`. Getting the input order on one run is an accidental detail, not a contract.

If you need **uniqueness + first-seen order**, choose `LinkedHashSet` via `toCollection`. If you need **uniqueness + comparison order**, choose `TreeSet` with a meaningful comparator.

### Unique Set vs. Business Deduplication

A Java `record Payment` computes `equals` across all components. Two records with the same `eventId` but different `amountUsd` will **not be equal**, so `toSet` can keep **both**; treating them as two distinct payments produces wrong reports.

Conversely, a `TreeSet` whose comparator checks only `eventId` can drop one of two conflicting records **without reporting an error**. Usually the right approach is a **conflict check per business ID** rather than silently picking one version.

## 7. toCollection: Choosing the Target Data Structure Yourself

`Collectors.toCollection(Supplier<C>)` uses the supplier to create a new collection, inserts elements into it, and returns that exact collection type:

```java
ArrayList<String> mutable = Stream.of("b", "a", "b")
    .collect(Collectors.toCollection(ArrayList::new));
// [b,a,b] and allows add/remove.

LinkedHashSet<String> orderedUnique = Stream.of("b", "a", "b")
    .collect(Collectors.toCollection(LinkedHashSet::new));
// Iterates in order [b,a], duplicates kept once.

TreeSet<String> sortedUnique = Stream.of("b", "a", "b")
    .collect(Collectors.toCollection(TreeSet::new));
// Iterates in order [a,b].

ArrayDeque<String> deque = Stream.of("b", "a", "b")
    .collect(Collectors.toCollection(ArrayDeque::new));
// Iterates in insertion order; still has 3 elements.
```

### Meaning of the Supplier

The collector must be able to create **independent collections**, especially when the Stream runs in parallel. Never return the same shared mutable variable inside the supplier:

```java
List<String> shared = new ArrayList<>();

// INCORRECT: supplier always returns the same List, causing shared state.
// stream.parallel().collect(
//     Collectors.toCollection(() -> shared));
```

This is not a "low-memory" collector trick; it violates the fresh-container expectation and can cause races, duplication, data loss, or corruption when the combiner runs.

### Choosing a Collection Based on Subsequent Operations

| Target | When to Choose | Caveats |
|---|---|---|
| `ArrayList` | Mutable List, need index/`get`/sort/edit copy | Not thread-safe; duplicates retained |
| `LinkedList` | API requires List/Deque with head-tail operations | Sequential `get(i)` can be O(N²); node overhead |
| `LinkedHashSet` | Unique by equality, preserves insertion/encounter order | More memory than HashSet, not sorted |
| `TreeSet` | Unique and sorted by comparator | Comparator also defines "duplicate" identity, O(log U) per insert |
| `ArrayDeque` | In-RAM FIFO/LIFO processing | Allows duplicates, rejects null, not a bounded queue |
| `PriorityQueue` | Retrieve priority elements | Iterator does not yield priority order; must `poll()` per comparator |

**Start with business requirements before optimizing for speed.** A slightly faster structure that silently drops valid records or misorders items ruins the result.

## 8. Ordering, Duplicates, and Data Stability

Suppose a Stream has **encounter order**:

```text
[e-03, e-01, e-03, e-02]
```

| Collector | Logical Content | Guaranteed Iteration Order |
|---|---|---|
| `toList()` | Four elements, including repeated `e-03` | Encounter order |
| `toSet()` | Three distinct IDs | None |
| `toCollection(LinkedHashSet::new)` | Three IDs, second `e-03` dropped | `e-03, e-01, e-02` |
| `toCollection(TreeSet::new)` | Three IDs | `e-01, e-02, e-03` |
| `toCollection(ArrayDeque::new)` | Four elements | Insertion order, including duplicates |

If the source is inherently a `HashSet` or `HashMap.keySet()`, **there is no business encounter order to preserve**. `LinkedHashSet` only preserves the order supplied by the source; it does not turn an unordered source into a deterministic order.

For stable checksums or reconciliation output, choose a contract comparator—such as `(businessDay, customerId, paymentId)`—and sort explicitly. Never assume an arbitrary Set stores the "first event" by event time.

### Correctness of distinct Depends on the Key

`distinct()` on a Stream also uses `equals/hashCode` (and maintains state), so:

```java
List<String> uniqueInEncounterOrder = Stream.of(
    "e-03", "e-01", "e-03", "e-02")
    .distinct()
    .toList();
// [e-03, e-01, e-02] on an ordered Stream.
```

However, `distinct()` is not automatically equivalent to deduplicating by `eventId` on a multi-field `Payment`. You must normalize business identity and handle payload conflicts separately.

## 9. Java 17: Dataset with Replays and Expected Counts

The reference event set has **7 logical events** (6 PAID, 1 PENDING). Source deliveries include three extra PAID duplicates:

| eventId | customerId | status | amountUsd | Delivery count | Valid effect |
|---|---|---|---:|---:|---:|
| e-01 | c-01 | PAID | 100.00 | 2 | 1 |
| e-02 | c-01 | PAID | 20.00 | 1 | 1 |
| e-03 | c-02 | PAID | 40.00 | 2 | 1 |
| e-04 | c-02 | PAID | 5.00 | 1 | 1 |
| e-05 | c-03 | PAID | 12.50 | 2 | 1 |
| e-06 | c-03 | PAID | 7.50 | 1 | 1 |
| e-07 | c-01 | PENDING | 999.00 | 1 | 0 |

Counts by layer:

```text
source deliveries         = 10
PAID deliveries           = 9
PENDING deliveries        = 1
unique PAID events        = 6
replayed PAID deliveries  = 3
```

Summing all nine PAID deliveries directly adds `100.00+40.00+12.50=152.50` extra:

\[
\mathrm{naivePaidAmount}=337.50,\quad
\mathrm{correctPaidAmount}=185.00.
\]

Expected per-customer results after business deduplication:

| customerId | SUM(amountUsd) | COUNT(PAID events) |
|---|---:|---:|
| c-01 | 120.00 | 2 |
| c-02 | 45.00 | 2 |
| c-03 | 20.00 | 2 |
| **Total** | **185.00** | **6** |

**A plain Set happens to give the right result** on this dataset only because duplicate deliveries match across all record fields. Real sources may have corrections, event versions, or conflicting same-ID records, so you must specify the identity and guarantee scope explicitly.

## 10. Complete Java 17 Example: Comparing Three Collectors and Business Oracle

The following program requires no dependencies outside Java SE 17:

- `Payment` is an immutable record; `amountUsd` is a `BigDecimal` with scale 2.
- `deliveries` has 10 deliveries, including 3 identical PAID replays.
- `Collectors.toList()`, `Collectors.toSet()`, `toCollection(ArrayList::new)`, `toCollection(LinkedHashSet::new)`, `toCollection(TreeSet::new)`, `toCollection(ArrayDeque::new)`, and `Stream.toList()` are compared by size and semantics.
- The reference dataset `uniquePaidReference` is explicitly visible; `summarize` uses a loop and `Map.merge` to verify independently of collection method.
- The program intentionally checks the **wrong sum** when taking all deliveries, then confirms the unique collections from `LinkedHashSet`/`toSet` match the oracle.
- This is an **in-RAM illustration** and does not replace transactions/idempotent ledgers at a real sink.

Save as `CollectorChoiceExample.java`:

```java
import java.math.BigDecimal;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.SortedSet;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.Collectors;

public class CollectorChoiceExample {
    enum Status { PAID, PENDING }

    record Payment(
        String eventId,
        String paymentId,
        String customerId,
        Status status,
        BigDecimal amountUsd
    ) {}

    record Stats(BigDecimal amountUsd, long count) {
        Stats plus(Stats other) {
            return new Stats(
                amountUsd.add(other.amountUsd()),
                Math.addExact(count, other.count())
            );
        }
    }

    static void validate(Payment p) {
        if (p == null
                || p.eventId() == null || p.eventId().isBlank()
                || p.paymentId() == null || p.paymentId().isBlank()
                || p.customerId() == null || p.customerId().isBlank()
                || p.status() == null
                || p.amountUsd() == null
                || p.amountUsd().scale() != 2
                || p.amountUsd().signum() < 0) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
    }

    static Payment p(
            String eventId,
            String customerId,
            Status status,
            String amount) {
        return new Payment(
            eventId, "payment-" + eventId, customerId,
            status, new BigDecimal(amount));
    }

    static Map<String, Stats> summarize(
            Iterable<Payment> records) {
        Map<String, Stats> totals = new HashMap<>();
        for (Payment payment : records) {
            validate(payment);
            if (payment.status() == Status.PAID) {
                totals.merge(
                    payment.customerId(),
                    new Stats(payment.amountUsd(), 1L),
                    Stats::plus
                );
            }
        }
        return Map.copyOf(totals);
    }

    static BigDecimal total(
            Map<String, Stats> totals) {
        return totals.values().stream()
            .map(Stats::amountUsd)
            .reduce(new BigDecimal("0.00"), BigDecimal::add);
    }

    static long count(
            Map<String, Stats> totals) {
        return totals.values().stream()
            .mapToLong(Stats::count)
            .sum();
    }

    static void assertEqual(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Payment e1 = p("e-01", "c-01", Status.PAID, "100.00");
        Payment e2 = p("e-02", "c-01", Status.PAID, "20.00");
        Payment e3 = p("e-03", "c-02", Status.PAID, "40.00");
        Payment e4 = p("e-04", "c-02", Status.PAID, "5.00");
        Payment e5 = p("e-05", "c-03", Status.PAID, "12.50");
        Payment e6 = p("e-06", "c-03", Status.PAID, "7.50");
        Payment e7 = p("e-07", "c-01", Status.PENDING, "999.00");

        List<Payment> deliveries = List.of(
            e1, e2, e1, e3, e4, e3, e5, e6, e7, e5);
        deliveries.forEach(CollectorChoiceExample::validate);

        List<Payment> paidList = deliveries.stream()
            .filter(p -> p.status() == Status.PAID)
            .collect(Collectors.toList());
        Set<Payment> paidSet = deliveries.stream()
            .filter(p -> p.status() == Status.PAID)
            .collect(Collectors.toSet());
        ArrayList<Payment> mutableList = deliveries.stream()
            .filter(p -> p.status() == Status.PAID)
            .collect(Collectors.toCollection(ArrayList::new));
        LinkedHashSet<Payment> orderedSet = deliveries.stream()
            .filter(p -> p.status() == Status.PAID)
            .collect(Collectors.toCollection(LinkedHashSet::new));
        SortedSet<Payment> sortedSet = deliveries.stream()
            .filter(p -> p.status() == Status.PAID)
            .collect(Collectors.toCollection(() ->
                new TreeSet<>(Comparator.comparing(Payment::eventId))));
        ArrayDeque<Payment> deque = deliveries.stream()
            .filter(p -> p.status() == Status.PAID)
            .collect(Collectors.toCollection(ArrayDeque::new));
        List<Payment> readOnlyList = deliveries.stream()
            .filter(p -> p.status() == Status.PAID)
            .toList();

        List<Payment> uniquePaidReference =
            List.of(e1, e2, e3, e4, e5, e6);
        Map<String, Stats> oracle = summarize(uniquePaidReference);
        Map<String, Stats> fromOrderedSet = summarize(orderedSet);
        Map<String, Stats> fromPlainSet = summarize(paidSet);
        Map<String, Stats> fromAllDeliveries = summarize(paidList);

        assertEqual(deliveries.size() == 10,
            "SOURCE_DELIVERIES");
        assertEqual(paidList.size() == 9
                && mutableList.size() == 9
                && deque.size() == 9
                && readOnlyList.size() == 9, "LIST_DUPLICATES");
        assertEqual(paidSet.size() == 6
                && orderedSet.size() == 6
                && sortedSet.size() == 6, "SET_UNIQUE");

        assertEqual(new ArrayList<>(orderedSet)
                .equals(uniquePaidReference), "LINKED_HASH_ORDER");
        assertEqual(new ArrayList<>(sortedSet)
                .equals(uniquePaidReference), "SORTED_SET_ORDER");
        assertEqual(paidSet.equals(new HashSet<>(uniquePaidReference)),
            "SET_CONTENT");

        assertEqual(fromOrderedSet.equals(oracle)
                && fromPlainSet.equals(oracle), "UNIQUE_AGGREGATE");
        assertEqual(!fromAllDeliveries.equals(oracle),
            "MISSING_DUPLICATE_EFFECT");
        assertEqual(count(oracle) == 6
                && total(oracle).compareTo(
                    new BigDecimal("185.00")) == 0, "ORACLE_TOTAL");
        assertEqual(count(fromAllDeliveries) == 9
                && total(fromAllDeliveries).compareTo(
                    new BigDecimal("337.50")) == 0, "NAIVE_TOTAL");
        assertEqual(new Stats(new BigDecimal("120.00"), 2L)
                .equals(oracle.get("c-01"))
                && new Stats(new BigDecimal("45.00"), 2L)
                    .equals(oracle.get("c-02"))
                && new Stats(new BigDecimal("20.00"), 2L)
                    .equals(oracle.get("c-03")),
            "GROUP_RECONCILIATION");

        System.out.println(
            "Deliveries=10 PaidDeliveries=9 UniquePaid=6");
        System.out.println(
            "toList=9 toSet=6 LinkedHashSet=6"
            + " TreeSet=6 ArrayDeque=9");
        System.out.println(
            "NaiveAmount=" + total(fromAllDeliveries).toPlainString()
            + " CorrectAmount=" + total(oracle).toPlainString());
        new TreeMap<>(oracle).forEach((customerId, stats) ->
            System.out.println(customerId
                + " sum=" + stats.amountUsd().toPlainString()
                + " count=" + stats.count()));
        System.out.println("Matches oracle=true");
    }
}
```

Expected output:

```text
Deliveries=10 PaidDeliveries=9 UniquePaid=6
toList=9 toSet=6 LinkedHashSet=6 TreeSet=6 ArrayDeque=9
NaiveAmount=337.50 CorrectAmount=185.00
c-01 sum=120.00 count=2
c-02 sum=45.00 count=2
c-03 sum=20.00 count=2
Matches oracle=true
```

This is a **semantic verification** result. The code performs no benchmarking, database calls, or broker ACKs; data resides inside a single JVM. A correct result in RAM does not by itself prove an exactly-once effect after a crash or across multiple nodes.

## 11. Dissecting the Example: Differences in Results and Contracts

### `toList` Keeps Every Delivery

`paidList` has nine elements. `summarize(paidList)` intentionally performs a business-incorrect calculation: it treats each delivery as an independent payment. Events `e-01`, `e-03`, and `e-05` appear twice, raising the PAID count from 6 to 9 and the sum from 185.00 to 337.50.

This is why **`COUNT(Stream elements)` cannot be used as `COUNT(unique payments)`** when the source has redeliveries.

### `toSet` Eliminates Identical Records by Equality

`paidSet` has six elements because in the example every redelivery is the same `Payment` or has completely equivalent contents. However, **there is no guarantee on iteration order** for `paidSet`. The program asserts `paidSet.equals(new HashSet<>(reference))`, not `new ArrayList<>(paidSet)` against input order.

### `LinkedHashSet` Preserves First-Encounter Order

`orderedSet` yields events in first-seen order: `e-01,e-02,e-03,e-04,e-05,e-06`. Subsequent encounters of `e-01` are neither inserted again nor moved to the end.

This is suitable when you need **unique + first-encounter order** on a Stream with stable encounter order. Never infer that the first encounter is the **earliest event by event time** or the latest business version.

### `TreeSet` Uses the Comparator Both to Sort and to Define Duplicates

`sortedSet` compares by `Payment::eventId`, sorting ascending by ID string. In the sample dataset, the IDs already follow natural order, so the List from `TreeSet` matches the oracle. However, a comparator on `eventId` **ignores customer/status/amount**, so records with the same ID and conflicting payloads risk being treated as one element, **hiding the conflict**. Do not use this pattern as a business dedup guarantee.

### `ArrayDeque` Keeps All Replays

`deque` has nine elements after filtering PAID: a deque is a queue/deque structure, not a Set. You can use it as an in-RAM sequential processing buffer, but it does not create a durable queue, enforce bounded capacity, or prevent replay.

### Why Check Per-Key?

Suppose a bug accidentally moved `e-02` (20.00) from `c-01` to `c-02`. The global total remains 185.00, yet each customer's figures are wrong. Therefore the program asserts each customer individually:

```text
c-01 = (sum=120.00,count=2)
c-02 = (sum= 45.00,count=2)
c-03 = (sum= 20.00,count=2)
```

Comparing only Set size or the global monetary total is **insufficient** to prove report validity.

## 12. Business Identity vs. Java Equality: Same eventId, Different Payload

A true redelivery normally has the **same `eventId` and the same business payload**. Real systems, however, can receive:

```text
(eventId=e-01, customer=c-01, amount=100.00)
(eventId=e-01, customer=c-01, amount=900.00)
```

These two records are **not equal** under `record Payment.equals`, because `amountUsd` differs. `Collectors.toSet()` keeps both; aggregating both yields 1,000.00 instead of handling a conflict.

Conversely, using a `TreeSet` comparator on `eventId` alone treats them as equal, so the Set **keeps one copy** and discards evidence of the conflicting payload.

### Choosing a Map by Business Key and Validating Payloads

One option when the input is a small in-RAM snapshot:

```java
// Placed inside the CollectorChoiceExample class in section 10.
Map<String, Payment> byEventId = deliveries.stream()
    .collect(Collectors.toMap(
        Payment::eventId,
        java.util.function.Function.identity(),
        (previous, incoming) -> {
            if (!previous.equals(incoming)) {
                throw new IllegalStateException(
                    "EVENT_ID_PAYLOAD_CONFLICT");
            }
            return previous; // Duplicates with identical payload are allowed.
        },
        java.util.LinkedHashMap::new
    ));
```

Here:

1. The key is `eventId`, rather than the whole object.
2. Two copies with identical payloads yield a single value for the ID.
3. If the same ID has differing content, the program **fails intentionally** instead of silently choosing "first" or "last."
4. `LinkedHashMap` preserves key insertion order from an ordered source, helpful for investigation/reconciliation.
5. Key scope must be defined: `(source,eventId)`, `(consumer,eventId)`, or `(paymentId,revision)` may fit better than bare `eventId` in multi-source systems.
6. This remains in-RAM state and does **not** protect DB commits if the process crashes and the source replays.

### Valid Duplicates vs. Corrections

A `paymentId=p-01` with `revision=1` amount 100 and `revision=2` amount 120 is not necessarily a duplicate-ID error. These may be two **valid changes** on the same payment. If the report represents current state, you must retract rev1's contribution, add rev2, and store the latest revision; using a Set on `paymentId` to drop rev2 would produce wrong numbers.

**Rule:** Before choosing a deduplicating collector, define the **business unit, version, and conflict policy**.

## 13. BigDecimal and Equality Behavior: 1.0 Is Not 1.00 Under equals

A subtle detail in Java:

```java
BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.compareTo(b) == 0); // true: numeric values are equal.
System.out.println(a.equals(b));          // false: scales differ.
```

- `BigDecimal.compareTo` compares numeric value without requiring identical scale.
- `BigDecimal.equals` checks **both value and scale**, so `1.0` differs from `1.00` under `equals`.
- `HashSet<BigDecimal>` uses `equals/hashCode` and can hold **both**.
- `TreeSet<BigDecimal>` with natural order uses `compareTo` and typically keeps **one**, as the comparator treats them as equal.

```java
Set<BigDecimal> hashValues = Stream.of(
    new BigDecimal("1.0"),
    new BigDecimal("1.00")
).collect(Collectors.toSet());

TreeSet<BigDecimal> sortedValues = Stream.of(
    new BigDecimal("1.0"),
    new BigDecimal("1.00")
).collect(Collectors.toCollection(TreeSet::new));

// Under the stated semantics: hashValues has 2, sortedValues has 1.
```

### Never Use a Set of Amounts to Deduplicate Payments

Two independent payments both with amount 100.00 are **two payments**, not one. Collecting `payment.amountUsd` into a `Set<BigDecimal>` and summing drops payments with identical amounts and understates revenue.

In financial code, you should:
- Specify `currency`, scale, and rounding before calculating.
- Use `BigDecimal` or integer minor units with overflow checks.
- Use **business IDs** to deduplicate transactions/events, never amounts as identifiers.
- Understand that normalizing scale changes value equality without changing payment identity.

## 14. HashSet, LinkedHashSet, and TreeSet: Same Interface, Three Meanings

| Characteristic | `HashSet` | `LinkedHashSet` | `TreeSet` |
|---|---|---|---|
| Uniqueness | `equals/hashCode` | `equals/hashCode` | Comparator or natural ordering returns 0 |
| Iteration order | Not guaranteed | Insertion/encounter order | Comparator order |
| Average lookup/insert | Typically O(1) | Typically O(1) + order links | O(log U) |
| Memory | Hash table based | Hash table plus order links | Node-based tree structure |
| Comparator needed? | No | No | Yes if type is not `Comparable` |
| Null | Depends on Set/implementation | Depends on Set/implementation | Usually rejected when comparator/natural order does not support it |
| Best suited for | Uniqueness without ordering | Uniqueness and first-encounter order | Uniqueness by comparison criteria and sorted iteration |

`U` is the number of unique elements. Average-case complexity of hash structures assumes good hash distribution; with bad keys/collisions and costly equality checks, runtime differs from expectations.

### Comparator Consistent with equals

An ideal comparator for `SortedSet` should be consistent with `equals` to preserve the **equality-based Set contract**. If the comparator inspects only a subset of fields:

```java
Comparator<Payment> byEventId =
    Comparator.comparing(Payment::eventId);
```

then two `Payment` records with the same `eventId` and different amounts are considered "duplicates" by `TreeSet` even though `Payment.equals` returns false. Java permits such comparators in certain cases, but the resulting Set behaves inconsistently with an `equals`-based `Set`. When both sorting and conflict detection are needed, **validate uniqueness with a business-key Map first**, then sort the accepted records.

### Element Equality Must Remain Stable Inside a Set

If an object inside a `HashSet` has fields participating in `equals/hashCode` mutated while in the Set, `contains/remove` operations can fail. Prefer immutable records/DTOs and normalize before inserting into a Set. Never mutate the business key of an already-hashed element.

## 15. toCollection with a Supplier: Target Type and Lifecycle

Abbreviated signature:

```java
<T, C extends Collection<T>> Collector<T, ?, C>
toCollection(Supplier<C> collectionFactory)
```

This illustrates the signature, not a redefinition of `Collectors`. The supplier is invoked to create the collection container; `toCollection` returns a Collection of the factory's type.

### Choosing ArrayList When Further Modification Is Needed

```java
ArrayList<String> working = Stream.of("a", "b", "c")
    .collect(Collectors.toCollection(ArrayList::new));

working.remove("b");
working.add("d");
// Mutable because the factory returns a fresh ArrayList.
```

Cases such as filter-in-place or sorting are clear reasons to pick `ArrayList::new`. However, if the original must remain immutable for auditing, create a working copy and leave source data untouched.

### Choosing LinkedHashSet When First-Encounter Order Is Needed

```java
LinkedHashSet<String> firstEncounter = Stream.of(
    "e-03", "e-01", "e-03", "e-02")
    .collect(Collectors.toCollection(LinkedHashSet::new));
// Iteration order: e-03, e-01, e-02.
```

This is **first encountered in the Stream**, not necessarily the business "earliest event time." If you want earliest by timestamp, you need `eventTime` and a tie-breaking rule.

### Choosing TreeSet with an Explicit Comparator

```java
TreeSet<String> sorted = Stream.of("b", "c", "a")
    .collect(Collectors.toCollection(
        () -> new TreeSet<>(Comparator.naturalOrder())));
// a,b,c.
```

If elements are `Payment` and the comparator checks only `customerId`, `TreeSet` retains at most **one Payment per customer**, potentially dropping countless valid payments. The comparator must match the exact desired unit of uniqueness, or sorting must run **after** the valid element set is determined.

### Choosing ArrayDeque for Subsequent Sequential Processing

```java
ArrayDeque<String> workQueue = Stream.of("p-01", "p-02", "p-01")
    .collect(Collectors.toCollection(ArrayDeque::new));

while (!workQueue.isEmpty()) {
    String id = workQueue.removeFirst();
    System.out.println(id);
}
```

Three IDs are processed; duplicates remain. `ArrayDeque` does not support nulls, is not thread-safe across threads, and has no fixed capacity like `ArrayBlockingQueue`. Do not treat it as a durable broker or a bounded backpressure queue.

## 16. Choosing toCollection Based on Downstream Operation Order

Learners sometimes select a collection solely based on the terminal operation and forget **what happens next**:

```mermaid
flowchart TD
    A["Validated result stream"] --> B{"What is needed next?"}
    B -->|Read all and keep duplicates| L["List: toList or Stream.toList"]
    B -->|Unique without order| S["toSet"]
    B -->|Unique and first-encounter order| H["toCollection(LinkedHashSet::new)"]
    B -->|Sorted and unique per comparator| T["toCollection(TreeSet supplier)"]
    B -->|Add/remove elements in working copy| M["toCollection(ArrayList::new)"]
    B -->|In-RAM FIFO/LIFO| Q["toCollection(ArrayDeque::new)"]
    B -->|Dedup by eventId + report conflicts| D["Map/ledger by business key"]
    D --> R["Check all payload conflicts before aggregating"]
```

Common design mistakes:
- Needing a mutable `List` while using `Stream.toList()` → calling `remove/add` throws an exception.
- Needing uniqueness by `paymentId` while using `toSet` on full `Payment` records → keeps records with the same ID and different payloads.
- Needing sorted output while using `Collectors.toSet()` → order is unspecified.
- Needing a `customerId → SUM/COUNT` map while materializing all rows into a List before grouping → can waste RAM unnecessarily.
- Needing the first 10 source records while iterating a Set → "first" is no longer reliable if the Set does not preserve encounter order.
- Wanting immutability while only wrapping another mutable List in an unmodifiable view → underlying references may still mutate it; not a durable snapshot.

## 17. Collection Immutability and Defensive Copies

"Unmodifiable" differs from "every nested object inside is also immutable":

```java
record MutableHolder(StringBuilder content) {}

MutableHolder holder = new MutableHolder(
    new StringBuilder("before"));
List<MutableHolder> view = Stream.of(holder).toList();

holder.content().append("-after");
// view still forbids adding/removing elements,
// but the StringBuilder content inside holder has changed.
```

`Stream.toList()` and `List.copyOf()` do not deep-copy mutable objects. In multi-worker pipelines, prefer records that are truly immutable down to their components or make deep copies where needed.

### Snapshot vs. View

`Collections.unmodifiableList(existingMutableList)` creates a wrapper rejecting mutations through the wrapper, yet if other code retains a reference to `existingMutableList`, the backing data can change.

Conversely, `List.copyOf(existingMutableList)` returns an unmodifiable List holding the current elements, provided none are null; subsequent structural changes to the source List do not appear in the resulting List. However, mutable objects inside the List still need separate protection.

### When You Need a Versioned Snapshot

For batch reports, an unmodifiable List in RAM **does not** equal a durable source snapshot across restarts. You need a source snapshot/object version, schema/rule version, manifest, and checksum to reproduce exact results. A Java Collection does not serve as a durable snapshot.

## 18. Null Policy and Invalid Elements

In real data, a `null` can mean several things:
- A malformed record from failed parsing.
- A valid optional missing field.
- A lookup that found no reference.
- A buggy mapper returning `null` instead of `Optional.empty()` or an error type.

### Do Not Use a Collector as a Validation Tool

```java
List<String> values = Stream.of("a", null, "b")
    .filter(java.util.Objects::nonNull)
    .toList();
```

This is valid **only when business rules allow dropping null elements**. In a revenue report, silently dropping a null payment can lose data and produce inaccurate reports.

If null is an error, produce an error record with source locator, stage, and rule version, or fail the job per quality policy.

### Null Behavior Varies by Collector

| Collector/Target | Policy to Remember |
|---|---|
| `Stream.toList()` in Java 17 | Unmodifiable result; may contain null |
| `Collectors.toUnmodifiableList()` | Rejects null |
| `Collectors.toUnmodifiableSet()` | Rejects null |
| `Collectors.toList()` and `toSet()` | No universal guarantee across implementations on null acceptance |
| `toCollection(ArrayList::new)` | `ArrayList` permits null |
| `toCollection(LinkedHashSet::new)` | `LinkedHashSet` permits one null |
| `toCollection(ArrayDeque::new)` | `ArrayDeque` rejects null |
| `toCollection(TreeSet::new)` | Depends on comparator; natural ordering usually rejects null |

Using `TreeSet` with `Comparator.nullsFirst(...)` or equivalent changes the null policy. Define the rule upfront instead of relying on a specific collection throwing an exception as your quality control mechanism.

### Distinguishing Empty from Invalid

An empty `Stream` may represent valid data with zero elements. Filtering a `PENDING` record out of revenue is a business operation, not invalid data. An unparseable record or an HTTP lookup timeout must **not** be treated as empty if the system must retry or quarantine it.

## 19. Ordering When Using Parallel Streams

A Stream with encounter order such as `List.stream()` can use `parallelStream()`. With a proper Collector, the Stream library creates multiple local accumulation results and merges them; **there is no need to manually share a mutable `ArrayList`/`HashSet` across threads**.

### Ordering and Collectors

- `Collectors.toList()` and `toCollection(ArrayList::new)` accumulate according to the specified encounter order when the source is ordered, even though execution may run in parallel.
- `Collectors.toSet()` is an **unordered collector**, so Set iteration order has no guarantee.
- `toCollection(LinkedHashSet::new)` is designed to accumulate in the encounter order of an ordered source, though you must not assume "first" means smallest source event-time.
- With unordered sources like `HashSet` or after `unordered()`, output order depends on the source and execution.
- `forEach` on a parallel stream does not guarantee encounter order; `forEachOrdered` can preserve order where needed at the cost of reduced parallelism.

### Never Use a Shared Supplier in Parallel Collect

```java
List<String> shared = new ArrayList<>();

// WRONG: shared collection reused by every accumulator.
// var result = values.parallelStream().collect(
//     Collectors.toCollection(() -> shared));
```

Instead, each accumulator must receive a **new container** via `ArrayList::new` so the Collector/combiner works per contract. If you want concurrent aggregation, evaluate `toConcurrentMap`, `groupingByConcurrent`, or an appropriate key/effect structure rather than trying to make `toCollection` concurrent by sharing one Set.

### Parallel Does Not Solve Durable Deduplication

A Set created per task partition eliminates duplicates **within that partition**, yet the same `eventId` in another partition will still appear new if results are written straight to a sink. You must design global/scoped merging/dedup and proper commits; `parallelStream()` does not provide exactly-once effects by itself.

## 20. Downstream Collectors in groupingBy: List, Set, or LinkedHashSet Per Group?

These collectors are not used only as Stream terminals. They can also serve as **downstream collectors** inside `groupingBy`, `mapping`, `filtering`, `flatMapping`, or `partitioningBy`.

Assume the `deliveries` dataset from section 10.

### Retaining All eventIds Per Customer (Including Replays)

```java
Map<String, List<String>> allIdsByCustomer = deliveries.stream()
    .filter(p -> p.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Payment::customerId,
        Collectors.mapping(
            Payment::eventId,
            Collectors.toList()
        )
    ));
```

For `c-01`, the list is `[e-01,e-02,e-01]`. The result reflects the **delivery log**, not a list of unique payments.

### Collecting Unique IDs Per Customer

```java
Map<String, Set<String>> uniqueIdsByCustomer = deliveries.stream()
    .filter(p -> p.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Payment::customerId,
        Collectors.mapping(
            Payment::eventId,
            Collectors.toSet()
        )
    ));
```

`c-01` has two eventIds, `e-01` and `e-02`; do not rely on Set iteration order. Note: this **deduplicates only by ID** and does not check whether identical IDs carry different payloads.

### Needing Both Customer Order and First-Seen Event Order

```java
Map<String, LinkedHashSet<String>> orderedUniqueIds =
    deliveries.stream()
        .filter(p -> p.status() == Status.PAID)
        .collect(Collectors.groupingBy(
            Payment::customerId,
            java.util.LinkedHashMap::new,
            Collectors.mapping(
                Payment::eventId,
                Collectors.toCollection(LinkedHashSet::new)
            )
        ));
```

`LinkedHashMap` preserves group encounter order, and `LinkedHashSet` preserves first-seen event ID order **within each group**. Choose this when output requires deterministic encounter order from a stable ordered source.

### Distinguishing Three Metrics

For `c-01`:
- `COUNT(deliveries) = 3`.
- `COUNT(unique eventId) = 2`.
- `SUM(amount by unique effective event) = 120.00`.

All three can be valid metrics depending on the goal. For monitoring retries, you want delivery counts. For revenue reporting, you want unique business effects. Never pick `toSet` merely to make numbers look cleaner while inadvertently erasing retry evidence.

### When You Do Not Need to Retain Each Event in the Map

If you only need per-key `SUM/COUNT`, maintaining `Map<customerId,Stats>` via `groupingBy`/`reducing` or `toMap` with a merge is sufficient once unique events are determined. **There is no need** to build `Map<customerId,List<Payment>>`, because the Lists can grow up to all N events and consume excessive RAM.

## 21. Complexity and Memory Budgets

Let:
- `N`: number of input elements after filtering.
- `U`: number of unique values by equality/comparator.
- `K`: number of output groups retained during aggregation.

| Collector/Target | Typical Time Cost | Result Memory | Considerations |
|---|---|---|---|
| `toList()` / `toCollection(ArrayList::new)` | Typically O(N) | O(N) references/elements | Keeps all duplicates |
| `toSet()` on hash-based Set | Average O(N) with good hash | O(U) | Unordered; Set type unspecified |
| `toCollection(LinkedHashSet::new)` | Average O(N) | O(U) + order links | Preserves first encounter |
| `toCollection(TreeSet::new)` | O(N log U) per comparator | O(U) | Deterministic order, but comparator may collapse business records |
| `toCollection(ArrayDeque::new)` | Typically O(N) | O(N) | In-RAM queue, keeps duplicates |
| `groupingBy(key, downstream toList)` | Depends on key/Map; typically processes each input | O(N+K) | Retains every element in each group |
| `groupingBy + aggregate Stats` | Depends on Map, typically one pass | O(K) | Avoids keeping each event if not needed for separate audit |

These are **typical structural estimates**, not benchmarks of a specific JDK. Hashing, equality, comparator, resizing, boxing, GC, and key distribution all affect real throughput.

### A Set Alone Does Not Solve Memory Issues

If 10 million events are all unique (`U≈N`), a Set still holds millions of elements. To deduplicate large sources, consider:
- Partitioning by business key and processing piece by piece.
- External sort/merge or a disk/TTL-backed state store.
- Local pre-aggregation before shuffle.
- A source ledger/ID store covering the replay horizon.
- Bounded chunks and staged outputs with manifests.
- Approximate structures **only** when business rules tolerate false positives/discrepancies; never use a Bloom filter alone to drop potentially valid payments.

### Parallelism Can Increase Peak Temporary Memory

Parallel Streams create multiple local accumulators before merging them. Peak memory can exceed sequential runs, even though the collector yields the same final result. Measure memory/GC with realistic inputs, key distributions, and thread counts; do not assume parallel is always faster.

## 22. Batch: When to Keep Every Row vs. a Unique Set?

A batch job might read CSV/Parquet files and aggregate by customer. Collector choice should match **each stage's goal**:

```mermaid
flowchart LR
    S[(Immutable input snapshot)] --> V["Parse + validate"]
    V --> R["Raw valid delivery list for audit (if needed)"]
    V --> I["Business ID check / conflict handling"]
    I --> F["Filter PAID"]
    F --> G["groupBy + SUM/COUNT"]
    G --> M["Reconcile + immutable report manifest"]
    M --> P[(Published version)]
```

- **Audit stage:** may need to retain every delivery, including duplicates, to observe retries/re-reads.
- **Dedup stage:** requires business IDs and conflict/version policies; a full-record Set may not suffice.
- **Grouping stage:** if only totals are needed, retaining lists of every payment is unnecessary.
- **Publish stage:** requires version, source snapshot, rule/config, and chunk manifest; an in-RAM `List`/`Set` is not output publication.
- **Error stage:** unparseable data must go to error records/quarantine per contract, never silently dropped from the Stream.

### Chunk Retries

Suppose chunk `C-07` is processed by both worker A and worker B due to retry/speculation:

```text
C-07/attempt-A: paid=500, amount=20000.00
C-07/attempt-B: paid=500, amount=20000.00
```

If the coordinator puts all partials in a List and runs `SUM`, the total becomes `40000.00`. If it uses a Set of `Stats`, two identical partials merge—**but two different independent chunks that happen to have identical `Stats` would also be wrongly collapsed**.

You need logical identity `(jobId,sourceSnapshotId,chunkId)` and a separate attempt identity. Pick **exactly one valid partial per chunk**, reconcile input coverage, and then merge. Never use equality of monetary totals as chunk identity.

### Coverage Reconciliation

When the source is validated and deduplicated, and each PAID event contributes to exactly one group:

\[
\mathrm{recordsRead}
=\mathrm{recordsValid}+\mathrm{recordsRejected},
\]

\[
\mathrm{recordsValid}
=\mathrm{uniqueEvents}+\mathrm{duplicateDeliveries}
\]

**only** when every valid delivery is classified into one of those two disjoint sets; otherwise pending/in-flight states must also be accounted for.

After filtering:

\[
\sum_{\mathrm{customers}}\mathrm{groupCount}
=\mathrm{uniquePaidEvents}.
\]

Data involving CDC corrections, one-to-many joins, or multi-emission windows requires different reconciliation rules rather than mechanically applying these formulas.

## 23. Streaming: Java Stream Terminal Collection vs. Streaming Engines

`Stream<T>` in Java Collections is a computation pipeline abstraction over finite or per-batch-bounded sources; it **does not provide**:
- Watermarks or event-time windows.
- Broker offsets or durable checkpoints.
- Multi-node partitioned state.
- Retries, failover, fencing, or replay.
- Exactly-once effects at sinks.
- Network-wide backpressure.
- Retention for dedup state.

An unbounded stream cannot run `collect(toList())` or `collect(toSet())` across all data without bounds: memory will exhaust or the terminal operation will never finish.

### Collecting Per Window or Micro-Batch

```text
Kafka/source events
    ↓
Bounded window/chunk (with event-time & source positions)
    ↓
validate → dedup → aggregate
    ↓
commit state/sink according to protocol
    ↓
ACK/checkpoint source safely
```

A Collector can be used **inside a bounded micro-batch or window**, but another engine/design is needed to manage time, lateness, and checkpoints.

### Dedup TTL and Late Replay

If an in-RAM Set keeps IDs for only 24 hours while the broker can replay events after 30 days, the same payment can be applied a second time. You cannot call that indefinite exactly-once. Pin the replay horizon, retention markers, `reportVersion`/backfill, and reconciliation rules when state expires.

### Reordering Across Windows

An event with `eventTime=10:04` processed at `10:08` still belongs to tumbling window `[10:00,10:05)`. If Set/dedup operates by `processingTime` rather than business `eventTime`, the event may be misgrouped or counted in the wrong window. A collector's name does not determine windowing; pass the proper key, source locator, and version.

## 24. Distributed Processing: Is Uniqueness Global or Per-Partition?

Running `toSet` on **each partition** guarantees uniqueness by equality only **within that partition**. Two copies of `e-01` landing on two partitions still yield two independent results. Reducing each partition to a Set and pushing results straight to a sink as separate contributions still risks double counting.

### Levels of Deduplication

| Level | Unit | What It Does Not Guarantee |
|---|---|---|
| Inside one Stream terminal | Single `collect` call | Durability across restarts |
| Inside one chunk | Records in that chunk | Duplicates appearing in other chunks |
| Inside one worker | Worker state | Duplicates on other workers or after rescale |
| Inside a business-key partition | Events routed to that partition | Routing/version bugs and replays past retention |
| In a transactional sink ledger | Business key at the sink | Control over external non-transactional sinks |
| System-wide via coordinated protocol | Declared scope | Arbitrary extension to unsupported HTTP side effects |

### Hot Keys After Grouping

A customer generating 70% of payments can bottleneck a single reducer/partition. A `toSet` collector does not solve key skew. Consider local partial aggregation, planned hot-key partitioning, and two-stage merges where mathematically valid, while preserving CDC state/version ownership and exactly-once effect conditions.

### Fencing and Winner Selection

If two speculative attempts write output simultaneously, per-task Sets do not decide which attempt wins. You need `jobId/partitionId/attemptId`, owner epoch/fencing, immutable partial staging, and one-winner commit followed by atomic publication of the report version.

## 25. Errors, Data Quality, and Preconditions for Collectors

Choose `toList`/`toSet`/`toCollection` only after defining input states:

| Input Condition | Recommended Handling |
|---|---|
| Valid PAID record | Include in aggregation per business ID |
| Valid PENDING record | Retain in audit or filter from revenue per policy |
| Duplicate delivery with same event ID/payload | Track attempt metric, apply only one effect |
| Same event ID with differing payload | `EVENT_ID_CONFLICT`; never pick one arbitrarily |
| Malformed amount | `INVALID_AMOUNT`, quarantine or fail per quality policy |
| Unnormalized currency | Never sum multiple currencies into one total |
| Wrong amount scale/rounding | Apply explicit rules and record rule version |
| Reference lookup timeout | Retry within budget, do not treat as missing |
| Null `customerId` | Validate; `groupingBy` should not accept null keys without a contract |
| Payment reassigned to another customer via correction | Retract/add on proper keys by revision |
| Uncertain sink commit outcome | Retry with idempotency key or verify state |

### Do Not Let a Collector "Swallow" Business Errors

If upstream code does:

```java
.filter(p -> p != null)
.distinct()
.collect(Collectors.toSet())
```

it can drop null records and eliminate equality duplicates **without recording source, cause, or rule**. That is acceptable only if the contract allows silently discarding both. In auditable reports, emit error metrics/records for rejected rows and track detected duplicates instead of treating a "smaller Set" as clean data.

### Controlling Overflow and SUM

`COUNT` should consider `Math.addExact` when accumulating into `long` if overflow detection is needed. For currency, use `BigDecimal` or integer minor units with explicit scale/currency checks rather than `double` when cent-exact reconciliation is required. A Set collector cannot fix rounding errors or misparsed prices.

## 26. Test Matrix for Output Collectors

| Case | Input | Pass Condition |
|---|---|---|
| Empty stream | 0 elements | List/Set/Collection has 0 elements |
| Single element | `[a]` | All three keep `a` |
| Two equal elements | `[a,a]` | List keeps 2; Set keeps 1 |
| Two objects same `eventId`, different amount | Payload conflict | Do not treat Set as automatic business dedup |
| Ordered source with duplicates | `[b,a,b]` | List `[b,a,b]`, LinkedHashSet `[b,a]` |
| Unordered HashSet source | Multiple elements | Do not assert business encounter order |
| TreeSet sorted | `[b,a,c]` | `[a,b,c]` |
| Comparator comparing `customerId` only | Two payments for same customer | Risk of dropping valid events detected |
| TreeSet comparator inconsistent with equals | Same-ID payments with differing payloads | Does not silently claim valid dedup |
| `BigDecimal(1.0)` vs `BigDecimal(1.00)` | HashSet and TreeSet | Shows difference between `equals` and `compareTo` |
| `Collectors.toList()` mutability | Attempt `add` | Contract does not depend on that operation |
| `Stream.toList()` mutability | Attempt `add` | Throws `UnsupportedOperationException` |
| `toUnmodifiableList` with null | `["a",null]` | Throws `NullPointerException` |
| `ArrayList` supplier | Needs mutation | `add/remove` permitted |
| `ArrayDeque` with null | Source contains null | Throws error; not used for implicit validation |
| `LinkedHashSet` preserves order | `[e3,e1,e3,e2]` | `[e3,e1,e2]` |
| Map grouped List vs Set | Duplicates per customer | Delivery count differs from unique ID count |
| Parallel ordered List | Uses `parallelStream` | Matches contract and oracle without shared supplier |
| Broken shared supplier | Returns same ArrayList | Test detects race/corruption; never used in prod |
| Section 9 input of 10 deliveries | 9 PAID, 1 PENDING | 6 unique PAID; 3 duplicates |
| Naive SUM | Sum of all 9 PAID | 337.50, differs from oracle |
| Unique SUM | 6 PAID events | 185.00, groups 120/45/20 |
| File/chunk retry | Two attempts for same chunk | Only one partial accepted |
| Replay across two partitions | Same `eventId` in two places | Global/business-key dedup not bypassed |
| CDC revision | v1 amount 100, v2 amount 120 | Revision 2 not dropped as duplicate |
| Nullable source | Null payment | Explicit error record per policy |
| Too many unique IDs | Set grows rapidly | Memory bound/TTL/state design enforced |
| Streaming window | Late-arriving event | Dedup key includes event-time/window/revision |
| Sink commit before ACK | Worker crash | Replay does not double-add effects |
| Versioned output build | Some chunks incomplete | Not published as a complete report |

### Organizing Tests

**Unit tests:** verify size, membership, encounter order, contract mutability, exceptions, comparators, and `null`.

**Property-based tests:** generate randomized event Lists with duplicates, compare `toSet` and `toCollection(LinkedHashSet::new)` by element set; verify `LinkedHashSet` preserves first-encounter order on ordered sources. When generating `eventId` conflicts, assert failures via Map merge/check rather than treating Set as sufficient.

**Integration tests:** test source replays, retries, chunk ownership/fencing, sink commits, checkpoints, and output manifests; reconcile per-business-ID/per-key aggregates against an independent oracle.

## 27. Workflow for Choosing a Pipeline Collector

1. **Identify the Stream element unit:** delivery, business event, payment state, line item, or chunk partial.
2. **Define duplicate semantics:** keep duplicates, unique by `equals/hashCode`, or unique by business ID and revision?
3. **Decide ordering:** encounter order, sorted order, or order-independent?
4. **Decide mutability:** will downstream `add/remove/sort` on the collection, or only read?
5. **Select the concrete collector:** `toList` to keep elements, `toSet` for an unordered Set, `toCollection` to guarantee target type.
6. **Handle nulls/validation:** decide whether null is valid or an error, pin rule version, and route errors before collecting.
7. **Pin numeric/key normalization:** `BigDecimal` scale, currency, ID canonicalization, and comparators.
8. **Separate State/Report:** source snapshot/record coverage and business effects belong to layers outside in-RAM Java Collections.
9. **Evaluate memory:** N deliveries, U unique keys, K groups, GC overhead, and parallelism.
10. **Avoid overusing terminal collections:** if you only need per-key aggregates, use `groupingBy`/`toMap` or direct partial aggregation.
11. **Protect against replay:** ACK/checkpoint source only after safe effects; keep sinks idempotent by business ID/epoch.
12. **Reconcile:** read/valid/duplicate/paid counts, per-group COUNT, and per-key SUM; verify output version before publishing.

### Verbal Decision Tree

If you need **all elements including possible duplicates**, pick a List. If you need **deduplication purely by Java equality** and no ordering, pick `toSet`. If you need a **specific collection type**, pick `toCollection` with a fresh Supplier: `ArrayList` when mutable, `LinkedHashSet` when unique + encounter order, `TreeSet` when sorted by comparator. If the requirement is **business-key dedup, CDC revisions, conflict detection, or exactly-once effects**, pick a **Map/ledger/transaction protocol** rather than merely swapping one Collector for another.

## 28. Practice Exercises

**Exercise 1 — Three collectors.** Given Stream `["b","a","b","c"]`, collect with `toList`, `toSet`, `toCollection(LinkedHashSet::new)`, and `toCollection(TreeSet::new)`. State which orders/sizes are guaranteed and which are not.

**Exercise 2 — Mutability.** Create Lists via `collect(Collectors.toList())`, `stream.toList()`, and `toCollection(ArrayList::new)`. Try adding/removing elements, distinguish current JDK behavior from API guarantees, and explain why `toList()` must not be used if `removeIf` will be called afterward.

**Exercise 3 — Java 17.** Run `CollectorChoiceExample`. Add another replay of `e-02` (20.00), predict delivery count, unique count, naive SUM, and correct result. Update assertions and expected output.

**Exercise 4 — Conflict detection.** Create a new event with `eventId=e-01` and amount 900.00. Compare `toSet`, a `TreeSet` with an `eventId` comparator, and `Collectors.toMap` with a payload-checking merge function. Explain why only the conflict-checking approach satisfies audit requirements.

**Exercise 5 — BigDecimal.** Collect `1.0` and `1.00` into `HashSet` and `TreeSet`, then explain how `equals` differs from `compareTo`. Explain why two payments with the same amount cannot be collapsed into one payment.

**Exercise 6 — LinkedHashSet and source order.** Compare a List source ordered `e-03,e-01,e-03,e-02` against a HashSet source holding the same IDs. Why is the `LinkedHashSet` output from the List source trustworthy for first-encounter order while the HashSet output is not?

**Exercise 7 — groupingBy downstream.** Using the 10-delivery dataset, create `Map<customerId,List<eventId>>` and `Map<customerId,Set<eventId>>`. Reconcile delivery counts against unique event counts per customer; add `LinkedHashMap + LinkedHashSet` to preserve order.

**Exercise 8 — TreeSet comparator.** Create a `Set<Payment>` sorted by `customerId`. Supply two payments for the same customer and observe one disappearing. Design a comparator or separate sort/dedup steps so valid business events are never dropped.

**Exercise 9 — ArrayDeque.** Collect validated IDs into an `ArrayDeque` and process FIFO using `removeFirst`. Why is a deque neither a durable broker nor a bounded queue? What should be done for multi-threaded processing?

**Exercise 10 — Memory optimization.** A source has 10 million records across only 10,000 customers. Compare storing `List<Payment>` then `groupingBy` against aggregating directly into `Map<customerId,Stats>` after dedup. Identify where a ledger is still required to prevent double counting on retry.

**Exercise 11 — Batch retry.** Two distinct chunks share `Stats(sum=100,count=5)`, while one chunk executes two attempts. Why is using `Set<Stats>` to merge wrong? Design `(jobId,chunkId,attemptId)` and winner/manifest selection.

**Exercise 12 — CDC.** Payment `p-01` has rev1 amount 100 and rev2 amount 120. What happens if a `Set` on `paymentId` keeps only one entry? Design updates by `(paymentId,revision)` and retract/add logic so the current result is 120.

**Exercise 13 — Streaming window.** An event is replayed after its dedup marker TTL expires, targeting an already-published window. Analyze why `collect(toSet())` in the new window fails to prevent a double effect; propose a sink ledger, report version, and replay horizon.

**Exercise 14 — End-to-end architecture.** Design the pipeline `read → validate → dedup → filter → groupBy → publish`. Select collections and collectors for audit, dedup, per-key aggregation, staging, and output; specify clearly where Java Stream's role ends and where transactions/checkpoints/outbox/manifests take over to guarantee results.

### Key Takeaways

**`Collectors.toList()` preserves elements, `Collectors.toSet()` removes duplicates by equality without promising order, and `Collectors.toCollection(supplier)` lets you choose a concrete Collection such as `ArrayList`, `LinkedHashSet`, or `TreeSet`.** In Java 17, `Stream.toList()` returns an unmodifiable List, unlike `Collectors.toList()` which makes no mutability promise. Choosing the right Collector must start with **data grain, duplicate semantics, ordering, and downstream needs**, not speed alone. In `DATA_PROCESSING`, a Set cannot replace a business-key ledger, retry-safe commits, or correction logic. Always check source coverage, errors, duplicates, per-key `SUM/COUNT`, and output versions so in-RAM collection never masks business discrepancies.
