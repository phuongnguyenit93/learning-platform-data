# Distinguishing Stateful vs Stateless Operations

> **Chapter:** Java Stream  
> **Module:** DATA_PROCESSING — Designing data processing pipelines across normalization, filtering, transformation, grouping, joins, and aggregation, combining Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while resolving state, time windows, load throttling, errors, and result verification.

A system receives millions of transactions, needs to normalize regions, select only `PAID` transactions, remove duplicates, sort by amount, and take the top three transactions. The pipeline looks completely natural:

```java
List<Event> top3 = events.stream()
    .map(this::normalize)
    .filter(this::isPaid)
    .distinct()
    .sorted(byAmountDescending)
    .limit(3)
    .toList();
```

Every call belongs to the Stream API, yet they **do not share the same characteristics**. `map` and `filter` typically process one element without needing to know about others. `distinct` must recognize elements seen previously; `sorted` must examine all elements in the sort scope before deciding order; `limit` must track how many elements have been selected in the required order. This difference affects *laziness*, parallel work splitting, latency, memory, and output semantics.

There is another equally dangerous confusion: `filter` is a **stateless** intermediate operation per API classification, yet a developer can sneak an external mutable `HashSet` or counter into the predicate. In that case, **the passed function is stateful**, even though the operation name is still `filter`; when running `parallelStream`, reusing lambdas, or replaying data, results easily become nondeterministic.

This lesson focuses on answering:

- What is a **stateless intermediate operation**, and which calls belong to this group?
- What must a **stateful intermediate operation** remember across elements, and why can it be costlier?
- How does a **stateful behavioral parameter** differ from an intentionally stateful intermediate operation?
- Is state inside `Collector`s, keyed/window state, and checkpointed durable state the same as internal state inside `distinct`/`sorted`?
- When can we parallelize, move to batch/distributed streaming, or optimize top-K while keeping results accurate?

**Core principle:** classify by **operation contract** and **cross-element dependency**, not by whether the code happens to declare a local variable. A stateful operation is neither inherently wrong nor always O(N) memory; likewise, a stateless operation does not automatically guarantee thread-safety if the lambda you supply has side effects.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Describe sources, intermediate operations, terminal operations, laziness, and the single-use property of Java Streams.
2. Distinguish `map`, `filter`, `flatMap`, `mapMulti`, and `peek` (stateless intermediate operations) from `distinct`, `sorted`, `limit`, `skip`, `takeWhile`, and `dropWhile` (stateful intermediate operations).
3. Explain that `sorted`/`distinct` may need to observe prior elements, whereas `limit`/`skip` may only track counts or prefix progress—*stateful does not automatically mean retaining all N elements*.
4. Distinguish *stateful operations* from *stateful lambdas*, especially predicates capturing a `HashSet`, counter, cache, or updating shared variables.
5. Explain encounter order, ordered/unordered streams, `findFirst`/`findAny`, and their effect on `limit`, `skip`, `takeWhile`, and `dropWhile` during parallel execution.
6. Analyze time/memory complexity, blocking boundaries, short-circuiting, and the efficiency of sorting before taking top-K.
7. Write a standalone Java 17 example using `record`, `BigDecimal`, `distinct`, `sorted`, `limit`, `takeWhile`/`dropWhile`, `groupingBy`, and output reconciliation.
8. Design deduplication by **business ID** properly, avoiding `filter(e -> sharedSet.add(e.id()))` as an unsafe shortcut.
9. Know when a `Collector` has properly managed state and when state must be checkpointed for streaming/distributed processing.
10. Test outputs, ordering, replay, parallel execution, cardinality, and backpressure with deliberate datasets.

## 2. What does a Stream pipeline actually do?

A Java Stream describes **a flow of operations over elements**, not a collection storing intermediate results at every stage.

A pipeline consists of:

```text
source
  → intermediate operation 1
  → intermediate operation 2
  → ...
  → terminal operation
```

Example:

```java
List<String> regions = List.of(" hcm ", "HN", "HCM", "DN");

List<String> result = regions.stream()
    .map(s -> s.strip().toUpperCase(Locale.ROOT))
    .filter(s -> !s.equals("DN"))
    .distinct()
    .toList();
```

Following the `List` encounter order, the result is `["HCM", "HN"]`. `map` normalizes each string; `filter` evaluates each string; `distinct` keeps one representative per equal value; `toList` is the terminal operation creating the result list.

Intermediate operations are **lazy**: specifying a pipeline does not process data on its own.

```java
Stream<String> pipeline = regions.stream()
    .map(String::strip)
    .filter(s -> !s.isBlank());

// No terminal operation here yet; the pipeline has not been
// asked to traverse elements to produce a result.
List<String> values = pipeline.toList();
```

A `Stream` is typically consumed **once**. Do not attempt to call `count()` and then `toList()` on the same stream:

```java
Stream<String> stream = regions.stream();
long n = stream.count();
// stream.toList(); // Error: the stream has already been consumed.
```

To execute two terminal operations, create two fresh pipelines from a re-readable source, or materialize the result once and use that collection as needed.

### A Stream is not a distributed event-streaming system

Java `Stream<T>` is an element-processing API inside one Java program. It does not automatically provide:

- Broker/source offsets, watermarks, and event-time windows.
- Durable checkpoints and end-to-end exactly-once semantics.
- Multi-machine scale-out, network shuffles, and owner fencing.
- Automatic backpressure across HTTP/brokers/sinks.
- State stores surviving process crashes.

A Java Stream can be used **inside** a batch worker or streaming operator, yet the state of intermediate operations is a different concept from state spanning micro-batches/windows in a distributed engine.

## 3. Three layers of "state" commonly conflated

| Layer | Example | Meaning |
| --- | --- | --- |
| **Intermediate operation state** | `distinct` remembers seen values; `sorted` holds elements to sort; `limit` tracks count taken | Part of the **operation contract** while consuming one stream |
| **State inside behavioral parameters** | Lambda `x -> seen.add(x.id())`; counter `i++`; mapper updating an external map | **Injected by the programmer** into predicate/mapper; can violate statelessness/non-interference |
| **Terminal reduction/collector state** | `groupingBy` uses a map accumulator, `collect` uses supplier/accumulator/combiner | State **managed by the reduction mechanism**; must obey the collector contract |
| **Application pipeline state** | Dedup IDs, keyed-window accumulators, offsets, checkpoints, retry ledgers | Business state spanning **multiple records, batches, or runs**, requiring ownership/durability |
| **External side effects** | Sending email, updating DB, writing audit, calling webhook | An external effect outside the stream; not state needed to compute `map`/`filter` |

A `filter` can carry **improper state** inside its lambda while still being classified as a *stateless intermediate operation* by the Stream API. Conversely, `distinct` is a *stateful intermediate operation* legitimately designed and managed by the JDK—using it does not violate functional rules.

**Ask the right question:** must the operation itself observe/accumulate information about other elements to determine output, or is user code arbitrarily reading/writing a shared variable?

## 4. What is a stateless intermediate operation?

A **stateless** intermediate operation processes each element independently of elements processed previously according to the operation's logic. With pure, stateless behavioral parameters, elements can be transformed/filtered independently.

### `map`: per-element transformation

```java
List<String> canonical = List.of(" hcm ", " hn ").stream()
    .map(s -> s.strip().toUpperCase(Locale.ROOT))
    .toList();
// ["HCM", "HN"]
```

An element's output depends only on that element's value and the normalization rule. If rules/predicates read immutable configuration, independent per-element processing remains sound. If a mapper updates a global counter or performs remote I/O, behavior is no longer pure and can be unstable across parallel runs or retries.

### `filter`: per-element predicate check

```java
List<Integer> even = List.of(1, 2, 3, 4, 5, 6)
    .stream()
    .filter(n -> n % 2 == 0)
    .toList();
// [2, 4, 6]
```

The predicate only takes `n` and checks `n % 2`. It does not need to remember how many even numbers were seen. Thus `filter` is stateless, even though a terminal operation may materialize a result list.

### `flatMap`: each element to 0..n elements

```java
List<List<String>> batches = List.of(
    List.of("a", "b"),
    List.of("c")
);

List<String> flat = batches.stream()
    .flatMap(List::stream)
    .toList();
// ["a", "b", "c"]
```

`flatMap` is a stateless intermediate operation in Stream API taxonomy: flattening one list needs no memory of prior lists. However, **cardinality changes**: N inputs can produce E outputs much larger than N. Thus a stateless operation is not automatically cheap in total work or output memory.

