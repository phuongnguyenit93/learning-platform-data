# Traversing with Loops, Iterator, and Iterable

> **Chapter:** Collections in Java  
> **Module:** `DATA_PROCESSING` — Design data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while handling state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **index-based loops** (`for`), **enhanced for** (`for-each`), `Iterator<E>`, and `Iterable<E>` by responsibility, level of control, and preconditions.
2. Explain the contracts of `hasNext()`, `next()`, `remove()`, and `forEachRemaining()`, and why `next()` must throw `NoSuchElementException` when exhausted.
3. Choose appropriate traversal approaches for `ArrayList`, `LinkedList`, `Set`, and `Map` views; never assume every collection is indexed or stably ordered.
4. Know when elements can be **removed via the Iterator itself**, and when `UnsupportedOperationException` or `ConcurrentModificationException` may arise.
5. Implement `Iterable<Payment>` with a *lazy filtering* iterator, ensuring consecutive `hasNext()` calls do not skip elements and each `iterator()` call can start a fresh traversal when the source supports it.
6. Write a Java 17 example comparing `SUM/COUNT` per customer across indexed `for`, enhanced for, `Iterator`, custom `Iterable`, and the Stream API; reconcile results rather than comparing speed alone.
7. Identify boundaries between **in-memory traversal**, chunked data reading, continuous stream reading, and distributed processing: ordering, memory, backpressure, checkpoints, retries, and resource closing.
8. Design tests for empty sets, nulls, mutation, exhausted iterators, malformed data, ordering, single-use iterators, and aggregation mismatches.

## 2. “Traversal” Is a Data-Access Contract, Not Just Loop Syntax

In a `DATA_PROCESSING` pipeline, a payment dataset may flow through:

```text
source → validate → filter(PAID) → normalize(amount)
       → groupBy(customerId) → SUM / COUNT → output
```

At each step, you must answer:

- Is the data currently an **in-RAM List**, a `Set`, a `Map`, or a chunked read result?
- Do you need **index positions** to attach `sourceOrdinal`/reconciliation metadata, or just each element?
- Might elements be **removed or modified during traversal**?
- Can each element be read **multiple passes** or only a single pass?
- Do you need to pause, cancel, close a file/network cursor, or save a checkpoint on failure?
- Does traversal order affect results, such as `first/last`, top K, or keyed `SUM/COUNT`?

Two Java snippets that both return the right sum on a small `ArrayList` can behave very differently when switched to a `LinkedList`, a `HashSet`, or a lazy non-replayable source.

### Four Common Expressions

```java
List<String> ids = List.of("p-01", "p-02", "p-03");

// 1. Index-based (List with get(index)).
for (int i = 0; i < ids.size(); i++) {
    System.out.println(i + ": " + ids.get(i));
}

// 2. Enhanced for, no index needed.
for (String id : ids) {
    System.out.println(id);
}

// 3. Iterator manually controlling advancement.
Iterator<String> it = ids.iterator();
while (it.hasNext()) {
    System.out.println(it.next());
}

// 4. Iterable is an object PROVIDING an Iterator for for-each.
Iterable<String> iterable = ids;
for (String id : iterable) {
    System.out.println(id);
}
```

These illustrative snippets require `import java.util.List;` and `import java.util.Iterator;`. In the last example, `Iterable` is **not** a fourth syntax for moving a cursor: it is the **interface of a source capable of providing an iterator**.

## 3. API Relationship Map

```mermaid
flowchart TD
    I["Iterable&lt;E&gt;"] -->|iterator()| T["Iterator&lt;E&gt;"]
    T --> H["hasNext()"]
    T --> N["next()"]
    T --> R["remove() (if supported)"]
    T --> F["forEachRemaining()"]
    I --> C["Collection&lt;E&gt;"]
    C --> L["List&lt;E&gt;"]
    C --> S["Set&lt;E&gt;"]
    C --> Q["Queue&lt;E&gt;"]
    M["Map&lt;K,V&gt; does not extend Iterable"] --> K["keySet()"]
    M --> V["values()"]
    M --> E["entrySet()"]
    K --> I
    V --> I
    E --> I
    L --> LI["listIterator() → ListIterator&lt;E&gt;"]
```

The model above highlights key relationships:

- `Iterable<T>` is an interface whose primary method is `Iterator<T> iterator()`. It also provides default methods such as `forEach` and `spliterator`.
- `Iterator<T>` holds the **state of a single traversal pass**. It knows the next element and supports `hasNext` and `next`; `remove` works only if the implementation supports it.
- `Collection<T>` extends `Iterable<T>`; `List`, `Set`, and `Queue` are sub-interfaces of Collection.
- `Map<K,V>` is **neither a `Collection` nor an `Iterable`**. To traverse it, you must pick `keySet()`, `values()`, or `entrySet()`.
- `ListIterator<T>` extends Iterator with backward traversal, cursor position management, and conditional List modification operations.

Therefore:

```java
// Valid when iterable provides an Iterator:
for (String id : List.of("p-01", "p-02")) { /* ... */ }

// Invalid: an Iterator is not itself Iterable:
// for (String id : List.of("p-01").iterator()) { /* ... */ }

// Invalid: Map is not directly Iterable:
// for (var entry : Map.of("c-01", 1)) { /* ... */ }
```

**Syntax exception for for-each:** enhanced `for` also works directly on **arrays** (`String[]`, `int[]`) even though arrays do not implement `Iterable`. For arrays, Java uses a dedicated traversal mechanism; do not assume the compiler always calls `iterator()`.

## 4. Index-Based Loops: When Positions and Random Access Are Needed

```java
List<String> ids = List.of("p-01", "p-02", "p-03");
for (int i = 0; i < ids.size(); i++) {
    String id = ids.get(i);
    System.out.println("index=" + i + ", id=" + id);
}
```

### When Is It Appropriate?

- The input is a `List` with efficient indexed access, such as `ArrayList`.
- You need to compare element `i` and `i+1`, step by a stride, or retain/print source indices.
- You need to process a well-defined `[fromInclusive,toExclusive)` range to slice batch chunks.
- You want backward indexed traversal on an `ArrayList`.

### Performance Issue with LinkedList

On `ArrayList`, `get(i)` is typically `O(1)`, so traversing N elements by index is `O(N)`.

On `LinkedList`, `get(i)` must walk from the head or tail of the list, potentially taking `O(N)` per call. Looping across indices 0…N−1 can turn total cost into **`O(N²)`**.

```java
List<String> linked = new LinkedList<>();
// ... populate many elements ...

// Avoid this pattern on large LinkedLists:
for (int i = 0; i < linked.size(); i++) {
    use(linked.get(i));
}

// Sequential traversal via Iterator/enhanced for fits better:
for (String item : linked) {
    use(item);
}
```

This is pseudocode: `use` must be a declared method in the application, and `List` and `LinkedList` must be imported.

