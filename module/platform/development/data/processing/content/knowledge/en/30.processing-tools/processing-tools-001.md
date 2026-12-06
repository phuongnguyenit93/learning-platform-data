# Choosing Loops or Streams for In-Memory Data

A **DATA_PROCESSING** pipeline may read a batch of a few thousand to hundreds of thousands of records into Java Collections, then perform **normalization → filtering → transformation → reference-data joining → grouping → aggregation**. When all data for a stage fits in RAM, Java allows writing the processing logic using `for`/`for-each` loops or the Java **Stream API**. Both approaches can produce **the exact same result**, yet they differ in how logic is expressed, state control, debugging, memory usage, error handling, execution characteristics, and maintainability.

For example, to sum amounts by `(tenant,category)` from a `List<Order>`, we can use a `for` loop with `HashMap.merge`, or `stream().filter(...).map(...).collect(...)`. The critical question is not *"which syntax is more modern?"* but **which data contract must be preserved, which version is easier to verify, and which tool fits the current data and team**.

Within the **Processing Tools** chapter, this lesson focuses on **in-memory data** in Java 17 using **Collections and the Stream API**, while situating these choices within batch, incremental, streaming, and distributed processing contexts. Discussions of checkpoints, watermarks, backpressure, owner epochs, and sinks are introduced **to scope things accurately**, without confusing Java `Stream<T>` with networked streaming engines.

> **Principle:** choose a loop when you need explicit control flow, step-by-step state updates, branched error handling, or optimization of a measured hot path. Choose a Stream when a pure `filter/map/collect` chain is clear, inputs are stable, and a collector expresses business semantics cleanly. **Both approaches must preserve identity, ordering, arithmetic accuracy, resource bounds, and the output contract.**

## 1. What Does "In-Memory Data" Mean?

Here, the input source may be a `List`/`Map`/array already ready in RAM that **can be traversed multiple times** if needed. However, that does **not** mean there is enough RAM for every copy, every group, every intermediate object, or every future output.

```text
Source snapshot S1 (List<RawOrder> in RAM)
                 |
           validate/normalize
                 |
           filter business rule
                 |
       join catalog snapshot R7
                 |
         group by tenant/category
                 |
         aggregate count/sum
                 |
        immutable output snapshot
                 |
       sink + commit/checkpoint
```

To judge whether data truly "fits", calculate the **working set**:

- The input and objects referenced by the input.
- Reference indexes, dedup ID sets, or lookup tables used for joins.
- Intermediate collections created by `toList`, `groupingBy`, `sorted`, or `distinct`.
- Accumulators for each group/window and outputs retained after the stage.
- Concurrently processed batches/chunks and I/O buffers.
- Object overhead, GC, and data retained by caches, logging, debuggers, or callbacks.

**Example:** a list of 100,000 records may fit in heap, yet `groupingBy` on a nearly unique key creates almost 100,000 more entries; two consecutive `toList` steps can hold the input, normalized list, and enriched list simultaneously. `Stream` does not magically free data that a collector must materialize.

### Distinguishing Three Forms of "Stream"

| Term | Primary Meaning | Automatically Handles Checkpoints/Backpressure? |
|---|---|---|
| Java `Stream<T>` | API for processing a sequence of elements with lazy intermediate operations | No |
| Java `IntStream` / `LongStream` / `DoubleStream` | Streams specialized for primitive types | No |
| Event streaming / distributed stream processor | Event-stream processing system with source/sink/state | Depends on framework, topology, and configuration |

`list.stream()` does not run continuously as new data arrives, does not provide watermarks, and does not turn `parallel()` into a cluster. Throughout the rest of this lesson, "Stream" unless stated otherwise means the **Java Stream API**.

## 2. Tool Selection Criteria Before Writing Code

| Question | Favors Loop | Favors Stream |
|---|---|---|
| A short, pure `filter → map → collect` chain? | Usable | Usually very readable |
| Multiple `break/continue` branches, early returns, error routing? | Clear, easy to place breakpoints | `anyMatch`/`findFirst` work, but gets complex with multiple exit paths |
| One mutable accumulator with interdependent updates? | Easy to control ordering and state | Custom collectors/reductions can get verbose and hard to read |
| Simple N:1 grouping / aggregation? | `Map.merge` is quite concise | `groupingBy`/`toMap` express it well |
| Validation reporting multiple error types? | Easy to split accepted/rejected and counters | `partitioningBy`/`teeing` or typed results |
| Need item index and exit on first error? | `for (int i=...)` is very clear | `IntStream.range`/`findFirst` fit some cases |
| Need to optimize allocations on a hot path? | Usually easier to control | Primitive streams/collectors can be good; must benchmark |
| Planning to parallelize pure computation? | Requires custom executor/chunk logic | `parallelStream` can help with proper collectors, **not as default** |
| Working with I/O and per-record commits? | Explicit transaction/retry management | Never put mandatory side effects inside `peek` |
| Team new to the API? | A clear loop is often easier to maintain | Short streams are readable too; avoid deeply nested pipelines |

**Do not choose by line count.** A 12-stage stream expression with nested lambdas can be harder to understand than a 30-line loop. Conversely, three separate loops for `filter/map/group` can be verbose and increase the chance of retaining intermediate data accidentally compared to a clear stream pipeline.

### A Pragmatic Starting Rule

1. Write the **input/output contract**: grain, identity, null policy, version, ordering, and error handling.
2. Choose the approach with the **least hidden state** that is easiest to prove correct.
3. Build **reconciliation tests** on the same snapshot.
4. Measure CPU, memory, throughput, and GC if optimization is needed.
5. Switch tools only with evidence of improved readability/performance, not for style.

## 3. Same Filtering and Transformation: `for` vs. Stream

From a list of SKU codes, strip blank lines, normalize using `Locale.ROOT`, and keep codes starting with `SKU-`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

List<String> input = List.of(" sku-a ", "  ", "SKU-B", "invalid");
List<String> result = new ArrayList<>();

for (String code : input) {
    String normalized = code.strip().toUpperCase(Locale.ROOT);
    if (normalized.isEmpty()) {
        continue;
    }
    if (!normalized.startsWith("SKU-")) {
        continue;
    }
    result.add(normalized);
}

if (!result.equals(List.of("SKU-A", "SKU-B"))) {
    throw new AssertionError("Wrong loop result");
}
```

Stream version:

```java
import java.util.List;
import java.util.Locale;

List<String> result = input.stream()
    .map(s -> s.strip().toUpperCase(Locale.ROOT))
    .filter(s -> !s.isEmpty())
    .filter(s -> s.startsWith("SKU-"))
    .toList(); // Java 17: unmodifiable list
```

Both produce the same values, yet their **mutability contracts differ**: `ArrayList` in the loop example permits later mutation, whereas `Stream.toList()` returns an unmodifiable list. When passing across stage boundaries, actively choose an immutable snapshot:

```java
List<String> publishedFromLoop = List.copyOf(result);
```

If the input contains `null`, both examples fail when calling `strip`. Never blindly add `filter(Objects::nonNull)` if each null record must be **quarantined and counted**. Validation/rejection policies must be defined independently of syntax preferences.

### When Does `map` Come Before `filter`?

This example needs **normalization before filtering** so `" sku-a "` becomes `"SKU-A"`. Reversing the order changes behavior:

```java
// DIFFERENT SEMANTICS: checks prefix before strip/uppercase.
var filteredTooEarly = input.stream()
    .filter(s -> s.startsWith("SKU-"))
    .map(s -> s.strip().toUpperCase(Locale.ROOT))
    .toList();
```

Only an element already bearing the raw prefix survives. In DATA_PROCESSING, **stage ordering** matters far more than choosing `for` or Stream.

## 4. Lazy Evaluation: A Stream Is Not an Already-Executed Loop

A standard `for` loop executes immediately when control reaches the statement. With Streams, `map` and `filter` are **lazy intermediate operations**; actual traversal happens only when a **terminal operation** such as `toList`, `count`, `reduce`, `collect`, or `findFirst` runs.

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

AtomicInteger calls = new AtomicInteger();
IntStream lazy = IntStream.range(0, 5)
    .map(x -> {
        calls.incrementAndGet();
        return x * 2;
    });

if (calls.get() != 0) {
    throw new AssertionError("Intermediate map should be lazy");
}

int first = lazy.findFirst().orElseThrow();
if (first != 0) {
    throw new AssertionError("Wrong first element");
}
// findFirst may process fewer than 5 elements.
```

**Never use `peek` or side effects inside `map` to write to a DB, emit events, or confirm source progress**: terminal operations can short-circuit, some operations can optimize away per-element passes, and `parallel()` alters callback timing and ordering.

### Streams Are Single-Use

```java
import java.util.stream.LongStream;

LongStream values = LongStream.of(100L, 200L, 300L);
long total = values.sum();

// WRONG: values has already been consumed.
// long count = values.count();
```

If the input is a stable `List`, create **a new stream from the list** to compute another metric. If the source can only be opened once, use `summaryStatistics` or a single collector computing all metrics in **one terminal operation**; never try to count twice by reusing a stream variable.

## 5. Early Exit: `break`/`return` vs. `findFirst`/`anyMatch`

A loop clearly expresses **finding the first invalid record**:

```java
import java.util.List;
import java.util.Optional;

record Row(String eventId, long amountCents) {}
List<Row> rows = List.of(
    new Row("e1", 1000L),
    new Row("e2", -3L),
    new Row("e3", 500L)
);

Optional<Row> firstInvalid = Optional.empty();
for (Row row : rows) {
    if (row.amountCents() < 0) {
        firstInvalid = Optional.of(row);
        break;
    }
}
```

Stream version:

```java
Optional<Row> firstInvalidByStream = rows.stream()
    .filter(row -> row.amountCents() < 0)
    .findFirst();

if (!firstInvalid.equals(firstInvalidByStream)) {
    throw new AssertionError("Different first invalid row");
}
```

`findFirst` preserves **first in encounter order** of an ordered stream. On a `HashSet` or `unordered()`, "first" has no defined business order. `findAny` suits cases where **any** matching element works, especially in parallel.

### Checking Existence Without Materializing a List

```java
boolean hasInvalid = rows.stream()
    .anyMatch(row -> row.amountCents() < 0);
```

If the goal is to **collect every error for a report**, `findFirst` drops subsequent errors — changing the contract. Use a loop accumulating an error list or a controlled collector returning **accepted/rejected**, rather than swapping just to shorten code.

### Multi-Branch `continue` vs. `filter`

A loop with multiple `continue` statements makes rejection reasons easy to inspect:

```java
for (Row row : rows) {
    if (row.eventId() == null) {
        // route MISSING_ID
        continue;
    }
    if (row.amountCents() < 0) {
        // route NEGATIVE_AMOUNT
        continue;
    }
    // process valid row
}
```

Stream `filter` can filter too, but to **preserve each rejection reason**, have validation return a **typed decision/result** and branch on it, rather than putting external side effects inside predicates or silently dropping bad records.

## 6. Aggregation via `Map.merge` or `Collectors.toMap`

When computing `count` and `sum` per group, a loop with a local `HashMap` is straightforward. A Stream can use `groupingBy` or `toMap` with a merge function. Both **require a business-accurate group key**, an accumulator with proper associativity, and overflow protection.

Assuming data is normalized and each valid event appears once:

```java
import java.util.List;
import java.util.Map;
import java.util.HashMap;

record Sale(String tenantId, String category, long amountCents) {}
record GroupKey(String tenantId, String category) {}
record Totals(long count, long cents) {
    Totals plus(Totals other) {
        return new Totals(
            Math.addExact(count, other.count),
            Math.addExact(cents, other.cents)
        );
    }
}

List<Sale> sales = List.of(
    new Sale("T1", "BOOK", 1000),
    new Sale("T1", "BOOK", 2000),
    new Sale("T1", "OFFICE", 500),
    new Sale("T2", "BOOK", 1500)
);

Map<GroupKey, Totals> loopResult = new HashMap<>();
for (Sale sale : sales) {
    GroupKey key = new GroupKey(
        sale.tenantId(), sale.category()
    );
    loopResult.merge(
        key, new Totals(1L, sale.amountCents()),
        Totals::plus
    );
}
Map<GroupKey, Totals> loopSnapshot =
    Map.copyOf(loopResult);
```

Stream version:

```java
import java.util.stream.Collectors;

Map<GroupKey, Totals> streamSnapshot = Map.copyOf(
    sales.stream().collect(Collectors.toMap(
        sale -> new GroupKey(
            sale.tenantId(), sale.category()
        ),
        sale -> new Totals(1L, sale.amountCents()),
        Totals::plus
    ))
);

if (!loopSnapshot.equals(streamSnapshot)
        || !streamSnapshot.get(new GroupKey("T1", "BOOK"))
            .equals(new Totals(2L, 3000L))) {
    throw new AssertionError("Grouped results differ");
}
```

**Note:** subsequent snippets in this lesson occasionally reuse record types declared earlier; each code block is scoped to its section's context, while section 13 provides a complete standalone Java 17 program.

### When Is `groupingBy` More Readable?

`Collectors.groupingBy(key, downstream)` directly expresses grouping structure. Example:

```java
import static java.util.stream.Collectors.*;

Map<GroupKey, Long> totals = sales.stream().collect(
    groupingBy(
        sale -> new GroupKey(
            sale.tenantId(), sale.category()
        ),
        summingLong(Sale::amountCents)
    )
);
```

Here the result holds only **sum**, without count. If you need count, sum, min, and max of one column, consider `summarizingLong`; for two differently shaped results, `teeing(counting(),summingLong(...),...)` works. Do not build a convoluted collector when a `Map.merge` loop is already clear and checks overflow explicitly.

### Difference Between Immutability and Accumulators

`loopResult` is a mutable `HashMap` **private to the stage**; receivers should only get `Map.copyOf` holding immutable `Totals`. Stream `Collectors.toMap` does not guarantee an unmodifiable map by default, so explicitly snapshot when crossing stage boundaries.

**Never** copy a `HashMap` being concurrently mutated by another thread and assume you got a consistent snapshot. Freeze within the same owner or use proper synchronization / state backend snapshots.

## 7. N:1 Joins: Both Loops and `map` Need a Reference Contract

Suppose each payment has `tenantId` and `sku`; Catalog maps `(tenantId,sku) → category`. In both approaches, **the join key must include tenant** to avoid cross-tenant joins.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

record ProductKey(String tenantId, String sku) {}
record Payment(String eventId, ProductKey product,
               long amountCents) {}
record Enriched(Payment payment, String category) {}

Map<ProductKey, String> catalog = Map.of(
    new ProductKey("T1", "SKU-A"), "BOOK",
    new ProductKey("T2", "SKU-A"), "DEVICE"
);
List<Payment> payments = List.of(
    new Payment("e1", new ProductKey("T1", "SKU-A"), 1000),
    new Payment("e2", new ProductKey("T2", "SKU-A"), 500)
);

List<Enriched> enrichedLoop = new ArrayList<>();
for (Payment payment : payments) {
    String category = catalog.get(payment.product());
    if (category == null) {
        throw new IllegalStateException(
            "MISSING_REFERENCE: " + payment.product()
        );
    }
    enrichedLoop.add(new Enriched(payment, category));
}
```

Stream version:

```java
List<Enriched> enrichedStream = payments.stream()
    .map(payment -> {
        String category = catalog.get(payment.product());
        if (category == null) {
            throw new IllegalStateException(
                "MISSING_REFERENCE: " + payment.product()
            );
        }
        return new Enriched(payment, category);
    })
    .toList();

if (!enrichedLoop.equals(enrichedStream)) {
    throw new AssertionError("Join results differ");
}
```

### Syntax Choice Cannot Fix a Duplicated Dimension

If Catalog is supposed to be N:1 yet has two rows for the same `ProductKey`, join output can multiply or drop rows depending on how the index is built. When building a reference `Map`, **check for duplicate keys** and decide:

- Data error → fail/quarantine catalog;
- Multiple valid revisions → pick version by specified `effectiveTime`/tie-break;
- True N:M → use `Map<ProductKey,List<Reference>>` and publish accurate fan-out.

A loop calling `put` can **silently overwrite** the earlier value; `Collectors.toMap` without a merge function throws on duplicate keys. Under a strict N:1 contract, failing on duplicates is usually safer than arbitrary "last writer wins".

### An Easy Way to Lose Data

Calling `payments.stream().mapToLong(Payment::amountCents).sum()` before joining loses category/tenant when group totals are needed. Drop down to primitives only when performing final arithmetic; keep **identity and join keys** until they are no longer needed.

## 8. Deduplication and Replay Do Not Depend on Loop Syntax

Two events with **the same amount** are not necessarily duplicates. Deduplication must follow a defined business key, such as `(tenantId,eventId)`, and detect same-key different-payload conflicts.

### Loop with `LinkedHashMap`

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

record EventKey(String tenantId, String eventId) {}
record Event(String tenantId, String eventId, long cents) {}

List<Event> received = List.of(
    new Event("T1", "e1", 1000),
    new Event("T1", "e2", 1000),
    new Event("T1", "e1", 1000)
);

Map<EventKey, Event> unique = new LinkedHashMap<>();
for (Event event : received) {
    EventKey key = new EventKey(
        event.tenantId(), event.eventId()
    );
    Event old = unique.putIfAbsent(key, event);
    if (old != null && !old.equals(event)) {
        throw new IllegalStateException(
            "SAME_ID_DIFFERENT_PAYLOAD: " + key
        );
    }
}
List<Event> uniqueLoop = List.copyOf(unique.values());
```

A Stream collector version can use `toMap` with a merge function:

```java
import java.util.function.Function;
import java.util.stream.Collectors;

Map<EventKey, Event> uniqueByStream = received.stream()
    .collect(Collectors.toMap(
        event -> new EventKey(
            event.tenantId(), event.eventId()
        ),
        Function.identity(),
        (oldValue, newValue) -> {
            if (!oldValue.equals(newValue)) {
                throw new IllegalStateException(
                    "SAME_ID_DIFFERENT_PAYLOAD"
                );
            }
            return oldValue;
        },
        LinkedHashMap::new
    ));
List<Event> uniqueStream =
    List.copyOf(uniqueByStream.values());

if (!uniqueLoop.equals(uniqueStream)
        || uniqueStream.size() != 2) {
    throw new AssertionError("Dedup results differ");
}
```

In a **sequential ordered stream**, `LinkedHashMap` preserves insertion order of first arrivals in the example. If the stream becomes `parallel`/`unordered`, never rely on incidental iteration order to decide which record came "first" in business time. If canonical ordering is required, **sort by stable source position/event key** before publishing.