Similarly, `mapMulti` (Java 16+) can emit 0..n outputs via a consumer per input; it neither deduplicates automatically nor preserves 1:1 cardinality.

### `peek`: observation, not a place for critical side effects

```java
List<Integer> squared = List.of(1, 2, 3).stream()
    .map(n -> n * n)
    .peek(n -> debugLog(n)) // Illustrative only; debugLog is user-defined.
    .toList();
```

`peek` is a stateless intermediate operation per the API, yet the supplied action **is side-effecting**. The JDK can optimize pipelines; the action is not guaranteed to run for every element if execution is unnecessary or short-circuiting skips elements. Never use `peek` to record payments, mandatory audits, or counters used for reconciliation.

**Bottom line:** statelessness belongs to **the nature of the stream operation**, while side effects and external state inside lambdas remain the programmer's responsibility.

## 5. What is a stateful intermediate operation?

A **stateful** intermediate operation must depend on other elements or position within a prefix to produce outputs conforming to its contract.

| Operation | Core state/dependency | Remarks |
| --- | --- | --- |
| `distinct()` | Tracks `equals`-distinct values seen or coordinates partitions | Memory can scale with distinct value count |
| `sorted()`, `sorted(comparator)` | Knows the element set to establish order | Usually must read the entire finite source before emitting the first element |
| `limit(n)` | Tracks how many elements were selected, especially per encounter order | Stateful **and short-circuiting**; does not necessarily retain N elements |
| `skip(n)` | Tracks prefix elements skipped | Stateful; ordered parallel can incur coordination cost |
| `takeWhile(predicate)` | Identifies contiguous matching prefix | Stateful and short-circuiting on ordered streams |
| `dropWhile(predicate)` | Drops matching prefix then keeps the rest | Stateful; after prefix boundary, not equivalent to filter |
| `distinct/sorted` after `flatMap` | Evaluates **post-fanout elements** | State scales with flatMap output cardinality |

**Stateful does not mean O(N) memory.** `limit(3)` may only maintain a counter and stop early; `distinct()` over D unique values may require O(D) state; `sorted()` over a finite source typically needs O(N) memory/buffering in common implementations.

### Why use the word "stateful"?

Some operations cannot decide an element's output from that element alone:

- To know whether 42 is a second duplicate occurrence, `distinct` must know whether 42 was already seen.
- To know whether 100 belongs among the three smallest numbers, `sorted` must compare against other numbers.
- To know whether an element lies in the **first** 3 elements, `limit` must track encounter position.
- To know whether a record lies in the segment "from the start until a stopping condition," `takeWhile` must know the preceding prefix.

This is **API-managed state**. It differs from a mapper actively mutating global data on every invocation.

## 6. `distinct`: state that recognizes duplicates

```java
List<String> names = List.of(
    "HCM", "HN", "HCM", "DN", "HN"
);

List<String> unique = names.stream()
    .distinct()
    .toList();
// ["HCM", "HN", "DN"]
```

On a stream **with encounter order**, `distinct()` preserves the first element encountered among those deemed equal. On a stream **without encounter order**, there is no guarantee which "first copy" is retained.

### `equals`/`hashCode` decides duplicates

`distinct()` uses the element type's equality (`equals` for objects). For a Java `record`, `equals` compares all components. Two transactions sharing `eventId` yet differing in `amount` are **not equal**, so both pass through `distinct()`.

```java
record Payment(String eventId, BigDecimal amount) {}

Payment oldVersion =
    new Payment("e42", new BigDecimal("100.00"));
Payment newVersion =
    new Payment("e42", new BigDecimal("120.00"));

long n = Stream.of(oldVersion, newVersion)
    .distinct()
    .count();
// n = 2; same eventId does NOT make the two records equal.
```

If business logic requires uniqueness by `(tenantId,eventId,revision)` or picking the latest revision, build an explicit policy with `toMap`, a resolver, or a keyed state store. Whole-object `distinct` does not replace **business dedup**.

### Memory and unbounded sources

With N inputs and D distinct values, `distinct` on a finite sequential stream typically retains equality history of size O(D). If D grows over time, a pipeline using `distinct()` on a theoretically unbounded stream can grow state without bound.

For continuous event streams, you need **dedup windows/TTLs, event IDs, retention horizons, and checkpoints** per contract. Java Streams do not evict state by event time automatically.

### Distinct and distributed data

Local `distinct()` inside each worker is insufficient if the same logical event appears across two partitions. Global dedup must route all contributions sharing an identity to one authoritative resolver or use durable/idempotent state at matching scope. Never call local duplicate suppression end-to-end exactly-once.

## 7. `sorted`: a sorting boundary spanning the whole set

```java
List<Integer> sorted = List.of(7, 2, 9, 1, 5).stream()
    .sorted()
    .toList();
// [1, 2, 5, 7, 9]
```

To know the smallest element, the operator typically must read later elements; 1 might sit at the very end of the source. Hence `sorted` differs from `map` or `filter`, which can emit an output immediately per processed input.

For N elements, sorting generally takes O(N log N) time and may require O(N) memory/buffering (details depend on implementation, source, and primitive vs reference streams). `sorted` is not suitable to run alone on an unbounded source while expecting globally sorted output.

### Comparators must establish a valid, stable order

```java
Comparator<Payment> order =
    Comparator.comparing(Payment::amount)
        .reversed()
        .thenComparing(Payment::eventId);
```

A comparator should be consistent, transitive, and free of mutable state. If a comparator reads values changing between comparisons, sorting can produce wrong results or throw exceptions.

Use `thenComparing` for a deterministic tie-breaker when amounts are equal. That aids reproducible reporting, though only if the comparison keys carry genuine business meaning.

### Does `sorted` always use O(N) memory?

Do not make an absolute claim for every pipeline and implementation. The JDK optimizes certain sources/streams; however, by design, budget for the general case: an unordered stream must observe the full element set before determining sorted output. For very large N, consider external sorting, chunked sort-merge, or ordered indexes.

### `sorted().limit(3)` usually still reads the entire input

```java
List<Payment> biggest = payments.stream()
    .sorted(order)
    .limit(3)
    .toList();
```

Even though only three records are taken, `sorted` must check whether larger records sit at the end of the stream. **Downstream `limit` short-circuiting cannot arbitrarily skip elements required for ranking.** For large N when only top-T is needed, a bounded heap taking O(N log T) time and O(T) memory can fit better, provided tie/duplicate semantics are preserved.

## 8. `limit` and `skip`: stateful yet potentially lightweight

```java
List<Integer> first3 = List.of(10, 20, 30, 40, 50)
    .stream()
    .limit(3)
    .toList();
// [10, 20, 30]

List<Integer> after2 = List.of(10, 20, 30, 40, 50)
    .stream()
    .skip(2)
    .toList();
// [30, 40, 50]
```

Both are **stateful intermediate operations**. On an ordered stream, `limit(3)` retains the first three elements in encounter order; `skip(2)` drops the first two. A sequential implementation can use just a counter—no need to buffer all data.

### `limit` is short-circuiting, `skip` generally is not

On an ordered finite stream, `limit(3)` can stop requesting elements once three outputs are produced. `skip(2)` still traverses all remaining elements needed by the terminal operation. Behavior also depends on preceding stages.

Example:

```java
List<Integer> result = Stream.iterate(1, n -> n + 1)
    .filter(n -> n % 2 == 0)
    .limit(5)
    .toList();
// [2, 4, 6, 8, 10]
```

`Stream.iterate` is unbounded, yet `limit(5)` terminates the pipeline because the filter yields infinitely many matches. Putting `sorted()` before `limit` on an unbounded source cannot rely on that short-circuit to finish.

### Order of `limit` and `filter` matters

```java
List<Integer> numbers = List.of(1, 2, 3, 4, 5, 6);

List<Integer> a = numbers.stream()
    .filter(n -> n % 2 == 0)
    .limit(2)
    .toList();
// [2, 4]

List<Integer> b = numbers.stream()
    .limit(2)
    .filter(n -> n % 2 == 0)
    .toList();
// [2]
```

Pipeline A takes the **first two even** numbers; pipeline B takes the first two numbers and then keeps even ones. Never swap stages for speed without proving equivalence.

### Pagination via `skip` is not a durable offset

`stream.skip(1000).limit(100)` only selects positions in the **current traversal**. It is not a broker source offset, durable cursor, or stable pagination if data is inserted/deleted between pages. Large paginated APIs need deterministic ordering and usually keyset/cursor pagination rather than linear skipping.

