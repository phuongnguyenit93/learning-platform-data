# The Role of collect in Gathering Results

## 1. Where Does Collect Stand in a Data Processing Pipeline?

In the **DATA_PROCESSING** module, a pipeline may read records from Java Collections, files, queries, or event sources, and then normalize, filter, transform, deduplicate, sort, join, group, and aggregate them. With the Java 17 Stream API, many preceding operations are **intermediate operations** (such as `filter`, `map`, `flatMap`, `sorted`), whereas `collect` is a **terminal operation**: it triggers consumption of the Stream and gathers the elements flowing through the pipeline into an appropriate result.

~~~text
Source: List<Payment>
      |
      v
filter(valid)           intermediate, lazy
      |
      v
map(normalize)          intermediate, lazy
      |
      v
filter(accepted)        intermediate, lazy
      |
      v
collect(collector)      terminal: consumes the source and accumulates
      |
      +--> List<Payment>
      +--> Set<EventId>
      +--> Map<CustomerId, List<Payment>>
      +--> Map<GroupKey, Summary>
      +--> String or another aggregated object
~~~

**Key idea:** `collect` does not solely mean "converting a Stream into a List." It is a **mechanism for gathering data according to a collection contract**: creating an accumulation container, feeding elements into that container, combining accumulated partials when needed, and optionally finalizing the result before returning it.

### 1.1. Learning Objectives

After this lesson, learners will be able to:

1. Explain `collect` as a terminal operation and how it affects Stream execution.
2. Distinguish between **gathering into a data structure** and **business aggregation**.
3. Differentiate `collect`, `reduce`, `forEach`, `toList`, `count`, and `toArray`.
4. Understand the two overloads of `Stream.collect` and the four components `supplier`, `accumulator`, `combiner`, and `finisher` in `Collector`.
5. Choose among `Collectors.toList`, `toSet`, `toCollection`, `toMap`, `groupingBy`, `partitioningBy`, `mapping`, `filtering`, and downstream collectors.
6. Set appropriate policies for duplicate keys, null values, ordering, mutability, and `BigDecimal`.
7. Write Java 17 code to compute sum/count by key, deduplicate with conflict detection, and reconcile results.
8. Explain the `CONCURRENT`, `UNORDERED`, and `IDENTITY_FINISH` characteristics and the risks of custom Collectors on parallel streams.
9. Evaluate heap limits, cardinality, spill/state, checkpoints, and replay in batch/streaming/distributed processing.
10. Design tests to detect double counting, lost records, non-associative merges, or collectors that cause side effects.

### 1.2. Classic Example: From Numbers to a List and a Sum

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> numbers = List.of(1, 2, 3, 4);

List<Integer> evens = numbers.stream()
    .filter(n -> n % 2 == 0)
    .collect(Collectors.toList());

int total = numbers.stream()
    .collect(Collectors.summingInt(Integer::intValue));

System.out.println(evens); // [2, 4]
System.out.println(total); // 10
~~~

From the same source, you can obtain a **List** or an **aggregated number** depending on the collector. `collect` returns the result and terminates the Stream; after a terminal operation, the same Stream must not be reused to collect again.

### 1.3. The Right Questions Before Choosing a Collector

- Do you need to keep **every occurrence** or only **unique** elements?
- Do you need **lookup by key** or to keep **multiple records per key**?
- Do you need to return **full rows** or only **count/sum/average/min/max**?
- Must the result have a **deterministic order** or not?
- For duplicate keys, must it **throw**, keep the old/new entry, or merge according to a rule?
- Can it run in parallel, and is the merge operation **associative** and **order-independent**?
- Is the input bounded? How large can the result grow in the heap?
- If a worker crashes/replays, could re-collecting or re-publishing the result lead to duplicate side effects?

## 2. Why Is collect a Terminal Operation?

A Stream pipeline conceptually has two phases: **building the description** and **consuming**.

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<String> pipeline = List.of("  A ", "B", "  ").stream()
    .map(String::trim)
    .filter(s -> !s.isEmpty());

// Up to this point, no element has necessarily passed through map/filter yet.

List<String> result = pipeline.toList();
// The terminal operation triggers source traversal.

System.out.println(result); // [A, B]
~~~

In the example above, `toList()` is also a terminal operation. Replacing it with `collect(Collectors.toList())` still triggers the pipeline, though the result contract and mutability are not entirely identical.

### 2.1. A Stream Is Not a Collection

A `Collection` holds or represents a set of elements that can be traversed repeatedly per contract; a `Stream` describes a sequence of computations over a source, **typically consumed only once**. Once a terminal operation is called, the Stream is considered consumed, even though the original `List` source remains intact.

~~~java
var stream = List.of(1, 2, 3).stream();
long count = stream.count(); // 3
// Do not call stream.collect(...) again on the same Stream.
~~~

To compute two independent results, open **two new Streams from a re-traversable source**, or use a composite collector (such as `teeing`) to gather multiple metrics in a single pass.

### 2.2. Collect Does Not Automatically Mutate the Source

~~~java
var source = new java.util.ArrayList<>(
    List.of("A", "B", "A"));

var unique = source.stream().collect(
    Collectors.toSet());

System.out.println(source.size()); // 3
System.out.println(unique.size()); // 2
~~~

`collect` does not automatically remove duplicates from `source`. It creates a new result, unless a custom collector has side effects or returns/writes into a shared container (which should generally be avoided).

### 2.3. Some Collectors Retain Data, While Others Retain Only State

`toList` and `groupingBy(key)` typically retain **individual elements** or references. `counting`, `summingLong`, and custom summary collectors can retain only **summary state**.

This is a critical distinction in data processing: gathering all rows into RAM might succeed on 50 records and fail on 50 million records. `collect` does not automatically guarantee a bounded result.

## 3. Three Concepts That Should Not Be Conflated: Stream, collect, Collector

| Concept | Role | Example |
| --- | --- | --- |
| `Stream<T>` | Represents a sequence of elements and an operation pipeline | `payments.stream().filter(...)` |
| `Stream.collect(...)` | Terminal operation that consumes the Stream to gather a result | `collect(Collectors.toMap(...))` |
| `Collector<T,A,R>` | Contract for creating/accumulating/combining/finishing results | `Collector.of(...)` |
| `Collectors` | Utility class providing many built-in collectors | `groupingBy`, `toList`, `joining` |
| Accumulation state `A` | Intermediate container used during collection | `ArrayList<T>`, counter, map, summary |
| Result `R` | Final result received by the caller | `List<T>`, `Map<K,V>`, `Summary` |

A Collector has the generic type:

~~~java
Collector<T, A, R>
~~~

Where:

- `T`: the type of input elements.
- `A`: the intermediate container type, usually **mutable** and an implementation detail.
- `R`: the final result type, which may differ from `A` after the finisher step.

For example, a collector from `Payment` into `Map<GroupKey, MutableStats>` that ultimately returns `Map<GroupKey, ImmutableSummary>` has different `A` and `R`, preventing callers from retaining permission to mutate the internal accumulation state.

### 3.1. Collect Is Not Equivalent to an "End-of-Pipeline Callback"

An engine may invoke a collector's `accumulator` and `combiner` multiple times depending on its data-splitting strategy, especially with parallel streams. Therefore, you must not rely on callback order or invocation counts, nor treat the accumulator as a valid place to send emails or charge payment APIs.

### 3.2. A Collector Is Not a Database or a Transaction

A `HashMap` created by a Collector in RAM does not automatically persist across crashes, maintain a source checkpoint, or commit to a sink. Even when `collect` finishes inside the JVM, external effects and output durability belong to a **different protocol**.

## 4. The Two Overloads of Stream.collect in Java 17

### 4.1. Overload Accepting a Collector

~~~java
<R, A> R collect(
    java.util.stream.Collector<? super T, A, R> collector)
~~~

This is a **type-explanatory signature**, not a separate method you need to declare. A common call:

~~~java
var byCustomer = payments.stream().collect(
    java.util.stream.Collectors.groupingBy(
        Payment::customerId));
~~~

`payments` and `Payment` are assumed application models. Using built-in collectors is usually simpler and less risky than writing custom implementations.

### 4.2. Three-Argument Overload

~~~java
<R> R collect(
    java.util.function.Supplier<R> supplier,
    java.util.function.BiConsumer<R, ? super T> accumulator,
    java.util.function.BiConsumer<R, R> combiner)
~~~

Example creating an `ArrayList`:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> values = List.of(1, 2, 3).stream()
    .collect(
        ArrayList::new,
        List::add,
        List::addAll);

System.out.println(values); // [1, 2, 3]
~~~

This overload returns the container `R` directly, with no separate finisher step. If you need to convert a mutable accumulator into an immutable result, use `Collector.of(supplier,accumulator,combiner,finisher)` or `collectingAndThen`.

### 4.3. The Combiner Must Be Meaningful When the Stream Is Split

In a sequential stream, the engine can often accumulate into a single container. However, code should not rely on the combiner **never being called** under all circumstances. Under parallel execution, partial results must be merged properly:

~~~text
source: [1, 2, 3, 4]

partial A: [1, 2]
partial B: [3, 4]

combiner: A.addAll(B) -> [1, 2, 3, 4]
~~~

If the combiner simply does `return left` or keeps only the summary of the last partition, parallel collect will **lose data** even if sequential tests appear to pass.

## 5. The Four Parts of a Collector

A `Collector<T,A,R>` describes:

| Component | Conceptual Type | Responsibility | Consequence When Wrong |
| --- | --- | --- | --- |
| **Supplier** | `() -> A` | Create a *new*, independent container | Shared state mixes data/causes races |
| **Accumulator** | `(A,T) -> void` | Add one element into the state | Dropped rows, double counting, or side effects |
| **Combiner** | `(A,A) -> A` | Merge two partial containers | Wrong results in parallel or split sources |
| **Finisher** | `A -> R` | Produce final result after accumulation | Leaked mutable internals, wrong division, lost metadata |

In addition, there is `characteristics()` to describe properties that assist the engine in optimizing collector execution.

### 5.1. Visual Model

~~~mermaid
flowchart TD
  A["Source Stream<T>"] --> B["Split / traversal"]
  B --> C["supplier -> A1"]
  B --> D["supplier -> A2"]
  C --> E["accumulator(A1, item)"]
  D --> F["accumulator(A2, item)"]
  E --> G["combiner(A1,A2)"]
  F --> G
  G --> H["finisher(A)"]
  H --> I["Result R"]
~~~

The diagram illustrates the case with partials; it does not represent a fixed execution order for every engine/collector. A sequential Stream may not split; a concurrent collector may use a different accumulation strategy.

### 5.2. Supplier Must Not Return a Shared Mutable Singleton

~~~java
// WRONG if every call shares the same List:
List<Integer> shared = new java.util.ArrayList<>();
var wrong = java.util.stream.Collector.of(
    () -> shared,
    List<Integer>::add,
    (a, b) -> { a.addAll(b); return a; });
~~~

This snippet is a warning example and must not be used. The supplier must create an independent container whenever needed. Use `ArrayList::new` instead of `() -> shared`. With parallel collect, a shared mutable singleton causes races and may even be merged with itself, producing duplicate data or dangerous loops.

### 5.3. Accumulator Processes an Element Once *Within a Traversal*

An `accumulator` may add an element, update a sum/count, or build a map by key. It does not determine system-wide business deduplication when the source emits an event multiple times; the `accumulator` sees **every occurrence** provided by the stream unless an upstream pipeline filters it or the collector has an explicit dedup policy.

### 5.4. Combiner Must Preserve All Meaningful Data

For `sum`, the combiner adds the two totals. For `Map<Key,Summary>`, the combiner must merge summaries by key; it must not merely call `putAll` when keys overlap across two partials, because `putAll` overwrites one side's summary.

### 5.5. Finisher Can Make the Result Immutable

A collector can accumulate into a mutable list and then call `List.copyOf` to return an unmodifiable list. A finisher can also turn `(sum,count)` into an `Average` or an audit object with metadata. Note that `List.copyOf` is a snapshot of references and does not automatically deep-copy mutable elements.

## 6. Mathematical Contracts Required for Correct Collection

A Collector must satisfy **identity** and **associativity** requirements per the Java contract so that sequential and parallel traversals do not alter the meaningful result.

### 6.1. Identity

When taking an empty accumulator and combining it with a populated accumulator, the result must be equivalent to the populated accumulator:

\[
combine(a, empty) \equiv a.
\]

The `\equiv` sign here denotes observable equivalence after finishing, not necessarily identical object identity.

### 6.2. Associativity

Splitting the same input into parts and merging them according to different trees must yield equivalent results:

\[
combine(combine(a,b),c)
\equiv combine(a,combine(b,c)).
\]

Integer `long` addition (without overflow) is mathematically associative. Subtraction or division is not associative in general, so neither should be used to merge partials if parallel results are expected to match sequential ones.

### 6.3. When Order Matters

If a collector does not carry `UNORDERED` and the source has an encounter order, the result must conform to the Collector's ordering contract. For a list accumulated properly with `add`/`addAll`, element order must follow encounter order in an ordered collection per Stream semantics.

If a collector mistakenly declares `UNORDERED` while business logic requires the "first record," the result may depend on scheduling. Operations like set membership or sum/count by key are order-independent; "first seen" and "latest by arrival" are not.

### 6.4. Floating Point Is Not Strictly Associative

~~~text
(1e16 + -1e16) + 1.0 = 1.0
1e16 + (-1e16 + 1.0) = 0.0 (in typical double arithmetic)
~~~

For floating-point numbers, different merge trees can produce differences due to rounding. In financial processing, use `BigDecimal` with explicit scale/rounding rules or integer minor units when the value range permits. Do not mistake non-bit-identical parallel results solely for a concurrency bug; sometimes it is an arithmetic property.

## 7. Comparing collect with reduce, forEach, toList, and count

| Operation | Result | When to Use | Difference from collect |
| --- | --- | --- | --- |
| `collect(Collector)` | R per Collector | Gathering List/Map, grouping, summary | Mutable reduction/finisher per Collector |
| `collect(supplier,accumulator,combiner)` | Container R | Gathering with a mutable container | No separate finisher |
| `reduce(identity,accumulator)` | Single value T | Immutable/associative folding | Should not mutate shared state |
| `reduce(identity,accumulator,combiner)` | U | Combining/mapping with reduction | Strict associative contract |
| `forEach(consumer)` | void | Managed side effects, logging | Does not create aggregated output or transaction |
| `toList()` | Unmodifiable List | Collecting all elements into a List | No need to invoke Collectors, Java 16+ |
| `count()` | long | Counting occurrences | Specialized terminal operation |
| `toArray()` | Array | When an array is required | Materializes without collector policy |
| `findFirst()` | Optional | Need only the first valid element | Short-circuits, does not gather everything |

### 7.1. Why Should You Not Mutate an Accumulator Inside reduce?

~~~java
// DO NOT use a mutable List in reduce like this.
List<Integer> wrong = values.parallelStream()
    .reduce(
        new java.util.ArrayList<Integer>(),
        (list, n) -> { list.add(n); return list; },
        (left, right) -> {
            left.addAll(right);
            return left;
        });
~~~

This is an **anti-pattern**, especially with parallel streams: the mutable identity object is shared, and side effects violate reduction rules and can cause races/double counts. To gather a `List`, use `collect(ArrayList::new, List::add, List::addAll)` or `Collectors.toList()`.

### 7.2. When Is reduce Appropriate?

~~~java
int sum = List.of(1, 2, 3, 4).stream()
    .reduce(0, Integer::sum);
// 10
~~~

For money, you can use `map(Payment::amount).reduce(BigDecimal.ZERO,BigDecimal::add)` if you only need a single total. For multiple fields, grouping, or mutable state, a Collector is usually clearer.

### 7.3. forEach Does Not Replace collect for Stable Results

~~~java
// BROKEN design when using a parallel stream:
var output = new java.util.ArrayList<Integer>();
values.parallelStream().forEach(output::add);
~~~

`ArrayList` is not thread-safe; even with a synchronized list, callback order may not match encounter order. Use `collect` with the right collector; do not send emails or charge cards inside `forEach` assuming the Stream provides exactly-once effects.

### 7.4. Collectors.toList Differs from Stream.toList

- `Stream.toList()` (Java 16+) returns an **unmodifiable List**; concrete type is not guaranteed.
- `Collectors.toList()` **makes no guarantees** on the concrete type, mutability, serializability, or thread safety of the returned List. In common implementations it may be mutable, but you should not rely on that as a contract.
- If you want a specific list type, use `Collectors.toCollection(ArrayList::new)`.
- If you want an unmodifiable list, use `Collectors.toUnmodifiableList()` or `Stream.toList()`; pay attention to the different null policies between the two APIs.

Example:

~~~java
List<String> mutable = List.of("a", "bb").stream()
    .collect(java.util.stream.Collectors.toCollection(
        java.util.ArrayList::new));
mutable.add("ccc");

List<String> immutable = List.of("a", "bb").stream()
    .toList();
// immutable.add("ccc") -> UnsupportedOperationException.
~~~

`Collectors.toUnmodifiableList()` rejects null elements, whereas `Stream.toList()` may contain null elements per contract; do not treat the two as completely interchangeable in pipelines that may contain nulls.

## 8. Collecting into a List, Set, Specific Collection, and String

### 8.1. toList: Preserving Every Occurrence

~~~java
var input = java.util.List.of("e1", "e2", "e2", "e3");

var all = input.stream().collect(
    java.util.stream.Collectors.toList());

System.out.println(all); // [e1, e2, e2, e3]
~~~

Use a List when you need to retain all occurrences, preserve the encounter order of an ordered stream, or process records further by index. `toList` does not deduplicate. If you deliberately want a mutable List, use `toCollection(ArrayList::new)`.

### 8.2. toSet: Uniqueness Without Result Ordering

~~~java
var unique = java.util.List.of("e2", "e1", "e2")
    .stream()
    .collect(java.util.stream.Collectors.toSet());

System.out.println(unique.size()); // 2
~~~

`Collectors.toSet()` makes no guarantees on concrete implementation, iteration order, mutability, or thread safety of the resulting Set. When you need first-seen ID order on a source with encounter order:

~~~java
java.util.LinkedHashSet<String> firstSeen =
    java.util.List.of("B", "A", "B", "C").stream()
        .collect(java.util.stream.Collectors.toCollection(
            java.util.LinkedHashSet::new));

System.out.println(firstSeen); // [B, A, C]
~~~

If you need a Set sorted by a comparator:

~~~java
java.util.TreeSet<String> sorted =
    java.util.List.of("B", "A", "B").stream()
        .collect(java.util.stream.Collectors.toCollection(
            java.util.TreeSet::new));
~~~