### Never Put an External `HashSet` Inside `filter`

```java
// Dangerous in parallel runs or reused shared state:
// Set<EventKey> seen = new HashSet<>();
// received.parallelStream().filter(e ->
//     seen.add(new EventKey(e.tenantId(), e.eventId()))
// ).toList();
```

A predicate with side effects on `seen` violates Stream's stateless/non-interfering contract, and causes race conditions in parallel. Use a contract-compliant collector, an owned dedup stage, or durable ID storage to handle replays.

**Limitation of both versions:** they only deduplicate **within the current collection**. When the source resends an event in another batch after a restart, you need durable dedup/unique markers, entity revisions, or an idempotent sink **covering the replay horizon**, not just another loop or switching to Stream.

## 9. Ordering: `List`, `Map`, `sorted`, and Tie-Breaks

A `List` has **encounter order**; `stream()` on a list preserves that order in ordering-aware terminal operations like `toList()`. However:

- `HashMap` and `Map.copyOf` do not promise iteration order for report ordering.
- `Collectors.groupingBy`/`toMap` do not return `LinkedHashMap` by default.
- `Set.copyOf` is not a tool for preserving publication order.
- `forEach` on a parallel stream does not guarantee action order; `forEachOrdered` can preserve encounter order but does not make side effects transactional.

### Multi-Criteria Sorting with Explicit Tie-Breaks

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

record Candidate(String tenantId, String eventId,
                 long amountCents) {}

List<Candidate> candidates = List.of(
    new Candidate("T1", "e3", 2000),
    new Candidate("T1", "e1", 2000),
    new Candidate("T1", "e2", 500)
);
Comparator<Candidate> priority = Comparator
    .comparingLong(Candidate::amountCents).reversed()
    .thenComparing(Candidate::eventId);

List<Candidate> sortedLoop = new ArrayList<>(candidates);
sortedLoop.sort(priority);
List<Candidate> sortedStream = candidates.stream()
    .sorted(priority).toList();

if (!sortedLoop.equals(sortedStream)
        || !sortedStream.get(0).eventId().equals("e1")) {
    throw new AssertionError("Unexpected sort order");
}
```

Both results match because the comparator specifies **descending amount**, then **ascending eventId** on ties. If `eventId` is only unique per tenant, the comparator must include tenant/source key when combining across tenants. In distributed data, never rely on arrival order as a tie-breaker.

### What If Only Top-K Is Needed?

`stream().sorted(comparator).limit(k)` sorts the entire set before taking k (typically O(n log n) comparisons plus buffering). When n is large and k is very small, a loop with a **bounded `PriorityQueue`** can cut work down to roughly O(n log k) and memory to O(k), using the same tie-break comparator. When n is small and readability matters, `sorted().limit(k)` may suffice. Choose after measuring.

### Canonical Serialization

If outputs are hashed or compared across runs, **sort keys and records in a defined order** before serializing, while normalizing nulls, timestamps, currencies, numeric precision, and schemas. `Map.copyOf` creates an unmodifiable map, **not** canonical ordering.

## 10. Arithmetic: `sum` Does Not Guarantee Overflow Safety

For monetary amounts in **cents**, `long` avoids floating-point errors yet remains bounded:

```java
import java.util.List;

List<Long> cents = List.of(1000L, 2000L, 3000L);

long loopSum = 0L;
for (long amount : cents) {
    loopSum = Math.addExact(loopSum, amount);
}

long streamSum = cents.stream()
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact);

if (loopSum != 6000L || streamSum != loopSum) {
    throw new AssertionError("Incorrect sum");
}
```

`LongStream.sum()` and `Collectors.summingLong` **do not automatically report overflow**. `Math.addExact` throws `ArithmeticException` when a `long` addition overflows. Note that with huge positive and negative values, regrouping additions differently in a parallel stream can trigger **overflow in a partial sum** even when the final mathematical sum fits in `long`. When order-independent exactness is required, use `BigInteger` or prove bounds on all partial sums.

### Unit Price and Quantity

```java
long units = 3_000_000L;
long unitPriceCents = 10_000L;
long amountCents =
    Math.multiplyExact(units, unitPriceCents);
```

Never multiply `int * int` and **only then assign to `long`**, because multiplication can overflow before widening. Both loops and Streams need identical bounds rules, currency units, and rejection branches for bad data.

### Never Substitute `double` for `long` with Money

`double` has representation errors and loses precision on large integers. When decimal precision is needed or `long` overflows, use `BigDecimal` with explicit scale/rounding policies, or `BigInteger` for integer currency units. In Streams, `map(BigDecimal::new).reduce(...)` is more accurate than `mapToDouble(...).sum()`, albeit with higher allocations.

### Average of Group Averages

If one group has 1 event and another has 9 events, averaging the **two group averages** does not equal the average across all 10 events. When combining partial results, retain **`(count,sum)`**, merge by weights, and divide only at the end; whether using `for` or `Collectors.averagingLong`, never discard `count` when reports need reconciliation.

## 11. Nulls, Invalid Data, and Error Policies

A short stream like:

```java
// NOT a valid default for business behavior:
// input.stream().filter(java.util.Objects::nonNull).toList();
```

can silently drop null records when the source requires **counting, saving to an error branch, and tracking provenance**. Likewise, `if (row == null) continue;` in a loop carries the same risk — changing syntax does not resolve the obligation.

### Create a Typed Validation Result Before Processing

```java
record Validated<T>(T value, String errorCode) {
    boolean isValid() {
        return errorCode == null;
    }
}

Validated<String> validateSku(String raw) {
    if (raw == null || raw.isBlank()) {
        return new Validated<>(null, "MISSING_SKU");
    }
    return new Validated<>(raw.strip(), null);
}
```

This is a **method signature illustration** intended inside a class or written as a `static` helper in a demo class; it is not standalone top-level file code. A production implementation can use sealed result types `Accepted/Rejected` to avoid internal nulls.

Once you have `Validated<T>`:

- A loop can `switch` or `if` to route accepted/rejected into **two collections**.
- A Stream can use `partitioningBy(Validated::isValid)` or `teeing(filtering(valid,...),filtering(invalid,...),merger)`.
- If rejected records must be stored durably, **`List.copyOf(rejected)` is only an in-RAM snapshot**; persist/ack per contract.
- If a source record is permanently invalid, infinite retries will not fix it; if a reference is temporarily missing, hold pending/wait rather than lumping every exception into a reject.

### Exceptions in the Pipeline

With a loop, adding context is easy:

```java
for (int i = 0; i < rows.size(); i++) {
    try {
        // validate and transform row i
    } catch (IllegalArgumentException badInput) {
        // record source position i and error code per policy
    }
}
```

Streams can also `map` to a result type; however, burying `try/catch` deep inside nested lambdas and losing context makes debugging harder. If the policy is **fail-fast on the whole chunk**, throwing inside `map` can make sense; if you need to **collect all errors**, design a separate validation output before aggregation.

## 12. Data Snapshots and Mutable State Ownership

Input "already in RAM" is not guaranteed to remain **stable throughout processing**. If another thread keeps adding/removing elements from an `ArrayList` while a loop or stream iterates, results can become inconsistent or throw exceptions. Never rely on `ConcurrentModificationException` as a coordination or data-protection mechanism.

```java
import java.util.ArrayList;
import java.util.List;

List<String> working = new ArrayList<>(List.of("e1", "e2"));
List<String> snapshot = List.copyOf(working);

working.add("e3");
if (!snapshot.equals(List.of("e1", "e2"))) {
    throw new AssertionError("Structure should be frozen");
}
```

`List.copyOf` **snapshots the structure**, not deep copies of inner objects. If the list holds `MutableOrder`, modifying `amountCents` on the same object after copying still makes both loops and Streams observe the changed value. Before crossing stages, convert records into **immutable records** and snapshot the collection.

### What Loops Do Well

A loop using a local `HashMap`:

```text
owner thread
  ├─ mutable Map<Key,Totals> working
  ├─ for each event: validate, lookup, merge
  └─ when finished: Map.copyOf(working) -> immutable output