## 9. `takeWhile` and `dropWhile` differ from `filter`

Given a sequence with encounter order:

```java
List<Integer> values = List.of(1, 2, 3, 1, 4);

List<Integer> selected = values.stream()
    .takeWhile(n -> n < 3)
    .toList();
// [1, 2]

List<Integer> remaining = values.stream()
    .dropWhile(n -> n < 3)
    .toList();
// [3, 1, 4]

List<Integer> filtered = values.stream()
    .filter(n -> n < 3)
    .toList();
// [1, 2, 1]
```

- `filter` keeps **every element** matching the predicate.
- `takeWhile` takes the **longest contiguous prefix** matching the predicate on an ordered stream; hitting 3 stops it, never coming back for the later 1.
- `dropWhile` drops the matching prefix; once 3 is hit, it keeps the trailing 1 even though 1 still satisfies the predicate.

Both *while* operations are stateful; `takeWhile` is also short-circuiting. `dropWhile` is not an alternate syntax for `filter(!predicate)`, because the predicate only detects the **prefix boundary**, without filtering later elements.

### Ordering requirements must be explicit

With an **unordered stream**, `takeWhile`/`dropWhile` have no clear encounter-order prefix like a `List`; the API permits differing subsets consistent with ignoring order. Never use them on unordered/parallel streams to express "all events before offset X" or "data up to watermark Y" unless ordering is properly established.

### Risk of bugs on unsorted data

`takeWhile(event -> event.eventTime().isBefore(cutoff))` is **not** a general time filter when inputs have out-of-order event times. It halts at the first non-matching event, dropping later-arriving events with older timestamps.

To select all events before cutoff, `filter` usually expresses the condition properly; to take an increasing event-time prefix, ensure the source **is sorted by that criterion** and handle late events/corrections per business rules.

## 10. Lazy evaluation and short-circuiting: never use logs as business evidence

Not every intermediate callback is invoked for every element. Example:

```java
List<Integer> out = List.of(1, 2, 3, 4, 5).stream()
    .map(n -> n * 10)
    .limit(2)
    .toList();
// [10, 20]; map does not need to run for all five elements.
```

The JDK may optimize pipelines so long as Stream API results remain valid. With short-circuiting, it skips extra elements; with certain terminals like `count()` on known-size sources, it may skip traversing stages that do not change cardinality.

```java
long count = List.of("a", "b", "c").stream()
    .peek(s -> System.out.println("visited " + s))
    .count();
// count = 3; do not rely on peek printing three lines.
```

**Never write audits, update DBs, send emails, or increment business counters inside `peek`** expecting every callback to execute. Also do not treat mapper/predicate call counts as "durably processed" event counts.

To verify committed record counts, build a dedicated stage/transaction/ledger with explicit evidence rather than debug side effects inside a Stream pipeline.

### `anyMatch`, `allMatch`, `noneMatch`, `findFirst`, and `findAny`

These are short-circuiting **terminal operations**, not intermediate operations in the stateless/stateful table above.

```java
boolean hasNegative = List.of(3, 1, -2, 5).stream()
    .anyMatch(n -> n < 0);
// true; no need to examine remaining elements after finding -2.
```

`findFirst` honors encounter order when the stream is ordered; `findAny` may return any matching element to favor parallelism. If business requires "latest record by revision," never use `findAny` and treat it as the latest.

## 11. Encounter order, sorted order, and completion order

**Encounter order** is the order elements arrive from an `ORDERED` source, such as a `List`. `HashSet` promises no equivalent stable encounter order.

**Sorted order** is imposed by `sorted` using a comparator; this may differ from initial encounter order.

**Completion order** is the order threads/tasks finish work in a parallel program; it is neither of the two orders above.

| Source or operation | What does order mean? |
| --- | --- |
| `list.stream()` | Encounter order matching list positions |
| `hashSet.stream()` | Do not assume a stable order |
| `stream.sorted(comparator)` | Imposes comparator order on output |
| `stream.unordered()` | Drops encounter-order requirement if present |
| `parallelStream().forEach(...)` | No guarantee actions run in encounter order |
| `parallelStream().forEachOrdered(...)` | Guarantees terminal actions follow encounter order if ordered, at possible parallel performance cost |
| `stream.findFirst()` | First element in encounter order when ordered |
| `stream.findAny()` | Any matching element, beneficial in parallel |
| `List.parallelStream().distinct().toList()` | Preserves encounter order on ordered stream, potentially with coordination cost |

### Why can `unordered()` help performance?

For operations sensitive to encounter order—`distinct`, `limit`, `skip`—preserving exact prefixes or first elements during parallel execution can require inter-task synchronization/buffering. If business **does not require order**, `unordered()` gives the runtime more freedom, sometimes improving speed.

However, `unordered()` alters the **result contract**. For example, `limit(5)` on an unordered stream may pick any five valid elements, no longer "the first five transactions in the source file." Use it only when elements are interchangeable or another ordering rule exists.

### Do not use arrival order as revision

In distributed processing, `revision=3` can arrive before `revision=2` due to retries or partition scheduling. Even though `forEachOrdered` preserves encounter order within a local stream, it does not confer "real-time latest revision" globally. Use an authoritative comparator/version policy, key owner, and source metadata.

## 12. Stateful operation is not the same as stateful lambda

A common anti-pattern written to "distinct by ID":

```java
Set<String> seen = new HashSet<>();

List<Event> uniqueById = events.stream()
    .filter(event -> seen.add(event.eventId()))
    .toList();
```

**Do not treat this as proper general Stream usage.** Outside `filter`, a mutable `Set` is being modified. The predicate:

- Produces results dependent on previously processed elements.
- Can fail or race under `parallelStream`.
- If `seen` is reused across runs, subsequent runs may filter everything out.
- Can be disrupted by pipeline/terminal optimizations, skipping, or evaluation strategies.
- Does not express a policy for **same ID with different payload/revision**.
- Lacks checkpoint/replay durability if `seen` only lives in RAM.

`AtomicInteger` or `ConcurrentHashMap.newKeySet()` can make operations thread-safe at the data-structure level, yet **does not automatically fix encounter-order semantics, source replay, or business dedup**. A concurrent set inside a predicate remains a stateful behavioral parameter violating the Stream API's stateless/non-interference guidelines.

### Clearer approach: materialize and use a Map with a conflict policy

```java
Map<String, Event> unique = new LinkedHashMap<>();

for (Event event : events) {
    Event previous = unique.putIfAbsent(
        event.eventId(), event);

    if (previous != null && !previous.equals(event)) {
        throw new IllegalStateException(
            "Conflicting event ID: " + event.eventId()
        );
    }
}
```

This is a contextual snippet. It has **explicit state, clear ownership**, and separates deduplication from `filter`. Use `LinkedHashMap` to preserve first-seen ID order in sequential traversal; for business revisions/corrections, replace the policy with a version-aware resolver rather than just `putIfAbsent`.

In production code, dedup by `(tenantId,eventId,revision)` or appropriate key, committing outputs only after reconciliation. Across multi-partition streams, route matching IDs to the same owner/resolver or durable state store rather than keeping a map in one worker.

### Is `distinct()` "unsafe" like `filter(seen.add)`?

No. `distinct()` is **a well-defined stateful operation in the Stream API**, where the runtime manages state and parallel semantics. The `filter(seen.add)` trick hides state inside a predicate expected to be stateless, breaking optimization and parallelism guarantees. Both "remember prior elements," yet they have completely different contracts.

## 13. Do not interfere with the source during traversal

A behavioral parameter must be **non-interfering**: it must not modify a non-concurrent data source while a stream traverses it.

```java
List<Integer> values = new ArrayList<>(List.of(1, 2, 3));

// ANTI-PATTERN: modifying the source itself inside the stream.
values.stream()
    .filter(n -> {
        values.add(99);
        return n % 2 == 1;
    })
    .toList();
```

This can throw `ConcurrentModificationException` or produce undefined results. Do not rely on that exception as a comprehensive detector: not all violations are caught.

A safer version:

```java
List<Integer> inputSnapshot = List.copyOf(values);

List<Integer> odds = inputSnapshot.stream()
    .filter(n -> n % 2 == 1)
    .toList();
// [1, 3]
```

`List.copyOf` snapshots **the references to elements** and blocks structural edits through that list. If elements are mutable objects, add defensive copies or ownership rules to prevent concurrent modification during processing.

### Predicates must return deterministic results