**Do not conclude “indexed for is always faster than for-each.”** Data structure complexity and inner processing cost usually matter far more than loop syntax.

### Index Shift Bug When Removing Elements

```java
List<String> ids = new ArrayList<>(
    List.of("bad-1", "bad-2", "ok"));

for (int i = 0; i < ids.size(); i++) {
    if (ids.get(i).startsWith("bad-")) {
        ids.remove(i);
    }
}
```

After removing at index i, subsequent elements **shift back to i**, yet the loop still increments i, which can skip the next element. Use `Iterator.remove()`, `removeIf()`, or carefully controlled index adjustments if in-place mutation is truly required.

## 5. Enhanced for: Simple Syntax for Iterable and Arrays

```java
List<String> ids = List.of("p-01", "p-02");
for (String id : ids) {
    System.out.println(id);
}
```

When the expression after `:` has type `Iterable`, the compiler semantically uses an `Iterator` to fetch elements. This gives:

- No need to manage `i`, `hasNext`, or `next`.
- Works for `List`, `Set`, `Map` collection views, and custom `Iterable`s.
- Ideal for **read/validate/aggregate** operations element by element.
- Does not expose the active iterator to call `remove` safely.

### The Loop Variable Is Not an Element Slot in the Collection

```java
List<String> ids = new ArrayList<>(
    List.of("p-01", "p-02"));
for (String id : ids) {
    id = id.toUpperCase(); // Only reassigns the local variable id.
}
// The ids list still contains "p-01", "p-02".
```

With mutable objects, calling `id.setSomething(...)` can mutate the object's state, which is **different** from reassigning the reference variable. In data pipelines, prefer creating new immutable records/DTOs rather than mutating shared objects being read by other workers.

### Do Not Remove Directly from a List Inside for-each

```java
List<String> ids = new ArrayList<>(
    List.of("p-01", "drop", "p-02"));

// AVOID: structurally modifying the List outside the for-each Iterator.
for (String id : ids) {
    if ("drop".equals(id)) {
        ids.remove(id);
    }
}
```

With `ArrayList`, this **may throw `ConcurrentModificationException`**, though it is not guaranteed to throw deterministically or immediately in every case. Do not rely on a small example “running without error” to deem such mutation valid.

**Rule:** use enhanced for when only traversing; if controlled deletion is needed, use an explicit `Iterator` or `removeIf` on a supporting collection.

## 6. Iterator: An Object Managing a Single Traversal Pass

Core contract:

```java
Iterator<String> it = List.of("a", "b").iterator();
while (it.hasNext()) {
    String value = it.next();
    System.out.println(value);
}
```

| Method | Role | Notes |
|---|---|---|
| `hasNext()` | Reports whether a next element exists | Does not consume an element in normal iterators; repeated consecutive calls must not skip elements |
| `next()` | Returns the next element and advances the cursor | Throws `NoSuchElementException` when none remain |
| `remove()` | Removes from the underlying collection the last element returned by `next()`, if supported | Not every iterator allows this; call only per its state machine |
| `forEachRemaining(action)` | Continues traversing remaining elements with a `Consumer` | Uses the same iterator and consumes remaining elements; callback may throw |

### Iterator State Transitions

```text
Newly created Iterator: positioned before the first element
    hasNext() ──► true / false
    next()    ──► retrieves element and advances one step
    remove()  ──► removes the just-retrieved element (if supported)
    next()    ──► advances to the following element
    ...
    hasNext() ──► false
    next()    ──► NoSuchElementException
```

**Do not call `next()` twice for the same condition**:

```java
// WRONG INTENT: consumes up to two elements per iteration.
while (it.hasNext()) {
    if (matches(it.next())) {
        process(it.next());
    }
}
```

This is pseudocode assuming `matches` and `process` are declared. Every `next()` call is **one step forward**; the checked element differs from the processed element. Better:

```java
while (it.hasNext()) {
    String value = it.next();
    if (matches(value)) {
        process(value);
    }
}
```

### An Exhausted Iterator Does Not Reset Automatically

An `Iterator` represents **one traversal pass**; once exhausted, to traverse an ordinary List again you must call `list.iterator()` to obtain a fresh iterator. Holding onto the old iterator and calling `next()` again does not rewind its position.

## 7. Iterator.remove: Controlled Removal from a Mutable Collection

Example excluding transactions that do not count toward revenue:

```java
List<Payment> paidOnly = new ArrayList<>(source);
Iterator<Payment> it = paidOnly.iterator();

while (it.hasNext()) {
    Payment payment = it.next();
    if (payment.status() != Status.PAID) {
        it.remove();
    }
}
```

This is pseudocode because `Payment`, `Status`, and `source` need definitions (complete version in section 12).

**Key conditions:**

- `Iterator.remove()` throws `UnsupportedOperationException` by default; the implementation must support structural modification.
- `List.of(...)` creates an unmodifiable List; calling `remove` via its iterator is disallowed.
- The example uses `new ArrayList<>(source)` because it intends to mutate a **copy**, preserving the original source for reconciliation.
- Do not call `remove()` before `next()`, and do not call `remove()` twice consecutively without an intervening `next()`: this yields `IllegalStateException` when `remove` is supported.
- Deleting via `it.remove()` modifies the traversed collection in the manner allowed by the iterator; concurrent deletion through another path has no such guarantee.
- An Iterator does not guarantee thread safety merely because it has `remove()`.

### When Simple Filtering Is All You Need

```java
List<String> working = new ArrayList<>(
    List.of("ok-1", "drop", "ok-2"));
working.removeIf("drop"::equals);
// working = ["ok-1", "ok-2"]
```

`removeIf` has in-place removal semantics and must be supported by the collection. If you want to **keep the source immutable** and produce a new collection, use `stream().filter(...).toList()` or build a separate List in a loop; do not mutate inputs just to save a few lines of code.

## 8. Iterable: Provider of Iterators, Not an Iterator Itself

`Iterable<T>` declares:

```java
public interface Iterable<T> {
    Iterator<T> iterator();
    // forEach(...) and spliterator(...) have default implementations.
}
```

The snippet above is an abbreviated representation to explain the standard interface; do not recreate `java.lang.Iterable` in application code.

A custom class can implement `Iterable` without implementing all of `Collection`:

```java
final class ThreeIds implements Iterable<String> {
    @Override
    public Iterator<String> iterator() {
        return List.of("p-01", "p-02", "p-03").iterator();
    }
}

for (String id : new ThreeIds()) {
    System.out.println(id);
}
```

Here `iterator()` creates a new iterator each time, so two for-each passes both read three IDs. However, **the `Iterable` interface does not automatically promise that every source is replayable**: if an implementation wraps a socket, a one-shot cursor, or a consuming queue, calling `iterator()` twice may be invalid or return different data.

### Designing a Reusable Iterable