```

This avoids copying the map per event and cleanly pinpoints **when the stage finishes**. In Streams, collectors also use internal mutable accumulators, but lambdas must never mutate an **external** map observed by other threads before the terminal operation finishes.

### Normalization Order and Version Pinning

If enrichment uses Catalog `R7`, a batch retry must re-read the exact same **reference snapshot** or treat changes as a new run/correction. Choosing a loop or Stream does not pin the Catalog automatically. The report should record `sourceSnapshotId`, `referenceSnapshotId`, `transformVersion`, units, and output grain for auditability.

## 13. Complete Java 17: Two Implementations for the Same Pipeline

This full example can be saved as **`LoopVsStreamPipelineDemo.java`** and compiled/run with Java 17. The fixed fixture contains eight raw rows:

| Category | Records | Handling |
|---|---|---|
| Valid | `e1..e5` | Five transactions included in the report |
| Replay | Repeated `e1` with identical payload | Drop exactly one duplicate delivery |
| Invalid | `bad` with `units=-1` | Recorded in RAM rejected list |
| Cancelled | Valid `e6` with `cancelled=true` | Excluded from revenue |

Goal: produce **4 groups** by `(tenant,category,UTC hour)`, **5 contributing transactions**, and total revenue of **5,300 cents**. Both approaches run the exact same logic after a shared preparation stage normalizes inputs, verifies business event identity, and classifies source errors.

**Why use a shared preparation stage?** To compare fairly, both approaches receive **the exact same set of immutable facts and the exact same Catalog**. Choosing between a loop or Stream in aggregation should not be muddled by differences in validator/dedup policies. Note also that all functions in this demo run purely in RAM, **with no durable commits or checkpoints**.

### 13.1. Standalone Code

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public final class LoopVsStreamPipelineDemo {
    private LoopVsStreamPipelineDemo() {}

    record RawSale(
        String eventId, String tenantId, String sku,
        long units, long unitPriceCents,
        Instant eventTime, boolean cancelled
    ) {}

    record SourceBatch(
        String sourceSnapshotId, List<RawSale> rows
    ) {
        SourceBatch {
            Objects.requireNonNull(sourceSnapshotId);
            if (sourceSnapshotId.isBlank()) {
                throw new IllegalArgumentException("Blank snapshot");
            }
            rows = List.copyOf(rows);
        }
    }

    record ProductKey(String tenantId, String sku) {
        ProductKey {
            if (tenantId == null || tenantId.isBlank()
                    || sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("Bad product key");
            }
        }
    }

    record EventKey(String tenantId, String eventId) {}

    record CanonicalSale(
        String eventId, ProductKey product,
        long amountCents, Instant eventTime,
        boolean cancelled
    ) {}

    record Catalog(
        String referenceSnapshotId,
        Map<ProductKey, String> categories
    ) {
        Catalog {
            Objects.requireNonNull(referenceSnapshotId);
            categories = Map.copyOf(categories);
        }
    }

    record Rejected(String eventId, String reason) {}

    record Prepared(
        String sourceSnapshotId,
        List<CanonicalSale> uniqueSales,
        List<Rejected> rejected,
        long replayCount
    ) {
        Prepared {
            uniqueSales = List.copyOf(uniqueSales);
            rejected = List.copyOf(rejected);
        }
    }

    record GroupKey(
        String tenantId, String category, Instant hourStart
    ) {}

    record Totals(long eventCount, long totalCents) {
        Totals plus(Totals other) {
            return new Totals(
                Math.addExact(eventCount, other.eventCount),
                Math.addExact(totalCents, other.totalCents)
            );
        }
    }

    record Enriched(CanonicalSale sale, String category) {
        GroupKey groupKey() {
            return new GroupKey(
                sale.product().tenantId(), category,
                sale.eventTime().truncatedTo(ChronoUnit.HOURS)
            );
        }
    }

    record Report(
        String sourceSnapshotId,
        String referenceSnapshotId,
        long inputCount,
        long uniqueValidCount,
        long replayCount,
        long rejectedCount,
        long includedCount,
        Map<GroupKey, Totals> groups
    ) {
        Report {
            groups = Map.copyOf(groups);
        }
    }

    static boolean valid(RawSale raw) {
        return raw != null
            && raw.eventId() != null
            && !raw.eventId().isBlank()
            && raw.tenantId() != null
            && !raw.tenantId().isBlank()
            && raw.sku() != null
            && !raw.sku().isBlank()
            && raw.eventTime() != null
            && raw.units() > 0
            && raw.unitPriceCents() >= 0;
    }

    static CanonicalSale normalize(RawSale raw) {
        if (!valid(raw)) {
            throw new IllegalArgumentException("Invalid sale");
        }
        ProductKey product = new ProductKey(
            raw.tenantId().strip(),
            raw.sku().strip().toUpperCase(Locale.ROOT)
        );
        return new CanonicalSale(
            raw.eventId(), product,
            Math.multiplyExact(
                raw.units(), raw.unitPriceCents()
            ),
            raw.eventTime(), raw.cancelled()
        );
    }

    static Prepared prepare(SourceBatch input) {
        Map<EventKey, CanonicalSale> unique =
            new LinkedHashMap<>();
        List<Rejected> rejected = new ArrayList<>();
        long replays = 0L;

        for (RawSale raw : input.rows()) {
            if (!valid(raw)) {
                rejected.add(new Rejected(
                    raw == null ? null : raw.eventId(),
                    "INVALID_RAW_SALE"
                ));
                continue;
            }
            // May throw ArithmeticException if amount exceeds long.
            CanonicalSale sale = normalize(raw);
            EventKey key = new EventKey(
                sale.product().tenantId(), sale.eventId()
            );
            CanonicalSale old = unique.putIfAbsent(key, sale);
            if (old != null) {
                if (!old.equals(sale)) {
                    throw new IllegalStateException(
                        "SAME_ID_DIFFERENT_PAYLOAD: " + key
                    );
                }
                replays = Math.addExact(replays, 1L);
            }
        }
        return new Prepared(
            input.sourceSnapshotId(),
            new ArrayList<>(unique.values()),
            rejected, replays
        );
    }

    static Enriched enrich(
            CanonicalSale sale, Catalog catalog) {
        String category =
            catalog.categories().get(sale.product());
        if (category == null) {
            throw new IllegalStateException(
                "MISSING_REFERENCE: " + sale.product()
            );
        }
        return new Enriched(sale, category);
    }

    // APPROACH A: Loop managing accumulator directly.
    static Report byLoop(Prepared prepared, Catalog catalog,
                         long inputCount) {
        Map<GroupKey, Totals> working = new HashMap<>();
        long included = 0L;

        for (CanonicalSale sale : prepared.uniqueSales()) {
            if (sale.cancelled()) {
                continue;
            }
            Enriched enriched = enrich(sale, catalog);
            working.merge(
                enriched.groupKey(),
                new Totals(1L, sale.amountCents()),
                Totals::plus
            );
            included = Math.addExact(included, 1L);
        }
        return new Report(
            prepared.sourceSnapshotId(),
            catalog.referenceSnapshotId(),
            inputCount,
            prepared.uniqueSales().size(),
            prepared.replayCount(),
            prepared.rejected().size(),
            included,
            working
        );
    }

    // APPROACH B: filter/map/toList then grouping collector.
    static Report byStream(Prepared prepared, Catalog catalog,
                           long inputCount) {
        List<Enriched> included = prepared.uniqueSales()
            .stream()
            .filter(sale -> !sale.cancelled())
            .map(sale -> enrich(sale, catalog))
            .toList();

        Map<GroupKey, Totals> grouped = included.stream()
            .collect(Collectors.toMap(
                Enriched::groupKey,
                e -> new Totals(1L, e.sale().amountCents()),
                Totals::plus
            ));

        return new Report(
            prepared.sourceSnapshotId(),
            catalog.referenceSnapshotId(),
            inputCount,
            prepared.uniqueSales().size(),
            prepared.replayCount(),
            prepared.rejected().size(),
            included.size(),
            grouped
        );
    }

    public static void main(String[] args) {
        Instant ten = Instant.parse(
            "2026-11-28T10:10:00Z"
        );
        Instant eleven = Instant.parse(
            "2026-11-28T11:10:00Z"
        );
        RawSale first = new RawSale(
            "e1", "T1", " sku-a ", 2L, 500L, ten, false
        );
        SourceBatch input = new SourceBatch(
            "snapshot-S1",
            List.of(
                first,
                new RawSale("e2", "T1", "SKU-B",
                            1L, 2500L,
                            ten.plusSeconds(600), false),
                new RawSale("e3", "T2", "SKU-A",
                            3L, 300L,
                            ten.plusSeconds(1200), false),
                new RawSale("e4", "T1", "SKU-A",
                            1L, 500L, eleven, false),
                new RawSale("e5", "T1", "SKU-B",
                            4L, 100L,
                            ten.plusSeconds(2400), false),
                first, // Retry with same eventId and payload.
                new RawSale("bad", "T1", "SKU-Z",
                            -1L, 100L, ten, false),
                new RawSale("e6", "T1", "SKU-A",
                            1L, 999L, ten, true)
            )
        );

        Catalog catalog = new Catalog(
            "catalog-R7",
            Map.of(
                new ProductKey("T1", "SKU-A"), "BOOK",
                new ProductKey("T1", "SKU-B"), "OFFICE",
                new ProductKey("T2", "SKU-A"), "DEVICE"
            )
        );

        Prepared prepared = prepare(input);
        Report loop = byLoop(
            prepared, catalog, input.rows().size()
        );
        Report stream = byStream(
            prepared, catalog, input.rows().size()
        );

        Instant hour10 =
            ten.truncatedTo(ChronoUnit.HOURS);
        Instant hour11 =
            eleven.truncatedTo(ChronoUnit.HOURS);

        if (!loop.equals(stream)
                || stream.inputCount() != 8L
                || stream.uniqueValidCount() != 6L
                || stream.replayCount() != 1L
                || stream.rejectedCount() != 1L
                || stream.includedCount() != 5L
                || stream.groups().size() != 4
                || !new Totals(1, 1000).equals(
                    stream.groups().get(
                        new GroupKey("T1", "BOOK", hour10)
                    ))
                || !new Totals(1, 500).equals(
                    stream.groups().get(
                        new GroupKey("T1", "BOOK", hour11)
                    ))
                || !new Totals(2, 2900).equals(
                    stream.groups().get(
                        new GroupKey("T1", "OFFICE", hour10)
                    ))
                || !new Totals(1, 900).equals(
                    stream.groups().get(
                        new GroupKey("T2", "DEVICE", hour10)
                    ))) {
            throw new AssertionError(
                "Loop and Stream disagree on data contract"
            );
        }

        long sum = 0L;
        long count = 0L;
        for (Totals group : stream.groups().values()) {
            sum = Math.addExact(sum, group.totalCents());
            count = Math.addExact(count, group.eventCount());
        }
        if (sum != 5300L || count != 5L) {
            throw new AssertionError(
                "Final group reconciliation failed"
            );
        }

        // Same snapshot/ref/version -> same computed values.
        if (!stream.equals(
                byStream(prepared, catalog, input.rows().size())
            )) {
            throw new AssertionError("Replay changed computation");
        }
        System.out.println(
            "PASS: loop == stream; 8 input, 5 included, 5300 cents"
        );
    }
}
```