A filter like `event -> System.currentTimeMillis() % 2 == 0` depends on a changing clock, violating deterministic business contracts. If a cutoff time is required, compute an immutable `Instant cutoff` **before** the pipeline and pass it in. For event time, use `event.eventTime`, never processing time when windows must be repeatable.

## 14. Java 17 Example: comparing stateless and stateful in one pipeline

The standalone program below illustrates:

- `map/filter` per event and `limit` taking the first three PAID transactions in encounter order.
- `distinct()` removing one **entire-record identical** duplicate, which does not mean business-ID dedup.
- `sorted(...).limit(3)` taking top 3 by amount, differing from the first three in the source.
- `takeWhile`/`dropWhile` vs `filter` on a non-monotonic sequence.
- `Collectors.groupingBy(..., counting())` and `Map.merge` yielding matching counts/amounts.
- `parallelStream` on an **ordered List** still produces `distinct().toList()` in encounter order, even if internal state/synchronization differs.
- Input → distinct → filter invariants and per-currency totals without mixing VND and USD.

**Sample dataset:** 13 input rows including one identical duplicate `e04`; 12 unique records, one of which is `CANCELLED`. Thus 11 logical PAID records remain after `distinct`, grouped into four `(region,currency)` buckets.

Save as `StatefulVsStatelessStreamsDemo.java`, run on Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class StatefulVsStatelessStreamsDemo {
    record Event(
        String eventId,
        String region,
        String currency,
        BigDecimal amount,
        String status
    ) {
        Event {
            eventId = Objects.requireNonNull(
                eventId, "eventId").strip();
            region = Objects.requireNonNull(
                region, "region").strip()
                .toUpperCase(Locale.ROOT);
            currency = Objects.requireNonNull(
                currency, "currency").strip()
                .toUpperCase(Locale.ROOT);
            amount = Objects.requireNonNull(
                amount, "amount").setScale(
                    2, RoundingMode.UNNECESSARY);
            status = Objects.requireNonNull(
                status, "status").strip()
                .toUpperCase(Locale.ROOT);

            if (!eventId.matches("[a-z0-9-]{1,32}")
                    || !region.matches("[A-Z]{2,10}")
                    || !currency.matches("[A-Z]{3}")
                    || amount.signum() < 0
                    || !(status.equals("PAID")
                      || status.equals("CANCELLED"))) {
                throw new IllegalArgumentException(
                    "Invalid event");
            }
        }
    }

    record GroupKey(String region, String currency) {}

    record Summary(long count, BigDecimal total) {
        Summary {
            if (count <= 0) {
                throw new IllegalArgumentException(
                    "Nonempty summary requires count > 0");
            }
            Objects.requireNonNull(total, "total");
        }

        static Summary one(Event e) {
            return new Summary(1L, e.amount());
        }

        Summary merge(Summary other) {
            return new Summary(
                Math.addExact(count, other.count),
                total.add(other.total)
            );
        }
    }

    static Event event(
        String id, String region, String currency,
        String amount, String status
    ) {
        return new Event(
            id, region, currency,
            new BigDecimal(amount), status
        );
    }

    static GroupKey keyOf(Event event) {
        return new GroupKey(
            event.region(), event.currency()
        );
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Event e04 = event(
            "e04", "HN", "VND", "30.00", "PAID");

        List<Event> input = List.of(
            event("e01", " hcm ", "VND", "100.00", "PAID"),
            event("e02", "HCM", "VND", "50.00", "PAID"),
            event("e03", "HN", "VND", "20.00", "CANCELLED"),
            e04,
            event("e05", "HCM", "USD", "5.00", "PAID"),
            event("e06", "HN", "VND", "40.00", "PAID"),
            event("e07", "HCM", "VND", "25.00", "PAID"),
            event("e08", "DN", "VND", "70.00", "PAID"),
            event("e09", "HCM", "VND", "50.00", "PAID"),
            event("e10", "HN", "VND", "10.00", "PAID"),
            e04, // Exact duplicate of e04.
            event("e11", "HCM", "VND", "60.00", "PAID"),
            event("e12", "HCM", "VND", "90.00", "PAID")
        );

        // filter/map: stateless; limit: stateful,
        // short-circuiting by encounter order.
        List<String> firstThreePaid = input.stream()
            .filter(e -> e.status().equals("PAID"))
            .map(Event::eventId)
            .limit(3)
            .toList();

        check(firstThreePaid.equals(
                List.of("e01", "e02", "e04")),
            "Wrong first-three PAID events");

        // distinct: stateful; equality across entire record.
        List<Event> unique = input.stream()
            .distinct()
            .toList();

        List<Event> accepted = unique.stream()
            .filter(e -> e.status().equals("PAID"))
            .toList();

        check(input.size() == 13
                && unique.size() == 12
                && accepted.size() == 11,
            "Wrong distinct/filter accounting");

        // sorted: stateful, inspects full set before limit.
        Comparator<Event> byAmountDescending =
            Comparator.comparing(Event::amount)
                .reversed()
                .thenComparing(Event::eventId);

        List<String> topThreeByAmount = accepted.stream()
            .sorted(byAmountDescending)
            .limit(3)
            .map(Event::eventId)
            .toList();

        check(topThreeByAmount.equals(
                List.of("e01", "e12", "e08")),
            "Wrong top-three by amount");

        // distinct() is not business dedup by ID.
        Event conflictingSameId = event(
            "e04", "HN", "VND", "31.00", "PAID");
        long distinctSameId = Stream.of(
            e04, conflictingSameId
        ).distinct().count();

        check(distinctSameId == 2,
            "Different payloads must not be equal records");

        // takeWhile/dropWhile: prefix-based; differs from filter.
        List<Integer> values = List.of(1, 2, 3, 1, 4);

        List<Integer> taken = values.stream()
            .takeWhile(n -> n < 3)
            .toList();
        List<Integer> dropped = values.stream()
            .dropWhile(n -> n < 3)
            .toList();
        List<Integer> filtered = values.stream()
            .filter(n -> n < 3)
            .toList();

        check(taken.equals(List.of(1, 2))
                && dropped.equals(List.of(3, 1, 4))
                && filtered.equals(List.of(1, 2, 1)),
            "Wrong prefix/filter semantics");

        // Terminal aggregation via Map.merge.
        Map<GroupKey, Summary> accumulator =
            new HashMap<>();

        for (Event e : accepted) {
            accumulator.merge(
                keyOf(e), Summary.one(e),
                Summary::merge
            );
        }
        Map<GroupKey, Summary> groups =
            Map.copyOf(accumulator);

        // Second oracle: Stream collector counting().
        Map<GroupKey, Long> countsFromStream =
            accepted.stream()
                .collect(Collectors.groupingBy(
                    StatefulVsStatelessStreamsDemo::keyOf,
                    Collectors.counting()
                ));

        check(groups.size() == 4
                && groups.size() == countsFromStream.size(),
            "Wrong group count");

        for (var entry : groups.entrySet()) {
            check(Objects.equals(
                    countsFromStream.get(entry.getKey()),
                    entry.getValue().count()),
                "Map.merge and Stream counting disagree");
        }

        Summary hcmVnd = groups.get(
            new GroupKey("HCM", "VND"));
        check(hcmVnd != null
                && hcmVnd.count() == 6L
                && hcmVnd.total().compareTo(
                    new BigDecimal("375.00")) == 0,
            "Wrong HCM/VND group");

        long sumCounts = groups.values().stream()
            .mapToLong(Summary::count)
            .sum();
        check(sumCounts == accepted.size(),
            "Group contributions were lost or duplicated");

        Map<String, BigDecimal> totalsByCurrency =
            new HashMap<>();
        groups.forEach((key, summary) ->
            totalsByCurrency.merge(
                key.currency(), summary.total(),
                BigDecimal::add
            )
        );

        check(totalsByCurrency.get("VND").compareTo(
                    new BigDecimal("525.00")) == 0
                && totalsByCurrency.get("USD").compareTo(
                    new BigDecimal("5.00")) == 0,
            "Currency totals mismatch");

        // With an ordered List, parallel distinct still
        // preserves results in encounter order.
        List<Event> parallelOrderedUnique =
            input.parallelStream()
                .distinct()
                .toList();

        check(parallelOrderedUnique.equals(unique),
            "Ordered parallel distinct changed result");

        // flatMap: a stateless intermediate operation.
        List<String> flattened =
            List.of(
                List.of("a", "b"),
                List.of("c"))
            .stream()
            .flatMap(List::stream)
            .toList();

        check(flattened.equals(List.of("a", "b", "c")),
            "Wrong flatMap result");

        System.out.println(
            "Input rows=13, unique records=12, accepted PAID=11");
        System.out.println(
            "First 3 PAID=" + firstThreePaid);
        System.out.println(
            "Top 3 by amount=" + topThreeByAmount);
        System.out.println(
            "Groups=4, HCM/VND count=6 sum="
                + hcmVnd.total());
        System.out.println(
            "Currency VND=525.00 USD=5.00");
        System.out.println(
            "takeWhile=" + taken
                + " dropWhile=" + dropped
                + " filter=" + filtered);
        System.out.println(
            "Same ID but conflicting payload remains distinct: PASS");
        System.out.println(
            "Parallel ordered distinct result equality: PASS");
        System.out.println("Reconciliation: PASS");
    }
}
```

Expected output:

```text
Input rows=13, unique records=12, accepted PAID=11
First 3 PAID=[e01, e02, e04]
Top 3 by amount=[e01, e12, e08]
Groups=4, HCM/VND count=6 sum=375.00
Currency VND=525.00 USD=5.00
takeWhile=[1, 2] dropWhile=[3, 1, 4] filter=[1, 2, 1]
Same ID but conflicting payload remains distinct: PASS
Parallel ordered distinct result equality: PASS
Reconciliation: PASS
```

### 14.1. Why do the two groups of three transactions differ?

`firstThreePaid` takes **the first three PAID in the source list**, returning `e01,e02,e04`. `topThreeByAmount` must examine all deduplicated PAID events to sort descending by amount, returning `e01,e12,e08`. These are **two distinct business questions**—you cannot replace `sorted().limit(3)` with `limit(3).sorted()`.

### 14.2. Why is `distinct()` insufficient for event IDs?

The repeated `e04` has identical fields and is removed by `distinct()`. However, `e04` with amount 31.00 differs from `e04` with amount 30.00; `record.equals` sees them as two distinct elements. Resolving conflicts by ID/revision requires dedicated business logic rather than object equality.

### 14.3. Why compare `Map.merge` and `groupingBy(counting())`?

Both represent **counting accepted events per GroupKey**. Comparing them ensures no contribution was dropped in the summary loop. Both still rely on `accepted`; a bug in **upstream dedup/filtering** would affect both equally. Production tests also need an oracle from the source snapshot or an independent audit ledger.

### 14.4. Does the parallel result mean parallel is always faster?

No. The test only confirms that **ordered stream output** under `distinct` equals sequential output. It does not measure throughput, peak memory, or barrier costs. On small datasets, `parallelStream` is often slower due to task splitting and coordination.

### 14.5. Does the example retain state?

Yes, at multiple layers:

- `distinct()` holds internal intermediate-operation state.
- `sorted()` handles whole-set ordering.
- `limit(3)` tracks the prefix to keep.
- `Map<GroupKey,Summary>` is manually built terminal aggregation state.
- `List<Event> accepted` is materialization for verification and illustration.

**Do not label all of that memory "state of map/filter."** Each piece has its own semantics and lifecycle.

## 15. Swapping stage order: optimization or changing data semantics?

With pure behavioral parameters and compatible contracts, some operations can be reordered to shrink data volume, yet **never swap arbitrarily**.

| Before → after | Always equivalent when swapped? | Reason |
| --- | --- | --- |
| `map(normalize) → filter(isValid)` | No | `isValid` may expect normalized data |
| `filter(p) → filter(q)` | Usually same result set if p/q pure and side-effect-free; check short-circuit/exceptions and ordering | Side-effecting or throwing functions change execution behavior |
| `filter(even) → limit(2)` | **No** | First two evens differs from filtering first two items |
| `distinct → map(toRegion)` | Not always | Two different events can share a region |
| `map(toRegion) → distinct` | Not always | Deduplicates by region, not by event |
| `sorted → limit(3)` | **No** | Top-3 differs from first three records |
| `limit(3) → sorted` | **No** | Only sorts a three-record prefix |
| `filter(p) → sorted` | Usually same element set as `sorted → filter(p)` when p pure and comparator stable, though cost/side effects/output semantics must be checked | Filtering before sorting reduces N to sort |
| `map(immutableProjection) → distinct` | Depends on projection | Equality may change after projection |
| `skip(10) → limit(5)` | Not always when swapped | Selects different positions |
| `takeWhile(p)` vs `filter(p)` | **No** | Prefix vs all elements |
| `unordered() → limit(3)` | Can alter output | No longer guaranteed first three elements |

A practical rule: **move selective filters ahead of sorted/distinct if doing so preserves semantics and retains needed fields**. For example, sorting only PAID transactions instead of sorting all statuses first reduces buffered elements. Yet if the requirement is "take the three largest transactions and keep only PAID ones," you cannot turn it into "filter PAID then take top 3."

### Processing boundary diagram

```mermaid
flowchart TD
    S["Source N events"] --> M["map / filter: per-element, stateless"]
    M --> D["distinct: remembers encountered equality classes"]
    D --> R["sorted: global ordering state"]
    R --> L["limit: prefix count, short-circuit"]
    L --> T["terminal: toList / collect / reduce"]