If you want a “re-iterable” contract, you need:

1. A stable backing source (such as an immutable snapshot/List).
2. Each `iterator()` call creates its own traversal state without sharing progress cursor fields.
3. Filtering/transformation rules that are reproducible or version-pinned.
4. No dependency on consumed network/cursor state.

Conversely, if it supports only one pass, **explicitly document** “single-use” in the API and clarify who owns the resource/cursor closing.

## 9. Lazy Filtering Iterator: hasNext Must Retain the Found Element

To return only `PAID` payments without pre-building a new `List`, we can build a lazy-filtering `Iterable<Payment>`. This deepens understanding of the relationship between Iterable and Iterator.

### Common Mistake

```java
// WRONG PSEUDOCODE: hasNext() consumes elements without saving them.
boolean hasNext() {
    while (source.hasNext()) {
        if (isPaid(source.next())) {
            return true;
        }
    }
    return false;
}

Payment next() {
    return source.next(); // This may be the element AFTER the PAID payment!
}
```

If `hasNext()` has already called `source.next()` to find a qualifying payment, the filtering iterator's `next()` method must **return that exact found element**, not pull another new element.

### One-Element Buffer Invariant

```text
hasNext():
  if already buffered → true
  otherwise: search for PAID payment, save in buffered and mark ready
  if exhausted → false

next():
  call hasNext() to ensure an element remains
  take buffered as result
  clear buffered/ready state
  return the found payment
```

Thus:

```text
it.hasNext() → true  (finds e-01, stores it)
it.hasNext() → true  (does not search further)
it.next()    → e-01  (returns exact stored element)
it.hasNext() → ...   (continues searching)
```

Complete code containing `PaidIterable` is in section 12. The extra buffer is **`O(1)` elements**, not a copy of the whole filtered set. Yet the in-RAM source List still holds all elements; “lazy filtering” **does not automatically make total source RAM O(1)**.

## 10. Traversing Collection Structures by Practical Characteristics

| Structure | Indexed? | Typical Order | Suitable Traversal |
|---|---|---|---|
| `ArrayList<E>` | Yes; `get(i)` efficient | Encounter order by List position | Indexed for, enhanced for, Iterator |
| `LinkedList<E>` | Yes via List, but `get(i)` walks for position | List order | Enhanced for, Iterator, or ListIterator |
| `HashSet<E>` | No | **No stable order guaranteed** | Enhanced for, Iterator |
| `LinkedHashSet<E>` | No | Insertion order (for normal usage) | Enhanced for, Iterator |
| `TreeSet<E>` | No | Comparator/natural order | Enhanced for, Iterator |
| `ArrayDeque<E>` | No `get(i)` | Iterates in deque-defined order | Iterator; use `poll` when **consuming the queue** |
| `HashMap<K,V>` | No; Map is not Iterable | **No order guaranteed** | `entrySet()`, `keySet()`, `values()` |
| `LinkedHashMap<K,V>` | No | Insertion order or access order per config | `entrySet()` |
| `TreeMap<K,V>` | No | Key comparator/natural order | `entrySet()` |

### Map Requires Choosing Which View to Traverse

```java
Map<String, BigDecimal> totals = Map.of(
    "c-01", new BigDecimal("115.00"),
    "c-02", new BigDecimal("25.00"));

for (Map.Entry<String, BigDecimal> entry : totals.entrySet()) {
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
```

When you need both key and value, `entrySet()` is usually preferable to iterating `keySet()` and calling `get(key)` repeatedly—especially when Map lookups carry noticeable cost. Never attach “first transaction” meaning to the first element of a `HashMap`.

### Order Is Part of the Result Contract

`SUM` and `COUNT` with exact `BigDecimal` may not depend on traversal order. However, `first`, `last`, selecting the latest revision, top K with tie-breaking, event-time windows, and snapshot serialization **can depend on order**. If a stable output file is required, sort using a specified comparator:

```java
new TreeMap<>(totals).forEach((key, amount) ->
    System.out.println(key + "=" + amount));
```

`TreeMap` sorts by key for output; it does not determine the source's “first event” rule.

## 11. Complexity: Choosing Traversal by Both Source and Operation

Let N be the number of elements to traverse; the table below assumes no heavy callbacks, I/O, or mutation:

| Approach | Example Structure | Typical Total Cost | Extra Memory |
|---|---|---|---|
| `for (i) + get(i)` | `ArrayList` | `O(N)` | `O(1)` |
| `for (i) + get(i)` | `LinkedList` | Can be `O(N²)` | `O(1)` |
| Enhanced for / Iterator | `ArrayList/LinkedList` | `O(N)` | `O(1)` for iterator |
| Enhanced for / Iterator | `HashSet` | Depends on structure and hash table size; do not hard-claim O(N) on entries when capacity is huge | `O(1)` iterator |
| `entrySet()` | `HashMap` | Traverses hash table; unordered | `O(1)` iterator |
| Lazy filtering iterator | Source List + O(1) predicate | `O(N)` | `O(1)` buffer |
| `stream().filter(...).toList()` | Source List | `O(N)` for filter | `O(K)` for K result elements |
| `removeIf` on `ArrayList` | Mutable ArrayList | Typically efficient single-pass scan + compaction | Implementation-dependent |

**Note:** the table describes in-RAM traversal. If each `process(payment)` makes a 100 ms HTTP call, I/O cost typically dwarfs any difference between `for` and `Iterator`. With `groupBy`, state map memory depends on the number of keys, **not** the iterator's own memory.

### What Is a “Single Pass Over the Data”?

A single pass lets you process elements one at a time only if all required information can be updated incrementally, such as `SUM/COUNT`. Determining top K, median, joins, or exact deduplication may still require auxiliary state; merely swapping `for` for `Iterator` **does not erase algorithmic cost**.

## 12. Complete Java 17: Five Traversal Paths, One SUM/COUNT Result

This example uses eight normalized transactions; only `PAID` transactions contribute to the per-`customerId` report.

**Input Data and Contract:**

- Eight `Payment` records with distinct `paymentId`s, non-negative USD amounts, and exactly two decimal places.
- Two `PENDING` payments are validated but **not** counted toward revenue.
- Six `PAID` payments total `150.00 USD`, with customers `c-01`, `c-02`, and `c-03` each having two payments.
- The `List.of(...)` source is immutable; the `record` entries are also immutable.
- All traversal approaches must yield the **exact same `Map<String,Stats>`**, independent of task/Map order. Java Stream serves as one comparison oracle alongside hand-calculated expected values.
- The `Iterator.remove` example mutates only `new ArrayList<>(source)`, leaving the canonical source untouched.