Be careful: in `TreeSet`, a comparator returning 0 causes two elements to be treated as equal. If the comparator only compares event time, two events with different IDs sharing the same timestamp can be lost.

### 8.3. toUnmodifiableList and toUnmodifiableSet

~~~java
var immutableIds = java.util.List.of("e1", "e2").stream()
    .collect(java.util.stream.Collectors.toUnmodifiableList());
~~~

You cannot call `immutableIds.add(...)`. With `Collectors.toUnmodifiableList`, null inputs are rejected; `toUnmodifiableSet` also rejects nulls. An unmodifiable Set does not make nested objects deeply immutable.

### 8.4. joining: String Output Rather Than a List

~~~java
var result = java.util.List.of("A", "B", "C")
    .stream()
    .collect(java.util.stream.Collectors.joining(", ", "[", "]"));

System.out.println(result); // [A, B, C]
~~~

`joining` consumes `CharSequence`; if the source consists of domain objects, use `map` to format them first. With millions of rows, a huge report string can consume excessive heap and is unsuitable as output for large pipelines; use a streaming writer with a commit/staging workflow instead.

### 8.5. toCollection for Special Needs

For example, collecting into a deque for FIFO processing within **a single JVM**:

~~~java
java.util.ArrayDeque<String> queue =
    java.util.List.of("e1", "e2").stream()
        .collect(java.util.stream.Collectors.toCollection(
            java.util.ArrayDeque::new));
~~~

An `ArrayDeque` is neither thread-safe nor bounded by default. Do not use an in-memory queue as a replacement for a durable source checkpoint.

## 9. toMap: Key Mapping and Collision Rules

`Collectors.toMap` is very useful for building indexes, latest-by-key lookups, and per-key aggregations, but **duplicate keys are a business decision**, not merely a syntax issue.

### 9.1. Map with Unique Keys

~~~java
record Dimension(String code, String name) {}

var dimensions = java.util.List.of(
    new Dimension("USD", "US Dollar"),
    new Dimension("EUR", "Euro"));

java.util.Map<String, String> byCode =
    dimensions.stream().collect(
        java.util.stream.Collectors.toMap(
            Dimension::code,
            Dimension::name));
~~~

If the source contains two `Dimension` entries with the same code, the two-argument overload typically **throws `IllegalStateException`** instead of silently picking the first or last record.

### 9.2. The Merge Function Must State the Business Policy Clearly

~~~java
record Update(String orderId, long revision, String status) {}

var updates = java.util.List.of(
    new Update("O1", 2L, "PAID"),
    new Update("O1", 1L, "CREATED"),
    new Update("O2", 1L, "OPEN"),
    new Update("O1", 3L, "SHIPPED"));

var latest = updates.stream().collect(
    java.util.stream.Collectors.toMap(
        Update::orderId,
        java.util.function.Function.identity(),
        (left, right) -> left.revision() >= right.revision()
            ? left : right));

System.out.println(latest.get("O1").status()); // SHIPPED
~~~

This example illustrates revision selection. If two records share the **same revision but have different payloads**, the merge above lacks a conflict guard; production code needs to quarantine/reject or use an authoritative source sequence. If the result must be independent of encounter order, tie-breaking must be explicit and associative.

### 9.3. Do Not Use "Keep Last" on Unordered or Parallel Streams to Define Newest

~~~java
// Does NOT prove 'newest' in business terms:
(left, right) -> right
~~~

This simply says "keep the right-hand side in the merge tree," not necessarily the highest revision or the record with the latest event time. When the result matters, select by `revision`, `sourcePosition`, or a pair of fields with a total ordering and an appropriate conflict policy.

### 9.4. Choosing the Map Type When Order Matters

The overload `toMap(keyMapper,valueMapper,mergeFunction,mapFactory)` allows specifying the implementation:

~~~java
var byCodeInOrder = dimensions.stream().collect(
    java.util.stream.Collectors.toMap(
        Dimension::code,
        Dimension::name,
        (a, b) -> a,
        java.util.LinkedHashMap::new));
~~~

`LinkedHashMap` preserves insertion order during accumulation; if the source is ordered and the collector is not declared unordered, it can be used when encounter-based ordering is required. However, if the overall result comes from multiple independent workers, it **does not imply a global order**. If sorted output is needed, use `TreeMap` with a valid Comparator or sort explicitly at the end.

### 9.5. Nulls and Duplicates Are Different

Some `toMap` collectors reject null values, and `toUnmodifiableMap` rejects null keys/values; do not rely on `HashMap` allowing nulls to assume `Collectors.toMap` will accept nulls in every scenario. Validate/normalize nulls before collecting.

If key `e1` repeats with the **same payload**, it may be a retry. If key `e1` repeats with a **different amount/account**, record a conflict rather than silently dropping via `(oldValue,newValue) -> oldValue`.

### 9.6. BigDecimal and Key-Based Merging

~~~java
import java.math.BigDecimal;
import java.util.Map;
import java.util.stream.Collectors;

record Sale(String currency, BigDecimal amount) {}

Map<String, BigDecimal> sumByCurrency =
    java.util.List.of(
        new Sale("USD", new BigDecimal("10.00")),
        new Sale("USD", new BigDecimal("5.00")),
        new Sale("EUR", new BigDecimal("3.00"))
    ).stream().collect(
        Collectors.toMap(
            Sale::currency,
            Sale::amount,
            BigDecimal::add));

System.out.println(sumByCurrency); // USD=15.00, EUR=3.00
~~~

The merge function `BigDecimal::add` combines amounts of the **same currency**. Do not merge USD and EUR into a single monetary value without an exchange-rate snapshot and explicit business rules.

## 10. groupingBy: From Map<Key,List<T>> to Map<Key,Summary>

`groupingBy(classifier)` groups all elements into lists by key:

~~~java
var groups = payments.stream().collect(
    java.util.stream.Collectors.groupingBy(
        Payment::customerId));
~~~

`Payment` and `payments` are assumed application types/variables. The result is `Map<CustomerId,List<Payment>>`; if a customer has 200,000 payments, that group's list holds 200,000 references. Choose this approach **only when you genuinely need the raw records**.

### 10.1. Downstream counting Instead of Retaining Full Rows

~~~java
var counts = payments.stream().collect(
    java.util.stream.Collectors.groupingBy(
        Payment::customerId,
        java.util.stream.Collectors.counting()));
~~~

The resulting `Map<String,Long>` holds one counter per group. With N inputs and K groups, the rows are not retained inside `List`s by the downstream collector (excluding the source or other state).

### 10.2. Two-Level Grouping

~~~java
var byCustomerAndCurrency = payments.stream().collect(
    java.util.stream.Collectors.groupingBy(
        Payment::customerId,
        java.util.stream.Collectors.groupingBy(
            Payment::currency)));
~~~

The result is `Map<String,Map<String,List<Payment>>>`. This structure is useful if raw rows are needed along two dimensions, but its overhead is high when there are many customers and currencies. If you only need sum/count, using a composite `record GroupKey(String customer,String currency)` with a single summary map is cleaner and easier to version.

### 10.3. Grouping with a Composite Key

~~~java
record GroupKey(String customerId, String currency) {}

var byGroup = payments.stream().collect(
    java.util.stream.Collectors.groupingBy(
        p -> new GroupKey(p.customerId(), p.currency()),
        java.util.stream.Collectors.counting()));
~~~

Use an immutable record whose `equals`/`hashCode` matches its components. Do not concatenate strings like `customerId + currency` because two distinct pairs could collide after concatenation; do not turn null customer IDs into one giant group if business policy requires quarantine.

### 10.4. groupingBy and Iteration Order

`Collectors.groupingBy` does not guarantee a Map type or iteration order unless an appropriate `mapFactory` is provided. `groupingBy(classifier, TreeMap::new, downstream)` can produce sorted keys when keys are comparable; its cost also differs from `HashMap`.

Do not infer that `groupingBy` preserves global record order across multiple Kafka partitions or worker nodes.

### 10.5. groupingBy Does Not Automatically Deduplicate Source Events

If `payment e2` appears twice due to a retry, `groupingBy(..., counting())` **counts two occurrences**. When business logic requires unique events, you must deduplicate using proper event identity and conflict policy before grouping, or use a downstream collector that computes distinctness with explicit memory/retention bounds.

## 11. partitioningBy: Two Boolean Branches, Not Distributed Partitioning

`Collectors.partitioningBy(predicate)` splits elements into two **true/false** groups:

~~~java
var flags = java.util.List.of(2, 5, 8, 11).stream()
    .collect(java.util.stream.Collectors.partitioningBy(
        n -> n % 2 == 0));

System.out.println(flags.get(true));  // [2, 8]
System.out.println(flags.get(false)); // [5, 11]
~~~

The result is a `Map<Boolean,List<T>>` with two boolean keys; `partitioningBy` also has an overload accepting a downstream Collector:

~~~java
var counts = java.util.List.of(2, 5, 8, 11).stream()
    .collect(java.util.stream.Collectors.partitioningBy(
        n -> n % 2 == 0,
        java.util.stream.Collectors.counting()));

System.out.println(counts.get(true));  // 2
System.out.println(counts.get(false)); // 2
~~~

### 11.1. When Should You Use It?

- Separating valid/invalid records with **a single defined predicate**.
- Separating needs-review/accepted records.
- Counting succeeded/failed records after validation.
- Separating positive/negative cases for QA reporting.

If you need three or more branches such as `VALID/REJECTED/REVIEW`, use `groupingBy` with an enum classifier rather than nesting hard-to-explain boolean partitions.