```

This diagram highlights **where state is required and where barriers may occur**, not an assertion that the JDK executes each stage as a separate loop/materialization. Stream runtimes can fuse pipelines and optimize steps within contract bounds.

## 16. Algorithmic Cost: N, D, K, T, and data sizes

Let:

- `N`: input elements entering the stage under discussion.
- `N'`: elements remaining after filtering.
- `D`: distinct values by `equals` for `distinct`.
- `K`: group keys during collector execution.
- `T`: top-T or limit count to select.
- `L`: cost of hashing/equals/comparing/serializing a key or record.
- `P`: number of workers/tasks in parallel mode.
- `F`: average fan-out when `flatMap` generates multiple outputs.

| Operation | Typical time | Auxiliary memory / characteristics |
| --- | --- | --- |
| `map(f)` | `O(N×cost(f))` | Can run per-element without retaining N |
| `filter(p)` | `O(N×cost(p))` | Per-element; N'≤N |
| `flatMap(f)` | Depends on output count E≈NF | Does not retain N by itself, yet fan-out increases total work |
| `distinct()` | Expected near `O(N)` with good hashing; equality/hash cost matters | Around `O(D)` state; ordered parallel coordinates |
| `sorted()` | Typically `O(N log N)` on general data | May need `O(N)` buffer |
| `limit(T)` | Can stop early on ordered sequential if upstream permits | Small counter; ordered parallel requires coordination |
| `skip(T)` | Must skip prefix T before emitting rest | Doesn't necessarily retain N, yet source access can still cost |
| `takeWhile(p)` | Traverses to first failing element on ordered stream | Prefix state, short-circuiting |
| `dropWhile(p)` | Traverses all outputs after dropped prefix | Prefix tracking |
| `groupingBy(key, counting())` | Hash grouping expected `O(N)` | `O(K)` count map |
| `groupingBy(key)` | Hash grouping expected `O(N)` | `O(N+K)` because List references are retained |
| `sorted().limit(T)` | Usually still near `O(N log N)` sort cost | Implementation-dependent, often large buffer |
| Custom top-T heap | `O(N log T)` | `O(T)` state with right comparator |

Do not rely on Big-O alone to guarantee real latency. Lambdas calling DBs, large object allocations, heavy regexes, GC pauses, boxing/unboxing, and data skew can all dominate total cost.

**Crucial:** a stateless operation like `flatMap` can still emit half a billion elements or invoke heavy logic; a stateful operation like `limit(5)` can be tiny. Stateless/stateful labels help reason about **data dependencies and optimization potential**, not automatic fast/slow rankings.

## 17. Optimizing top-T: `sorted().limit(T)` or a heap?

If the question is "three customers with highest total revenue," **group/aggregate first**, then take top-T over K groups rather than sorting N raw events.

```text
N raw events
  → normalize/filter/dedup
  → groupBy customer → K summaries
  → top-T over K summaries
  → publish
```

When K is large and T is small, a bounded heap is an option:

```java
// Java-like pseudocode: comparator worstFirst matching
// business ranking order must be defined beforehand.
PriorityQueue<SummaryRow> heap =
    new PriorityQueue<>(worstFirst);

for (SummaryRow row : groupRows) {
    if (heap.size() < topT) {
        heap.add(row);
    } else if (bestFirst.compare(row, heap.peek()) < 0) {
        heap.remove();
        heap.add(row);
    }
}
```