Save as `CollectionTraversalExample.java` and run with Java 17:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class CollectionTraversalExample {
    enum Status { PAID, PENDING }

    record Payment(
        String paymentId,
        String customerId,
        Status status,
        BigDecimal amountUsd
    ) {}

    record Stats(BigDecimal sumUsd, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sumUsd.add(other.sumUsd()),
                Math.addExact(count, other.count())
            );
        }
    }

    record Summary(Map<String, Stats> byCustomer) {}

    static void validate(Payment payment) {
        if (payment == null
                || payment.paymentId() == null
                || payment.paymentId().isBlank()
                || payment.customerId() == null
                || payment.customerId().isBlank()
                || payment.status() == null
                || payment.amountUsd() == null
                || payment.amountUsd().signum() < 0
                || payment.amountUsd().scale() != 2) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
    }

    static final class Accumulator {
        private final Map<String, Stats> totals = new HashMap<>();

        void acceptPaid(Payment payment) {
            if (payment.status() == Status.PAID) {
                totals.merge(
                    payment.customerId(),
                    new Stats(payment.amountUsd(), 1L),
                    Stats::plus
                );
            }
        }

        Summary snapshot() {
            return new Summary(Map.copyOf(totals));
        }
    }

    // 1. Indexed for on List; suitable for ArrayList.
    static Summary indexedFor(List<Payment> rows) {
        Accumulator a = new Accumulator();
        for (int i = 0; i < rows.size(); i++) {
            Payment p = rows.get(i);
            validate(p);
            a.acceptPaid(p);
        }
        return a.snapshot();
    }

    // 2. Enhanced for relying on Iterable.
    static Summary enhancedFor(Iterable<Payment> rows) {
        Accumulator a = new Accumulator();
        for (Payment p : rows) {
            validate(p);
            a.acceptPaid(p);
        }
        return a.snapshot();
    }

    // 3. Explicit Iterator.
    static Summary iteratorWhile(Iterable<Payment> rows) {
        Accumulator a = new Accumulator();
        Iterator<Payment> it = rows.iterator();
        while (it.hasNext()) {
            Payment p = it.next(); // Exactly once per loop.
            validate(p);
            a.acceptPaid(p);
        }
        return a.snapshot();
    }

    // 4. Custom Iterable lazily filtering PAID;
    // each iterator() creates independent traversal state.
    static final class PaidIterable implements Iterable<Payment> {
        private final List<Payment> source;

        PaidIterable(List<Payment> source) {
            this.source = List.copyOf(source);
        }

        @Override
        public Iterator<Payment> iterator() {
            Iterator<Payment> base = source.iterator();

            return new Iterator<>() {
                private Payment buffered;
                private boolean ready;

                @Override
                public boolean hasNext() {
                    if (ready) {
                        return true;
                    }
                    while (base.hasNext()) {
                        Payment candidate = base.next();
                        validate(candidate);
                        if (candidate.status() == Status.PAID) {
                            buffered = candidate;
                            ready = true;
                            return true;
                        }
                    }
                    return false;
                }

                @Override
                public Payment next() {
                    if (!hasNext()) {
                        throw new NoSuchElementException();
                    }
                    Payment result = buffered;
                    buffered = null;
                    ready = false;
                    return result;
                }
                // remove() not overridden: unsupported by default.
            };
        }
    }

    // 5. Stream API as an independent oracle for traversal.
    static Summary streamReference(List<Payment> rows) {
        Map<String, Stats> result = rows.stream()
            .peek(CollectionTraversalExample::validate)
            .filter(p -> p.status() == Status.PAID)
            .collect(Collectors.toMap(
                Payment::customerId,
                p -> new Stats(p.amountUsd(), 1L),
                Stats::plus
            ));
        return new Summary(Map.copyOf(result));
    }

    static Payment p(
            String id, String customer, Status status,
            String amountUsd) {
        return new Payment(
            id, customer, status, new BigDecimal(amountUsd)
        );
    }

    public static void main(String[] args) {
        List<Payment> source = List.of(
            p("p-01", "c-01", Status.PAID, "100.00"),
            p("p-02", "c-02", Status.PAID, "20.00"),
            p("p-03", "c-01", Status.PENDING, "999.00"),
            p("p-04", "c-01", Status.PAID, "15.00"),
            p("p-05", "c-03", Status.PAID, "7.50"),
            p("p-06", "c-01", Status.PENDING, "30.00"),
            p("p-07", "c-03", Status.PAID, "2.50"),
            p("p-08", "c-02", Status.PAID, "5.00")
        );

        Summary indexResult = indexedFor(source);
        Summary forEachResult = enhancedFor(source);
        Summary iteratorResult = iteratorWhile(source);
        PaidIterable paidView = new PaidIterable(source);
        Summary lazyResult = enhancedFor(paidView);
        Summary secondPass = enhancedFor(paidView);
        Summary oracle = streamReference(source);

        // In-place filtering on a COPY using Iterator.remove().
        List<Payment> mutable = new ArrayList<>(source);
        Iterator<Payment> it = mutable.iterator();
        while (it.hasNext()) {
            Payment payment = it.next();
            validate(payment);
            if (payment.status() != Status.PAID) {
                it.remove();
            }
        }
        Summary afterRemoval = enhancedFor(mutable);

        // Verify calling hasNext() twice does not swallow an element.
        Iterator<Payment> check = paidView.iterator();
        if (!check.hasNext() || !check.hasNext()
                || !"p-01".equals(check.next().paymentId())) {
            throw new AssertionError("ITERATOR_LOOKAHEAD_BROKEN");
        }

        if (!indexResult.equals(oracle)
                || !forEachResult.equals(oracle)
                || !iteratorResult.equals(oracle)
                || !lazyResult.equals(oracle)
                || !secondPass.equals(oracle)
                || !afterRemoval.equals(oracle)
                || mutable.size() != 6
                || !new Stats(new BigDecimal("115.00"), 2L)
                    .equals(oracle.byCustomer().get("c-01"))
                || !new Stats(new BigDecimal("25.00"), 2L)
                    .equals(oracle.byCustomer().get("c-02"))
                || !new Stats(new BigDecimal("10.00"), 2L)
                    .equals(oracle.byCustomer().get("c-03"))) {
            throw new AssertionError("TRAVERSAL_MISMATCH");
        }

        long paidCount = oracle.byCustomer().values().stream()
            .mapToLong(Stats::count).sum();
        BigDecimal paidSum = oracle.byCustomer().values().stream()
            .map(Stats::sumUsd)
            .reduce(new BigDecimal("0.00"), BigDecimal::add);
        if (paidCount != 6
                || paidSum.compareTo(new BigDecimal("150.00")) != 0) {
            throw new AssertionError("TOTAL_MISMATCH");
        }

        System.out.println("Input=" + source.size()
            + " Paid=" + paidCount
            + " Filtered=" + (source.size() - paidCount));
        System.out.println("Five traversal paths match=true");
        System.out.println("Mutable after Iterator.remove="
            + mutable.size());
        new TreeMap<>(oracle.byCustomer()).forEach((customer, stats) ->
            System.out.println(customer + " sum="
                + stats.sumUsd().toPlainString()
                + " count=" + stats.count()));
        System.out.println("Paid total=" + paidSum.toPlainString());
        System.out.println("Reconciled=true");
    }
}
```

Expected output:

```text
Input=8 Paid=6 Filtered=2
Five traversal paths match=true
Mutable after Iterator.remove=6
c-01 sum=115.00 count=2
c-02 sum=25.00 count=2
c-03 sum=10.00 count=2
Paid total=150.00
Reconciled=true
```

In this example, the “five paths” are `indexedFor`, `enhancedFor`, `iteratorWhile`, `PaidIterable`, and `streamReference`; the second pass over `PaidIterable` and filtering via `Iterator.remove` are additional checks.
## 13. Explaining the Example: One Result, Different Traversal Mechanisms

| Traversal | Mechanism | Mutates Source? |
|---|---|---|
| `indexedFor` | `rows.get(i)` by index | No |
| `enhancedFor` | Iterator obtained from Iterable | No |
| `iteratorWhile` | Direct `hasNext()` and `next()` calls | No |
| `PaidIterable` | Lazy-filtering Iterator with its own buffer | No |
| `streamReference` | Stream `filter` then `Collectors.toMap` | No |
| `Iterator.remove` | Removes from a copy `ArrayList` | **Yes**, but only in the copy |

In the example:

\[
\mathrm{recordsRead}=8=\mathrm{recordsPaid}(6)+\mathrm{recordsPending}(2).
\]

\[
\sum_k\mathrm{groupCount}[k]=6,\qquad
\sum_k\mathrm{groupSum}[k]=115+25+10=150.00.
\]

A bug dropping a c-01 payment and double-counting a c-02 payment might leave the grand total unchanged if both amounts match. Therefore you must compare **key sets and per-customer `SUM/COUNT`**, not just the overall `SUM`.

### Re-Iterable by Creating a New Iterator

`PaidIterable.iterator()` creates a fresh `Iterator<Payment> base` on every call. Two `enhancedFor(paidView)` passes therefore do not share cursor position. Storing a single iterator in a field and returning it for every `iterator()` call would cause the second pass to yield no data.

### Why Must `hasNext()` Maintain a Buffer?

When `hasNext()` finds a PAID element, it places it into `buffered` and sets `ready`. The next `hasNext()` call returns true **without calling `base.next()` again**; `next()` retrieves that exact buffered element. After `next()`, `ready` becomes false and the next cycle searches for the next element. This ensures elements are never swallowed simply because a client checks `hasNext()` multiple times.

### What the Checks Do Not Prove

- This is an immutable `List.of` source, not a network cursor. An iterator reading files or HTTP may perform I/O right inside `hasNext()`.
- `List.copyOf(source)` makes an unmodifiable list copy, yet **does not deep-copy** mutable objects inside; sample data uses records holding immutable values.
- All traversal paths validate every payment; moving `validate` after `filter` could silently skip invalid schemas on PENDING rows. That would change the processing contract.
- `PaidIterable` does not support `remove()`; its default iterator throws `UnsupportedOperationException`.
- `Map.copyOf` does not guarantee iteration order; therefore reporting uses `TreeMap` for stable key ordering.

## 14. ListIterator: Moving Backward and Conditionally Editing Lists

`ListIterator<E>` extends `Iterator<E>` specifically for `List`, providing:

- `hasPrevious()` and `previous()` for backward traversal.
- `nextIndex()` and `previousIndex()` to inspect cursor position.
- `set(E)` to replace the last accessed element, if supported by the implementation.
- `add(E)` to insert at the cursor position when permitted.
- `remove()` to remove the last accessed element per the iterator state machine.

```java
List<String> ids = new ArrayList<>(
    List.of("p-01", "p-02", "p-03"));