### 13.2. Reconciling Output Against the Contract

| Metric | Expected Value | Meaning |
|---|---|---|
| Input deliveries | 8 | Number of raw rows in the snapshot |
| Rejected rows | 1 | `units=-1`; currently held only in RAM list |
| Replay deliveries | 1 | `e1` with identical key/payload |
| Unique valid events | 6 | Includes one `cancelled` event |
| Included events | 5 | Non-cancelled records only |
| Group count | 4 | Split by tenant, category, and hour |
| T1/BOOK 10h | 1 event, 1000 cents | Excludes cancelled e6 |
| T1/BOOK 11h | 1 event, 500 cents | Does not merge two hours |
| T1/OFFICE 10h | 2 events, 2900 cents | Two SKU-B records with distinct event IDs |
| T2/DEVICE 10h | 1 event, 900 cents | No cross-join with T1 |
| Total | 5 events, 5300 cents | Reconciled across four groups |

**What the program proves:** over the same immutable `CanonicalSale` set, same Catalog snapshot, same filters, and overflow-checked integer addition, **loop and Stream produce identical output values**. `Report` retains source/catalog provenance and a `Map.copyOf` of immutable `Totals`.

**What the program does not prove:** there is no DB/broker, commit marker, checkpoint, streaming watermark, cross-process recovery, outbox, or business event ID protection across batches. In-RAM `replayCount` only detects duplicates **within the current snapshot**. Identical outputs recomputed after a restart can still be written **twice** if the sink is not idempotent.

### 13.3. Comparing Both Implementations in Code

| Detail | `byLoop` | `byStream` |
|---|---|---|
| Fact traversal | Single `for` loop | `filter/map/toList` then `collect` |
| Intermediate collection | Does not allocate enriched list | Allocates `List<Enriched>` |
| Mutable state | Local `HashMap` and `included` counter | Collector owns internal mutable accumulator map |
| Exit/filtering | `continue` | `filter` |
| Enrichment | Direct `enrich` call | `map(sale -> enrich(...))` |
| Grouping & summing | `working.merge` | `Collectors.toMap` |
| Output | `Report` freezes map | `Report` freezes map |
| Testing | `Report.equals` against stream | `Report.equals` against loop |

For larger datasets, the Stream version can **avoid the intermediate enriched list** by writing `.filter(...).map(...).collect(Collectors.toMap(...))` directly, reducing peak memory. Keeping the intermediate list in the example makes it easy to inspect and illustrates **materialization cost**, not a rule that all Streams allocate multiple lists.

## 14. Avoiding Unnecessary Intermediate Collections

An advantage of the Stream API is that intermediate `filter/map` operations are **lazy and fused** when consumed by a terminal operation, so chains of transformations do not automatically allocate intermediate lists:

```java
Map<GroupKey, Totals> direct = prepared.uniqueSales()
    .stream()
    .filter(sale -> !sale.cancelled())
    .map(sale -> enrich(sale, catalog))
    .collect(Collectors.toMap(
        Enriched::groupKey,
        enriched -> new Totals(
            1L, enriched.sale().amountCents()
        ),
        Totals::plus
    ));
```

Here `map` allocates `Enriched` objects transiently as items flow, without holding a `List<Enriched>`. The collector still maintains a map sized proportionally to the group count.

### Operations That Must Buffer or Retain Data

| Operation | Typical State / Memory Needed | What to Check |
|---|---|---|
| Pure `filter`/`map` | Processes element by element without materializing a list | Does mapper allocate huge objects? |
| `limit(n)` | Short-circuits after n under suitable conditions | Placed properly before/after sort? |
| `sorted` | Must sort, typically buffering elements | O(n log n) cost and heap usage |
| `distinct` | Tracks previously seen values | Cardinality, equality semantics, and memory |
| `toList` | Materializes all output elements | Unsuitable for very large sources |
| `groupingBy` | State per group/key | Hot keys, key cardinality |
| `toMap` | Map entry per key | Collision policy and mutable values |
| `collect(toSet())` | Set of unique values | Accidentally collapsing valid multiplicity? |
| `parallel` | Adds tasks/buffers/combiners | Not lower memory by default |

**Never conclude a Stream uses negligible memory just because `map/filter` are lazy.** A terminal `toList` or `groupingBy` collector can retain nearly the entire dataset until completion.

### When Loops Have an Advantage

A single `for` loop can filter, join, and aggregate directly into a local `HashMap` without creating enriched lists. When fine-grained error branches and hot-path optimization matter, this structure is very clear. However, if the code accumulates remotely mutated variables or dozens of tangled branches, extract **pure helper functions** to preserve readability rather than turning "one-pass optimization" into an unverifiable monolith.

## 15. Primitive Streams, Boxing, and Numeric Data

`Stream<Long>` and `LongStream` differ by boxed `Long` wrappers vs. primitive `long`. For pure arithmetic, switching to `mapToLong` reduces boxing overhead:

```java
import java.util.List;

List<Long> amounts = List.of(100L, 200L, 300L);

long total = amounts.stream()
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact);
```

On a `List<Payment>`, numeric fields can be extracted without creating `List<Long>`:

```java
long totalFromRecords = payments.stream()
    .mapToLong(Payment::amountCents)
    .reduce(0L, Math::addExact);
```

This assumes `Payment` has `amountCents()`. A loop likewise avoids boxing by keeping a primitive `long total` updated with `Math.addExact`. Never assume Streams are automatically faster/lighter than loops solely due to `mapToLong`.

### Do Not Lose Semantics When Dropping to Primitives

Converting `Stream<Payment>` into a `LongStream` drops `tenantId`, `eventId`, and `sourcePosition` from subsequent stages. If deduplication, joining, grouping, or entity-versioned output is required, perform those steps before only a sequence of numbers remains, or carry key/value pairs in a dedicated record.

### Arrays and Indexing

For `int[]` or `long[]`, `for (int i=0;...)` gives direct index and element control. `Arrays.stream(int[])` or `IntStream.range(0,n)` fit numeric reductions or index sequences:

```java
import java.util.Arrays;
import java.util.stream.IntStream;

int[] values = {2, 4, 6, 8};
long loopTotal = 0L;
for (int value : values) {
    loopTotal = Math.addExact(loopTotal, value);
}
long streamTotal = Arrays.stream(values)
    .asLongStream().reduce(0L, Math::addExact);

int[] indexesWithValueAtLeast6 =
    IntStream.range(0, values.length)
        .filter(i -> values[i] >= 6)
        .toArray();

if (loopTotal != 20L || streamTotal != 20L
        || !Arrays.equals(
            indexesWithValueAtLeast6,
            new int[]{2,3}
        )) {
    throw new AssertionError("Wrong primitive results");
}
```

**Note:** `IntStream.range` iterates indexes, while `Arrays.stream` iterates values. Never use `rangeClosed(0,values.length)` because the upper bound goes out of array bounds. For `long` source offsets, use `long`/`LongStream` with an explicit snapshot/range contract.

## 16. Cost Analysis and Picking What to Measure

Algorithmically, loops and Streams usually share the same complexity:

- Traverse/transform each record once: O(n).
- `HashMap` lookup averages O(1) expected per record, depending on hashing, collisions, and load factor.
- Grouping by key: O(n) expected time, O(g) memory where g is group count.
- Full sort: O(n log n) comparisons and buffer memory per implementation.
- Set/map deduplication: O(u) memory where u is unique key count.
- N:M join: output grows with match count; no longer O(n) under large fan-out.

**Same asymptotic complexity does not imply same runtime speed.** Real cost varies by lambda/object allocation, JIT inlining, cache locality, GC, collector/combiner overhead, boxing, memory bandwidth, and lookup latency.

### Do Not Benchmark the Wrong Thing

A naive microbenchmark:

```java
long start = System.nanoTime();
long sum = values.stream().mapToLong(x -> x).sum();
long elapsed = System.nanoTime() - start;
```

is **insufficient to prove** whether Stream or loop is faster. A single timing measurement is distorted by JIT warmup, GC, CPU frequency scaling, dead-code elimination, and unrepresentative inputs. If the compiler sees an unused result, computations may be eliminated; if the loop ran millions of times in a hot JVM while the Stream ran once, the comparison is unfair.

### A More Reliable Benchmarking Process

1. Use the **same input snapshot** and **verifiable identical outputs** for both implementations.
2. Measure **normalize, join, aggregate** separately or end-to-end according to a clear goal.
3. Generate realistic distributions for key counts, rejection rates, fan-out, and string lengths.
4. Warm up sufficiently before measured iterations; never fold data loading into only one candidate.
5. For Java microbenchmarks, prefer a framework like **JMH** with proper blackholes/consumers to prevent measurement artifacts.
6. Measure across multiple runs: throughput, latency distribution, allocation rate, GC, and peak heap.
7. Also measure **cold/restart** times if tasks have tight startup SLAs, not steady state alone.
8. When I/O is involved, measure **committed output throughput**, not just an in-heap `sum`.
9. Hold JDK version, hardware, heap/GC flags, and concurrency constant.
10. Optimize only when the difference is significant and preserves correctness and maintainability.