This is an **illustrative snippet**, not immediately standalone compilable; `SummaryRow`, `worstFirst`, `bestFirst`, `groupRows`, and `topT` must be defined. Idea: the heap keeps the lowest-ranked of the T candidates at the root so better candidates replace it quickly; final output sorts the T elements with tie-breaking.

### Never take local top-T and merge blindly

Worker A: X=100, Z=99. Worker B: Y=100, Z=99. Each worker's local top-1 only has X and Y, yet globally Z=198 is top-1.

Thus you cannot take `localTop1` and assume it suffices for `globalTop1` when a key has contributions across multiple workers. You need **full per-key summary merges** or provably valid pruning/bounds.

### When only "the first three elements" are needed

Use `limit(3)`; do not pay unnecessary sorting costs. If input is unordered, however, "first" must be redefined. For reproducible results, use an explicit ordering key before taking a prefix.

## 18. Can a Collector legitimately hold state?

Yes. `collect`, `groupingBy`, and `reducing` are **terminal operations**. A collector can allocate temporary state via its supplier and merge partials via its combiner, and the Java Stream API defines rules governing that process.

```java
Map<String, Long> counts = events.stream()
    .filter(e -> e.status().equals("PAID"))
    .collect(Collectors.groupingBy(
        Event::region,
        Collectors.counting()
    ));
```

Here `filter` remains a **stateless intermediate operation**. The `Map<String,Long>` state belongs to the **terminal reduction** and does not turn `filter` into a stateful intermediate operation.

### `Collector.of` with dedicated accumulators

```java
record Total(long count, BigDecimal sum) {}

static final class Acc {
    long count;
    BigDecimal sum = BigDecimal.ZERO;

    void add(BigDecimal amount) {
        count = Math.addExact(count, 1L);
        sum = sum.add(amount);
    }

    Acc combine(Acc other) {
        count = Math.addExact(count, other.count);
        sum = sum.add(other.sum);
        return this;
    }

    Total finish() {
        return new Total(count, sum);
    }
}
```

This snippet needs `BigDecimal` imported and belongs inside a class. Each collector invocation must receive accumulators per lifecycle rules; never share one `static Acc` across tasks.

### What do parallel collectors guarantee?

A valid collector must ensure:

- The supplier returns a fresh accumulator.
- The accumulator mutates state belonging to that collector invocation.
- The combiner merges two states associatively with proper identity.
- The finisher builds the contracted result.
- Characteristics `CONCURRENT`/`UNORDERED`/`IDENTITY_FINISH` are declared only when genuinely satisfied.

A `HashMap` managed **separately per partial** and merged properly is completely different from a shared `HashMap` mutated concurrently by `parallelStream().forEach`.

### `Collectors.toMap` with duplicate keys

```java
Map<String, Event> byId = events.stream()
    .collect(Collectors.toMap(
        Event::eventId,
        java.util.function.Function.identity()
    ));
```

If duplicate keys appear, the two-argument `toMap` overload throws `IllegalStateException`. That may be desirable if event IDs must be unique. If data includes replays/versions, supply a merge function enforcing a **conflict policy** rather than blindly "taking the later arrival" when encounter order is unguaranteed. When a key legitimately maps to multiple records, use `groupingBy` or a multi-valued structure.

## 19. Parallelism: correctness, thread safety, and coordination

`parallelStream` lets the JDK split traversal/reduction into tasks within one JVM. It neither guarantees faster execution, multi-node distribution, nor automatic checkpoints.

### Anti-pattern: shared mutable counters or lists

```java
List<Integer> results = new ArrayList<>();

numbers.parallelStream()
    .filter(n -> n % 2 == 0)
    .forEach(results::add); // UNSAFE.
```

`ArrayList` is not safe for concurrent `add` calls. Switching to a synchronized list prevents structural corruption but adds contention, loses ordering guarantees, and side effects remain poor reduction design.

Simpler approach:

```java
List<Integer> results = numbers.parallelStream()
    .filter(n -> n % 2 == 0)
    .toList();
```

For ordered sources, `toList()` preserves encounter order. After `unordered()`, do not rely on a specific order. `toList()` returns a structurally unmodifiable list, though mutable element objects themselves could still be mutated.

### Stateful operations can reduce parallel gains

`distinct` on an ordered parallel stream may need a barrier to keep the first representative by encounter order. `sorted` requires coordinated sort/merge. `skip`/`limit`/`takeWhile`/`dropWhile` on ordered parallel streams can require extra work to preserve exact prefixes.

**Do not delete `sorted`, `distinct`, or blindly add `unordered()` just because parallel is slow:** first verify whether ordering/dedup is genuinely unnecessary, then revise the contract or algorithm.

### Local variables are state, not "stateful parameters"

`map(e -> { BigDecimal tax = ...; return ...; })` using a local variable scoped to a single call is completely normal. The problem is **mutable variables shared across elements/invocations**, making one element's output depend on the history of others. Distinguish state scope rather than banning all variables inside lambdas.

## 20. Batch Processing: ordering stages to bound state

A finite batch can use Java Streams for in-memory data:

```text
Read input chunk
 → parse / normalize       [stateless per-record]
 → validate / filter       [stateless per-record]
 → resolve event identity  [stateful business dedup]
 → enrich reference        [lookup dependency/version]
 → group / aggregate       [terminal state per key]
 → sort groups / top-T     [stateful selection]
 → validate / stage
 → publish / checkpoint
```

Everything does not have to sit in **one single Stream pipeline**. When record counts are large or state needs durability, splitting stages into explicit steps/iterators/chunks/collectors with clear ownership improves memory and fault control.

### When should you materialize?

Materialize results after filtering/normalization when:

- The same snapshot is needed across multiple verification passes or reports.
- A stage boundary needs durability/reconciliation.
- The input is small enough or appropriate spill/staging exists.

Avoid materializing a `List` after every intermediate operation just to print debug output. Laziness and fusion allow stateless operations to process sequentially without allocating N list objects at every stage.

### External sort instead of `sorted()` on massive N

When N exceeds RAM, sort individual chunks and merge sorted runs on disk. This is an **external sorting algorithm**, not an automatic capability of `stream.sorted()` on every JVM/source.

After creating grouped summaries, group count K may be vastly smaller than N. Sorting K groups instead of N events is usually good design when business only needs group rankings.

## 21. Streaming over Time: stateful Java Streams differ from keyed/window state

In an event-streaming system, state may take forms like:

```text
(tenantId, eventId, revision)      → dedup/decision
(region, currency, windowStart)   → count,sum,min,max
(sourceId,partitionId)            → checkpoint/cursor
(windowKey, outputVersion)        → published snapshot
```

This is **application state** whose lifetime outlives a single `list.stream()` call, requiring checkpoint recovery and late-event handling.

### Why not use unbounded `distinct()` for dedup?

Valid event IDs can be unique and grow forever. Running `distinct` over an entire Java stream may retain every ID ever seen, growing memory without bound. Streaming systems require explicit policies such as:

- Dedup within a time window or offset range.
- TTL aligned with replay horizon and source retention.
- Keyed state store with snapshot/recovery support.
- Conflict policy when the same ID has different payload/revision.
- Output idempotency preventing duplicate commits on source replay.

You cannot evict IDs after 10 minutes while promising to suppress duplicates from a source that can replay after a day, unless another safeguard exists.

### Watermarks and `takeWhile` are not equivalent

`takeWhile(e -> e.eventTime() < cutoff)` depends on **encounter order**, and does not manage watermarks. In distributed streaming, an event with event time 10:03 can arrive after 10:06 due to network/partition delays. `takeWhile` stops at 10:06 and misses the late 10:03 event. An event-time engine requires watermarks, allowed lateness, key/window state, and explicit result-correction policies.

### Emitted windows are not necessarily immutable

A window might fire on-time with total 100 and then receive a late correction bringing it to 120. If the sink uses snapshots, upsert the new version replacing the old snapshot rather than summing 100+120. If using deltas, identify the contribution ID and apply +20 exactly once. This is business/sink state, not plain Java `sorted()` state.

## 22. Distributed Processing: where stateful ops live determines semantics

In distributed processing, operations like `map` can run independently per partition. However, a **global** `distinct` or `sorted` requires coordination across workers.