### 11.2. Do Not Confuse with Distributed System Partitioning

`partitioningBy` in the Stream API does not choose hash partitions, Kafka partitions, or worker placement. It only builds a map with true/false keys inside the JVM. In distributed systems, partitioning by key/range/round-robin and managing shuffle/state/checkpoints are separate concerns.

### 11.3. If Invalid Data Must Still Be Retained, Do Not Discard It Automatically

`partitioningBy(valid)` helps classify, but does not define error handling on its own. If a collector creates `Map<Boolean,List<Record>>` and only `true` is used, information needed for quarantine/audit may be accidentally discarded; decide retention, redaction, and side outputs according to business policy.

## 12. Mapping, filtering, flatMapping, and collectingAndThen

Downstream collectors allow expressing complex aggregations in a **single collect call**.

### 12.1. mapping: Transforming Inside Each Group

~~~java
var customersByCurrency = payments.stream().collect(
    java.util.stream.Collectors.groupingBy(
        Payment::currency,
        java.util.stream.Collectors.mapping(
            Payment::customerId,
            java.util.stream.Collectors.toSet())));
~~~

The result is `Map<String,Set<String>>`. It differs from `Map<String,List<Payment>>` because it keeps only distinct customer identities per currency rather than full rows.

### 12.2. Downstream filtering Differs from Upstream filter

~~~java
var paidByCustomer = payments.stream().collect(
    java.util.stream.Collectors.groupingBy(
        Payment::customerId,
        java.util.stream.Collectors.filtering(
            p -> p.status().equals("PAID"),
            java.util.stream.Collectors.counting())));
~~~

`Payment.status()` is assumed to exist in this example's model. Downstream `filtering` means: **every group seen in the input still gets an entry**, even a group with no items passing the predicate (yielding count=0). Conversely, calling `stream.filter(paid)` before `groupingBy` causes groups with no paid items to **disappear completely**. Choose based on whether the report must show 0 or only active groups.

### 12.3. Downstream flatMapping

~~~java
record Order(String customerId, java.util.List<String> tags) {}

var tagsByCustomer = java.util.List.of(
    new Order("A", java.util.List.of("vip", "online")),
    new Order("A", java.util.List.of("repeat")),
    new Order("B", java.util.List.of("new"))
).stream().collect(
    java.util.stream.Collectors.groupingBy(
        Order::customerId,
        java.util.stream.Collectors.flatMapping(
            o -> o.tags().stream(),
            java.util.stream.Collectors.toSet())));
~~~

The result is `A -> {vip,online,repeat}` and `B -> {new}`; `Set` does not guarantee order. `flatMapping` should only map streams with proper lifecycles, especially if creating I/O-backed substreams. It does not remove the requirement to close the outer Stream's resources.

### 12.4. collectingAndThen: Finalizing Immutable Structures

~~~java
var immutableByCustomer = payments.stream().collect(
    java.util.stream.Collectors.groupingBy(
        Payment::customerId,
        java.util.stream.Collectors.collectingAndThen(
            java.util.stream.Collectors.toList(),
            java.util.List::copyOf)));
~~~

Each `List<Payment>` inside the Map becomes an unmodifiable list (shallow immutability). The outer Map may still be mutable; if an immutable outer map is needed, add an appropriate finishing step, paying attention to nulls/duplicates and snapshot semantics.

### 12.5. collectingAndThen to Return a Domain Result

An accumulator holding `sum` and `count` can be finished into an `AverageReport`, rather than exposing mutable stats directly to callers. This is useful for closing state, checking `count=0`, and attaching sample-size metadata.

## 13. counting, summing, averaging, summarizing, and teeing

### 13.1. counting and summing

~~~java
long count = payments.stream().collect(
    java.util.stream.Collectors.counting());

long units = orders.stream().collect(
    java.util.stream.Collectors.summingLong(
        Order::units));
~~~

These two snippets assume `payments`, `orders`, and `Order.units()` belong to the application. `summingLong` does not automatically detect overflow in a business-safe way; very large numbers require domain range checks or an accumulator using `Math.addExact`.

### 13.2. averagingDouble Does Not Mean Exact Monetary Arithmetic

~~~java
double average = java.util.List.of(2.0, 3.0, 4.0)
    .stream()
    .collect(java.util.stream.Collectors.averagingDouble(
        Double::doubleValue));
// 3.0
~~~

Floating-point precision depends on order and accumulation strategy; for currency, retain `BigDecimal sum` and `count`, and divide with an explicit `MathContext` or scale/rounding rule.

### 13.3. summarizingInt/Long/Double

~~~java
var stats = java.util.List.of(3, 7, 9, 11).stream()
    .collect(java.util.stream.Collectors.summarizingInt(
        Integer::intValue));

System.out.println(stats.getCount()); // 4
System.out.println(stats.getSum());   // 30
System.out.println(stats.getMin());   // 3
System.out.println(stats.getMax());   // 11
~~~

The `*SummaryStatistics` classes are great for numeric metrics within valid ranges, but have no semantics for currency, grouping by eventID, or business deduplication; choose an appropriate model.

### 13.4. teeing: Computing Two Results in One collect Pass

Java 12+ supports `Collectors.teeing(downstream1,downstream2,merger)`:

~~~java
record MinMax(int min, int max) {}

var range = java.util.List.of(3, 7, 9, 11).stream()
    .collect(java.util.stream.Collectors.teeing(
        java.util.stream.Collectors.minBy(
            Integer::compareTo),
        java.util.stream.Collectors.maxBy(
            Integer::compareTo),
        (min, max) -> new MinMax(
            min.orElseThrow(), max.orElseThrow())));

System.out.println(range); // MinMax[min=3, max=11]
~~~

If the input is empty, `orElseThrow` throws an exception; this is an **explicit policy**. If the domain allows empty sets, return an `Optional` or a type carrying an `EMPTY` state.

### 13.5. Do Not Average Averages When Merging Partitions

Suppose partition A has 1 record with `amount=100`, and partition B has 9 records with `amount=10`:

~~~text
Avg(A) = 100
Avg(B) = 10
(Avg(A)+Avg(B))/2 = 55    (WRONG)

Combined sum = 100 + 9*10 = 190
Combined count = 1 + 9 = 10
Avg(global) = 190 / 10 = 19  (RIGHT)
~~~

You must merge `(sum,count)` and divide afterward; `Map<Key,AverageOnly>` is insufficient to merge properly when partition sizes differ.

## 14. Complete Java 17 Example: From Multi-Occurrence Source to Accurate Grouped Results

The example below uses six occurrences including one exact replay of `e2`. Objectives:

1. Retain occurrences to inspect the input.
2. Eliminate replays with **identical content** using `Collectors.toMap` with a merge policy.
3. **Report a conflict** if the same `eventId` has a different payload.
4. Group unique events by `(customerId,currency)`.
5. Gather `(count,sum)` **without creating a `List<Payment>` per group**.
6. Reconcile USD/EUR totals separately and assert invariants.

### 14.1. Input Data

| Occurrence | eventId | customerId | currency | amount | Notes |
| --- | --- | --- | --- | ---: | --- |
| 1 | e1 | A | USD | 10.00 | Valid |
| 2 | e2 | B | USD | 5.00 | Valid |
| 3 | e3 | A | USD | 7.50 | Valid |
| 4 | e2 | B | USD | 5.00 | Exact replay |
| 5 | e4 | A | EUR | 3.00 | Valid |
| 6 | e5 | C | USD | 2.50 | Valid |

After dedup: **5 logical events**, **4 groups**, USD total = **25.00**, EUR = **3.00**.

### 14.2. Standalone Source Code