Do not rewrite all Streams to loops over a few percent difference in a toy benchmark, nor assume Streams are "free" because JIT can inline lambdas. Performance must be judged on the **specific workload**.

### Sample Benchmark Matrix to Record

| Scenario | Condition | What to Verify Alongside Timings |
|---|---|---|
| 10,000 rows, 50 group keys | Few groups, moderate input | Equivalent output counts/sums |
| 500,000 rows, 450,000 keys | High cardinality | Peak heap/GC and group key accuracy |
| 200,000 rows, one hot key | Key skew | CPU, memory, long-tail latency, and overflow |
| 100,000 rows, N:M join fan-out 10 | Output larger than input | Allocations and cardinality |
| 50,000 rows, 30% rejected | Multi-branch validation | Rejected count and logging overhead |
| 100,000 rows, sorted Top-20 | Small k only | `sorted().limit` vs. bounded heap |

These are **test scenarios**, not pre-reported benchmark numbers; never fabricate speeds or cite them as proof one tool wins.

## 17. `parallelStream`: Use Only After Verifying Safe Parallel Computation

`collection.parallelStream()` or `stream.parallel()` executes certain stages **in parallel within a single JVM**; it provides no checkpoints, distributed ownership, broker offsets, or exactly-once guarantees.

```java
import java.util.List;

List<Long> numbers = List.of(100L, 200L, 300L, 400L);
long parallelTotal = numbers.parallelStream()
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact);

if (parallelTotal != 1000L) {
    throw new AssertionError("Wrong parallel result");
}
```

This integer addition is exact as long as total and partial sums stay within bounds. With extreme opposite-signed values, parallel `Math.addExact` reduction can overflow in a partial sum even when the final sum fits in `long`; use `BigInteger` when order-independent correctness is required.

### Never Mutate a Shared Map in `parallel().forEach`

```java
// DO NOT DO THIS: HashMap is unsynchronized -> races + data loss.
// Map<GroupKey, Totals> shared = new HashMap<>();
// rows.parallelStream().forEach(row -> shared.merge(...));
```

Stream collectors `groupingBy` or `toMap` manage accumulators/combiners cleanly for parallel streams. For concurrent key merging, `groupingByConcurrent` has its own contract and does not preserve encounter order by default; inspect collector characteristics, data skew, and semantics. Never "fix" a shared map by wrapping every event in a global `synchronized` block and expecting parallel speedups.

### External Side Effects Must Not Be Parallelized Blindly

If each lambda calls HTTP or a DB, `parallelStream` fails to enforce max concurrent remote operations, deadlines, idempotency, retry budgets, transaction ordering, or ambiguous outcomes. This is typically a **bounded asynchronous I/O** problem using semaphores/executors/queues and source backpressure, not swapping `stream()` for `parallelStream()`.

### Testing Parallel Must Account for Ordering

On ordered streams, collectors can preserve encounter order when required by contract; `forEach` in parallel does not preserve execution order. If a **canonical output order** is needed, sort by explicit keys/tie-breaks or use an order-preserving collector. Never depend on thread scheduling.

## 18. When Is a Loop Better Than an Overly Complex Collector?

Consider a stage needing to **count accepted items, count rejected items by reason, sum amounts per tenant, retain the first error, and build a list of source positions to retry**. You could nest multiple `teeing(groupingBy(...),partitioningBy(...))` collectors, but generic types, state containers, and mergers quickly become unreadable.

A clear loop:

```java
Map<String, Long> rejectedByCode = new HashMap<>();
Map<String, Long> acceptedCents = new HashMap<>();
List<Long> retryOffsets = new ArrayList<>();

for (Decision decision : decisions) {
    if (decision.isReject()) {
        rejectedByCode.merge(
            decision.errorCode(), 1L, Math::addExact
        );
        continue;
    }
    if (decision.isRetryable()) {
        retryOffsets.add(decision.sourceOffset());
        continue;
    }
    acceptedCents.merge(
        decision.tenantId(),
        decision.amountCents(),
        Math::addExact
    );
}
```

This snippet is **Java pseudocode assuming `Decision` is defined** with matching accessors. It clearly expresses **three mutually exclusive branches**; in a real implementation, persist rejected/retryable records durably if required and guard against disallowed `null` values in maps/objects.

### When a Stream Beats a Long Loop

If processing is simply:

```text
valid canonical orders
  -> filter cancelled=false
  -> map enrich
  -> collect totals by group
```

then a 3–4 step Stream pipeline is usually clearer than a loop managing temporary variables. If predicates/mappers are extracted as **named pure functions**, unit tests can verify each step independently. No custom collector is needed when `groupingBy` or `toMap` already expresses the business rule.

**The decision threshold is not operator count**, but the **complexity of state and inter-branch dependencies**. An unexplainable tree of collectors signals that you should switch to an explicit loop/accumulator or split the pipeline into smaller stages with clear contracts.

## 19. RAM Limits, Chunking, and When to Materialize

Even when data **fits in memory**, pipelines need **batch size and concurrency bounds**. A 200,000-element `List` with 1,000 groups differs vastly from a 200,000-element `List` with 200,000 groups; map entries, strings, lists, and object references can dominate heap.

### A Loop-Based Pipeline

```text
input List<CanonicalSale> (~n records)
    |
    | for sale in input
    v
local Map<GroupKey,Totals> (~g groups)
    |
    v
Map.copyOf + output snapshot
```

This keeps the input and the group map without allocating an intermediate enriched list. A direct `filter/map/collect` Stream follows a similar footprint:

```text
input List<CanonicalSale> (~n records)
    |
  lazy filter/map
    |
    v
collector Map<GroupKey,Totals> (~g groups)
    |
    v
Map.copyOf + output snapshot
```

However, inserting `.toList().stream()` between two steps retains an intermediate `List` of ~k elements during aggregation; doing so **when you need an explicit stage snapshot or test boundary** is reasonable, but not free.

### Splitting a Large Batch into Chunks

```text
Source immutable snapshot S1
  -> chunk [0,10_000) -> loop/Stream -> committed partial P0
  -> chunk [10_000,20_000) -> loop/Stream -> committed partial P1
  -> chunk [20_000,30_000) -> loop/Stream -> committed partial P2
  -> merge P0/P1/P2 each once -> result
```

Chunking bounds the working set and retry blast radius. Yet when **merging partial summaries**, track `(runId,chunkId,sourceSnapshot,transformVersion)` and detect replays. An already-committed partial may be re-emitted if a worker crashes after commit but before checkpointing.

### A Single Memory Number Is Not Enough

Enforce multiple quotas as needed:

- `maxBatchRows` and `maxBatchBytes`.
- `maxGroupKeys` or `maxMapBytes`.
- `maxJoinMatchesPerFact` to prevent runaway fan-out.
- `maxConcurrentChunks` / `maxInFlightSinkWrites`.
- `maxQueuedBytes` and `maxRetryAge`.
- Retention limits for staging/output snapshots and dedup markers.

When quotas are exceeded, apply **bounded backpressure, safe spilling/chunking/rejection** per contract. Never arbitrarily `clear` a pending join/window map just to free RAM if those events still carry business obligations.

## 20. Batch Processing: Computation Tools Are Not Commit Protocols

In batch processing, both loops and Streams typically operate over a finite source. What matters is a **fixed input snapshot** and outputs **published only after completion**.

```text
Read immutable input snapshot S1
    |
    v
Normalize/filter/join/aggregate
    |  (loop or Stream inside worker)
    v
Staging artifact + checksum/manifest
    |
    v
Sink commit/active pointer
    |
    v
Checkpoint/progress confirmed
```

Once `list.stream().collect(...)` finishes, the result lives only in RAM — it is not durably written to DB or disk yet. Conversely, a `for` loop writing row-by-row to a database inside the loop body can leave **partial side effects** on mid-run failure; using a loop does not automatically make that safer.

### Three Distinct Milestones

| Milestone | Meaning | Safe to Checkpoint Source Yet? |
|---|---|---|
| Computed in RAM | Result Map/List created in memory | No, if output still has persistence obligations |
| Artifact/output committed | Sink persisted and issued evidence per contract | Yes, depending on consistency design |
| Source progress committed | Offset/range durably recorded | Must reflect resolved output or required error branches |

A common recovery rule: **commit sink before checkpointing**, and ensure the sink handles replays idempotently if a crash occurs between the two steps. If output and progress live in the same DB, commit them **in one transaction** where design allows. Never attribute these durability guarantees to `for` or `Stream.collect`.

### Multi-File Output

If a batch writes 20 part files, finishing input stream processing does not mean all 20 parts are ready for consumers. Use staging + manifest/commit markers so readers only see a **complete snapshot**. If two runs write the same dataset, use versioned outputs and conditional publishing to prevent "last finisher overwrites" — independent of whether internal math used loops or Streams.

## 21. Incremental/CDC: Mutating Sources and Late Events

Incremental processing is not just "running a small List each time". A subsequent batch can contain:

- Brand-new unseen events.
- Replays of previously processed events.
- Entity updates with newer revisions.
- Late-arriving older revisions.
- DELETE/tombstone records.
- Events that **move a group** from BOOK to MEDIA.