| Operation | Is local per-worker execution enough for global? | Conditions |
| --- | --- | --- |
| `map(normalize)` | Usually yes | Pure function, identical rule version |
| `filter(isPaid)` | Usually yes | Independent predicate, identical policy |
| `flatMap(expand)` | Possible | Valid fan-out, identity/ordering per contract |
| `distinct()` | Not always | Same value/ID can appear across workers |
| `sorted()` | Not always | Local sorting does not establish global order |
| `limit(T)` | Not always | Local first-T per worker is not global first-T |
| `skip(T)` | Not always | Depends on global prefix |
| `takeWhile/dropWhile` | Not always | Needs global encounter order/prefix |
| `groupBy(key,sum)` | Can pre-aggregate locally then merge | Associative merge, sufficient state, duplicate protection |
| Top-T after group | Local top-T not always enough | Must prove pruning bounds or merge full group state |

### Shuffle enables accurate per-key aggregation

You can `keyBy`/shuffle so records sharing a business key reach the same owner, or run local combiners by key followed by a global merge. Yet associative/commutative summary addition **does not mean idempotent**: if a worker retries the same partial, merging it twice globally will double-count.

Distinguish `logicalContributionId` from `attemptId`, adding checkpoints, outbox/sink markers, and owner/fencing where required. The Java Stream API alone manages none of those.

### Global ordering can be expensive

To sort all N records across P workers, you must define comparators, partition boundaries, and merge orders. If only top-T by a metric is required, a distributed top-K scheme with provable upper bounds can shrink data, yet never treat `parallelStream().sorted().limit(T)` per machine as equivalent to global sort/limit.

## 23. Result Reconciliation: stateful stages must not drop contributions

For a finite snapshot:

\[
N_{\text{raw}}
=N_{\text{duplicate}}
+N_{\text{rejected}}
+N_{\text{accepted}}
+N_{\text{other resolved/pending}},
\]

when categories are defined as **mutually exclusive** under a clear contract. In the Java example in Section 14:

\[
13=1_{\text{duplicate identical}}+
1_{\text{cancelled}}+
11_{\text{accepted PAID}}.
\]

After grouping by `(region,currency)`, the four groups hold:

\[
\sum_{g\in\text{groups}}\mathrm{count}(g)=11.
\]

Summing amounts **per currency**:

\[
\sum_{\text{groups VND}}\mathrm{amountTotal}=525.00,
\]

\[
\sum_{\text{groups USD}}\mathrm{amountTotal}=5.00.
\]

Never add 525 VND + 5 USD into "530 unitless money." When converting currencies, do so only with consistent rate/time/rounding rules.

### With `flatMap` or sliding windows

One input can yield multiple contributions. Then `Σ groupCount` must be checked against **post-fanout contributions**, not raw input count. An event falling into three sliding windows legitimately contributes three times *by definition*, not as an erroneous duplicate.

### With whole-object `distinct()`

If the same event ID arrives with different amounts, `distinct()` removes neither because the records are unequal. Counting results **after `distinct()`** without reconciling ID/revision can hide double-counted revenue. Always distinguish `record equality` from `logical event identity`.

### With parallel terminal collectors

A valid collector must yield the same semantic result for identical inputs and contracts; however, if `double` is used, addition order can alter trailing bits due to floating-point rounding. For currency, use decimal/fixed-point arithmetic and round only at defined business boundaries.

## 24. Errors, Side Effects, and Processing Progress

A Java Stream pipeline does not automatically record durable `processed/committed/published` states.

```text
Input fetched
 → map/filter/distinct/sorted in JVM
 → terminal result computed
 → sink staged
 → sink committed
 → source checkpoint/ack
 → output published/visible
```

Failures can occur at each step:

| Situation | What NOT to infer | Appropriate action |
| --- | --- | --- |
| `map` throws on bad data | All inputs are invalid | Per-record data validation/quarantine |
| Predicate throws `NullPointerException` | It's always just a data error | Check contract and root cause (bug vs data) |
| `distinct` uses too much RAM | Just add `parallel()` and it vanishes | Design bounded dedup / state TTL / indexing |
| `sorted` OOMs | Bad input, just drop records | External sort / top-T / chunking if contract allows |
| `peek` logged | Event was committed | Separate commit ledger/sink |
| `forEach` calls HTTP and times out | Remote definitely didn't receive it | Handle commit-unknown / idempotency / outbox |
| `collect` produces RAM result | Durable output exists | Stage / transaction / manifest |
| Sink committed, checkpoint unacked | Replay can be ignored | Idempotent retries when source replays |
| Worker rebalanced | Old attempt can no longer write safely | Owner fencing and output versions |
| Late-arriving data | Event time is wrong | Window lateness/correction policy |

**Never send emails or perform mandatory DB writes inside `map/filter/peek`** expecting pipeline retries to be safe. For side-effecting post-processing, use outboxes/durable intents with dedicated workers; for primary data, use transactions/sink protocols with confirmation.

## 25. Test Suite by State and Ordering

| Test | Data/condition | Expected result |
| --- | --- | --- |
| Empty source | `List.of()` | Pure ops produce valid empty results |
| Single element | `filter/map` | Does not create duplicates |
| `map` on padded string | `" hcm "` | Canonical key per rule |
| `filter` with differing prefix | 1,2,3,4,5 | Filter selects all matches |
| `limit` before/after filter | 1..6 | Outputs can differ |
| `skip` before/after filter | 1..6 | Verify exact positions |
| `takeWhile` vs filter | 1,2,3,1,4 | Prefix [1,2] vs [1,2,1] |
| `dropWhile` | 1,2,3,1,4 | [3,1,4] |
| `distinct` on identical records | repeated e04 | Removes one duplicate per equals |
| Same event ID diff amount | e04 v1/v2 | `distinct` keeps both; resolver must handle |
| `distinct` on unordered | Multiple equal values | Do not rely on encounter-order first |
| `sorted` comparator tie | Equal amounts | Deterministic tie-breaker |
| `sorted().limit` vs `limit().sorted` | Largest value at end | Top-T differs from prefix sort |
| `flatMap` multiple outputs | One event spawns three tags | Count contributions post-fanout |
| Intermediate-only Stream | No terminal | Do not rely on callback side effects |
| `peek().count()` | Known-size source | Do not assume peek runs every time |
| Stream reuse | Two terminals on same stream | Enforce single-use |
| Ordered `parallelStream` | Ordered list + distinct | Result preserves encounter order |
| `parallel forEach` into ArrayList | Large N | Test catches broken design/race |
| Stateful lambda shared HashSet | Parallel + replay | Test exposes non-interference/ordering bugs |
| Valid stateful collector | Per-task accumulator | Exact count/sum |
| `groupingBy` retaining List | Large N / small K | Identify O(N) memory retention |
| Downstream `counting` | Large N / small K | O(K) state and accurate counts |
| Cardinality D≈N | Every record distinct | High `distinct` state |
| Sorting large N | Double N | Monitor CPU/heap/GC |
| `limit` on infinite iterate | Filter has enough matches | Pipeline terminates |
| `sorted` on infinite iterate | Unbounded source | Never design job waiting for full sort |
| Unordered + limit | Encounter order dropped | Do not require exact first-N |
| Out-of-order event time | 10:06 then 10:03 | `takeWhile` does not represent window |
| Differing currencies | VND/USD in same region | Never sum together |
| Cross-partition duplicate | Same eventId on different workers | Local distinct is insufficient |
| Partial retry | Same source range sent twice | Does not double global sum |
| Checkpoint mismatch | Old state / new offset | Detects lost contributions |
| Window late correction | Old/new snapshot | Upsert/delta never sums two snapshots |
| Quota exceeded | Many unique IDs | Clear backpressure/spill/failure |
| Crash after sink commit | Source ack unwritten | Idempotent replay, no double-counting |

### Core invariants

1. **No non-interference violations:** behavioral parameters do not mutate traversing sources or unprotected shared state.
2. **Stateless stages are reproducible:** identical event and rule version give identical output regardless of thread history or clock.
3. **Stateful stages follow exact semantics:** `distinct` by equality, `sorted` by comparator, `limit`/`skip` by chosen encounter order.
4. **Reconcile logical contributions:** after dedup/filtering, contribution counts are fully accounted for.
5. **Preserve currency units:** count/sum by currency/rule/window.
6. **Replays do not multiply effects:** identical logical event/range/version never re-adds to sink.
7. **Progress tracks durable commits:** never ACK sources based on `map/filter/peek` callbacks or RAM `collect`.
8. **Bounded resources:** N, D, K, active windows, and flush/backpressure all stay within budget.

## 26. Benchmarking Performance and Observing Real Behavior