~~~java
import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class CollectorsPipelineExample {

    record Payment(
        String eventId,
        String customerId,
        String currency,
        BigDecimal amount
    ) {}

    record GroupKey(String customerId, String currency) {}

    record Summary(long count, BigDecimal sum) {}

    // A: mutable partial state; R: immutable Summary.
    static final class Stats {
        private long count;
        private BigDecimal sum = BigDecimal.ZERO;

        void add(Payment payment) {
            count = Math.addExact(count, 1L);
            sum = sum.add(payment.amount());
        }

        Stats merge(Stats other) {
            count = Math.addExact(count, other.count);
            sum = sum.add(other.sum);
            return this;
        }

        Summary finish() {
            return new Summary(count, sum);
        }
    }

    static void validate(Payment p) {
        if (p == null
                || p.eventId() == null
                || p.eventId().isBlank()
                || p.customerId() == null
                || p.customerId().isBlank()
                || p.currency() == null
                || !(p.currency().equals("USD")
                     || p.currency().equals("EUR"))
                || p.amount() == null
                || p.amount().signum() < 0
                || p.amount().scale() != 2) {
            throw new IllegalArgumentException(
                "Invalid payment");
        }
    }

    static Collector<Payment, Stats, Summary>
            summaryCollector() {

        return Collector.of(
            Stats::new,        // supplier: a new Stats instance.
            Stats::add,        // accumulator.
            Stats::merge,      // combiner.
            Stats::finish      // finisher.
        );
    }

    static Map<String, Payment> uniqueByEventId(
            List<Payment> occurrences) {

        occurrences.forEach(
            CollectorsPipelineExample::validate);

        return occurrences.stream().collect(
            Collectors.toMap(
                Payment::eventId,
                Function.identity(),
                (first, retry) -> {
                    if (!first.equals(retry)) {
                        throw new IllegalStateException(
                            "Conflicting eventId: "
                            + first.eventId());
                    }
                    return first;
                },
                LinkedHashMap::new
            )
        );
    }

    static Map<GroupKey, Summary> groupAndSummarize(
            Map<String, Payment> unique) {

        return unique.values().stream().collect(
            Collectors.groupingBy(
                p -> new GroupKey(
                    p.customerId(), p.currency()),
                LinkedHashMap::new,
                summaryCollector()
            )
        );
    }

    static BigDecimal sumCurrency(
            Map<GroupKey, Summary> groups,
            String currency) {

        return groups.entrySet().stream()
            .filter(e -> e.getKey()
                .currency().equals(currency))
            .map(e -> e.getValue().sum())
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public static void main(String[] args) {
        List<Payment> source = List.of(
            new Payment("e1", "A", "USD",
                new BigDecimal("10.00")),
            new Payment("e2", "B", "USD",
                new BigDecimal("5.00")),
            new Payment("e3", "A", "USD",
                new BigDecimal("7.50")),
            new Payment("e2", "B", "USD",
                new BigDecimal("5.00")),
            new Payment("e4", "A", "EUR",
                new BigDecimal("3.00")),
            new Payment("e5", "C", "USD",
                new BigDecimal("2.50"))
        );

        Map<String, Payment> unique =
            uniqueByEventId(source);

        Map<GroupKey, Summary> summary =
            groupAndSummarize(unique);

        Map<String, Set<String>> customersByCurrency =
            unique.values().stream().collect(
                Collectors.groupingBy(
                    Payment::currency,
                    Collectors.mapping(
                        Payment::customerId,
                        Collectors.toCollection(
                            LinkedHashSet::new))));

        long uniqueCount = unique.size();
        long groupedCount = summary.values().stream()
            .mapToLong(Summary::count)
            .sum();

        BigDecimal usd =
            sumCurrency(summary, "USD");
        BigDecimal eur =
            sumCurrency(summary, "EUR");

        System.out.println(source.size());   // 6
        System.out.println(uniqueCount);     // 5
        System.out.println(summary.size());  // 4
        System.out.println(summary.get(
            new GroupKey("A", "USD")));
        // Summary[count=2, sum=17.50]

        System.out.println(usd); // 25.00
        System.out.println(eur); // 3.00
        System.out.println(customersByCurrency);
        // USD -> [A, B, C], EUR -> [A]
        // Iteration order of the outer Map is not guaranteed.

        if (uniqueCount != 5
                || groupedCount != uniqueCount
                || summary.size() != 4
                || usd.compareTo(
                    new BigDecimal("25.00")) != 0
                || eur.compareTo(
                    new BigDecimal("3.00")) != 0) {
            throw new AssertionError(
                "Reconciliation failed");
        }
    }
}
~~~

### 14.3. How the Collectors Work Together

- `toMap` builds `Map<eventId,Payment>` from the occurrences. The merge function compares the **entire Payment**, keeping one exact copy and rejecting payload conflicts.
- `LinkedHashMap::new` specifies the result Map type to iterate in insertion order of first-seen `eventId`s on an ordered source.
- `groupingBy` groups by `GroupKey` with exactly two components: customer and currency.
- `summaryCollector` retains only `Stats(count,sum)` per group, avoiding raw rows in a `Map<Key,List<Payment>>`.
- `Stats::merge` adds two partial stats when the engine combines results, giving both sequential and parallel grouping a per-group merge path.
- `Stats::finish` returns a `record Summary`, preventing callers from silently mutating accumulated `Stats`.
- `mapping` + `toCollection(LinkedHashSet::new)` returns the set of distinct customer IDs per currency.
- `reduce` in `sumCurrency` sums totals of the same currency only, after groups have been formed.

### 14.4. Scope of Guarantees

This is a model **within one JVM over a small, finite list**. It does not automatically guarantee durable dedup across restarts, unique event IDs across multiple source systems, source checkpoints, exactly-once DB effects, watermarks, TTL, or handling millions of distinct groups. In production, namespace event keys by `(sourceSystem,eventId)`, validate canonical payloads, store dedup/idempotency state over the replay horizon, and choose an output commit protocol.

### 14.5. Reconciliation Numbers

After dedup:

| GroupKey | count | sum |
| --- | ---: | ---: |
| A / USD | 2 | 17.50 |
| B / USD | 1 | 5.00 |
| A / EUR | 1 | 3.00 |
| C / USD | 1 | 2.50 |

Total counts = `2+1+1+1=5`. Total USD = `17.50+5.00+2.50=25.00`. EUR is not added into USD. Event `e2` appears **only once** in the logical post-dedup dataset.

### 14.6. What If the Source Is No Longer Ordered?

In the example, `LinkedHashMap` was chosen for local insertion order, but when the source is parallel, unordered, or distributed, first-appearance order may lose global business meaning. For reports requiring deterministic ordering, sort by key/time with an explicit tie-breaker at the publication layer.

## 15. Custom Collector: From Accumulator to Immutable Result

A custom Collector is helpful when business logic needs multiple statistics in a **single pass** that built-in collectors cannot express concisely, or when overflow/rounding control is required.

### 15.1. Separating Accumulation Type and Result Type

In Section 14's example:

~~~text
T = Payment
A = Stats {long count; BigDecimal sum;}
R = Summary(count, sum)
~~~

`Stats` is a private implementation detail, created by `supplier` and mutated during `accumulator`. Callers see only `Summary` after `finisher`. This type separation prevents downstream code from accidentally mutating collector state after collection.

### 15.2. Why Does Stats::merge Return `this`?

~~~java
Stats merge(Stats other) {
    count = Math.addExact(count, other.count);
    sum = sum.add(other.sum);
    return this;
}
~~~

A combiner for `Collector.of` has type `BinaryOperator<Stats>`: it accepts two containers and returns a container representing the merged result. It **may mutate left** and return left per contract, provided partials are independent and not improperly reused. Under parallel collect, each container is created by an independent supplier in normal mutable reduction.

### 15.3. When Not to Write a Custom Collector

If the requirement is `toList`, `toSet`, `groupingBy(...,counting())`, or `mapping(...,toSet())`, built-in APIs are easier to audit. A custom Collector must prove identity/associativity, empty handling, concurrency, and overflow behavior; a collector that "seems to work" on a 5-element List is not necessarily correct on parallel streams.

### 15.4. Do Not Perform Side Effects Inside the Accumulator

~~~java
// SEMANTICALLY WRONG if the source has replays or runs in parallel:
Collector<Payment, ?, ?> unsafe = Collector.of(
    java.util.ArrayList::new,
    (list, p) -> {
        paymentGateway.charge(p);
        list.add(p);
    },
    (a, b) -> {
        a.addAll(b);
        return a;
    });
~~~

This is an anti-pattern snippet where `paymentGateway` is an assumed dependency and types are simplified. Do not rely on collector callbacks being invoked "exactly once in business terms" to trigger side effects; external commits belong in a separate stage with idempotency and recovery.

### 15.5. Do Not Reuse a Shared Object in the Supplier

If the supplier returns the same mutable `Stats` singleton for all partials, parallel workers can concurrently update that object, causing data races and double counting when the combiner merges it with itself. The supplier must return `new Stats()` each time.

### 15.6. Testing a Collector Across Different Source Splits

A reliable collector test suite should compare:

1. Sequential execution on the full dataset.
2. Parallel execution on the same ordered input.
3. Manually splitting the input into parts A/B and merging partials.
4. Varying the partial-combination tree when the operation is expected to be order-independent.
5. Empty inputs, singletons, duplicate keys, very large numbers, and payload conflicts.

With exact `BigDecimal` monetary addition under the same currency and a stable scale policy, sums must match; with `double`, addition is not strictly associative, so tests should use error tolerances/bounds rather than expecting bit-identical results.

## 16. Collector.Characteristics: Promises to the Execution Engine

A Collector may declare the following characteristics:

| Characteristic | Meaning | When Appropriate |
| --- | --- | --- |
| `CONCURRENT` | Accumulator may be called concurrently on **the same result container** per contract | Container and update operations are thread-safe |
| `UNORDERED` | Result does not depend on encounter order | Sum/count/set membership when business order does not matter |
| `IDENTITY_FINISH` | Finisher is the identity function; A can be used directly as R per contract | Collector accumulates and returns the container itself |

### 16.1. CONCURRENT Is Not Required Just Because You Use parallelStream

A custom Collector backed by `ArrayList` or mutable `Stats` must **not** be marked `CONCURRENT` because updates to the same container are not thread-safe. Java can use multiple independent containers and combine them later without sharing a single container across threads.

A `ConcurrentHashMap` with atomic per-key operations does not automatically make **multi-key updates** a transaction. Do not mark a collector `CONCURRENT` if the accumulator calls external APIs or needs atomic updates across multiple map entries.

### 16.2. UNORDERED Declares That Business Order Does Not Matter

Set membership and sum/count by key can be invariant under encounter order; however, "keep the first record" is not order-insensitive. If `UNORDERED` is declared erroneously, the engine may optimize in ways that alter the result. Avoid using arrival order as latest-by-key when the source is parallel.

### 16.3. IDENTITY_FINISH Must Truly Be Identity

If `A=Stats` and `R=Summary`, the finisher creates a new record and **must not** declare `IDENTITY_FINISH`. If `finisher` merely returns the container and A/R are compatible per contract, this characteristic may be used. The three-argument `Collector.of(supplier,accumulator,combiner)` overload without a separate finisher typically declares `IDENTITY_FINISH`.

### 16.4. Collector.of Is Not Automatically Thread-Safe

A lambda `(stats, p) -> stats.add(p)` operating on mutable state is not synchronized merely by being passed to `Collector.of`. Never add `CONCURRENT` to "speed things up" without proving thread safety and correctness.

### 16.5. Parallel Streams Are Not Distributed Data Processing

`parallelStream` runs within a single JVM (typically on a `ForkJoinPool`) and does not provide Kafka partitions, distributed checkpoints, per-key state migration, or exactly-once sink commits. Characteristics help the framework choose how to accumulate inside the JVM; they do **not** replace distributed protocols.

## 17. Parallel Collectors and the Relationship Between Order, State, and Concurrency

### 17.1. Parallel Is Not Automatically Faster

For small inputs, object allocation and merge overhead can make `parallelStream` slower. With high-cardinality grouping, each worker partial map has K keys, and the combiner must merge multiple maps, which can cause memory spikes.

For I/O-bound data, opening unbounded database connections can exhaust pools or increase tail latency. Measure throughput, latency, CPU/GC, allocation rate, number of groups, and partial sizes before choosing parallel execution.

### 17.2. groupingByConcurrent

~~~java
var concurrent = payments.parallelStream().collect(
    java.util.stream.Collectors.groupingByConcurrent(
        Payment::customerId,
        java.util.stream.Collectors.counting()));
~~~

The result has type `ConcurrentMap<String,Long>`. `groupingByConcurrent` is a concurrent and unordered collector; it does not guarantee value encounter order. In this example, downstream `counting` yields one counter per key, suitable when order does not matter.

**Note:** Do not assume an arbitrary downstream collector is thread-safe merely because the outer collector is concurrent; the implementation may use synchronization where needed to protect downstream operations. Writing a custom concurrent collector requires verifying contract correctness for every update.

### 17.3. toConcurrentMap and Null Keys/Values

~~~java
var byId = payments.parallelStream().collect(
    java.util.stream.Collectors.toConcurrentMap(
        Payment::eventId,
        java.util.function.Function.identity(),
        (a, b) -> {
            if (!a.equals(b)) {
                throw new IllegalStateException(
                    "Duplicate eventId conflict");
            }
            return a;
        }));
~~~

`ConcurrentHashMap` rejects null keys/values; a validator must check beforehand. Because the Map result does not guarantee encounter order, merging exact duplicates is fine, whereas **a merge selecting the "first by source"** is not a safe policy under concurrency.

### 17.4. Map.merge and Thread Safety Do Not Mean a Global Snapshot

`ConcurrentMap.merge` protects single-key updates per contract, but reading `map.values()` while updates are running is not an atomic snapshot across all accounts/keys. For reports requiring multi-key consistency, quiesce/snapshot or use a versioned transaction/state store.

### 17.5. Combiner Performance and Skew

If one customer accounts for 60% of the input, partial maps will still share that hot key and its combiner/merge work. `parallelStream` can improve throughput when work can be split and merged, but it does not solve hot-key bottlenecks in distributed workers or many-to-many join fanouts.

### 17.6. Choosing APIs by Ordering Needs

- Need to keep all rows in encounter order: `toList` on an ordered Stream; consider sequential execution.
- Need a distinct set without order: `toSet`.
- Need a Map sorted by business key: `toMap(..., TreeMap::new)` with a valid comparator, or sort the output.
- Need unordered group count/sum: `groupingBy` or `groupingByConcurrent` guided by benchmarks.
- Need "latest by revision": merge by revision/sequence and a valid tie-breaker; never use scheduling order.

## 18. Memory, Cardinality, and Lifecycle of Collect Results

A Collector may retain all elements or only summaries; it has no built-in bounded-state mechanism by default.

### 18.1. Memory in Terms of N and K

Let `N` be the number of input occurrences, `K` the number of distinct group keys, and `Lmax` the largest group:

| Collector | Conceptual Accumulated Memory | Risk |
| --- | --- | --- |
| `toList()` | O(N) references + row objects if retained | OOM on large datasets |
| `toSet()` | O(U) unique values | When U approaches N, Set becomes huge |
| `toMap(eventId,record)` | O(U) keys/records | Unbounded dedup state |
| `groupingBy(key)` | O(N+K) + lists overhead | Giant groups and fanout |
| `groupingBy(key,counting())` | O(K) summaries | Excessive K / high cardinality |
| `groupingBy(key,summaryCollector())` | O(K) summaries | State TTL/replay/heap budget |
| `joining` | O(total output text) | Huge strings, Unicode/escaping |
| `summarizingLong` | O(1) | Overflow/missing-group semantics |

Big-O counts elements/state without fully accounting for object headers, hash table capacity, GC, per-key byte size, and copies created during parallel merges. A `Map` with one million very long keys can exceed a memory budget even when storing only count/sum.

### 18.2. Deliberate Materialization

When exporting all records to a file, calling `toList()` and then writing wastes RAM. You can use an I/O-backed source iterator/stream, process per record/batch, write **attempt-scoped staging output**, and publish a manifest after validation/commit. This does not negate the value of `collect` for in-memory batches; it defines its **operating boundary**.

### 18.3. Group Keys Must Be Canonicalized

Keys like `" A "` and `"A"` may need to be merged or distinguished depending on the domain. Using `GroupKey(customerId,currency)` without normalization can split the same customer across multiple groups. Turning null customer IDs into a single group can create a hot key or violate policy. Define Unicode/case/null/tenant namespacing before the collector.

### 18.4. Collectors Do Not Automatically Support Unbounded Incremental Results

A streaming source with no EOF may never finish a terminal `collect`. Instead of trying to collect an unbounded Stream into a Map forever, use **bounded windows**, a keyed state store with TTL, checkpoints, backpressure, and a snapshot/incremental sink.

### 18.5. Clearing a Map Does Not Mean Processing Is Complete

A task might call `collector.clear()` to save RAM, but if the output has not been durably committed, clearing state can lose results on crash. Distinguish **flush**, **sink commit**, **checkpoint**, and **state cleanup**. When a worker is cancelled, do not delete published outputs or checkpoint state needed for recovery.

## 19. Batch, Streaming, and Incremental Processing: Limits of collect

`collect` is well-suited for gathering **finite datasets** or bounded micro-batches. When the source is unbounded, results must survive across attempts, or CDC modifies past records, you must add state, progress tracking, and commit protocols outside the Stream API.

### 19.1. Finite Batch on Collections

~~~text
List<Payment> snapshot
  -> filter(valid) -> map(normalize)
  -> collect(groupingBy(GroupKey, summaryCollector()))
  -> validate counts/sums
  -> publish report version
~~~

Pros: easy to read and test. Cons: the entire source is already in RAM; K groups can be very large, and completing `collect` does not equal durable output commit.

### 19.2. Each Micro-Batch Produces Only a Partial Result

~~~text
batch-1 -> Map<GroupKey,Summary> partial-1
batch-2 -> Map<GroupKey,Summary> partial-2
batch-3 -> Map<GroupKey,Summary> partial-3
~~~

Obtaining a global summary requires **merging by GroupKey** rather than overwriting with `Map.putAll`. If `partial-1` is published twice due to a retry, merging it twice causes double counting. You need logical partial IDs, retry/dedup handling, and snapshot versioning—not just a pure combiner.

### 19.3. CDC INSERT/UPDATE/DELETE

- **INSERT:** add contribution.
- **UPDATE:** retract `before` from the old group/window, add `after` to the new group/window.
- **DELETE:** retract the existing contribution.
- **Replay:** the same change ID/version must not be applied twice.
- **Out-of-order:** resolve by authoritative source revision/log position.

`groupingBy` collects observed occurrences; it does not automatically retract deltas for CDC or emit corrections when a record switches groups.

### 19.4. Event-Time Windows and Late Updates

~~~text
Window [10:00,10:05), A/USD
 v1 = {count=1, sum=10.00}

Late e2 amount=5.00, eventTime falls inside the window
 v2 = {count=2, sum=15.00}
~~~

If the output has snapshot semantics, consumers **replace v1 with v2** rather than adding 10+15. If the output has delta semantics, a correctionId/retraction is required. `collect` has no built-in watermarks, allowed lateness, TTL, or revision/manifest handling.

### 19.5. Dedup State and Replay

An in-memory `Set<EventId>`/`Map<EventId,Payload>` can grow unboundedly and vanish when the JVM crashes. External DB effects may commit before a checkpoint, so replay requires a **durable idempotency ledger** or checkpointed state with sufficient retention. A RAM Set alone never proves exactly-once semantics.

### 19.6. Closing I/O-Backed Streams After collect

`Files.lines`, `Files.walk`, and custom Iterators holding file/socket/JDBC resources require closing. `collect` **does not automatically close the Stream**.

~~~java
try (java.util.stream.Stream<String> lines =
        java.nio.file.Files.lines(path)) {
    var counts = lines
        .filter(s -> !s.isBlank())
        .collect(java.util.stream.Collectors.groupingBy(
            s -> s,
            java.util.stream.Collectors.counting()));
    consumeCounts(counts);
}
~~~

`path` and `consumeCounts` belong to the application; try-with-resources closes the Stream even if `collect` throws an exception. If a Stream is backed by a resource-owning iterator, attach an `onClose` handler to close upstream resources.

### 19.7. Bounded Buffers and Backpressure

If a source produces 8,000 events/s while the sink processes 3,000/s, queues will grow without throttling. `collect` does not provide demand/backpressure. Use bounded micro-batches, source pausing, inflight limits, and checkpoint along the **contiguous safe commit frontier** rather than counting rows buffered in RAM.

### 19.8. Collected Results Are Not Automatically Durable

If `collect` builds a valid Map but the worker dies before output commit, the Map is lost. If the report is published before the source offset commits, replay may rewrite the report; use idempotent versioned publication rather than relying solely on `collect` succeeding.

## 20. Collecting Results in Distributed Systems

### 20.1. One JVM's Partial Collector Is Not Cluster-Wide

~~~text
Worker A: Map<GroupKey,Summary> partial-A
Worker B: Map<GroupKey,Summary> partial-B
Worker C: Map<GroupKey,Summary> partial-C
      |
      v
network shuffle / repartition / merge
      |
      v
final Map<GroupKey,Summary>
      |
      v
durable sink commit / report publication
~~~

Java's `Collector.combiner` is a contract for merging partials **within a single Java Stream**. Multiple JVMs require network exchange, key ownership, fault recovery, checkpoint/fencing, and output idempotency.

### 20.2. Merge Operations That Are Not Equivalent

| Operation | Proper Merge | Common Pitfall |
| --- | --- | --- |
| Sum/count | Add within the same group with overflow checks | Double-counting retried partials |
| Min/max | Comparator with total order | Missing tie-breaker |
| Average | Merge `(sum,count)`, divide afterward | Average-of-averages |
| Latest-by-key | Source revision/sequence | Worker arrival order |
| Exact distinct count | Union ID sets / exact dedup | Summing local distinct counts |
| Median/percentile | Full data or bounded-error sketches | Median of medians |
| Top-K | Candidate merge with proven pruning | Dropping the global winner |

### 20.3. Co-Partitioning by Business Key

To sum per customer/currency, contributions sharing the same `GroupKey` must be merged accurately. A hash collision only routes two distinct keys to the same worker; it does not make them equal in the Map. Changing the partition count can shift key ownership; state handoff/restore must carry serializer/plan versions.

### 20.4. A Replayed Partial Corrupts Results Even When the Combiner Is Correct

~~~text
partial A = {A/USD count=2, sum=17.50}
partial B = {A/USD count=1, sum=2.50}

correct total = {count=3,sum=20.00}

replay partial A and naive add:
wrong total = {count=5,sum=37.50}
~~~

`Map.merge` does not know that the same logical partial was already applied. You need deterministic partial identity, a checkpoint/sink commit protocol, owner fencing, and durable deduplication.

### 20.5. Local Sorting Does Not Yield a Globally Sorted Report

A `TreeMap` on each worker is sorted **locally**. Concatenating outputs in completion order does not yield global order; you need range partitioning or merge sort with an explicit comparator and tie-breaker.

### 20.6. Exactly-Once State Does Not Cover External Side Effects

Consistent operator-state checkpoints do not automatically make emails or payment APIs execute once. Effects committed before a checkpoint can repeat on replay; checkpointing before an effect can lose it. Use transactions, idempotency, or an outbox matched to the sink.

### 20.7. Schema and Partition Plan Evolution

If `GroupKey`, normalization, or the partition plan changes between deployments, old checkpoints may no longer match lookups. Version schemas, serializers, and key routing; migrate and reconcile carefully before rollout.

### 20.8. When Should You Not Use collect for Global Results?

When the source is unbounded, N/K exceeds RAM, joins/shuffles are complex, CDC corrections occur, or output requires durable distributed transactions, use an appropriate state store, stream engine, database, or external aggregator. `Collectors` remains very useful for **local bounded partial aggregation** inside those systems.

## 21. Test Matrix for collect, Collector, and Collected Results

The matrix below separates **arithmetic correctness**, **collector contract compliance**, **ordering and concurrency**, **resource limits**, and **fault recovery**. A test passing on a 10-element List does not prove a custom collector is safe under parallelism, replay, or external sinks.

| Test | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Declare `filter/map` without terminal op | Pipeline is not consumed by declaration alone |
| T02 | Call `collect` | Stream is consumed and result returned |
| T03 | Second terminal op on the same Stream | Reuse rejected |
| T04 | `collect(toList)` with duplicate occurrences | All occurrences preserved |
| T05 | `toSet` with duplicates | Distinct by equality, no reliance on iteration order |
| T06 | `toCollection(LinkedHashSet::new)` | Encounter order preserved on ordered source |
| T07 | `toCollection(TreeSet::new)` | Sorted distinct per comparator |
| T08 | TreeSet comparator using eventTime only | Detects two distinct-ID events being collapsed |
| T09 | `Stream.toList` followed by `add` | `UnsupportedOperationException` |
| T10 | `Collectors.toList` | No assumption of specific concrete type/mutability |
| T11 | `toCollection(ArrayList::new)` | Mutable ArrayList per contract |
| T12 | `Collectors.toUnmodifiableList` with null | Null rejected |
| T13 | `Stream.toList` containing null | May contain null per contract |
| T14 | `Collectors.joining` with prefix/delimiter/suffix | Exact formatted string |
| T15 | `toCollection(ArrayDeque::new)` | Specific container created |
| T16 | `toMap` unique keys | Exactly one value per key |
| T17 | `toMap` duplicate key without merge | `IllegalStateException` |
| T18 | `toMap` duplicate key with sum merge | Values summed accurately |
| T19 | Same eventId, same payload | Dedup policy retains one logical event |
| T20 | Same eventId, different amount | Conflict raised, not silently dropped |
| T21 | Two source systems using same ID | Scoped identity avoids false collision |
| T22 | Right-only merge for latest | Test catches encounter-order dependency |
| T23 | Revisions 2,1,3 arrive out of order | Revision 3 selected |
| T24 | Same revision with differing content | Explicit conflict/tie-breaker policy |
| T25 | `LinkedHashMap::new` in toMap | Iteration follows insertion order |
| T26 | Null classifier key in groupingBy | Rejected/quarantined per contract |
| T27 | Mutable key changing `hashCode` after insert | Test catches broken lookup |
| T28 | Composite record GroupKey | No customer/currency confusion |
| T29 | `groupingBy(key)` | Values contain all occurrences |
| T30 | `groupingBy(key,counting())` | Each key holds its counter |
| T31 | Nested groupingBy | Two grouping levels accurate |
| T32 | groupingBy custom summaryCollector | Avoids unnecessary raw lists |
| T33 | `partitioningBy` with all items true | False key still has empty/zero downstream result |
| T34 | `partitioningBy(predicate,counting())` | True and false counts accurate |
| T35 | Three business states | Enum classifier used instead of misleading boolean |
| T36 | Downstream `mapping` customer IDs | Accurate set per currency |
| T37 | Downstream `filtering` with zero paid items | Group retained with count 0 |
| T38 | Upstream `filter` before groupingBy | Group with no matching items absent |
| T39 | Downstream `flatMapping` tags | Accurate tags per customer |
| T40 | `collectingAndThen(toList,List::copyOf)` | Unmodifiable list |
| T41 | Outer Map around immutable downstream list | Outer Map not assumed immutable automatically |
| T42 | `counting` on 6 occurrences | Count=6 before dedup |
| T43 | `counting` on 5 unique events | Count=5 after dedup |
| T44 | `summingInt` with positive numbers | Sum accurate within range |
| T45 | `Math.addExact` on overflow | Throws error instead of silent wrap |
| T46 | `summarizingInt` on 3,7,9,11 | Count=4, sum=30, min=3, max=11 |
| T47 | `teeing` min/max | MinMax(3,11) |
| T48 | `teeing` empty input with `orElseThrow` | Exception per policy |
| T49 | Two partials with averages 100 and 10 of different sizes | Global average=19, not 55 |
| T50 | BigDecimal sum per currency | No binary `double` error |
| T51 | Example source 6 occurrences with e2 replay | Unique events=5 |
| T52 | GroupKey(A,USD) | Count=2, sum=17.50 |
| T53 | Example GroupKey count | 4 groups |
| T54 | Example USD | 25.00 |
| T55 | Example EUR | 3.00 |
| T56 | Sum of group counts | 5 |
| T57 | Supplier returning a mutable singleton | Test catches shared-state race |
| T58 | Supplier creating fresh Stats | Independent partials |
| T59 | Accumulator receives one valid record | Count/sum increment accurately |
| T60 | Map combiner using only `putAll` on shared keys | Test catches lost partial |
| T61 | Stats combiner merges two partials | Accurate count/sum |
| T62 | Finisher returns immutable Summary | No mutable accumulator leaked |
| T63 | Identity law with empty Stats | Equivalent result |
| T64 | Associativity across multiple combiner trees | Equivalent result |
| T65 | Using subtraction as combiner | Test catches non-associativity |
| T66 | Collector wrongly declaring CONCURRENT | Race/contract violation caught |
| T67 | UNORDERED when business needs first-seen | Order-semantics error caught |
| T68 | Wrong IDENTITY_FINISH when A differs from R | Type/semantic conflict caught |
| T69 | Sequential and parallel on same sample | Identical business summary |
| T70 | `groupingByConcurrent` | Accurate per-key counts, no order reliance |
| T71 | `toConcurrentMap` with null | Null rejected |
| T72 | `parallelStream.forEach` mutating shared ArrayList | Test catches thread-safety bug |
| T73 | ConcurrentHashMap multi-key updates | No atomic multi-key transaction promised |
| T74 | Group cardinality K near N | State/heap budget warning |
| T75 | One hot key dominating input | Skew and merge contention measured |
| T76 | `toList` on very large source | Materialization risk detected |
| T77 | `collect` on `Files.lines` | TWR closes file even when collect fails |
| T78 | Calling `count` then `collect` on same Stream | Reuse rejected |
| T79 | Polling timeout on unbounded source | Not treated as EOF to finalize entire job |
| T80 | Late event updating old window | Snapshot revision v2 replaces v1 cleanly |
| T81 | CDC UPDATE replay | Delta not applied twice |
| T82 | UPDATE changing key from A to B | Retract old, apply new |
| T83 | DELETE after aggregate | Contribution retracted |
| T84 | Source checkpoint before external effect then crash | Lost-effect risk detected |
| T85 | Sink commit before checkpoint then crash | Idempotent replay |
| T86 | Partial emitted twice | Stable partial ID prevents double merge |
| T87 | Summing local distinct counts with overlapping IDs | Overcount detected |
| T88 | Concatenating locally sorted TreeMaps from workers | Global sorted order not assumed |
| T89 | Dedup TTL shorter than replay horizon | Duplicate risk detected |
| T90 | Matching grand total with wrong event IDs | Identity reconciliation detects mismatch |
| T91 | Merging USD/EUR into one GroupKey lacking currency | Currency mixing caught |
| T92 | Source snapshot changes between retries | Source version/checksum mismatch caught |
| T93 | Partial committed but task reports failure | Cleanup does not delete referenced output |
| T94 | Worker rebalance between collect and publish | Fencing/checkpoint maintains consistency |
| T95 | Report has right count but wrong payload fingerprint | Audit detects conflict |

### 21.1. Invariants Used in the Example

With 6 source occurrences, where exactly one occurrence of `e2` is a duplicate:

\[
N_{\mathrm{occurrences}}
=
N_{\mathrm{uniqueLogical}}
+
N_{\mathrm{duplicateOccurrences}}
=
5+1=6.
\]

Assuming each valid logical event is assigned to **exactly one GroupKey** (no join fanout, `flatMap`, or hopping windows):

\[
N_{\mathrm{uniqueLogical}}
=
\sum_{\mathrm{groups}} count(group)
=
2+1+1+1=5.
\]

By currency:

\[
sum_{\mathrm{USD}}=25.00,\qquad
sum_{\mathrm{EUR}}=3.00.
\]

Do not add USD + EUR without an exchange rate and conversion policy. Reconcile by event identity, customer/currency/amount, and source snapshot, not by grand total alone—one missing event and one duplicate event of the same amount can leave the grand total unchanged.

### 21.2. Testing a Custom Collector Across Different Partitionings

To verify the contract without relying on a single execution schedule:

1. Collect sequentially over the entire input.
2. Collect in parallel over the same input and assert invariants.
3. Split the input into 2, 3, and 5 partitions; collect partials and merge them using different trees.
4. Test empty/singleton inputs, nulls, duplicates, and conflicting payloads.
5. For floating-point numbers, specify tolerance/rounding; for `BigDecimal`, enforce scale/precision policies.
6. Verify that collector characteristics do not falsely claim thread safety, ordering, or identity finish.
7. Measure heap/GC and combiner overhead at realistic N and K.
8. Fault-inject crashes/replays after external publication and verify idempotency.

### 21.3. Evaluating All Three Axes

| Axis | Verification Question |
| --- | --- |
| Computation correctness | Are groups, sum/count, duplicates, ordering, nulls, and merges right? |
| Resources and performance | Are Map/List bounded, avoiding RAM, queue, FD, or DB pool exhaustion? |
| Recovery and final result | Are checkpoint/replay, partial IDs, output versions, and sink commits consistent? |

A collector whose sums are right in every unit test can still fail **exactly-once business effects** if output is published twice after a retry. Conversely, an idempotent output can still be wrong if the combiner drops partials.

## 22. Applied Exercise and Pre-Deployment Checklist

A commercial system in the `DATA_PROCESSING` module has:

~~~text
Kafka payments + CSV backfill + Orders CDC
  -> validate / normalize
  -> dedup logical events
  -> join dimension Orders
  -> collect group summaries
  -> publish snapshot report and DB ledger
  -> checkpoint source/state
~~~

Assumptions:

- CSV has 10 million rows; Kafka receives 8,000 events/s with crash replays.
- Data contains both exact duplicate IDs and duplicate IDs with differing amounts.
- One customer generates 60% of events; the number of distinct customers can be very large.
- CDC UPDATE can move an order between two customers or business dates.
- Reports are grouped by `customerId/currency/windowStart`, requiring late corrections.
- The job can scale from 4 to 8 workers, with partial retries and rebalances.
- The sink DB has rate limits; results must neither lose nor duplicate business effects.

### 22.1. Design Exercise

1. Choose whether each step should use `toList`, `toMap`, `groupingBy`, or a custom Collector, and explain why.
2. Define `Payment`, `GroupKey`, and `Summary` as Java records along with canonical key rules.
3. Use `toMap` with scoped event identity to accept exact duplicates and flag conflicts.
4. Write a count/sum collector returning an immutable `Summary`; prove identity and associativity.
5. Use downstream `mapping` to obtain distinct customers per currency.
6. Compare `groupingBy` raw lists versus `groupingBy` downstream counting/summary in terms of RAM.
7. Use `collectingAndThen` to return an unmodifiable result when required by business logic.
8. Contrast upstream `filter` and downstream `filtering` when retaining groups with `count=0`.
9. Use `teeing` to compute two metrics in one pass, defining empty-input behavior.
10. Test `parallelStream`; measure results, memory, and combiner overhead.
11. Identify where to use `groupingByConcurrent` versus where encounter order must be preserved.
12. For large source files, switch to bounded micro-batches and close I/O Streams with try-with-resources.
13. Design partial merges by stable ID so retries do not double-add.
14. For CDC UPDATE/DELETE, describe retract-old/add-new and report revisions.
15. When a worker changes ownership after a rebalance, specify state, checkpoint, and fencing.
16. Reconcile IDs, counts, amounts, and currencies after a crash/partial replay.

### 22.2. Implementation Checklist

- [ ] Identified `collect` as a terminal operation; Stream is consumed only once.
- [ ] Chosen the exact output needed (List/Set/Map/String/summary), not defaulting to List.
- [ ] Decided whether to retain occurrences or dedup logical events by ID.
- [ ] Configured `toMap` duplicate-key policy (throw/merge/latest/conflict) per business rules.
- [ ] Included customer, currency, time-window, and required scope in grouping keys.
- [ ] Avoided mutable objects whose hash/equality changes as GroupKeys.
- [ ] Distinguished Map/Set iteration order from encounter order and global order.
- [ ] Avoided relying on unpromised mutability/concrete types from `Collectors.toList`.
- [ ] Avoided confusing `Stream.toList` with `Collectors.toList`/`toUnmodifiableList`.
- [ ] Defined explicit reject/quarantine policies for null/invalid inputs.
- [ ] Avoided collecting full rows into a per-key List when only count/sum is needed.
- [ ] Merged averages from `(sum,count)` rather than averaging averages.
- [ ] Used `BigDecimal` or appropriate integer minor units for money without mixing currencies.
- [ ] Built custom Collector suppliers that return independent containers.
- [ ] Kept accumulators and combiners complete and free of external side effects.
- [ ] Prevented finishers from leaking mutable internal state when immutable output is required.
- [ ] Tested identity/associativity across multiple partition trees.
- [ ] Avoided misdeclaring `CONCURRENT`/`UNORDERED`/`IDENTITY_FINISH` against contract.
- [ ] Avoided `reduce` with mutable identity or parallel `forEach` into a shared `ArrayList`.
- [ ] Estimated heap/cardinality K/N and max group size before materializing.
- [ ] Handled large sources with bounded batches/partial state rather than keeping everything in RAM.
- [ ] Closed I/O-backed Streams via try-with-resources.
- [ ] Handled unbounded streaming with windows, state TTL, and backpressure instead of waiting to collect the entire source.
- [ ] Handled CDC UPDATE/DELETE with before/after images, retractions, and correction strategies.
- [ ] Assigned stable identities to partial results to prevent double merging on retry.
- [ ] Supported distributed group-by with repartition/merge and plan versions.
- [ ] Designed source checkpoints and external sink commits separately.
- [ ] Ensured crash recovery replay uses idempotent publication/effect ledgers.
- [ ] Instrumented keys/cardinality, hot keys, heap/GC, source lag, and collector failures.
- [ ] Tested duplicates/conflicts, nulls, ordering, parallelism, empty inputs, overflow, and replay.
- [ ] Reconciled identities, counts/sums, currencies, and snapshot/versions rather than only grand totals.
- [ ] Avoided claiming "exactly-once" without clearly defining source/state/sink guarantees.

**Conclusion:** `collect` is a **terminal operation for gathering data according to a contract**; it can produce a `List`, `Set`, `Map`, string, or domain summary rather than merely turning a Stream into a list. `Collector` expresses four steps—**supplier → accumulator → combiner → finisher**—to organize grouping, counting, summing, deduplication, and merging partials, which is especially crucial when a Stream runs in parallel. In `DATA_PROCESSING`, choosing the right collector must go hand in hand with **business-accurate group keys, duplicate/conflict policies, valid merge algebra, memory bounds, batch/streaming/distributed handling, and post-replay reconciliation**. Completing `collect` inside the JVM **does not mean** data has been committed or external side effects executed once; those guarantees require dedicated checkpointing, idempotency, and output transaction protocols.