```java
record EntityChange(
    String entityId, long revision,
    String category, long amountCents, boolean deleted
) {}
```

If `entityId=O9` receives revision 7 and later revision 6, both loop and Stream implementations must enforce **version guards** so state never regresses. If a DELETE at revision 7 occurred, a late UPSERT at revision 6 must not resurrect the entity. Calling `stream().map(...).toList()` on the current batch alone provides no prior batch state.

### Changing Groups Requires More Than Adding After-Images

Suppose `O9` changes from `BOOK,1000` to `MEDIA,1500`:

```text
before-image: BOOK  +1000
after-image : MEDIA +1500
transition:  BOOK  -1000; MEDIA +1500
             entity revision = new revision
```

Simply running `groupingBy(...,summingLong(...))` over after-images and adding to old totals **double-counts the old value**. If a loop subtracts BOOK and crashes before adding MEDIA, totals temporarily undercount. You need atomic state transitions or an idempotent effect ledger, snapshots, and checkpoints aligned with consistency boundaries.

### When to Choose a Loop in CDC?

For multi-step state transitions, inspect:

1. `oldRevision` and event ID.
2. Deleted/tombstone status.
3. Before-image or snapshot when retractions are needed.
4. New contribution.
5. Outbox/output intent and checkpoints.

A loop calling an `applyChange` function with an **explicit state owner** is usually easier to follow than a `map/peek/reduce` chain hiding side effects. Still, a Stream can **normalize an immutable micro-batch** prior to the state transition step. Combining both in the right places is completely valid.

## 22. Event Time and Streaming: Java Stream API Has No Watermarks

A batch of 1,000 events in RAM can be grouped by `Instant` with either loops or Streams. Yet a real streaming system must know **when a window triggers, finalizes, and revises for late events**.

```text
Window [10:00,10:05)
  e1 at 10:01 -> +1000
  e2 at 10:04 -> +2000
watermark 10:05 -> emit INITIAL v1 (2 events, 3000)
late e3 at 10:03 -> +500 (within allowed lateness)
watermark 10:06 -> emit UPDATE v2 (3 events, 3500)
watermark 10:07 -> emit FINAL v3 (3 events, 3500)
```

A single `collect` over available events computes only **state as of read time**. It does not maintain cross-invocation state, register timers, track watermarks, hold pending joins, or emit retractions. A continuously running loop **cannot** do those automatically either without a protocol.

### Published Result Snapshots Must Not Be Mutated

Output `v1=(2,3000)` must remain immutable after keyed state advances to `v2=(3,3500)`. Use an immutable record `WindowResult`:

```java
record WindowResult(
    long resultVersion, long count,
    long cents, boolean finalResult
) {}
```

Inside the operator, update owner-confined mutable state per event and emit a **new immutable result** on each trigger; the sink keys on `(tenant,group,windowStart,windowEnd,resultVersion)` or versioned UPSERT per contract. Never sum `3000+3500+3500` and report 10,000 window revenue: those are three **result revisions**, not three new contributing events.

### Late-Event Policy

With allowed lateness, retain necessary state until the event-time cutoff. Events past the cutoff go to a late side output, quarantine, or backfill/reconciliation. A loop `if (eventTime < now) continue` or Stream `filter(e -> e.time().isAfter(Instant.now()))` is **not** a proper watermark/late policy and can drop data arbitrarily based on run timing.

## 23. Distributed Processing: Local Loops/Streams Are Only One Piece

In distributed processing, workers typically handle **partitions or chunks**:

```text
Source snapshot S1
    |
  partition P0 -> Worker A (for/Stream) -> partial A
  partition P1 -> Worker B (for/Stream) -> partial B
  partition P2 -> Worker C (for/Stream) -> partial C
                                         |
                                         v
                              verify commit receipts
                                         |
                                         v
                              merge each partial once
                                         |
                                         v
                                   publish output
```

**Every worker does not need identical syntax.** Worker A can use `for`, Worker B can use Stream; given the same snapshot, transform, and merge contract, outputs must reconcile cleanly. Cluster-level guarantees required:

- Partition ownership/leases/fencing so stale workers cannot write after rebalance.
- Stable source snapshots, offset ranges, and transform/reference versions.
- Checkpoint/commit receipts identifying completed partials.
- Exactly-once *effects* or idempotent sinks within committed boundaries.
- Bounded in-flight jobs, queue bytes, and throttling when downstream slows.
- Recovery for ambiguous commit timeouts without blindly assuming rollback.

### When the Same Chunk Is Recomputed

```text
Worker A: chunk C1 -> partial(sum=500) -> sink COMMIT
                              |
                         lost ACK
                              |
Worker B: chunk C1 -> partial(sum=500) -> retry send
```

If the reducer sums both partials, the total is wrong even though **both A and B computed accurately** regardless of syntax. Enforce `(runId,chunkId,sourceSnapshot,transformVersion)` or stable business effect keys and verify same-key/same-payload during merges. On same-key different-payload, raise a conflict/reconciliation rather than blindly overwriting.

### Confirmed Chunk Order

If chunks `[0,100)` and `[200,300)` committed while `[100,200)` has not, do not advance the **contiguous confirmed frontier** past `100`. Generating chunk ranges with `LongStream.range` only means **chunk definitions were created**, not that chunks completed. Progress must rest on sink receipts or required error-branch persistence.

## 24. Quick Situation-Based Decision Matrix

| Specific Situation | Starting Choice | Why? | When to Pivot? |
|---|---|---|---|
| Normalize strings then filter valid codes | `stream().map().filter().toList()` | Pure transformation, clear intent | If multi-branch error reporting is needed |
| Find first invalid element | `for + break` or `findFirst` | Short-circuits without scanning everything | Collect fully if all errors are required |
| Sum a `long` column | `mapToLong().reduce(Math::addExact)` | Avoids list/wrapper allocations | When `BigInteger`/decimal is needed |
| Group count/sum by key | `Map.merge` or `toMap` | Compact single-map accumulator | When needing multiple metrics, `groupingBy/teeing` |
| N:1 join against lookup map | `for` or `stream().map(enrich)` | Identical lookup semantics | Complex fan-out or error routing |
| Dedup with payload conflict check | `LinkedHashMap`/`toMap` merge | Enforces same-key same-content | When state must persist across batches |
| Split accepted/rejected across many error codes | `for` with typed result | Branching/auditing easy to follow | `partitioningBy` for strictly two clean branches |
| Fully sorted report | `List.sort` or `stream().sorted()` | Shared comparator | Bounded heap if only small Top-K is needed |
| Top-10 out of 1M records | Bounded `PriorityQueue` | Avoids sorting entire dataset | If n is small, `sorted().limit` is cleaner |
| Update keyed state via CDC | `for` / single-owner state function | Revisions, tombstones, before/after | Stream for pure batch preprocessing |
| Micro-batches of 10,000 events each | Clear stages; loop or Stream | Bounded batch, easy equivalence tests | When memory/throughput misses targets |
| 1M async HTTP requests | **Do not use unbounded `parallelStream`** | Needs bounded concurrency/backpressure | Use queues/executors/async protocols |
| Distributed aggregation | Local loop/Stream + durable merge | Cluster semantics live outside Java Stream | Pick framework by state/checkpoint needs |
| Stream with windows/late events | Event-time runtime + keyed state | Watermarks, timers, retractions | Use Stream only for intra-stage math |

**Not a "universal performance truth" table.** These are starting choices emphasizing code clarity and contracts. When data cardinality/size changes, latency SLAs tighten, or JDK/runtime shifts, benchmark and re-verify.

### Three Questions for Quick Selection

1. **"Am I transforming data or orchestrating state?"** Pure transformations suit Streams; multi-step state machines suit explicit loops/functions.
2. **"Am I retaining unnecessary intermediates?"** If you only need one aggregated map, skip redundant `toList` calls in both approaches.
3. **"Can outputs replay or mix versions?"** If so, design snapshots/versions/commits first; never pick tools based on syntax aesthetics.

## 25. Test Matrix Comparing Two Implementations

Tests comparing `for` and Stream should run **against the same snapshot** and verify **data semantics**, not merely equal collection sizes. Specifically test cases where code looks equivalent yet diverges on ordering, collectors, nulls, or overflow.