Never benchmark by timing `map` setup while skipping the terminal operation. Because pipelines are lazy:

```java
long started = System.nanoTime();
Stream<Event> pipeline = events.stream()
    .filter(this::isPaid)
    .map(this::normalize);
long elapsed = System.nanoTime() - started;
```

does not measure element transformation work; it mostly measures pipeline construction. To measure **actual processing**, include the terminal operation and verify the result. The functions above are illustrative application APIs.

### Three key workload profiles

1. **Large N, small D:** 1 million events with many repeats—`distinct` shrinks output substantially yet still reads inputs; state scales near D.
2. **Large N, D≈N:** mostly unique events—`distinct` retains huge state and reduces output little.
3. **Large N, needing top-T with tiny T:** compare `sorted().limit(T)` against a bounded heap on identical snapshots and comparators/tie-breakers.

For `parallelStream`, benchmark both sequential and parallel; vary N, element size, lambda cost, core count, GC, and duplicate rate. **Never compare timings without comparing outputs**, since dropping order or changing semantics can make a broken algorithm look "fast."

### Suggested metrics

| Metric | Role |
| --- | --- |
| `input_records_total` | Logical inputs per scope/snapshot |
| `filter_rejected_total` | Records excluded per policy |
| `distinct_input_total` and `distinct_output_total` | Reduction ratio by equality |
| `duplicate_conflict_total` | Same business ID with differing payload/revision |
| `distinct_state_bytes` (if measurable) | Cost of uniqueness tracking |
| `sort_input_count`, `sort_duration_seconds` | Cost of full sort |
| `top_t_selected_count` | Ranked items retained |
| `group_key_count` | Terminal summary cardinality |
| `stream_processing_duration_seconds` | Measured only with terminal execution |
| `allocation_rate`, `gc_pause_seconds` | Object/heap pressure |
| `parallel_task_count`, `coordination_time` | Parallel overhead when instrumented |
| `checkpoint_lag`, `replay_attempts_total` | Comparing processing vs durability |
| `window_state_bytes`, `watermark_lag` | Application state / event-time progress |
| `sink_committed_unique_total` | Durably written business effects |
| `reconciliation_amount_gap_by_currency` | Detects monetary discrepancies |

Avoid using `eventId` as a time-series label, or cardinality will explode. Keep per-event traces in audit/trace logs with bounded retention and access control.

## 27. Misconceptions to Avoid

| False claim | Accurate understanding |
| --- | --- |
| "All intermediate operations are stateless." | `distinct`, `sorted`, `limit`, `skip`, `takeWhile`, `dropWhile` are stateful |
| "Stateful always means storing O(N) elements." | `limit`/`skip` can use counters; `distinct` scales with D, `sorted` is usually large |
| "`map` has a local variable so it's stateful." | Per-call local variables do not make `map` stateful |
| "`filter(seen.add)` equals `distinct`." | Stateful predicates break statelessness/non-interference, especially under parallel/replay |
| "`AtomicInteger` makes any stateful lambda safe." | Atomicity does not guarantee encounter order or determinism |
| "`distinct()` deduplicates by event ID." | It uses object equality, unaware of business identity |
| "`sorted().limit(3)` stops reading after three items." | Sort must inspect later elements to find top 3 |
| "`filter` and `takeWhile` are the same." | Filter takes all matches; takeWhile takes a prefix |
| "`takeWhile` on event time replaces watermarks." | No; out-of-order/late data needs state and policies |
| "`parallelStream` is always faster." | Stateful coordination and overhead can make it slower |
| "`unordered()` only optimizes without changing results." | It can change which elements `limit`/`findAny` select |
| "`peek` is guaranteed to run for every record." | Never depend on `peek` side effects for business logic |
| "Stateful collectors are wrong." | Collector-managed reduction state is valid when adhering to contract |
| "`groupingBy` keeps only counts by default." | By default it builds `Map<K,List<T>>`, retaining elements |
| "`Stream<T>` is itself an event streaming engine." | Lacks automatic checkpoints/watermarks/distributed shuffles |
| "Count after `distinct` equals unique business events." | True only if equality matches verified business identity |
| "Local distinct per partition is enough." | Duplicates can span partitions |
| "Having RAM output means published." | Requires sink commit/manifest/version and safe source progress |

## 28. Practice Exercises

A DATA_PROCESSING system receives 50 million payment events/day across 16 partitions. Each event contains:

```text
tenantId, eventId, revision, status, region, currency,
amount, eventTime, sourcePartition, sourceOffset
```

Data includes replay duplicates, same-event-ID corrections with newer revisions, late events, hot keys, and customer references changing by version. Compute transaction counts/revenue per `(tenantId,region,currency,5-minute-window)`, output top 10 groups, and preserve results across retries.

Tasks:

1. Label **stateless/stateful intermediate operations** in `normalize → filter → distinct → sorted → limit`, explaining state retained at each step.
2. Contrast stateless `map` with a mapper incrementing a global variable; analyze why parallel/replay runs can diverge.
3. Write Java 17 using `map/filter/flatMap` on fan-out data, measuring contribution counts after each stage.
4. Compare `filter(p)`, `takeWhile(p)`, and `dropWhile(p)` on a sequence containing a failing element followed by matching ones.
5. Demonstrate by example that `filter(even).limit(3)` differs from `limit(3).filter(even)`.
6. Construct two records with the same `eventId` and different amounts; apply `distinct()` and explain why a `revision`-aware resolver is needed.
7. Implement dedup by `(tenant,eventId,revision)` with `Map.putIfAbsent` and a conflict policy; avoid `filter(seen.add)` shortcuts.
8. Write both `sorted(comparator).limit(10)` and a bounded top-10 heap; compare result sets, tie-breaking, and CPU/heap on the same snapshot.
9. Compare `parallelStream().distinct().toList()` vs sequential on an ordered source; verify identical output and measure overhead.
10. Explain why `unordered().limit(10)` cannot replace `limit(10)` when needing "the first ten records of the file."
11. Build a `(sum,count)` collector to compute average accurately; never average two workers' local averages.
12. Compare `groupingBy(key,counting())` vs `groupingBy(key)`, measuring retained records for large N and small K.
13. Design an event-time window for out-of-order streams without using `takeWhile(eventTime<cutoff)` as a watermark.
14. Design dedup state TTL aligned with source replay horizon and allowed lateness.
15. Partition input across four workers, aggregate locally then merge globally; trigger a case where local `distinct` fails due to cross-worker duplicates.
16. Design checkpoints/source offsets, sink idempotency, and partial identities so worker retries do not inflate totals.
17. Inject a failure where sink commit succeeds but acknowledgment is lost; verify replay preserves exact business results.
18. Measure workloads with large N/small D, D≈N, and hot keys, recording `distinct` state, sort memory, p95/p99, GC, and backpressure.
19. Design reconciliation metrics across raw/filter/dedup/contribution/group counts and per-currency totals.
20. Write a short *decision record*: when to use a pure Java Stream pipeline, when to split stages for state/durability, and when to use external sort, keyed state backends, or distributed engines.

**Completion criteria:** a reviewer can state precisely **which operations require state and why, whether lambdas violate statelessness/non-interference, how ordering/short-circuiting changes outcomes, how memory/state is bounded, and whether replays/checkpoints preserve exact revenue**.

## Key Takeaways

**In Java Streams, `map`, `filter`, and `flatMap` are stateless intermediate operations; `distinct`, `sorted`, `limit`, `skip`, `takeWhile`, and `dropWhile` are stateful intermediate operations.** Stateful does not mean retaining the entire dataset: `limit` tracks prefixes, `distinct` remembers distinct values, and `sorted` usually observes the whole set. Laziness and short-circuiting govern which elements actually get processed; encounter order and `unordered` govern prefix selection and element-finding semantics.

**Distinguish stateful operations from lambdas holding external state.** Never write a `filter` backed by a shared `HashSet` and assume it equals `distinct` or works safely on `parallelStream`. When business-ID/revision dedup is needed, design keys, resolvers, ownership, and checkpoints intentionally. State in `Collectors.groupingBy` vs keyed/window state occupy different architectural layers with distinct merge/durability rules.

In DATA_PROCESSING, a trustworthy pipeline does more than pass `Stream.toList()`: it reconciles contributions per key and currency, honors event time, prevents local/global duplicates, bounds memory, and publishes outputs via sink/transaction/manifest contracts. **Only optimize stage order or enable parallelism once proven that business outputs remain accurate and state can recover safely.**