ListIterator<String> cursor = ids.listIterator();

while (cursor.hasNext()) {
    String id = cursor.next();
    if (id.equals("p-02")) {
        cursor.set("p-02-reviewed");
    }
}
while (cursor.hasPrevious()) {
    System.out.println(cursor.previous());
}
// p-03, p-02-reviewed, p-01
```

Requires importing `List`, `ArrayList`, and `ListIterator`. On an immutable `List.of`, `set`/`add`/`remove` are unsupported.

`set` is valid only after a matching `next` or `previous` call that has not been invalidated by `add` or `remove`. `remove` cannot be called twice for the same element. When simply mapping all elements into a new collection, use `stream().map(...).toList()` or build a new List rather than mutating the collection mid-traversal.

**Do not use ListIterator expecting it to always be faster than enhanced for**; its value lies in bidirectional movement and controlled editing of a mutable List.

## 15. Traversing Map: keySet, values, entrySet, and Key Correctness

`Map<K,V>` does not implement `Iterable`. Three collection views can be used in enhanced for:

```java
Map<String, Integer> counts = new HashMap<>();
counts.put("c-01", 2);
counts.put("c-02", 1);

for (String key : counts.keySet()) {
    System.out.println(key);
}
for (Integer count : counts.values()) {
    System.out.println(count);
}
for (Map.Entry<String, Integer> entry : counts.entrySet()) {
    System.out.println(entry.getKey() + ":" + entry.getValue());
}
```

With a mutable `HashMap`, `keySet()`, `values()`, and `entrySet()` are views backed by the underlying Map. Removing an entry via a view's iterator removes the corresponding entry from the Map when supported. `Map.Entry.setValue` can also update the value depending on the implementation—do **not** assume this works on an immutable `Map.of`.

When both key and value are needed, prefer `entrySet()`. Do not extract keys and values into two separate lists, sort them independently, and pair them by index: the two lists' orders may no longer correspond.

### Do Not Guess HashMap Order

`HashMap` makes no guarantee of iteration order. If a report requires deterministic key order, write:

```java
for (Map.Entry<String, Integer> entry
        : new TreeMap<>(counts).entrySet()) {
    System.out.println(entry.getKey() + "," + entry.getValue());
}
```

`LinkedHashMap` can preserve insertion order or access order as configured; `TreeMap` sorts by comparator/natural order. Even when keys are sorted, that is not the same as a business “first event” or “latest revision” rule.

## 16. Structural Modification and ConcurrentModificationException

**Structural modification** typically means adding/removing entries or altering the collection's structure, distinct from mutating an object's internal state.

```java
List<String> ids = new ArrayList<>(
    List.of("p-01", "p-02", "p-03"));
Iterator<String> iterator = ids.iterator();