| Test Case | Input / Fault Injection | Expected Result |
|---|---|---|
| Empty set | `List.of()` | Count=0, empty Map, no-data average handled properly |
| Single valid row | One event with amount=100 | One group, count=1, sum=100 |
| Two events with same amount | e1=100, e2=100 | Both counted; never dedup by amount |
| Same event replay | Repeated e1 with identical payload | Deduplicated to once per `EventKey` |
| Same ID, different payload | e1=100 and e1=200 | Conflict raised, never last-writer-wins |
| Duplicate across tenants | T1/e1 and T2/e1 | Two valid events under distinct namespaces |
| Raw null / missing ID | Malformed input schema | Rejected per policy; never silently dropped |
| Negative amount invalid | units=-1 when sales-only | Stored as reject (if negative disallowed by contract) |
| Valid refund | Negative adjustment under separate policy | Not rejected due to wrong schema |
| Amount overflow | units×unitPrice > `long` | `ArithmeticException`/validated reject, never wrap silently |
| Sum overflow | Multiple amounts exceeding `long` | Checked sum or `BigInteger` |
| Missing Catalog row | Missing N:1 reference | Fail/reject/pending per contract |
| Duplicate Catalog N:1 key | Two rows with same product key | Conflict detected instead of silent overwrite |
| N:M join | One fact matching two references | Fan-out at proper grain without doubling fact revenue |
| Same SKU across tenants | T1/SKU-A, T2/SKU-A | No cross-tenant joins |
| Case/whitespace SKU variance | `" sku-a "` and `"SKU-A"` | Match identically after canonicalization |
| Cancelled event | Cancelled transaction | Counted in accepted unique, excluded from KPI revenue |
| Boundary 10:59/11:00 | Two events in adjacent UTC hours | Two separate `GroupKey`s |
| Same amount, different hour | e1 and e2 equal money in different windows | Not merged across windows |
| Comparator tie | Equal amount, distinct event IDs | Deterministic output order |
| Group map iteration | `HashMap`/`Map.copyOf` | Never hash/checksum iteration order directly |
| `Stream.toList` mutability | Attempt `add/clear` | Unmodifiable; explicit snapshot |
| Nested mutable record | Record wrapping `byte[]`/mutable list | Defensive copy to prevent aliasing |
| Producer mutates input | After snapshot creation | Snapshot unchanged when source mutates |
| Single-use Stream | Two terminal calls on same stream variable | Never reuse; create fresh stream from source |
| Short-circuit | `findFirst` on first error | Do not assume all events were scanned |
| `parallelStream` shared state | `forEach(sharedMap::merge)` | Reject non-thread-safe design |
| Sequential vs. parallel exact sum | Multiple partitions without overflow | Identical value by associativity |
| Parallel double aggregate | Different combine orders | Explicit tolerance/precision policy |
| High cardinality | Nearly one group per record | Bounded heap/GC, no uncontrolled OOM |
| Large Top-K | Large n, small k | Bounded heap and sorted yield identical Top-K |
| Out-of-order chunks | Chunks 0,2 done; chunk 1 pending | Frontier does not skip the gap |
| Retry after sink commit | Crash before checkpoint | Idempotent replay does not multiply output |
| New backfill source | Catalog/reference version changed | Never merge incompatible results |
| Window late update | INITIAL v1 then UPDATE v2 | Sink retains active effective version |
| CDC stale revision | DELETE v7 before UPSERT v6 | Never resurrect deleted entity |
| Slow downstream | Queues/in-flight growing | Backpressure/concurrency limits engaged |

### Equivalence Testing Goes Beyond `Map.equals`

`Map.equals` ignores iteration order, making it handy for comparing **group values**. However, for published outputs:

- If output files require **sorted order**, verify serialization order separately.
- If aggregates use `double`, declare an explicit error tolerance or deterministic calculation; exact `equals` may fail.
- If results contain mutable lists, equality can change via aliasing after tests.
- If both implementations mistakenly drop rejected rows, `loop.equals(stream)` passes yet **both disagree with the source**.
- If both join on the wrong key, comparing them misses the bug; test against a **business oracle** and fixtures with overlapping tenant SKUs.

Therefore combine three kinds of evidence: **cross-checking both implementations**, **expected domain values**, and **source/snapshot invariants**.

### Additional Check for the Java 17 Example

In `main` of `LoopVsStreamPipelineDemo`, after computing `loop` and `stream`, verify:

```java
// Report is snapshotted; callers cannot mutate it directly.
try {
    stream.groups().clear();
    throw new AssertionError("Expected immutable output");
} catch (UnsupportedOperationException expected) {
    // PASS.
}

// Replays within the same snapshot are counted once.
if (stream.replayCount() != 1L
        || stream.includedCount() != 5L) {
    throw new AssertionError("Duplicate was counted");
}

// Reconcile against the same snapshot and Catalog version.
if (!byLoop(prepared, catalog, input.rows().size())
        .equals(byStream(
            prepared, catalog, input.rows().size()
        ))) {
    throw new AssertionError("Different deterministic results");
}
```

**Distinction:** these tests run **in RAM**; verifying durable recovery requires integration tests with DB/object store/broker, injecting lost ACKs and process restarts, and comparing outputs after replay across identical source/reference/transform versions. Never claim exactly-once from a single in-JVM `assertEquals`.

## 26. Reasoning Exercises Before Optimizing

### Scenario A — Quick Existence Check

You have a `List<Payment>` of 10,000 items and need to know **whether** any negative payment exists, without detailing every error yet. Either a `for` loop with `break` or `stream().anyMatch(...)` works cleanly. If you need the **eventId of the first error in source order**, use `findFirst` on an ordered source or a `for` loop returning position. If you need **every** error, do not short-circuit.

### Scenario B — Grouped Report

You have 100,000 `CanonicalSale` records and 100 `(tenant,category)` groups, and do not need enriched rows afterward. Either a `Map.merge` loop or `stream().filter().map().collect(toMap)` **without an intermediate `toList`** is suitable. Pick the easier one to maintain, then benchmark allocations if needed.

### Scenario C — Window with Late Correction

You receive a micro-batch of 500 late events for a window that already emitted v1. You can use a Stream to normalize/group **just this micro-batch**, but deltas must flow through keyed state, revisions, and allowed lateness. Never create a second `GroupTotal` and append it as a new window. Java syntax does not define update semantics.

### Scenario D — Top-20 Out of Millions of Results

If data still fits in RAM and only the top 20 records are needed, `stream().sorted(...).limit(20)` is readable but may sort everything; a bounded `PriorityQueue` inside a loop saves work. Both require a **deterministic tie-break comparator** so Top-20 remains stable across replays.

### Scenario E — Calling an API per Event

A sequential `for` loop is easy to throttle yet can be slow; `parallelStream().forEach(api::send)` looks fast yet loses control over in-flight count, retries, and timeouts. Use a **bounded asynchronous workflow** with idempotency keys, proper progress/ACK tracking, error classification, and backpressure. Loops and Streams are only parts of that architecture.

## 27. Checklist for Choosing Loops or Streams

1. **Are inputs frozen?** Are `sourceSnapshotId`, immutable `List`, or ownership defined before iteration?
2. **Does it truly fit memory?** Are input + indexes + groups + intermediate lists + concurrent batches within quota?
3. **What is the processing grain?** Event, row, group, chunk, or window; does grain ever shift unintentionally?
4. **Is identity clear?** How do event ID/tenant/source position differ from content equality and amount equality?
5. **Does null/rejected policy** record reasons and required error outputs before checkpointing?
6. **Are transform functions** pure, deterministic, and free of shared-state mutations?
7. **Are there many break/continue/retry branches?** Is a loop clearer than a nested tree of collectors?
8. **Can filter/map/collect chains** be written as short named functions instead of long lambdas?
9. **Are redundant `toList` intermediates removed?** If kept, is there a valid API/test/serialization reason?
10. **Are collectors/map merges** associative under the numeric representation and overflow-checked?
11. **What do empty sets mean?** Zero count, missing average, or absent group?
12. **Is output order specified?** Could map iteration or parallel order skew checksums?
13. **Do join keys** include tenant/version and uniqueness/fan-out policies?
14. **Does deduplication** verify same-key/same-payload rather than dropping valid payments via `distinct(amount)`?
15. **Does arithmetic** enforce currency/units and `Math.addExact/multiplyExact` or larger types?
16. **Are mutable source elements** defensively copied before crossing threads or stages?
17. **Is parallelism** genuinely needed and benchmarked, free of shared mutable accumulators or unbounded I/O?
18. **Are resource-backed Streams** closed via `try-with-resources` and never reused after terminal operations?
19. **Do batch chunks** have stable IDs, contiguous confirmed frontiers, and output receipts before checkpoints?
20. **Does CDC/streaming** have revision guards, late-event policies, watermarks, and immutable output versions?
21. **Do distributed workers** enforce ownership/fencing, source/reference snapshots, and retry idempotency?
22. **Do memory/backpressure controls** cap group keys, queue bytes, in-flight requests, and retry budgets?
23. **Do tests** compare loop vs. Stream on the same fixture and assert **expected values**, not `equals` alone?
24. **Do benchmarks** include warmup, allocation/GC/real throughput, and representative workloads?
25. **Maintainability:** can another engineer trace processing order, error branches, and completion criteria just by reading the code?

## 28. Conclusion

**Choosing loops or Streams for in-memory data** is a decision about **algorithmic clarity, data contracts, and execution cost**, not a Java style contest. `for` loops shine when controlling steps explicitly, updating a local accumulator, handling multi-branch errors, or tuning a measured hot path. `Stream` often shines for pure `filter/map` chains and `collect/groupingBy/toMap` aggregations; thanks to lazy intermediate operations, it avoids allocating collections per step, though terminals like `sorted/toList/groupingBy` still carry CPU and memory costs.

For the **DATA_PROCESSING** module, before picking syntax, define **source snapshot, event identity, null/reject policy, join keys/cardinality, group grain, numeric precision, ordering, and publication contract**. Write both implementations for one fixture, compare expected values alongside source/reference versions, and measure when optimization is truly needed. Both loops and Streams only handle **data and accumulators inside a single stage**; batch, incremental, streaming, and distributed pipelines still require **checkpoints, watermarks, bounded concurrency, idempotent sinks, owner fencing, and reconciliation** at appropriate boundaries.

**The best result is a pipeline where both author and verifier can explain every step data passes through, why results are accurate, and how it recovers on failure** — whether the core logic uses a `for` loop or the Java Stream API.