iterator.next();
ids.add("p-04"); // Modifies List outside the Iterator.
iterator.next();  // May throw ConcurrentModificationException.
```

Many iterators of `ArrayList`/`HashMap` operate on a **best-effort fail-fast** basis: they *may* detect invalid structural modification and throw `ConcurrentModificationException`. This is **not** a synchronization mechanism or a guarantee to catch every race.

Never catch and ignore this exception to keep publishing metrics as if traversal completed. An iterator that stops partway can drop payments from the report.

| Structure / Scenario | What to Remember |
|---|---|
| `Iterator.remove` on mutable `ArrayList` | Supports removing the just-read element per contract |
| `list.remove` inside enhanced for | Risk of CME; do not use as valid removal |
| `List.of`, `Map.of` | Structural modification operations unsupported |
| `Arrays.asList(array)` | Fixed size; `set` usually supported, `add/remove` are not |
| `Collections.unmodifiableList(mutable)` | Disallows modification through wrapper; backing mutable may still change via another reference |
| `List.copyOf(mutable)` | Creates unmodifiable List, but does not deep-copy elements |
| `CopyOnWriteArrayList` | Iterator observes snapshot at creation time, does not support `Iterator.remove`; many writes incur copy cost |
| `ConcurrentHashMap` | Weakly consistent iterator; not an atomic snapshot or sorted order |
| `Collections.synchronizedList` | Requires same external lock during traversal; wrapper does not make the whole loop atomic |

### Synchronization Example When Traversing synchronizedList

```java
List<String> synchronizedIds =
    Collections.synchronizedList(new ArrayList<>());

// Every other access path must follow the same locking protocol.
synchronized (synchronizedIds) {
    for (String id : synchronizedIds) {
        System.out.println(id);
    }
}
```

Requires importing `Collections`, `List`, and `ArrayList`. If another site holds the backing list reference and mutates it without using the same lock, the example is unsafe. Avoid holding long locks across HTTP I/O when possible; prefer immutable snapshots, queues, or an appropriate concurrent structure.

## 17. Iterable.forEach, Iterator.forEachRemaining, and Stream.forEach

```java
List<String> ids = List.of("p-01", "p-02", "p-03");

ids.forEach(System.out::println);

Iterator<String> it = ids.iterator();
it.next(); // Consumed p-01.
it.forEachRemaining(System.out::println); // p-02, p-03.

ids.stream().forEach(System.out::println);
```

Differences:

- `Iterable.forEach` defaults to using the Iterable's iterator; implementations may override it.
- `Iterator.forEachRemaining` consumes **the remaining part of that exact active iterator**; it does not restart the pass.
- `Stream.forEach` is a **terminal operation** on Stream. Do not reuse a Stream after a terminal operation.
- With `parallelStream()`, `forEach` does not guarantee encounter order. If the Stream has an encounter order that must be preserved, `forEachOrdered` may fit better at the cost of parallelism.
- Never put side effects like incrementing a shared `long`, mutating an unsynchronized `HashMap`, or appending to a file inside `parallelStream().forEach` assuming safety.

`Stream` uses lazy intermediate operations such as `filter`/`map` and terminal operations such as `collect` and `count`. `Iterator`, meanwhile, provides element-by-element pulling via `next`. A `Collection` can produce both an iterator and a stream, yet the two abstractions are not identical.

```java
Stream<String> stream = ids.stream().filter(x -> !x.isBlank());
long count = stream.count();
// stream.forEach(...); // Wrong: Stream has already been consumed.
```

Requires importing `java.util.stream.Stream`. To recompute from a stable List, create a new `ids.stream()`.

## 18. Single-Use Iterable and Resource Lifecycle

An in-RAM List can usually create fresh iterators repeatedly. Yet an Iterable wrapping a file reader, database cursor, HTTP pagination, broker consumer, or consuming queue **may support only one pass**.

If a source is single-use, the API must document it and explicitly specify what a second `iterator()` call does (e.g., rejecting with `IllegalStateException`), rather than silently returning an exhausted iterator and making reports count 0.

### Iterator Does Not Automatically Close Resources

`java.util.Iterator` **does not extend `AutoCloseable`**. Enhanced for does not know how to close an HTTP connection or file cursor inside a custom implementation. Clear resource ownership is required:

```java
// Pseudocode: the cursor returned by repository.openCursor()
// is designed to implement AutoCloseable + hasNext/next.
try (var cursor = repository.openCursor(snapshotId)) {
    while (cursor.hasNext()) {
        Payment payment = cursor.next();
        process(payment);
    }
}
```

In real code, `repository`, `snapshotId`, and `process` must be declared. A remote cursor may incur I/O right inside `hasNext()`; timeouts, cancellation, bounded buffers, permissions, and error handling are necessary.

### Is It Reproducible After a Retry?

If an iterator reads API pages whose page tokens are unpinned to a snapshot or whose API results change between passes, calling `iterator()` again may return a different record set. To rerun for reconciliation, retain `sourceSnapshotId`, cursor/page versions, or key-based pagination with a stable contract; do not equate “having a new iterator” with “having the same dataset.”

## 19. Chunked Batching: Iterator Solves Traversal Only Within One Scope

```text
Immutable source snapshot
      ↓
Reader splits bounded chunks by rows and bytes
      ↓
Iterable<Payment> for each chunk
      ↓
for-each/Iterator: validate → filter → SUM/COUNT
      ↓
Partial result + source range + checksum
      ↓
Merge all chunks → reconcile → publish report version
```

An Iterator can traverse one chunk correctly, yet **cannot** by itself guarantee that chunks:

1. Cover the input with no gaps or overlaps.
2. Share the same source snapshot and schema/rule/reference versions.
3. Are not merged twice due to task retries or speculative attempts.
4. Are not published while a chunk remains unfinished.
5. Carry checksums/record counts sufficient for reconciliation.

### List Index Is Not Source Byte Offset

After filtering, `index=3` in a new `List` does not identify the original record. To log errors accurately, carry provenance:

```text
sourceId, sourceVersion, sourceRecordOrdinal
chunkId, byteOffset/physicalLine (if parser supports)
paymentId, ruleVersion, stageId
```

Quoted multiline CSV has logical record indices different from physical line numbers; UTF-8 characters have byte lengths different from `String.length()` (UTF-16 code units). Never infer byte offsets from a List index after normalization/filtering.

### Memory Bounds Still Depend on the Operation

A lazy-filtering iterator may add only an O(1) element buffer, yet if the source is already an in-RAM `List` or `groupBy` holds `U` keys, total memory does not become O(1):

\[
\mathrm{memory}\approx\mathrm{chunkBuffer}
+\mathrm{groupState}(U)+\mathrm{pendingOutput}.
\]

If keys are numerous or data does not fit in RAM, consider partial aggregation, spilling, chunk limits, or distributed processing; merely swapping `for` for Iterator does not solve that design.
## 20. Streaming: Loops May Never Terminate and Do Not Checkpoint Themselves

An event stream can be **unbounded**. If a custom Iterable wraps a broker consumer or socket, `hasNext()` may block waiting for new records and enhanced for can run indefinitely:

```java
// Pseudocode: liveEvents is a source that may wait indefinitely.
for (Payment payment : liveEvents) {
    process(payment);
}
```

**Advancing to the next element does not mean sink processing is complete.** You must decide:

- How the loop is cancelled/shut down, and who closes the consumer/cursor?
- When downstream is slower than upstream, are there bounded queues/backpressure?
- Does a failure after `next()` preserve the ability to replay the record?
- When to ACK/checkpoint: after in-RAM processing or after safe sink commit?
- Which window does an event belong to by `eventTime`, and what happens if it arrives late?
- Must per-payment/key ordering be preserved for `UPSERT/DELETE`?

### Read Order Is Not Event-Time Order

```text
Source offset 10 → eventTime=10:04
Source offset 11 → eventTime=10:01
Source offset 12 → eventTime=10:07
```

An Iterator can preserve **source delivery order**, yet it does not sort by event time. With a 5-minute tumbling window `[10:00,10:05)`, the first two events belong to the same window even though offset 11 arrived after offset 10. Never use `Instant.now()` as business time merely because a callback arrived late.

### Distinguish Three Kinds of Progress

1. **Java iterator position:** in-RAM state of `next()`.
2. **Source offset/checkpoint:** source progress usable for recovery/replay.
3. **Sink effective commit:** the record has produced an effective contribution per protocol.

If a worker crashes after sink commit before ACK, the offset may be replayed. If code just increments `SUM += amount` without idempotency, reports double-count. If it ACKs early before durable output, data can be lost. The `Iterator` interface provides no solution for those problems.

## 21. Concurrency and Distribution: Do Not Share a Plain Iterator Across Workers

`ArrayList` iterators have no thread-safe contract when two threads concurrently call `hasNext/next` or when one thread mutates the collection while another traverses it. Letting “two tasks pull from one iterator” does not magically turn into a correct scheduler:

```java
// Pseudocode NOT to use for load sharing:
Iterator<Payment> shared = source.iterator();
executor.submit(() -> consume(shared));
executor.submit(() -> consume(shared));
```

In this snippet `source`, `executor`, and `consume` are assumed variables/functions. Even if a lock wraps `next()`, you still must manage in-flight results, errors, checkpoints, ordering, and work ownership.

### Choose by Scope

| Goal | Organization |
|---|---|
| Small List, sequential processing | Enhanced for or Iterator |
| Batch with multiple independent chunks | One iterator/chunk source per worker; never share the same cursor |
| In-JVM producer/consumer | Bounded `BlockingQueue`; explicit completion and error signals |
| Multi-core CPU-bound | Partition data, local `SUM/COUNT`, merge partials |
| I/O-bound service lookups | Bound in-flight calls, rate, and timeout; no unbounded queues |
| Stateful keyed stream | Appropriate single owner, versioning/ordering, checkpoint |
| Multi-node cluster | Task ID/attempt ID, source/shuffle partitions, one committed effective result |

### Parallel Stream Does Not Replace a Sink Protocol

```java
long paid = source.parallelStream()
    .filter(p -> p.status() == Status.PAID)
    .count();
```

Java can split work via `Spliterator` and execute in parallel, yet `parallelStream()` does not guarantee API quotas, output order, idempotent sinks, retries, or checkpoints. Do not mutate a shared `HashMap` inside `parallelStream().forEach` without a proper synchronization protocol or collector.

**Skewed work distribution** must also be accounted for: if one hot key holds most payments, adding workers does not distribute state for that same key. This is a partitioning/aggregation problem independent of iterator syntax.

## 22. Result Verification: Correct Traversal Is Not Enough for Business Correctness

For a `validate → filter → groupBy → SUM/COUNT` pipeline, multiple layers must be verified:

1. **Coverage:** every record in the snapshot is accounted for; identify logical duplicates and rejected records.
2. **Validation:** `PENDING` rows are still validated if the contract requires it, rather than filtering before schema checks.
3. **Filter:** only `PAID` payments contribute; do not turn bad records into 0 amount.
4. **Grouping:** `customerId` is normalized and uses the same key across all traversal paths.
5. **Numeric:** `BigDecimal` with consistent scale/currency; counts guarded against overflow.
6. **Order:** `first/last`, latest revision, top K, and output snapshots must have explicit encounter/source order rules.
7. **Mutation:** no structural modification outside the active Iterator; avoid shared mutable input.
8. **Retry:** each event/chunk takes effect exactly once after crash recovery.
9. **Resources:** bounded memory, closed cursors, and downstream throttling.
10. **Publication:** source/group/checkpoint/manifest and rule versions suffice for reproducibility.

### Invariants of the Java 17 Example

```text
recordsRead       = 8
recordsValidated  = 8
recordsPaid       = 6
recordsPending    = 2

groupCount(c-01)  = 2
groupCount(c-02)  = 2
groupCount(c-03)  = 2

SUM(c-01)         = 115.00 USD
SUM(c-02)         =  25.00 USD
SUM(c-03)         =  10.00 USD
overall SUM       = 150.00 USD
```

You must compare the `customerId` key set, per-key `SUM/COUNT`, and included IDs. One record could be dropped while another of equal amount is double-counted, leaving the overall sum **still matching yet the result wrong**.

## 23. Iterator and Iterable Test Matrix

| Case | Scenario | Expected |
|---|---|---|
| Empty source | `List.of()` | `hasNext=false`, `next` throws `NoSuchElementException` |
| One PAID payment | Single element | `next` returns once, then exhausted |
| All PENDING | Multiple non-matching records | `PaidIterable` yields empty, still validates all |
| Valid payment at end | `PENDING,PENDING,PAID` | Iterator advances to final element |
| Filtered payment at end | `PAID,PENDING` | Does not emit stray element |
| Multiple `hasNext` calls | Three calls before `next` | Does not skip buffered element |
| `next` after exhaustion | No elements left | `NoSuchElementException` |
| Two passes over Iterable | Same List snapshot | Identical results, independent iterators |
| Two interleaved iterators | `itA,itB` from PaidIterable | Each cursor maintains its own position |
| `remove` before `next` | Mutable ArrayList iterator | `IllegalStateException` |
| `remove` twice | No `next` in between | `IllegalStateException` |
| `remove` on `List.of`/PaidIterable | Unsupported | `UnsupportedOperationException` |
| `Iterator.remove` on copy | Two consecutive PENDING | Removes both, leaves original List intact |
| Direct removal in for-each | Mutable `ArrayList` | Invalid; may throw CME |
| Indexed LinkedList traversal | Large List | Exposes `O(N²)` risk |
| HashMap output order | Unsorted | No guaranteed order |
| Sorted output | `TreeMap` | Ordered by comparator |
| Null payment | Nullable List | Validation fails per contract |
| Wrong amount scale | `10.0` instead of `10.00` | `INVALID_PAYMENT` per demo |
| Duplicate paymentId | Two messages for same event | Requires business dedup; iterator does not handle it |
| Concurrent source mutation | Writer and reader on ArrayList | Do not rely on fail-fast for correctness |
| Mutated CopyOnWriteArrayList | Iterator created before write | Observes snapshot per contract |
| Failure reading file/API | Mid-stream cursor | Closes resources and provides replay path |
| Chunk retried twice | Two attempts of same chunk | Only one partial/chunk committed |
| Out-of-order event time | Offset order differs from eventTime | Bucketed by eventTime and lateness policy |

### From Unit Tests to Integration Tests

**Iterator unit tests:** verify `hasNext/next`, end-of-stream, remove, re-iterability, and two interleaved iterators.

**Property tests:** generate diverse payment Lists and compare `indexedFor`, `enhancedFor`, `iteratorWhile`, `PaidIterable`, and the Stream oracle; for well-behaved `SUM/COUNT`, permuting input order does not alter per-key results.

**Integration tests:** sources/chunks with replay, idempotent sinks, fault injection crashing after sink commit before ACK, checking `SUM/COUNT`, manifest, and checkpoints. A correct Iterator alone does not prove correct result publication.

## 24. Step-by-Step Process for Choosing Traversal in a Stage

1. **Identify the source:** ArrayList, LinkedList, Set, Map view, array, cursor, or unbounded stream.
2. **Lock down ownership:** May the List be mutated? Are other workers reading/writing?
3. **Is position needed?** If source ordinal is needed, retain source metadata; use List indices only when they represent the actual required positional unit.
4. **Choose by complexity:** avoid indexed get on large LinkedLists; avoid unbounded data copies.
5. **Avoid mutating unnecessarily:** enhanced for for read-only, Iterator.remove/removeIf for valid removals, new List when preserving input.
6. **Custom Iterable:** each iterator holds its own cursor, `hasNext` never swallows elements, `next` throws properly at the end.
7. **I/O sources:** enforce timeouts, close/cancel, source locators, bounded queues, and retry budgets.
8. **Multi-worker tasks:** split independent chunks/key partitions; never share a plain iterator arbitrarily.
9. **Data semantics:** validation/filter/order/grouping/precision preserved per contract.
10. **Progress guarantees:** ACK/checkpoint after durable handoff or protocol effect, not merely after `next()`.
11. **Boundary checks:** empty set, single element, leading/trailing PENDING, nulls, schema errors, reused iterators, concurrent mutation.
12. **Reconciliation:** compare ID sets, groups, `SUM/COUNT`, and record counts across every stage on the same snapshot.

## 25. Practice Exercises

**Exercise 1 — Choosing abstractions.** Given an `ArrayList` of one million payments, a `LinkedList` of one million IDs, a `HashSet` of customer codes, and a `HashMap<String,Stats>`, choose indexed for, enhanced for, Iterator, or `entrySet` for each. Explain why an indexed loop can be O(N²) on LinkedList.

**Exercise 2 — Double `next` mistake.** With `["a","b","c","d"]`, intentionally write a `while(it.hasNext())` calling `it.next()` inside both the `if` condition and the processing branch. Identify which elements are dropped, then fix using a local variable.

**Exercise 3 — Removing elements.** Using an `ArrayList` `["x","drop","drop","y"]`, remove both `drop` elements with `Iterator.remove`. Compare against an indexed for loop removing directly to observe the index-shift bug; test calling `remove` before `next` and twice consecutively.

**Exercise 4 — Lazy filtering Iterable.** Implement `Iterable<Integer>` returning only even numbers from `List.of(1,2,3,4,5,6)` with buffering. Call `hasNext` three times before each `next`; test two interleaved iterators and the end-of-stream exception.

**Exercise 5 — Extending Java 17.** Run `CollectionTraversalExample`, add two c-02 PAID payments of `4.00` and `6.00`, and update the oracle and expected totals. Permute the List order while verifying per-customer results remain identical, unless business contracts dictate ordering.

**Exercise 6 — ListIterator.** Using an `ArrayList` of statuses `NEW,REVIEW,PAID`, replace `REVIEW` with `CHECKED` via `ListIterator.set` and traverse backward. Explain the error when calling `set` on `List.of`.

**Exercise 7 — Map views.** Build per-customer revenue using `Map.merge`, then traverse `entrySet` and `TreeMap` to export a stable CSV. Explain the risk of sorting keys and values separately before pairing them.

**Exercise 8 — Traversal race.** Two threads read/modify the same ArrayList. Why is `ConcurrentModificationException` not a lock? Propose immutable snapshots, `CopyOnWriteArrayList`, or queues with concrete trade-offs.

**Exercise 9 — CSV and provenance.** A UTF-8 file has quoted multilines; filtered data goes into a List. Why is the List index insufficient to identify the source line? Design a `RecordEnvelope` holding source version and appropriate logical/physical positions.

**Exercise 10 — Single-use Iterable.** A paginated API adapter allows only a single cursor pass. Design the behavior of a second `iterator()` call, timeouts, closing, snapshots, and retries; why can two calls to `enhancedFor(liveIterable)` differ?

**Exercise 11 — Streaming checkpoint.** A partition has offsets 100, 101, 102; 100 and 102 committed at the sink while 101 is still pending. What is the safe `nextOffset`? What is it once 101 commits? State the role of an idempotent sink when 102 is replayed.

**Exercise 12 — Chunking and reconciliation.** A 10,000-record batch has 100 validation errors, 200 post-validation duplicates, and 900 PENDING in the unique set. Calculate the PAID count and write the expected `sum(groupCount)`. If a chunk is retried twice, why doesn't a correct iterator prevent totals from being double-counted?

**Exercise 13 — Stream vs. Iterator.** Write `SUM/COUNT` with explicit Iterator + `Map.merge` and with `Stream.collect`. Try `parallelStream().forEach` writing to an unsynchronized shared HashMap and explain the race risk.

**Exercise 14 — Contract tests.** Build a test suite covering repeated `hasNext`, `next` at end, unsupported `remove`, source mutation during traversal, and exceptions while fetching the next page. Distinguish Iterator contract violations from source failures or pipeline logic bugs.

### Key Takeaways

**`for`, enhanced `for`, `Iterator`, and `Iterable` differ in access method, cursor state, and data manipulation rights.** Indexed for fits random-access Lists when indices are needed; enhanced for simplifies read passes; Iterator controls `hasNext/next` and supported `remove` deletions; Iterable describes how to obtain an iterator without automatically guaranteeing replayability. In `DATA_PROCESSING`, you must preserve record identity, avoid improper collection mutation, enforce appropriate ordering, manage I/O/backpressure/checkpoints at the right layers, and reconcile `SUM/COUNT` by key. **Correct traversal is a necessary condition, not a substitute for full pipeline and publication correctness.**
