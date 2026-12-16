# Preserving Order, Changing Order, and Their Impact on Result Meaning

Imagine a system receiving six events from customer orders. A **SHIPPED** event arrives before **CREATED** because the network replayed an older message. A **PAID** event arrives twice. If the application treats "the last element in the list" as the newest status, or blindly chains `distinct` and `limit`, it can generate an incorrect report.

In functional programming, collection transformations such as `map`, `filter`, `flatMap`, `distinct`, `sorted`, `groupBy`, `fold`, and `reduce` compose into readable pipelines. Yet every transformation carries its own **ordering contract**: some preserve input order; some actively impose a new order; some preserve order only under specific conditions; and some return structures with **no ordering commitment**.

**Ordering is not merely cosmetic.** It can determine:

- Which record wins as "first," "last," or "latest."
- The output of `limit(10)` and pagination.
- The contents of a joined string, audit log, or processing queue.
- Which element survives deduplication.
- Output reproducibility under parallel execution.
- Which failure surfaces first in a fail-fast validation flow.

This lesson belongs to the **Collection Transformations** chapter of the **`FUNCTIONAL_PROGRAMMING`** module. It extends pure functions, immutable data, higher-order functions, and composition to the question: **which values does a pipeline transform, in what order, and does the outcome preserve the intended business meaning?** Examples use **Java 17**, connecting with algebraic laws, side effects, Functors/Monads, and trade-offs between readability and performance.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **encounter order**, **iteration order**, **sort order**, **business event time**, and **execution order**.
- Identify ordering contracts of `List`, `LinkedHashSet`, `HashSet`, `TreeSet`, `LinkedHashMap`, and `TreeMap` in Java 17.
- Explain when `Stream.map`, `filter`, and `flatMap` preserve order, and how `sorted` creates a new order.
- Distinguish `distinct` (`equals/hashCode`) from business-key deduplication; understand when the first-appearing record wins.
- Reason about **operator placement**: `sorted().limit(n)` differs from `limit(n).sorted()`; `distinct().limit(n)` can differ from `limit(n).distinct()`.
- Know when to choose `findFirst`, `findAny`, `forEachOrdered`, `anyMatch`, or a loop with an explicit exit condition.
- Explain `unordered()` as **relaxing an ordering constraint**, not random shuffling.
- Choose the right collector when requirements demand **key ordering**, **in-group element ordering**, **uniqueness by key**, or **immutable structures**.
- Use comparators with **tie-breakers** for deterministic output; spot sort stability subtleties and comparators returning 0 for unequal items.
- Distinguish "last event received" from "event with the latest business timestamp."
- Understand why `reduce` associativity does not imply commutativity, and why order affects string concatenation, floating-point math, and record selection policies.
- Design **pure, ordered, testable** pipelines in Java 17.
- Write JUnit 5 tests checking deduplication winners, tie-breaks, group order, top-N, ordered parallel streams, and boundary cases.
- Evaluate when preserving order increases parallel stream overhead, and when correctness must never be traded for throughput.

## 2. First, Specify Which "Order" You Mean

Within a single pipeline, the word "order" can refer to very different things.

| Concept | Question | Example |
| --- | --- | --- |
| **Encounter order** | In what sequence does a Stream source supply values? | List `[A,B,C]` |
| **Iteration order** | In what sequence does iterating a collection yield items? | `LinkedHashSet` by insertion |
| **Sort order** | How does a comparator arrange items? | Price ascending, then SKU |
| **Event time** | When did the event actually occur? | `occurredAt` on a message |
| **Arrival/ingestion order** | In what sequence did the system receive the message? | `sourceIndex` or log sequence |
| **Execution order** | When do callbacks run across threads? | `parallelStream()` |
| **Output order** | In what sequence are results displayed or emitted? | Invoice line items |

These are not interchangeable.

### 2.1. Encounter Order Is a Property of Both Source and Pipeline

Example:

```java
List<String> source =
        List.of("B", "A", "C");

List<String> output = source.stream()
        .map(String::toLowerCase)
        .toList();

// [b, a, c]
```

A `List` has positional ordering, so its Stream carries **encounter order**. `map` transforms each item without rearranging its position in this output.

Conversely, a Stream from a `HashSet` carries no guaranteed encounter order. Never take one observed printout from a `HashSet` and codify it as a system contract.

### 2.2. Chronological Order Does Not Automatically Match Arrival Order

Suppose the system receives:

```text
Arrival 0: PACKED   at 10:03
Arrival 1: SHIPPED  at 10:04
Arrival 2: CREATED  at 10:01
```

The last item by **arrival order** is `CREATED`, whereas the latest state by **event time** is `SHIPPED`. Defining "latest" requires clarifying:

- Latest by **occurrence timestamp**?
- Latest by **system ingestion order**?
- Latest by **authoritative source sequence**?
- When timestamps tie, is there a **reliable tie-breaker**?

`sorted` with an explicit comparator enforces **one** chosen meaning; it cannot invent business semantics on its own.

### 2.3. Execution Order Need Not Equal Result Order

In parallel Streams, callbacks can run across multiple threads and finish out of encounter order. Even so, certain terminal operations preserve result order on ordered sources.

For instance, `stream().parallel().map(f).toList()` on an encounter-ordered `List` must preserve **result positions in encounter order** when the mapper is pure, even though `f` runs in arbitrary execution order across elements.

Never use `println` inside `map` to judge the ordering of `toList()`: you are observing **effect execution order**, not output value order.

## 3. What Do Java 17 Collections Guarantee?

| Collection / Source | Notable Ordering Contract |
| --- | --- |
| `ArrayList`, `List.of(...)` | Positional order by index |
| `LinkedList` | Positional order; `get(i)` has different cost characteristics from `ArrayList` |
| `LinkedHashSet` | Insertion order |
| `HashSet` | **No guarantee** on iteration order |
| `TreeSet` | Ordered by comparator or natural ordering |
| `LinkedHashMap` | Insertion order by default; access-order configurable on construction |
| `HashMap` | **No guarantee** on iteration order |
| `TreeMap` | Keys ordered by comparator or natural ordering |
| `Map.of(...)`, `Set.of(...)` | **No guarantee** on iteration order |
| `List.copyOf(...)` | Preserves list positions, returns unmodifiable list |
| `Set.copyOf(...)`, `Map.copyOf(...)` | Returns unmodifiable structure, **does not guarantee** source insertion order |
| `Stream.toList()` | Returns unmodifiable list preserving encounter order **if stream has encounter order** |
| `Collectors.toList()` | Collects into a `List`; makes no contract on concrete type or mutability |
| `Collectors.toSet()` | Makes no guarantee on `Set` type or iteration order |

### 3.1. `HashSet` Does Not Guarantee "Random Order" Either

`HashSet` has no ordering contract. On one machine or run, you might observe identical iteration order repeatedly; that **never makes it a guaranteed contract**.

Never write tests like:

```java
assertEquals(
        List.of("A", "B", "C"),
        new ArrayList<>(hashSet)
);
```

when the requirement is merely a **set of elements**. If A-B-C order is genuinely required, use an ordered source or sort with an explicit comparator.

### 3.2. `LinkedHashSet` Keeps First Appearance in Insertion Order

```java
var seen = new java.util.LinkedHashSet<String>();

seen.add("B");
seen.add("A");
seen.add("B");
seen.add("C");

System.out.println(seen);
// [B, A, C]
```

The second `"B"` does not reposition the entry; `"B"` stays at its initial position. This fits **unique-in-encounter-order** semantics nicely.

Still, `LinkedHashSet` detects duplicates using element `equals`/`hashCode`, not an arbitrary nested field like `eventId` or `sku`.

### 3.3. `TreeSet` Can Merge Unequal Values Under Its Comparator

```java
var sorted = new java.util.TreeSet<String>(
        String.CASE_INSENSITIVE_ORDER
);

sorted.add("book");
sorted.add("BOOK");

System.out.println(sorted.size()); // 1
```

Because the comparator returns `0`, `TreeSet` treats both strings as equivalent in set ordering, even though `String.equals` distinguishes case. That is a domain trade-off you must recognize.

When identity criteria differ from display sorting criteria, **deduplicate by identity key first**, then **sort with a display comparator**—avoid letting an incomplete comparator silently dictate record identity.

## 4. Pipeline Over an Encounter-Ordered List

Given:

```java
List<Integer> source =
        List.of(5, 2, 5, 1, 4);
```

### 4.1. `map` Preserves Positional Order

```java
var doubled = source.stream()
        .map(x -> x * 2)
        .toList();

// [10, 4, 10, 2, 8]
```

`map` replaces the **value** at each slot; the output follows the ordered source sequence once materialized.

### 4.2. `filter` Drops Items While Keeping Relative Order

```java
var odd = source.stream()
        .filter(x -> x % 2 != 0)
        .toList();

// [5, 5, 1]
```

`filter` does not sort surviving elements. On an ordered stream, retained items keep their **relative encounter order**.

### 4.3. `flatMap` Expands One Element into Many

```java
var letters = List.of("ab", "cd").stream()
        .flatMap(text ->
                text.chars()
                        .mapToObj(code -> String.valueOf(
                                (char) code
                        ))
        )
        .toList();

// [a, b, c, d]
```

Here both outer and inner streams are ordered. The output concatenates children of `"ab"` followed by `"cd"`.

If the callback yields **unordered** child streams or reads unordered sources, positional ordering is no longer preserved as in a list.

### 4.4. `peek` Is Not a Guaranteed Effect Mechanism

```java
var result = source.stream()
        .peek(x -> System.out.println("Observed " + x))
        .map(x -> x * 2)
        .toList();
```

`peek` aids debugging/observation, yet Streams are lazy and allowed to elide element invocations when permitted by terminal optimizations. **Never place emails, charges, or mandatory audit writes in `peek`/`map` and treat output order as proof every effect ran once.**

## 5. `distinct`: Ordering and "Which Record Survives?"

On an ordered stream:

```java
List<String> source =
        List.of("B", "A", "B", "C", "A");

var unique = source.stream()
        .distinct()
        .toList();

// [B, A, C]
```

`distinct` relies on `Object.equals`. On an **ordered stream**, it retains the **first-appearing** element per equivalence class and preserves encounter order among survivors.

### 5.1. For Objects, Whole-Object Equality Differs from Key Equality

Suppose:

```java
record Product(String sku, long priceVnd) {}

var a = new Product("BOOK", 100_000L);
var b = new Product("BOOK", 120_000L);
```

`a.equals(b)` is false because `priceVnd` differs. Hence:

```java
List.of(a, b).stream()
        .distinct()
        .toList();
```

keeps **both** records under record equality.

If business rules require uniqueness per SKU, specify an **explicit identity key**. Options:

- Build a `Map<Sku,Product>` with a selection policy.
- Loop with `LinkedHashMap.putIfAbsent` to keep the first seen.
- Use `Map.merge` to keep the latest according to an explicit comparator.
- Use a key-deduplicating collector.

Avoid using a stateful `Predicate` backed by an external `HashSet` inside `stream.filter(...)`, especially in parallel streams—it has side effects and produces nondeterministic results.

### 5.2. `distinct` on an Unordered Stream

When the source is unordered or `.unordered()` was called, `distinct` still removes duplicates under `equals`, yet makes **no promise of picking the "first" representative** along any order the API no longer commits to.

This is fine when all equal representatives are interchangeable. It is **unacceptable** if deduplication doubles as selecting "the authoritative first record."

### 5.3. "First Seen" and "Latest Version" Are Distinct Requirements

- **First seen:** retains whichever record arrived first in arrival order (`LinkedHashMap.putIfAbsent`).
- **Latest:** retains the highest timestamp/sequence record (requires a time comparator or merge rule).
- **Last seen:** retains whichever record arrived last in arrival order (updates map entry while scanning, keeping careful track of output order).
- **Highest priority:** uses a priority comparator, independent of time.

No single `distinct` satisfies all four.

## 6. `sorted` Imposes a New Order, Requiring Tie-Breakers

```java
List<String> codes =
        List.of("PEN", "BOOK", "BAG");

var sorted = codes.stream()
        .sorted()
        .toList();

// [BAG, BOOK, PEN]
```

`sorted` imposes natural ordering or comparator ordering rather than keeping source positions.

### 6.1. Comparators Must Make Business Sense

Sorting events by time:

```java
Comparator<Event> byTime =
        Comparator.comparing(Event::occurredAt);
```

treats two events sharing the **same timestamp** as order-tied, even when they represent distinct events.

To guarantee **deterministic output across runs**, add appropriate tie-breakers:

```java
Comparator<Event> deterministic =
        Comparator.comparing(Event::occurredAt)
                .thenComparingInt(Event::sourceIndex)
                .thenComparing(Event::eventId);
```

This signature illustrates `Event`, defined in full in Section 16.

**Tie-breakers must be authoritative.** If `sourceIndex` is merely local to a single batch, it cannot impose global order across shards. Global ordering requires an authoritative cross-system sequence contract.

### 6.2. Stable Sort Preserves Tied Elements' Order Only on Ordered Sources

Java's `List.sort` is stable. `Stream.sorted` is likewise **stable for ordered streams**: when the comparator returns 0, items keep their original encounter order.

Example:

```java
record Row(String id, int group) {}

var rows = List.of(
        new Row("A", 1),
        new Row("B", 2),
        new Row("C", 1)
);

var sorted = rows.stream()
        .sorted(Comparator.comparingInt(Row::group))
        .toList();

// [A(group=1), C(group=1), B(group=2)]
```

`A` and `C` share group 1; on an ordered stream, `A` precedes `C`.

**However**, if the source is unordered, sort stability cannot recover an encounter order that never existed. Whenever deterministic order matters, **define explicit tie-breakers** instead of leaning solely on "stable sort."

### 6.3. Avoid Overflowing or Contract-Breaking Comparators

Never write:

```java
Comparator<Event> bad =
        (a, b) -> a.sourceIndex() - b.sourceIndex();
```

because `int` subtraction can overflow. Write:

```java
Comparator<Event> safe =
        Comparator.comparingInt(Event::sourceIndex);
```

For `Instant`, use `Comparator.comparing(Event::occurredAt)`. For accented text and natural languages, Unicode code-point order or `String.CASE_INSENSITIVE_ORDER` rarely matches **linguistic/cultural collation**: use a configured `Locale` `Collator` paired with a deterministic tie-breaker when needed.

## 7. Operator Order Changes Results

Two pipelines containing the exact same stages in swapped positions are **not necessarily equivalent**.

### 7.1. `sorted().limit(n)` Differs from `limit(n).sorted()`

Given:

```java
List<Integer> values =
        List.of(9, 1, 7, 3);

var smallestTwo = values.stream()
        .sorted()
        .limit(2)
        .toList();

// [1, 3]
```

Conversely:

```java
var firstTwoThenSort = values.stream()
        .limit(2)
        .sorted()
        .toList();

// [1, 9]
```

The first pipeline finds the **two smallest values**. The second sorts **the first two arriving elements**. Both compile, yet express different business requirements.

### 7.2. `distinct().limit(n)` Differs from `limit(n).distinct()`

```java
List<Integer> values =
        List.of(2, 2, 3, 4);

var firstTwoUnique = values.stream()
        .distinct()
        .limit(2)
        .toList();

// [2, 3]
```

```java
var uniqueAmongFirstTwo = values.stream()
        .limit(2)
        .distinct()
        .toList();

// [2]
```

If an API asks for the **first two distinct values**, deduplicate **before** `limit`. If it asks for "distinct codes among the first two arriving records," place `limit` first.

### 7.3. `filter` and `limit` Are Not Freely Commutative

```java
List<Integer> values =
        List.of(1, 2, 4, 6);

var firstTwoEven = values.stream()
        .filter(n -> n % 2 == 0)
        .limit(2)
        .toList();

// [2, 4]
```

```java
var evenAmongFirstTwo = values.stream()
        .limit(2)
        .filter(n -> n % 2 == 0)
        .toList();

// [2]
```

One asks for **up to 2 matching elements**; the other inspects **only the first 2 source elements**.

### 7.4. Check Safety Before Swapping `map` and `filter`

If `filter` relies on original fields, you cannot move it after a `map` that discards those fields.

Example:

```java
record Customer(String id, boolean active) {}

var ids = customers.stream()
        .filter(Customer::active)
        .map(Customer::id)
        .toList();
```

Once `map(Customer::id)` runs, only `String`s remain; `active` is gone.

Even when types still align, **non-commuting** transformations must be proven equivalent rather than swapped blindly.

## 8. `skip`, `limit`, and Pagination

Index-based pagination usually looks like:

```java
var page = records.stream()
        .sorted(comparator)
        .skip(offset)
        .limit(pageSize)
        .toList();
```

For stable pagination, guarantee:

- `comparator` defines a **total deterministic order** with no ties.
- `offset` and `pageSize` are non-negative and overflow-safe.
- The underlying dataset **does not mutate unpredictably** between page fetches.
- Snapshots or version pins preserve consistency when needed.
- Database pagination includes an explicit **`ORDER BY`** ending in a unique tie-breaker column.

### 8.1. Never Omit `ORDER BY` Because "The Database Always Returns Stable Rows"

`SELECT ... LIMIT 20 OFFSET 20` **without `ORDER BY`** provides no dependable logical order. Even if tests happen to repeat an order locally, query plans, indexes, concurrent writes, or upgrades will break it.

Under continuous writes, offset pagination can still **skip or duplicate rows** across pages. Keyset/cursor pagination over deterministic composite keys with snapshot isolation is often safer.

### 8.2. `limit` on Ordered Parallel Streams Incurs Overhead

Obtaining the **exact first `n` elements** in encounter order requires coordination and buffering across parallel workers.

When the requirement accepts **any `n` elements**, relaxing order may cut overhead on some workloads—but that **changes semantics** and must be explicitly authorized.

## 9. `takeWhile`, `dropWhile`, and `filter` Are Not Identical

Java 9+ provides `takeWhile` and `dropWhile`.

Given:

```java
List<Integer> values =
        List.of(1, 2, 5, 3, 1);
```

```java
var taken = values.stream()
        .takeWhile(x -> x < 5)
        .toList();

// [1, 2]
```

On an ordered stream, `takeWhile` takes the **longest prefix** matching the predicate and stops at the first failure. Unlike:

```java
var filtered = values.stream()
        .filter(x -> x < 5)
        .toList();

// [1, 2, 3, 1]
```

On an ordered stream, `dropWhile` discards the **longest matching prefix** and keeps everything afterward:

```java
var dropped = values.stream()
        .dropWhile(x -> x < 5)
        .toList();

// [5, 3, 1]
```

### 9.1. Prefixes Lose Meaning on Unordered Streams

On unordered sources, the API permits `takeWhile` or `dropWhile` to select subsets differing from positional intuition because no encounter order defines a unique prefix.

If business logic reads "process logs up to the first STOP record," **guarantee log ordering first**—never relax encounter order casually for optimization.

## 10. `findFirst`, `findAny`, `anyMatch`, and "First"

### 10.1. `findFirst`

```java
Optional<Integer> firstEven =
        List.of(5, 2, 4).stream()
                .filter(x -> x % 2 == 0)
                .findFirst();

// Optional[2]
```

On an ordered stream, `findFirst` returns the **first matching item** in encounter order.

### 10.2. `findAny`

```java
Optional<Integer> anyEven =
        List.of(5, 2, 4).parallelStream()
                .filter(x -> x % 2 == 0)
                .findAny();
```

`findAny` may return **any** matching element, such as `2` or `4`. Even if it often yields one value on a given machine, it makes no "first element" promise.

Use `findAny` when **every qualifying candidate is equally acceptable**. If selecting a record drives billing or entitlement, use `findFirst` on an ordered stream or an explicit selection rule.

### 10.3. `anyMatch` and `allMatch` Short-Circuit

```java
boolean hasLarge = List.of(1, 7, 3).stream()
        .anyMatch(x -> x > 5);

// true
```

`anyMatch` selects no object; it returns an **existence boolean**. Never assume callbacks execute once per item or in loop order across execution modes.

On an empty stream, `anyMatch` returns `false` and `allMatch` returns `true` (vacuous truth); treat that as a logical contract, not a bug.

## 11. `forEach` and `forEachOrdered` When Effects Are Actually Needed

```java
List<String> values = List.of("A", "B", "C");

values.parallelStream()
        .forEach(System.out::println);
```

In parallel execution, print line order is **unpredictable**.

If encounter order output is mandatory:

```java
values.parallelStream()
        .forEachOrdered(System.out::println);
```

`forEachOrdered` respects encounter order when present, at the cost of coordinating execution and limiting parallelism.

### 11.1. Do Not Confuse Ordered Printing with Transactional Correctness

`forEachOrdered` controls **action invocation order**, not transactions, idempotency, retries, or rollbacks.

In invoice dispatch, a cleaner testable architecture is:

```text
Core: source → immutable List<InvoiceLine> in exact order

Shell: iterate List and persist/publish with proper
       checkpoints, retries, and idempotency
```

Achieving exactly-once external delivery relies on system architecture and protocols, not `forEachOrdered`.

## 12. `unordered()` Relaxes Constraints—It Does Not Shuffle

```java
var output = List.of(3, 1, 2).parallelStream()
        .unordered()
        .distinct()
        .toList();
```

`unordered()` frees the pipeline from **preserving encounter order**. It **does not shuffle elements** or pick random orders across runs.

Stateful stages like `distinct`, `limit`, and `takeWhile` can sometimes run lighter on unordered streams since they need not coordinate exact prefixes or first representatives.

### 12.1. When Can Order Be Relaxed?

Example requirement:

```text
Count unique SKUs in the collection,
regardless of which SKU appears first.
```

When only cardinality matters and equal representatives are interchangeable, unordered evaluation can fit cleanly.

### 12.2. When Must Order Never Be Dropped?

- Picking the **first event** in a sequence.
- Building ordered audit trails.
- Enforcing **first-writer-wins**.
- Selecting **top-N** with tie-breakers.
- Key/cursor pagination.
- Running stateful transitions sensitive to prior events.
- Non-commutative reductions where encounter order is part of the contract.

Changing `stream()` to `parallelStream().unordered()` is a **business and operational decision**, never an automatic safe optimization.

## 13. Grouping: Group Order Differs from Within-Group Order

Suppose the source is:

```text
(order=O1, event=A)
(order=O2, event=B)
(order=O1, event=C)
```

We want:

```text
O1 → [A, C]
O2 → [B]
```

Two distinct orders exist:

1. **Order of group keys:** O1 before O2?
2. **Order of elements within each group:** A before C?

### 13.1. Default `Collectors.groupingBy` Does Not Promise Ordered Maps

```java
Map<String, List<Event>> groups =
        events.stream().collect(
                java.util.stream.Collectors.groupingBy(
                        Event::orderId
                )
        );
```

By default, no **concrete Map class** or **key iteration order** is guaranteed.

To preserve first-seen key insertion order during sequential traversal:

```java
Map<String, List<Event>> groups =
        events.stream().collect(
                java.util.stream.Collectors.groupingBy(
                        Event::orderId,
                        java.util.LinkedHashMap::new,
                        java.util.stream.Collectors.toList()
                )
        );
```

For an ordered sequential `List` stream:

- `LinkedHashMap` iterates keys in **first-insertion order**.
- `Collectors.toList()` appends per-group events in pipeline encounter order.
- Returned Maps/Lists **may be mutable**; snapshot them if callers expect immutability.

### 13.2. Sorted-Key Grouping Differs from First-Seen Grouping

For ascending sorted keys, choose `TreeMap`:

```java
Collectors.groupingBy(
        Event::orderId,
        java.util.TreeMap::new,
        Collectors.toList()
)
```

Keys now follow **comparator/natural order** rather than arrival order.

Pick `LinkedHashMap` for arrival order and `TreeMap` for sorted keys—driven by the **output contract**, not habit.

### 13.3. `groupingByConcurrent` Has Different Semantics

`Collectors.groupingByConcurrent` supports concurrent grouping and is an **unordered collector**. When in-group element order is mandatory, never switch to concurrent grouping without reassessing semantics and testing.

Additionally, freezing an ordered map with `Map.copyOf(linkedHashMap)` **does not promise preserving iteration order**. Use a locally owned `LinkedHashMap` wrapped via `Collections.unmodifiableMap` when ordered iteration must remain intact.

## 14. `toSet`, `toMap`, and Ordering Traps

### 14.1. `Collectors.toSet()` Makes No Insertion-Order Guarantee

```java
var unique = List.of("B", "A", "B").stream()
        .collect(Collectors.toSet());
```

`unique`'s iteration order is unspecified. To preserve first appearance:

```java
var uniqueInOrder = List.of("B", "A", "B").stream()
        .collect(Collectors.toCollection(
                java.util.LinkedHashSet::new
        ));

// Iterates B then A
```

### 14.2. `Collectors.toMap` Requires a Duplicate-Key Policy

```java
record Product(String sku, long price) {}

List<Product> products = List.of(
        new Product("BOOK", 100_000L),
        new Product("BOOK", 120_000L)
);
```

Calling:

```java
products.stream().collect(Collectors.toMap(
        Product::sku,
        Product::price
));
```

throws `IllegalStateException` on duplicate keys under the two-argument overload.

That can be **desirable** when duplicate keys indicate corrupted data that should fail fast.

To pick the first:

```java
Map<String, Long> first = products.stream()
        .collect(Collectors.toMap(
                Product::sku,
                Product::price,
                (oldValue, newValue) -> oldValue,
                java.util.LinkedHashMap::new
        ));
```

To pick the last by encounter order:

```java
Map<String, Long> last = products.stream()
        .collect(Collectors.toMap(
                Product::sku,
                Product::price,
                (oldValue, newValue) -> newValue,
                java.util.LinkedHashMap::new
        ));
```

In **sequential ordered examples**, these express "first/last in source." Never apply them blindly to unordered streams or effectful merge functions; if choosing chronologically newest, **compare timestamps or sequences** instead of picking old/new blindly.

### 14.3. Overwriting a Value Does Not Move Its Key in `LinkedHashMap`

```java
var map = new java.util.LinkedHashMap<String, Integer>();

map.put("A", 1);
map.put("B", 2);
map.put("A", 3);

System.out.println(map.keySet());
// [A, B]
```

Under `LinkedHashMap`'s default **insertion-order** mode, updating an existing key **leaves key position unchanged**. Ordering by **most recent update** requires explicit design rather than expecting `put` to move keys.

Java 17 predates newer sequenced collection APIs; do not assume methods like `putLast` exist on Java 17 `LinkedHashMap`.

## 15. Reduction: Associative Operations Can Still Be Order-Sensitive

`reduce` requires an **associative** combiner so work can be grouped across subsets safely.

For string concatenation:

```text
("A" + "B") + "C" = "ABC"
"A" + ("B" + "C") = "ABC"
```

Concatenation is **associative**, yet **not commutative**:

```text
"A" + "B" = "AB"
"B" + "A" = "BA"
```

Hence two operations differ completely:

- **Re-parenthesizing** elements: valid by associativity.
- **Reordering** elements: alters meaning even when associative.

### 15.1. `Collectors.joining` Is Order-Sensitive

```java
String path = List.of("root", "src", "App.java")
        .stream()
        .collect(Collectors.joining("/"));

// root/src/App.java
```

Joining in another order yields a different path—not an operator flaw, because **paths are inherently ordered sequences**.

### 15.2. Floating-Point Arithmetic Changes Under Re-Grouping

`double` addition is not bitwise associative in general:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;   // 1.0
double right = a + (b + c);  // 0.0 on standard double
```

Intermediate rounding alters sums under re-association. Parallel reduction combines chunks in arbitrary groupings, demanding careful precision policies. In finance, use `BigDecimal` with explicit rounding rules and never treat parallel `double` sums as exact money.

### 15.3. State Transitions Are Not Orderless Set Sums

Suppose order states follow:

```text
CREATED → PAID → PACKED → SHIPPED
```

Sorting by status name or tossing events into a `HashSet` before reducing breaks causal sequences. Event sourcing demands **authoritative event sequences**, deduplication, and transition checks—never assume arrival order matches causal order unless guaranteed by the source.

An aggregation can be type-valid and associative while still yielding domain nonsense if inputs were improperly reordered.

## 16. Java 17 Program: Order Events Arriving Out of Chronological Order

We will build a program handling events along **two ordering axes**:

- `sourceIndex`: positional arrival order inside the ingested batch.
- `occurredAt`: business timestamp reported on each event.

An `eventId` may appear repeatedly due to retries. To resolve representatives:

- `firstSeenById` preserves the first arrival in the batch.
- `lastSeenById` keeps the last arrival in the batch while **preserving original key insertion position** in `LinkedHashMap`.
- `latestById` picks the newest `occurredAt`, breaking ties by `sourceIndex`.
- `chronological` sorts by event timestamp, then arrival batch index.
- `groupInEncounterOrder` preserves first-seen group key order and within-group event order.
- `latestForOrder` and `lastArrivalForOrder` can intentionally return **different results**.

### 16.1. Sample Dataset

| sourceIndex | eventId | orderId | occurredAt (UTC) | Action |
| ---: | --- | --- | --- | --- |
| 0 | E3 | O1 | 10:03 | PACKED |
| 1 | E4 | O1 | 10:04 | SHIPPED |
| 2 | E2 | O2 | 10:02 | PAID |
| 3 | E2 | O2 | 10:02 | PAID (redelivery) |
| 4 | E1 | O1 | 10:01 | CREATED |
| 5 | E5 | O2 | 10:05 | REFUNDED |

Assumptions:

- The second `eventId=E2` carries identical business content at a new `sourceIndex` due to redelivery.
- `sourceIndex` is **unique within this batch**, not a cross-system global sequence.
- `Instant` pins everything to an absolute UTC timeline independent of local machine timezones.
- State-transition validation is intentionally omitted; this lab studies **collection ordering and transformations**, not a full event-sourcing engine.

### 16.2. Transformation Flow Diagram

```mermaid
flowchart TD
    A["List<Event> in arrival order"] --> B["firstSeenById: LinkedHashMap.putIfAbsent"]
    A --> C["lastSeenById: LinkedHashMap.put"]
    A --> D["latestById: Map.merge + comparator"]
    A --> E["chronological: sorted(eventTime, sourceIndex, id)"]
    A --> F["groupInEncounterOrder: groupingBy + LinkedHashMap"]
    E --> G["Top N chronologically"]
    E --> H["Grouped in chronological order"]
    B --> I["First-wins: explicit policy needed"]
    C --> J["Last-arrival-wins: explicit policy needed"]
    D --> K["Latest-event-time-wins: explicit policy needed"]
```

Every branch returns **pure values** without sending emails or writing to databases. The application shell decides how to act on them.

### 16.3. Complete Standalone Source Code

Save as `CollectionOrderingDemo.java`:

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.stream.Collectors;

public final class CollectionOrderingDemo {

    private CollectionOrderingDemo() {}

    // =========================================================
    // 1. Immutable data types with clear input contracts.
    // =========================================================

    public enum Action {
        CREATED,
        PAID,
        PACKED,
        SHIPPED,
        REFUNDED
    }

    public record Event(
            String eventId,
            String orderId,
            Instant occurredAt,
            int sourceIndex,
            Action action
    ) {
        public Event {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(orderId, "orderId");
            Objects.requireNonNull(occurredAt, "occurredAt");
            Objects.requireNonNull(action, "action");

            if (!eventId.matches("[A-Z][A-Z0-9_-]{0,15}")
                    || !orderId.matches(
                            "[A-Z][A-Z0-9_-]{0,15}"
                    )
                    || sourceIndex < 0) {
                throw new IllegalArgumentException(
                        "Invalid event metadata"
                );
            }
        }

        public String label() {
            return eventId + ":" + action;
        }
    }

    // Chronological order + explicit tie-breakers.
    // Assumes sourceIndex is unique within a batch.
    public static final Comparator<Event> BY_EVENT_TIME =
            Comparator.comparing(Event::occurredAt)
                    .thenComparingInt(Event::sourceIndex)
                    .thenComparing(Event::eventId);

    // =========================================================
    // 2. Illustrative data: arrival != chronological.
    // =========================================================

    public static List<Event> sampleEvents() {
        return List.of(
                new Event(
                        "E3", "O1",
                        Instant.parse(
                                "2026-01-01T10:03:00Z"
                        ),
                        0, Action.PACKED
                ),
                new Event(
                        "E4", "O1",
                        Instant.parse(
                                "2026-01-01T10:04:00Z"
                        ),
                        1, Action.SHIPPED
                ),
                new Event(
                        "E2", "O2",
                        Instant.parse(
                                "2026-01-01T10:02:00Z"
                        ),
                        2, Action.PAID
                ),
                new Event(
                        "E2", "O2",
                        Instant.parse(
                                "2026-01-01T10:02:00Z"
                        ),
                        3, Action.PAID
                ),
                new Event(
                        "E1", "O1",
                        Instant.parse(
                                "2026-01-01T10:01:00Z"
                        ),
                        4, Action.CREATED
                ),
                new Event(
                        "E5", "O2",
                        Instant.parse(
                                "2026-01-01T10:05:00Z"
                        ),
                        5, Action.REFUNDED
                )
        );
    }

    // Snapshot input at each transformation boundary.
    // Reject null collection or null elements.
    private static List<Event> checked(List<Event> events) {
        return List.copyOf(
                Objects.requireNonNull(events, "events")
        );
    }

    public static List<String> labels(
            List<Event> events
    ) {
        return checked(events).stream()
                .map(Event::label)
                .toList();
    }

    // =========================================================
    // 3. Sorting creates a new chronological order.
    // =========================================================

    public static List<Event> chronological(
            List<Event> events
    ) {
        return checked(events).stream()
                .sorted(BY_EVENT_TIME)
                .toList();
    }

    public static List<Event> earliest(
            List<Event> events,
            long limit
    ) {
        if (limit < 0L) {
            throw new IllegalArgumentException(
                    "limit cannot be negative"
            );
        }

        return checked(events).stream()
                .sorted(BY_EVENT_TIME)
                .limit(limit)
                .toList();
    }

    // Intentionally differs from earliest: take prefix then sort.
    public static List<Event> sortFirstArrivals(
            List<Event> events,
            long limit
    ) {
        if (limit < 0L) {
            throw new IllegalArgumentException(
                    "limit cannot be negative"
            );
        }

        return checked(events).stream()
                .limit(limit)
                .sorted(BY_EVENT_TIME)
                .toList();
    }

    // =========================================================
    // 4. Three representative policies per eventId.
    // =========================================================

    // First record for each ID by arrival order.
    public static List<Event> firstSeenById(
            List<Event> events
    ) {
        Map<String, Event> selected =
                new LinkedHashMap<>();

        for (Event event : checked(events)) {
            selected.putIfAbsent(
                    event.eventId(), event
            );
        }

        return List.copyOf(selected.values());
    }

    // Last arriving record for each ID.
    // Key slot stays at first-insertion position.
    public static List<Event> lastSeenById(
            List<Event> events
    ) {
        Map<String, Event> selected =
                new LinkedHashMap<>();

        for (Event event : checked(events)) {
            selected.put(event.eventId(), event);
        }

        return List.copyOf(selected.values());
    }

    // Highest event time; ties break by highest sourceIndex
    // within the batch.
    public static List<Event> latestById(
            List<Event> events
    ) {
        Map<String, Event> selected =
                new LinkedHashMap<>();

        for (Event event : checked(events)) {
            selected.merge(
                    event.eventId(),
                    event,
                    (left, right) ->
                            BY_EVENT_TIME.compare(
                                    left, right
                            ) >= 0
                                    ? left
                                    : right
            );
        }

        // Map preserves first-seen ID order, not chronological
        // order of values.
        return List.copyOf(selected.values());
    }

    // =========================================================
    // 5. Grouping preserving first-seen key order.
    // =========================================================

    public static Map<String, List<Event>>
    groupInEncounterOrder(List<Event> events) {

        Map<String, List<Event>> grouped =
                checked(events).stream()
                        .collect(Collectors.groupingBy(
                                Event::orderId,
                                LinkedHashMap::new,
                                Collectors.toList()
                        ));

        Map<String, List<Event>> snapshot =
                new LinkedHashMap<>();

        grouped.forEach((key, values) ->
                snapshot.put(
                        key,
                        List.copyOf(values)
                )
        );

        // snapshot never escapes elsewhere, so this wrapper
        // safely preserves iteration order.
        return Collections.unmodifiableMap(snapshot);
    }

    // For chronological group & event order, sort prior to grouping.
    public static Map<String, List<Event>>
    groupChronologically(List<Event> events) {
        return groupInEncounterOrder(
                chronological(events)
        );
    }

    // =========================================================
    // 6. "Last arrival" differs from "latest event time".
    // =========================================================

    public static Optional<Event>
    lastArrivalForOrder(
            List<Event> events,
            String orderId
    ) {
        Objects.requireNonNull(orderId, "orderId");

        Event last = null;

        for (Event event : checked(events)) {
            if (event.orderId().equals(orderId)) {
                last = event;
            }
        }

        return Optional.ofNullable(last);
    }

    public static Optional<Event>
    latestForOrder(
            List<Event> events,
            String orderId
    ) {
        Objects.requireNonNull(orderId, "orderId");

        return checked(events).stream()
                .filter(e -> e.orderId().equals(orderId))
                .max(BY_EVENT_TIME);
    }

    public static Optional<Event>
    firstArrivalWithAction(
            List<Event> events,
            Action action
    ) {
        Objects.requireNonNull(action, "action");

        return checked(events).stream()
                .filter(e -> e.action() == action)
                .findFirst();
    }

    // =========================================================
    // 7. limit before vs. after distinct changes counts.
    // =========================================================

    public static List<String> firstNUniqueIds(
            List<Event> events,
            long limit
    ) {
        if (limit < 0L) {
            throw new IllegalArgumentException(
                    "limit cannot be negative"
            );
        }

        return firstSeenById(events).stream()
                .map(Event::eventId)
                .limit(limit)
                .toList();
    }

    public static List<String> uniqueIdsAmongFirstN(
            List<Event> events,
            long limit
    ) {
        if (limit < 0L) {
            throw new IllegalArgumentException(
                    "limit cannot be negative"
            );
        }

        return checked(events).stream()
                .limit(limit)
                .map(Event::eventId)
                .distinct()
                .toList();
    }

    // =========================================================
    // 8. Parallel stream over an ordered source.
    // =========================================================

    public static List<String> parallelLabels(
            List<Event> events
    ) {
        return checked(events).parallelStream()
                .map(Event::label)
                .toList();
    }

    public static List<String> chronologicalLabels(
            List<Event> events
    ) {
        return labels(chronological(events));
    }

    // =========================================================
    // 9. Shell: only prints returned values.
    // =========================================================

    public static void main(String[] args) {
        List<Event> arrival = sampleEvents();

        System.out.println(labels(arrival));
        // [E3:PACKED, E4:SHIPPED, E2:PAID,
        //  E2:PAID, E1:CREATED, E5:REFUNDED]

        System.out.println(chronologicalLabels(arrival));
        // [E1:CREATED, E2:PAID, E2:PAID,
        //  E3:PACKED, E4:SHIPPED, E5:REFUNDED]

        System.out.println(labels(firstSeenById(arrival)));
        // [E3:PACKED, E4:SHIPPED, E2:PAID,
        //  E1:CREATED, E5:REFUNDED]

        System.out.println(labels(earliest(arrival, 2)));
        // [E1:CREATED, E2:PAID]

        System.out.println(labels(
                sortFirstArrivals(arrival, 2)
        ));
        // [E3:PACKED, E4:SHIPPED]

        System.out.println(
                firstNUniqueIds(arrival, 4)
        );
        // [E3, E4, E2, E1]

        System.out.println(
                uniqueIdsAmongFirstN(arrival, 4)
        );
        // [E3, E4, E2]

        System.out.println(
                lastArrivalForOrder(arrival, "O1")
                        .orElseThrow().action()
        );
        // CREATED (arrived last, yet earliest event)

        System.out.println(
                latestForOrder(arrival, "O1")
                        .orElseThrow().action()
        );
        // SHIPPED (newest timestamp)

        System.out.println(
                new ArrayList<>(
                        groupInEncounterOrder(arrival)
                                .keySet()
                )
        );
        // [O1, O2]

        System.out.println(
                labels(arrival)
                        .equals(parallelLabels(arrival))
        );
        // true: toList preserves encounter order

        // Keep business side effects out of mappers.
        // All transformations above simply return values.
    }
}
```

### 16.4. Why Use Records and Snapshots?

`Event` is a `record` whose fields (`String`, `Instant`, `int`, enum) carry immutable value semantics. Public methods wrap inputs with `List.copyOf` to snapshot positional order and reject nulls.

This provides a clean, testable learning foundation; **copying on every call adds overhead** at high throughput. In production, snapshot **once at the boundary** and pass the immutable list cleanly through the functional core without repeated copies when ownership is established.

### 16.5. `List.copyOf` Protects Only the Container

If `Event` contained a `StringBuilder` or mutable object aliased externally, `List.copyOf` would not deep-copy it. Pure pipelines require **immutable element values** or deep defensive copying.

### 16.6. Updating a Value Does Not Reposition Keys in `LinkedHashMap`

In `lastSeenById`, `E2` is overwritten at `sourceIndex` 3 yet **still sits third** in key order matching its first appearance. `selected.values()` does not reflect "recency order of updates."

If you need values ordered **by the selected event itself**, call `sorted` on the chosen values using an appropriate comparator instead of abusing `LinkedHashMap` insertion order as a recency queue.

### 16.7. `latestById` Uses Event Time, Not Complete Causal Ordering

`Instant` records timestamps; in distributed systems, clocks drift, messages arrive late, and tied timestamps alone cannot establish causality.

`BY_EVENT_TIME` here fits **only when domain rules explicitly compare timestamps** with batch-local `sourceIndex` as tie-breaker. Real event-sourcing engines often track per-aggregate sequences, expected versions, and valid transition rules prior to applying state changes.

## 17. Tracing Results: Same Events, Multiple Meanings

On the sample data:

| Query | Output | Semantics |
| --- | --- | --- |
| `labels(arrival)` | E3, E4, E2, E2, E1, E5 | Batch arrival order |
| `chronologicalLabels(arrival)` | E1, E2, E2, E3, E4, E5 | Sorted by timestamp/tie-breaker |
| `firstSeenById` | E3, E4, E2(index 2), E1, E5 | First arrival per ID |
| `lastSeenById` | E3, E4, E2(index 3), E1, E5 | Last arrival per ID |
| `latestById` | E3, E4, E2(index 3), E1, E5 | Highest timestamp/tie-breaker per ID |
| `earliest(arrival,2)` | E1, E2(index 2) | Two earliest timestamp events |
| `sortFirstArrivals(arrival,2)` | E3, E4 | First two arrivals sorted |
| `lastArrivalForOrder(O1)` | CREATED | Last arriving O1 event in batch |
| `latestForOrder(O1)` | SHIPPED | Highest timestamp O1 event |

**Takeaway:** operators yield **multiple answers that are all code-valid yet semantically distinct**. Specific names like `firstSeenById` and `latestForOrder` beat vague names like `getLatest`.

## 18. A True "Latest" Requires a Tie-Breaking Policy

When two messages share `occurredAt`:

```text
E2 at 10:02, sourceIndex=2
E2 at 10:02, sourceIndex=3
```

the demo picks the larger `sourceIndex`. Keep these distinctions clear:

- `sourceIndex` tracks ingestion order **within one batch**, settling "arrived later" within that batch.
- Across separate batches or worker nodes, batch-local indices carry **no global meaning**.
- If `eventId` uniquely identifies one immutable event, **two differing payloads sharing an ID** signal a consistency violation warranting rejection or auditing rather than silent overwriting.

During design, inspect what the producer provides:

- Aggregate version.
- Monotonic per-key sequence numbers.
- Immutable event IDs.
- Synchronized vs. advisory timestamps.
- Tie-breaking and conflict-resolution policies.

**Do not try to "repair" an unordered event stream simply by sorting timestamps and applying state transitions** when causal sequence/versioning is required.

## 19. Select by Sorting or by Extremum?

You can find the newest event via `max(comparator)` without sorting the entire list:

```java
Optional<Event> latest = events.stream()
        .max(BY_EVENT_TIME);
```

Whereas:

```java
Optional<Event> latest = events.stream()
        .sorted(BY_EVENT_TIME)
        .reduce((left, right) -> right);
```

also yields the final sorted item, yet incurs a full sort. For `n` elements:

- `max`: typically `O(n)` time with no intermediate sorted list.
- `sorted`: typically `O(n log n)` time plus intermediate buffering.

When only one extremum is needed, **`max`/`min` is clearer and lighter than sorting** and picking an endpoint.

### 19.1. When You Need Top-K

```java
events.stream()
        .sorted(BY_EVENT_TIME)
        .limit(k)
        .toList();
```

accurately yields the `k` earliest events. When `n` is huge and `k` is tiny, a size-`k` heap cuts work compared to full sorting, provided final output preserves **deterministic comparator ordering**.

Verify any heap optimization against full sorting on tied timestamps and edge inputs—never subtly alter tie-breaker semantics during optimization.

## 20. Parallel Streams and What to Check

Suppose someone wants to rewrite:

```java
events.stream()
```

as:

```java
events.parallelStream()
```

for larger inputs. First inspect each operation's contract:

| Operation | On Ordered Source | Under Parallelism |
| --- | --- | --- |
| Pure `map`/`filter` | Output retains encounter order | Callbacks execute in arbitrary order |
| `toList` | Output follows source order | Preserves encounter order of output |
| `sorted` | Comparator order, stable on ordered source | May buffer, sort, and merge partitions |
| `distinct` | Keeps first `equals` match | May require coordination to keep stability |
| `limit(n)` | Exact `n`-item prefix | Prefix coordination adds overhead |
| `findFirst` | First matching item | Coordination overhead to locate earliest |
| `findAny` | Any matching item | No first-item guarantee; parallel-friendly |
| `forEach` | No execution order promise | Side effects interleave arbitrarily |
| `forEachOrdered` | Honors encounter order | Constrains action parallelism |
| `unordered()` | Drops encounter-order constraint | Does not shuffle; can lighten stateful stages |

### 20.1. Stateful Lambdas in Parallel Streams Are Hazardous

The following is broken:

```java
Set<String> seen = new HashSet<>();

List<Event> unique = events.parallelStream()
        .filter(e -> seen.add(e.eventId()))
        .toList();
```

This is an **anti-pattern**. `HashSet` is not thread-safe, and the predicate holds external shared state. Swapping in a concurrent set avoids memory corruption yet **does not make first-seen ordered**: whichever thread races ahead wins rather than the first element in encounter order.

Use an algorithm with an explicit selection policy, or move deduplication to a stage with proper ordering guarantees.

### 20.2. Comparators Must Never Depend on Mutable State

If a comparator reads priorities from a map mutated concurrently while sorting, comparisons drift mid-sort, causing garbage outputs or comparator contract exceptions.

**Snapshot priorities/sort keys** beforehand and sort over stable values. Pure-function thinking helps parallelize pipelines **when API contracts allow**, without automatically making every pipeline suited to parallel execution.

## 21. Immutability and Order Preservation Are Independent Contracts

Keep these two guarantees separate:

1. "Callers **cannot mutate the collection**."
2. "Callers **iterate the collection in a specified order**."

`Map.copyOf(linkedHashMap)` makes the map unmodifiable yet **makes no promise to preserve** insertion order.

`Collections.unmodifiableMap(new LinkedHashMap<>(source))` provides both: an unmodifiable Map view backed by an internally owned `LinkedHashMap` preserving insertion order. Remember `Collections.unmodifiableMap` is a **view**, not a deep immutable copy; mutations to the backing map would show through unless the backing map never leaks. Our main demo keeps `snapshot` strictly local.

### 21.1. Immutable Lists Still Need Immutable Elements

`List.copyOf`, `Stream.toList`, and `Collectors.toUnmodifiableList` do not deep-copy mutable objects. If an `Event` holds an `AtomicInteger` or `StringBuilder`, mutating it alters comparison behavior across time.

For reproducible results, **immutability of values participating in sort/dedup keys** matters most.

### 21.2. `Map.equals` Ignores Iteration Order

Two maps with identical entries and differing iteration orders still satisfy `map1.equals(map2)` under the `Map` contract. Whenever "key O1 must precede O2" is a requirement, assert key order explicitly:

```java
assertEquals(
        List.of("O1", "O2"),
        new ArrayList<>(groups.keySet())
);
```

Do not assume `assertEquals(expectedMap, actualMap)` verifies key order.

## 22. JUnit 5 Testing: Ordering Is Part of the Specification

Place `CollectionOrderingDemo.java` in main sources and `CollectionOrderingDemoTest.java` using JUnit Jupiter in the same package.

Crucially, tests **never** force `HashSet` or `findAny` into unpromised orders. They assert **guaranteed ordering contracts**, **representative selection semantics**, and **behavior when intentional reordering applies**.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;

class CollectionOrderingDemoTest {

    private static List<CollectionOrderingDemo.Event> sample() {
        return CollectionOrderingDemo.sampleEvents();
    }

    private static List<String> ids(
            List<CollectionOrderingDemo.Event> events
    ) {
        return events.stream()
                .map(CollectionOrderingDemo.Event::eventId)
                .toList();
    }

    private static List<Integer> indexes(
            List<CollectionOrderingDemo.Event> events
    ) {
        return events.stream()
                .map(CollectionOrderingDemo.Event::sourceIndex)
                .toList();
    }

    private static CollectionOrderingDemo.Event newEvent(
            String id,
            String order,
            String timestamp,
            int sourceIndex,
            CollectionOrderingDemo.Action action
    ) {
        return new CollectionOrderingDemo.Event(
                id,
                order,
                Instant.parse(timestamp),
                sourceIndex,
                action
        );
    }

    @Test
    void arrivalOrderIsNotChronologicalOrder() {
        var arrival = sample();

        assertEquals(
                List.of("E3", "E4", "E2", "E2", "E1", "E5"),
                ids(arrival)
        );

        assertEquals(
                List.of(0, 1, 2, 3, 4, 5),
                indexes(arrival)
        );
    }

    @Test
    void mapPreservesOrderedSourcePositions() {
        assertEquals(
                List.of(
                        "E3:PACKED",
                        "E4:SHIPPED",
                        "E2:PAID",
                        "E2:PAID",
                        "E1:CREATED",
                        "E5:REFUNDED"
                ),
                CollectionOrderingDemo.labels(sample())
        );
    }

    @Test
    void filterKeepsRelativeEncounterOrder() {
        var orderOne = sample().stream()
                .filter(e -> e.orderId().equals("O1"))
                .toList();

        assertEquals(
                List.of("E3", "E4", "E1"),
                ids(orderOne)
        );
    }

    @Test
    void orderedFlatMapKeepsOuterThenInnerOrder() {
        var result = List.of("AB", "CD").stream()
                .flatMap(s -> List.of(
                        s.substring(0, 1),
                        s.substring(1, 2)
                ).stream())
                .toList();

        assertEquals(
                List.of("A", "B", "C", "D"),
                result
        );
    }

    @Test
    void distinctRetainsFirstEqualValuesInOrderedList() {
        var result = List.of(
                "B", "A", "B", "C", "A"
        ).stream().distinct().toList();

        assertEquals(
                List.of("B", "A", "C"),
                result
        );
    }

    @Test
    void recordDistinctDoesNotDeduplicateByEventId() {
        // Two E2 events differ in sourceIndex => distinct records.
        var result = sample().stream()
                .distinct()
                .toList();

        assertEquals(6, result.size());
    }

    @Test
    void explicitFirstSeenPolicyKeepsFirstIdOccurrence() {
        var result =
                CollectionOrderingDemo.firstSeenById(
                        sample()
                );

        assertEquals(
                List.of("E3", "E4", "E2", "E1", "E5"),
                ids(result)
        );

        assertEquals(
                List.of(0, 1, 2, 4, 5),
                indexes(result)
        );
    }

    @Test
    void lastSeenKeepsLastValueButOriginalKeyPosition() {
        var result =
                CollectionOrderingDemo.lastSeenById(
                        sample()
                );

        assertEquals(
                List.of("E3", "E4", "E2", "E1", "E5"),
                ids(result)
        );

        assertEquals(
                List.of(0, 1, 3, 4, 5),
                indexes(result)
        );
    }

    @Test
    void latestEventTimeIsDifferentFromLastArrival() {
        var newer = newEvent(
                "E9", "O9", "2026-01-01T10:10:00Z",
                0, CollectionOrderingDemo.Action.SHIPPED
        );

        var olderReceivedLast = newEvent(
                "E9", "O9", "2026-01-01T10:00:00Z",
                1, CollectionOrderingDemo.Action.CREATED
        );

        var events = List.of(newer, olderReceivedLast);

        assertEquals(
                olderReceivedLast,
                CollectionOrderingDemo
                        .lastSeenById(events).get(0)
        );

        assertEquals(
                newer,
                CollectionOrderingDemo
                        .latestById(events).get(0)
        );
    }

    @Test
    void latestByIdHasDeterministicTimestampTieBreak() {
        var result =
                CollectionOrderingDemo.latestById(
                        sample()
                );

        assertEquals(
                List.of("E3", "E4", "E2", "E1", "E5"),
                ids(result)
        );

        // E2 at index 3 wins over E2 at index 2 with same timestamp.
        assertEquals(3, result.get(2).sourceIndex());
    }

    @Test
    void chronologicalSortChangesOrderIntentionally() {
        var original = sample();

        var chronological =
                CollectionOrderingDemo.chronological(
                        original
                );

        assertEquals(
                List.of("E1", "E2", "E2", "E3", "E4", "E5"),
                ids(chronological)
        );

        assertEquals(
                List.of(4, 2, 3, 0, 1, 5),
                indexes(chronological)
        );

        // Input list remains unmutated.
        assertEquals(
                List.of("E3", "E4", "E2", "E2", "E1", "E5"),
                ids(original)
        );
    }

    @Test
    void stableSortKeepsEqualTimestampOrderWhenOrdered() {
        var first = newEvent(
                "EA", "O1", "2026-01-01T10:00:00Z",
                7, CollectionOrderingDemo.Action.CREATED
        );

        var second = newEvent(
                "EB", "O1", "2026-01-01T10:00:00Z",
                3, CollectionOrderingDemo.Action.PAID
        );

        // Comparator intentionally checks timestamp only.
        Comparator<CollectionOrderingDemo.Event> byTimeOnly =
                Comparator.comparing(
                        CollectionOrderingDemo.Event::occurredAt
                );

        var sorted = List.of(first, second).stream()
                .sorted(byTimeOnly)
                .toList();

        assertEquals(
                List.of(first, second),
                sorted
        );
    }

    @Test
    void totalComparatorBreaksTimestampTies() {
        var first = newEvent(
                "EA", "O1", "2026-01-01T10:00:00Z",
                7, CollectionOrderingDemo.Action.CREATED
        );

        var second = newEvent(
                "EB", "O1", "2026-01-01T10:00:00Z",
                3, CollectionOrderingDemo.Action.PAID
        );

        var result = List.of(first, second).stream()
                .sorted(CollectionOrderingDemo.BY_EVENT_TIME)
                .toList();

        assertEquals(
                List.of(second, first),
                result
        );
    }

    @Test
    void sortingBeforeLimitFindsEarliestEvents() {
        var firstTwo =
                CollectionOrderingDemo.earliest(
                        sample(), 2L
                );

        assertEquals(
                List.of("E1", "E2"),
                ids(firstTwo)
        );

        assertEquals(
                List.of(4, 2),
                indexes(firstTwo)
        );
    }

    @Test
    void limitBeforeSortOnlySortsArrivalPrefix() {
        var firstTwo =
                CollectionOrderingDemo.sortFirstArrivals(
                        sample(), 2L
                );

        assertEquals(
                List.of("E3", "E4"),
                ids(firstTwo)
        );

        assertNotEquals(
                CollectionOrderingDemo.earliest(
                        sample(), 2L
                ),
                firstTwo
        );
    }

    @Test
    void distinctBeforeLimitDiffersFromLimitBeforeDistinct() {
        assertEquals(
                List.of("E3", "E4", "E2", "E1"),
                CollectionOrderingDemo
                        .firstNUniqueIds(sample(), 4L)
        );

        assertEquals(
                List.of("E3", "E4", "E2"),
                CollectionOrderingDemo
                        .uniqueIdsAmongFirstN(sample(), 4L)
        );
    }

    @Test
    void zeroLimitReturnsEmptyList() {
        assertEquals(
                List.of(),
                CollectionOrderingDemo.earliest(
                        sample(), 0L
                )
        );

        assertEquals(
                List.of(),
                CollectionOrderingDemo
                        .firstNUniqueIds(sample(), 0L)
        );
    }

    @Test
    void negativeLimitIsRejectedByTheDomainApi() {
        assertThrows(
                IllegalArgumentException.class,
                () -> CollectionOrderingDemo.earliest(
                        sample(), -1L
                )
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> CollectionOrderingDemo
                        .uniqueIdsAmongFirstN(
                                sample(), -1L
                        )
        );
    }

    @Test
    void eventLatestByTimeIsNotLastArrival() {
        var lastArrival =
                CollectionOrderingDemo
                        .lastArrivalForOrder(
                                sample(), "O1"
                        ).orElseThrow();

        var latestByTime =
                CollectionOrderingDemo
                        .latestForOrder(
                                sample(), "O1"
                        ).orElseThrow();

        assertEquals(
                CollectionOrderingDemo.Action.CREATED,
                lastArrival.action()
        );

        assertEquals(
                CollectionOrderingDemo.Action.SHIPPED,
                latestByTime.action()
        );
    }

    @Test
    void missingOrderHasNoLastOrLatestEvent() {
        assertTrue(
                CollectionOrderingDemo
                        .lastArrivalForOrder(
                                sample(), "MISSING"
                        ).isEmpty()
        );

        assertTrue(
                CollectionOrderingDemo
                        .latestForOrder(
                                sample(), "MISSING"
                        ).isEmpty()
        );
    }

    @Test
    void findFirstUsesArrivalOrderForOrderedStream() {
        Optional<CollectionOrderingDemo.Event> paid =
                CollectionOrderingDemo
                        .firstArrivalWithAction(
                                sample(),
                                CollectionOrderingDemo.Action.PAID
                        );

        assertEquals(
                2,
                paid.orElseThrow().sourceIndex()
        );
    }

    @Test
    void groupingKeepsFirstSeenKeyOrder() {
        Map<String, List<CollectionOrderingDemo.Event>> groups =
                CollectionOrderingDemo
                        .groupInEncounterOrder(sample());

        assertEquals(
                List.of("O1", "O2"),
                new ArrayList<>(groups.keySet())
        );

        assertEquals(
                List.of("E3", "E4", "E1"),
                ids(groups.get("O1"))
        );

        assertEquals(
                List.of("E2", "E2", "E5"),
                ids(groups.get("O2"))
        );
    }

    @Test
    void chronologicalGroupingKeepsPerGroupTimeOrder() {
        var groups =
                CollectionOrderingDemo
                        .groupChronologically(sample());

        assertEquals(
                List.of("O1", "O2"),
                new ArrayList<>(groups.keySet())
        );

        assertEquals(
                List.of("E1", "E3", "E4"),
                ids(groups.get("O1"))
        );

        assertEquals(
                List.of("E2", "E2", "E5"),
                ids(groups.get("O2"))
        );
    }

    @Test
    void groupAndListsAreUnmodifiable() {
        var groups =
                CollectionOrderingDemo
                        .groupInEncounterOrder(sample());

        assertThrows(
                UnsupportedOperationException.class,
                () -> groups.put("NEW", List.of())
        );

        assertThrows(
                UnsupportedOperationException.class,
                () -> groups.get("O1").clear()
        );
    }

    @Test
    void listOutputsAreUnmodifiable() {
        var output =
                CollectionOrderingDemo.chronological(
                        sample()
                );

        assertThrows(
                UnsupportedOperationException.class,
                () -> output.clear()
        );

        var unique =
                CollectionOrderingDemo.firstSeenById(
                        sample()
                );

        assertThrows(
                UnsupportedOperationException.class,
                () -> unique.clear()
        );
    }

    @Test
    void parallelToListPreservesOrderedResult() {
        var source = sample();

        assertEquals(
                CollectionOrderingDemo.labels(source),
                CollectionOrderingDemo.parallelLabels(
                        source
                )
        );
    }

    @Test
    void sortingAndGroupingHaveRepeatablePureOutputs() {
        var source = sample();

        assertEquals(
                CollectionOrderingDemo.chronological(source),
                CollectionOrderingDemo.chronological(source)
        );

        assertEquals(
                CollectionOrderingDemo
                        .groupInEncounterOrder(source),
                CollectionOrderingDemo
                        .groupInEncounterOrder(source)
        );

        // Map.equals checks entries; verify key order separately.
        assertEquals(
                new ArrayList<>(
                        CollectionOrderingDemo
                                .groupInEncounterOrder(source)
                                .keySet()
                ),
                new ArrayList<>(
                        CollectionOrderingDemo
                                .groupInEncounterOrder(source)
                                .keySet()
                )
        );
    }

    @Test
    void inputValidationRejectsInvalidMetadata() {
        assertThrows(
                IllegalArgumentException.class,
                () -> newEvent(
                        "BAD ID", "O1",
                        "2026-01-01T10:00:00Z",
                        0,
                        CollectionOrderingDemo.Action.CREATED
                )
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> newEvent(
                        "E9", "O1",
                        "2026-01-01T10:00:00Z",
                        -1,
                        CollectionOrderingDemo.Action.CREATED
                )
        );
    }

    @Test
    void functionsSnapshotMutableSourceBeforeOutput() {
        var mutable =
                new ArrayList<>(sample());

        var result =
                CollectionOrderingDemo.firstSeenById(
                        mutable
                );

        mutable.clear();

        assertEquals(5, result.size());
        assertEquals(
                List.of("E3", "E4", "E2", "E1", "E5"),
                ids(result)
        );
    }

    @Test
    void orderedTakeWhileIsNotFilter() {
        var values = List.of(1, 2, 5, 3, 1);

        assertEquals(
                List.of(1, 2),
                values.stream()
                        .takeWhile(n -> n < 5)
                        .toList()
        );

        assertEquals(
                List.of(1, 2, 3, 1),
                values.stream()
                        .filter(n -> n < 5)
                        .toList()
        );
    }

    @Test
    void joiningDependsOnEncounterOrder() {
        var values = List.of("A", "B", "C");

        assertEquals(
                "A/B/C",
                values.stream()
                        .collect(Collectors.joining("/"))
        );

        assertEquals(
                "C/B/A",
                List.of("C", "B", "A").stream()
                        .collect(Collectors.joining("/"))
        );
    }

    @Test
    void treeSetCanTreatDifferentStringsAsSame() {
        Set<String> ordered =
                new TreeSet<>(String.CASE_INSENSITIVE_ORDER);

        ordered.add("book");
        ordered.add("BOOK");

        assertEquals(1, ordered.size());
    }

    @Test
    void linkedHashSetKeepsFirstInsertionPosition() {
        Set<String> seen = new LinkedHashSet<>(
                List.of("B", "A", "B", "C")
        );

        assertEquals(
                List.of("B", "A", "C"),
                new ArrayList<>(seen)
        );
    }

    @Test
    void toMapWithoutMergeRejectsDuplicateKeys() {
        record Product(String sku, long priceVnd) {}

        var products = List.of(
                new Product("BOOK", 100_000L),
                new Product("BOOK", 120_000L)
        );

        assertThrows(
                IllegalStateException.class,
                () -> products.stream()
                        .collect(Collectors.toMap(
                                Product::sku,
                                Product::priceVnd
                        ))
        );
    }

    @Test
    void findAnyOnlyPromisesAValidMatchingElement() {
        var match = sample().parallelStream()
                .filter(e ->
                        e.action() ==
                        CollectionOrderingDemo.Action.PAID
                )
                .findAny();

        assertTrue(match.isPresent());
        assertEquals(
                CollectionOrderingDemo.Action.PAID,
                match.orElseThrow().action()
        );

        // Do not assert sourceIndex == 2 or 3:
        // findAny makes no promise on a specific representative.
    }
}
```

### 22.1. Why Not Assert "HashSet Must Iterate A, B, C"?

Because that **is not part of Java's contract**. Such a test can pass locally yet fail elsewhere, or accidentally lock code to internal implementation quirks.

Tests should guard properties the application genuinely requires:

- Unordered set of values → assert set equality.
- Ordered sequence → assert `List` and positions.
- Ordered Map keys → assert `keySet()` inside an ordered `List`.
- Selecting latest → assert `occurredAt` and tie-breakers.
- Accepting any matching item → assert **validity** of the match rather than one run's accidental choice.

### 22.2. Why Not Force `parallelStream` Callback Invocation Order in Tests?

Because that tests **execution order**, not output value order. `parallelToListPreservesOrderedResult` verifies `toList`'s output contract on an ordered source.

When ordered side effects matter, orchestrate effects in the shell and test via controlled interfaces rather than inspecting interleaved logs across worker threads.

### 22.3. Equal Value Outputs Do Not Guarantee Identical Operational Behavior

Sequential and parallel runs can return identical `List`s yet differ in:

- CPU and GC pressure.
- Execution counts of I/O callbacks under optimizations or retries.
- Failure paths and timing when buggy mappers throw.
- Intermediate memory buffered by `sorted` or `distinct`.
- Contention on the common `ForkJoinPool` or concurrent data sources.

Functional correctness testing and resource benchmarking must be **two separate evaluation passes**.

## 23. Error Ordering and Fail-Fast Strategies

Suppose we must validate every order and **return the first error**.

Given an ordered `List`:

```text
[OrderA, OrderB, OrderC]
```

"First error" can mean:

- Error at the **earliest input index**.
- Error with the **highest severity**.
- Error with the **earliest timestamp**.
- Error **finished first** during parallel execution.

These four meanings can diverge.

### 23.1. When Input-Order First Failure Is the Contract

Use a straightforward loop:

```java
for (Order order : orders) {
    Result<ValidatedOrder> outcome =
            validate(order);

    if (outcome.isFailure()) {
        return outcome.error();
    }
}
```

This is **Java pseudocode**: `Order`, `Result`, `ValidatedOrder`, and `validate` represent domain APIs to define explicitly. A loop clarifies **input order** and exit behavior, whereas complex Streams with side effects or parallelism obscure what "first error" means.

### 23.2. When All Errors Are Needed

Accumulate `List<Problem>` tagged with clear row indices or keys. You can evaluate sequentially or in parallel, then **sort errors by preserved input index** before returning to callers.

Never let "worker completion order" dictate error display order unless intentionally required.

### 23.3. With `Result`/`Optional`, Composition Order Still Matters

In:

```text
parse → validate → price → render
```

`flatMap` over `Result` typically short-circuits at the first error along the **dependent chain**. Swapping `validate` and `price` can change **which error surfaces first** or invoke a step before its preconditions hold.

**Operator order is part of the error contract**, not just the list contract.

## 24. Purity, Immutability, and Deterministic Ordering

A pipeline stays easy to reason about when:

- The source is an **immutable snapshot**.
- Mappers, comparators, and predicates have no side effects.
- Sort, merge, and tie-breaker rules are explicitly specified.
- Sources preserve encounter order whenever prefixes matter.
- Deduplication defines identity keys and representative policies clearly.
- Comparators never consult clocks or mutable global state.
- Code never relies on uncontracted iteration orders.
- Errors and overflows follow explicit contracts.

### 24.1. Immutability Does Not Create Ordering

`Set.of("A","B","C")` is unmodifiable, yet makes **no promise of A-B-C iteration order**.

### 24.2. Having Order Does Not Imply Purity

An `ArrayList` has positional order, yet `map(e -> repository.save(e))` still performs side effects.

### 24.3. Purity Does Not Guarantee Deterministic Output Order

A pure pipeline iterating a `HashSet` into a `List` still lacks guaranteed output order. Purity governs **referential transparency and absence of side effects**; deterministic output order additionally requires an **ordering contract**.

## 25. Performance and Memory: Ordering Often Has a Cost

Typical complexities for `n` items (implementation- and data-dependent):

| Operation | Reference Time | Memory / Trade-Offs |
| --- | --- | --- |
| Sequential `map`/`filter` | `O(n)` | Streams one by one; retains output only if materialized |
| Hash-based `distinct` | ~`O(n)` average | Buffers seen values; `hashCode`/`equals` crucial |
| `sorted` | Typically `O(n log n)` | Stateful; buffers elements before emitting |
| Hash-map `groupingBy` | ~`O(n)` average | Retains buckets and grouped elements |
| `TreeMap` inserts of `n` keys | `O(n log n)` | Maintains sorted key order |
| `LinkedHashMap.putIfAbsent` (`n` items) | ~`O(n)` average | Retains representative entries |
| `max`/`min` | `O(n)` | Tracks only current best sequentially |
| Top-K via size-`k` heap | `O(n log k)` | `O(k)` heap; final sort needed for ordered output |
| `limit(n)` on ordered parallel | Pipeline-dependent | Prefix synchronization/buffering overhead |
| `forEachOrdered` on parallel | Pipeline-dependent | Limits concurrent action throughput |

This is a **qualitative cost model**, not a hardware benchmark. Stateful stages interact with stream sources, adjacent stages, and terminal operations; no single formula predicts every execution plan.

### 25.1. Preserve Correctness Before Optimizing Order Away

If users require "the first 10 valid transactions chronologically," switching to `unordered().limit(10)` to trim overhead breaks the spec—that is a **different requirement**.

If users merely want "any 10 sample items for diagnostics," unordered evaluation is valid; document explicitly that the sample has **no canonical order**.

### 25.2. When Should You Benchmark?

At large scale or strict latency/throughput targets, measure:

- Full sort vs. size-K heap.
- `HashMap` vs. `LinkedHashMap` vs. `TreeMap`.
- Ordered vs. unordered parallel `distinct`.
- Materializing intermediate `List`s vs. single-pass streaming.
- Overhead of `List.copyOf` across boundaries.
- Cost of comparators involving heavy parsing/formatting.
- Runtime and memory behavior under heavy duplication or timestamp ties.

Measure representative workloads with proper JIT warmup via JMH. **Never alter semantics merely to chase a microbenchmark win.**

## 26. A Safe Refactoring Workflow for Collection Transformations

Before rewriting loops into Streams or reordering stages, follow this sequence:

1. **Identify the source:** `List`, `Set`, `Map`, DB query, or external stream? Does it have encounter order?
2. **State the output contract:** source order, price sort, event time, or unordered set?
3. **Define uniqueness:** by `equals`, business key, version, or ID?
4. **Define representative selection:** first-seen, last-arrival, latest-time, or highest-priority?
5. **Define tie-breakers:** how do equal keys break ties deterministically?
6. **Verify `filter`/`distinct`/`sorted`/`limit` placement** against examples with duplicates and out-of-order inputs.
7. **Check termination conditions:** prefix, first item, any item, or all items?
8. **Check collectors:** ordered Map/Set vs. unordered, immutable output Lists?
9. **Check reduction laws:** identity, associativity, and whether order/commutativity matter.
10. **Check side effects:** could callbacks run in parallel or out of encounter order?
11. **Write regression tests:** invalid rows, ties, reversed inputs, empty inputs, scale limits.
12. **Only afterward** benchmark and evaluate `parallel`/`unordered` or alternate data structures.

### 26.1. Name Variables After Their Ordering Semantics

Avoid:

```java
var data2 = events.stream()
        .sorted(...)
        .distinct()
        .toList();
```

where the name reveals nothing.

Prefer domain names:

```java
chronologicalEvents
firstSeenEventPerId
latestEventPerId
firstTenEligibleEvents
groupedByFirstSeenOrder
```

Readers immediately catch discrepancies when a pipeline builds a **different order than its name promises**.

## 27. Decision Table

| Requirement | Approach to Consider | Critical Check |
| --- | --- | --- |
| Keep `List` order, transform values | `map`/`filter` | Ordered source, pure mapper |
| First occurrence by `equals` | `distinct` on ordered stream | Proper `equals`/`hashCode` |
| First occurrence by business key | `LinkedHashMap.putIfAbsent` | Right key, ordered input |
| Last occurrence by arrival | `LinkedHashMap.put` or loop | Key slot stays at first insert |
| Newest occurrence by event time | `max`/`merge` with comparator | Tie-breaker and clock/sequence |
| Smallest `K` items | `sorted(...).limit(k)` | Do not reverse `limit` order |
| Inspect first `K` arrivals then sort | `limit(k).sorted(...)` | Prefix requirement confirmed |
| Group in first-seen key order | `groupingBy(..., LinkedHashMap::new, toList())` | Sequential ordered source |
| Group in ascending key order | `TreeMap` | Contract-valid comparator |
| Unique in insertion order | `LinkedHashSet` | Uniqueness matches `equals` |
| Unique in sorted order | `TreeSet` | `compare == 0` merges items |
| Find first matching value | `findFirst` | Encounter order defined |
| Find any matching value | `findAny` | All matching representatives valid |
| Check existence | `anyMatch` | Avoid `reduce` needing short-circuit |
| Print in encounter order | `forEachOrdered` | Does not add I/O transactions |
| Orderless counts/sets | Sets or unordered pipeline | Confirm order truly irrelevant |
| Paginate changing datasets | Deterministic `ORDER BY` + cursor/snapshot | Guard skips/duplicates under writes |
| Auditing / event sourcing | Authoritative sequence + dedup + transitions | Never treat arrival/timestamp sort as causal truth |

## 28. Common Misconceptions

**"An unmodifiable collection always has fixed order."** False. `Set.of`/`Map.copyOf` promise no iteration order.

**"`HashMap` kept my insertion order during tests."** No contract supports that.

**"`HashSet` randomizes elements."** Neither randomized nor shuffled; simply unguaranteed iteration order.

**"`List` and `Set` are interchangeable collections."** False. `List` is positional sequence; `Set` enforces uniqueness and may lack order.

**"`map`/`filter` always scramble order."** False on ordered streams with normal callbacks; surviving items keep encounter order.

**"`flatMap` shuffles child streams randomly."** False. With ordered outer and inner streams, concatenation follows encounter order.

**"`distinct` automatically compares record SKUs."** False, it uses `equals`; records sharing a SKU with differing prices stay unequal.

**"`distinct` picks the first record on every source."** First-seen representative is guaranteed only on **ordered streams**.

**"`sorted` is stable, so tie-breakers are unnecessary."** False when deterministic order is needed from unordered sources or across differing snapshots.

**"Rewriting `sorted().limit(n)` as `limit(n).sorted()` is just an optimization."** False—they solve different questions.

**"`limit(n).distinct()` always yields `n` distinct items."** False; the first `n` items can hold duplicates.

**"`filter` and `takeWhile` are identical."** False. `takeWhile` stops at the first failure on ordered prefixes.

**"`unordered()` randomizes results."** False. It merely lifts encounter-order obligations.

**"`findAny` in parallel still picks the first item."** False; that is `findFirst`'s contract on ordered streams.

**"`forEachOrdered` guarantees exactly-once email delivery."** False; it manages neither transactions, retries, nor idempotency.

**"Default `groupingBy` uses `LinkedHashMap`."** No concrete map class or key order is guaranteed.

**"`groupingByConcurrent` is a drop-in replacement for `groupingBy`."** False; concurrent/unordered collectors have different ordering contracts.

**"`Map.copyOf(linkedHashMap)` preserves insertion order."** Not guaranteed.

**"Overwriting a key in `LinkedHashMap` moves it to the end."** False in default insertion-order mode.

**"`TreeSet` drops elements only when `equals` is true."** False; `compare == 0` merges unequal objects.

**"Equal `Map`s (`map1.equals(map2)`) iterate keys in the same order."** False; `Map.equals` ignores key order.

**"Any associative `reduce` ignores element order."** False; associativity is not commutativity.

**"`double` addition is strictly associative like real numbers."** False due to floating-point rounding.

**"Last element in the list is the newest event."** False when messages arrive out of order.

**"Sorting timestamps suffices for distributed causal order."** False without addressing clock skew, missing sequences, or versions.

**"Parallel Streams always produce unordered lists."** False. `toList` on an ordered stream preserves encounter order even across parallel workers.

**"Using Streams makes every callback pure."** False. Lambdas can still mutate shared state or read mutable fields.

**"Tests passing with a `HashSet` order prove Java promises it."** False. Tests should never lock unguaranteed implementation behavior.

**"Always enable `parallel` and `unordered` for speed."** False when order is part of business logic or unmeasured.

## 29. Pre-Implementation Checklist

- [ ] Do I know whether the source guarantees **encounter order**?
- [ ] Have I distinguished encounter order, iteration order, sort order, and event time?
- [ ] Am I avoiding treating `HashMap`/`HashSet` order as a contract?
- [ ] Do I know how order flows from input `List` to output `List`?
- [ ] Did I pick `LinkedHashSet` vs. `TreeSet` intentionally rather than by habit?
- [ ] If using `distinct`, is it clear whether `equals` or a business key governs duplicates?
- [ ] Are first-seen, last-arrival, and latest-time policies defined clearly?
- [ ] Does the comparator include tie-breakers when deterministic output is required?
- [ ] Am I avoiding reliance on sort stability over unordered sources for deterministic order?
- [ ] Did I check `sorted().limit` vs. `limit().sorted`?
- [ ] Did I check `distinct().limit` vs. `limit().distinct`?
- [ ] Am I avoiding replacing `filter` with `takeWhile` when prefix stopping isn't meant?
- [ ] Am I using `findFirst` whenever the positional first item is actually required?
- [ ] Am I using `findAny` only when any valid match is acceptable?
- [ ] When grouping, did I separate **group key order** from **within-group value order**?
- [ ] When returning an ordered immutable `Map`, did I avoid assuming `Map.copyOf` keeps order?
- [ ] Did I check comparator laws and `TreeSet` `compare == 0` merging behavior?
- [ ] Have I avoided external stateful predicates in parallel Streams?
- [ ] Have I avoided hiding mandatory side effects in `peek`/`map`?
- [ ] Do I recognize `forEachOrdered` does not supply transactions?
- [ ] Do I know whether reductions are associative/commutative and whether output depends on order?
- [ ] Am I avoiding raw timestamps alone in place of causal sequences for event sourcing?
- [ ] Do tests assert both **values and positions** whenever order matters?
- [ ] Have duplicate keys, timestamp ties, reversed inputs, empty inputs, and limit boundaries been tested?
- [ ] Will `unordered`/`parallel` optimizations only happen after semantics verification and workload measurement?

## 30. Practice Exercises

### Exercise 1 — Three Kinds of Order

Explain the difference between **encounter order**, **iteration order**, and **sort order** with `List`, `HashSet`, and `TreeSet` examples. Which represents business event chronology?

### Exercise 2 — `map` on a `List`

Given `["b","a","c"]`, apply `map(String::toUpperCase)`. Predict the output and explain why relative positions remain intact.

### Exercise 3 — Filtering Without Sorting

Given `[5,2,5,1,4]`, extract odd values using `filter`. Does any sorting occur automatically? Compare against chaining `sorted`.

### Exercise 4 — Ordered `flatMap`

Given `[["A","B"],["C"],["D","E"]]`, flatten via `flatMap(List::stream)`. If the outer collection were an unordered `Set`, could you promise a fixed flat output sequence?

### Exercise 5 — `distinct` and Records

Given `Product("BOOK",100000)` and `Product("BOOK",120000)`, why doesn't `distinct` drop one? Write a SKU deduplication helper implementing keep-first.

### Exercise 6 — `LinkedHashSet`

Build a `LinkedHashSet` from `["B","A","B","C","A"]`. Predict iteration order. Swap for `HashSet` and explain what contract disappears.

### Exercise 7 — Case-Insensitive `TreeSet`

Add `"book"` and `"BOOK"` to a `TreeSet` with `String.CASE_INSENSITIVE_ORDER`. Why does only one stay despite `String.equals` distinguishing them?

### Exercise 8 — Stable Sort and Tie-Breakers

Three products have identical price and differing SKUs. Sort by price over an ordered `List`. Why does stable sort keep tied order? If the source were a `HashSet`, what is needed for deterministic output?

### Exercise 9 — Comparator Overflow

Consider a comparator written as `a.priority - b.priority`. Construct an `int` overflow counterexample, and replace it safely with `Integer.compare` or `Comparator.comparingInt`.

### Exercise 10 — Top Two Values

Given `[9,1,7,3]`, evaluate:

```java
stream.sorted().limit(2)
stream.limit(2).sorted()
```

Explain the distinct business questions behind the two outputs.

### Exercise 11 — `distinct` and `limit`

Given `[2,2,3,4]`, evaluate:

```java
stream.distinct().limit(2)
stream.limit(2).distinct()
```

When does an API want **two unique values** vs. **unique values within the first two records**?

### Exercise 12 — `filter` vs. `takeWhile`

Given `[1,2,5,3,1]`, compare `filter(x<5)`, `takeWhile(x<5)`, and `dropWhile(x<5)`. Why is input order critical for the latter two?

### Exercise 13 — `findFirst` vs. `findAny`

Build an ordered `List` `[1,4,6,8]`. Search for an even number with `findFirst` vs. `findAny` on a parallel stream. Which exact answer can you assert and why?

### Exercise 14 — Short-Circuiting

Use `anyMatch` to test for numbers above 100. Why shouldn't you swap in `reduce` if you want evaluation to stop once a witness is found?

### Exercise 15 — `forEachOrdered`

Given `["A","B","C"]`, compare `parallelStream().forEach` and `forEachOrdered`. When is unordered `forEach` acceptable, and why does neither guarantee exactly-once email delivery?

### Exercise 16 — `unordered()` Is Not Shuffling

Call `unordered()` before `distinct()`. Explain which constraint is relaxed and why it cannot produce a fair random permutation.

### Exercise 17 — Out-of-Order Events

Using `CollectionOrderingDemo.sampleEvents()`, find the last arrival for `O1` vs. the latest by `occurredAt`. Why do they differ? If a real system supplies a domain sequence, which policy applies?

### Exercise 18 — Redeliveries

For the two `E2` records sharing a timestamp with differing `sourceIndex`, compare `firstSeenById`, `lastSeenById`, and `latestById`. Why shouldn't batch-local `sourceIndex` serve as global causal order?

### Exercise 19 — Group Key Order

Compare `groupingBy(Event::orderId)` vs. `groupingBy(Event::orderId, LinkedHashMap::new, toList())`. Which preserves insertion key order? What Map fits alphabetical key order?

### Exercise 20 — Immutability with Order

A method populates a `LinkedHashMap` and returns `Map.copyOf(...)`. Why can't callers rely on iteration order from that copy? Rewrite it using a locally owned `LinkedHashMap` wrapped with `Collections.unmodifiableMap`.

### Exercise 21 — `Map.equals` vs. Iteration Order

Build two `LinkedHashMap`s with identical entries inserted in reverse order. Compare `map1.equals(map2)` against `new ArrayList<>(map1.keySet())`, and design a proper key-order test.

### Exercise 22 — Duplicate Keys in `toMap`

Create two `Product`s sharing a SKU with differing prices. Call `Collectors.toMap(Product::sku,Product::price)`, predict the exception, and add merge rules for keep-first and keep-last; why must the source be ordered for first/last semantics?

### Exercise 23 — Recency Is Not Insertion Order

Call `LinkedHashMap.put` twice on key `"A"` with new values and confirm key position stays fixed. Suggest a comparator/sequence design when sorting by update recency is required.

### Exercise 24 — Pagination

An API fetches 20 rows for page 3 from a database. Why is `ORDER BY` with a unique tie-breaker essential? What goes wrong with offset pagination under concurrent inserts? Suggest snapshot-pinned keyset/cursor pagination.

### Exercise 25 — Ordered String Joining

Join `["root","src","App.java"]` with `Collectors.joining("/")`, then reverse the input. Why is string concatenation associative yet non-commutative?

### Exercise 26 — `double` Addition

Compute `(1e16 + -1e16) + 1` and `1e16 + (-1e16 + 1)`. Why can floating-point results diverge? Propose a monetary summation policy with `BigDecimal` or minor integer units.

### Exercise 27 — Stateful Predicates

A developer writes `parallelStream().filter(e -> seen.add(e.id()))` using a shared `HashSet`. List the data race and first-wins defects, and replace it with a proper keyed dedup algorithm.

### Exercise 28 — Testing Ties

Create three events sharing the same timestamp. Compare sorting by timestamp alone vs. adding `sourceIndex` and `eventId` tie-breakers, and write a JUnit positional test; why not assert a fixed `HashSet` order?

### Exercise 29 — `limit` Boundaries

Test `earliest(events,0)`, `earliest(events,-1)`, and `earliest(events,100)` when fewer than 100 items exist. Should negative limits clamp to 0 or throw explicitly? Pick a contract and test it.

### Exercise 30 — Comprehensive Design Review

A system ingests 1 million events across shards with skewed clocks, duplicate IDs, audit requirements, and paginated APIs. A developer proposes:

```text
HashSet<Event>
  → parallelStream()
  → unordered()
  → distinct()
  → sorted(byTimestamp)
  → limit(100)
  → forEach(saveToDatabase)
```

Analyze every step:

1. Which source ordering does `HashSet` lose?
2. Does `distinct()` by `equals` deduplicate by event ID?
3. Does timestamp sorting guarantee causal ordering?
4. How does lacking tie-breakers affect top-100?
5. What does `limit(100)` mean given the preceding stages?
6. Does `forEach(saveToDatabase)` provide transactions or idempotency?
7. If input-ordered first failure is needed, does a parallel pipeline fit?
8. Where should snapshots, authoritative sequences, and boundary error handling live?
9. Which performance metrics make sense after fixing semantics?
10. Which regression tests are required for reversed inputs, tied timestamps, and duplicates?

### Self-Check Question

**Why are `sorted().limit(10)` and `limit(10).sorted()` not merely two ways to write the same computation?**

Because **operator order changes which set of items enters sorting**. The first sorts **all candidates** then takes the top 10 under the comparator—e.g., "the 10 earliest transactions overall." The second takes the **first 10 items from the source** and sorts only within those 10—e.g., "sort the first 10 ingested messages." On unsorted inputs, even the membership of the resulting 10 elements can differ, not merely display order.

## 31. Summary

Preserving or altering order inside a collection pipeline must be an **intentional design decision**, never an accidental side effect of picking an API.

1. **Identify which order is meant.** `List` encounter order, `Set`/`Map` iteration order, comparator sort order, business event time, and callback execution order **are not the same**.
2. **Know each transformation's contract.** `map`/`filter` preserve relative order on ordered sources; `distinct` keeps the first-seen winner on ordered streams; `sorted` imposes new order; `limit`/`takeWhile` depend on prefixes; `findAny` makes no first-item promise.
3. **Never reorder operators blindly.** `sorted().limit` differs from `limit().sorted`; `distinct().limit` differs from `limit().distinct`; swapping `filter` and `takeWhile` alters results. Refactoring must preserve **business semantics**, not just types.
4. **Pick collections and collectors matching the output contract.** `LinkedHashMap`/`LinkedHashSet` preserve insertion order; `TreeMap`/`TreeSet` impose comparator order; `HashMap`/`HashSet` promise no order. Container immutability and ordering are separate contracts; `Map.copyOf` does not guarantee insertion order.
5. **Handle parallelism and effects carefully.** Parallel Streams can invoke callbacks out of order while `toList` preserves ordered output. `unordered` does not shuffle, `forEachOrdered` does not replace transactions, and stateful callbacks hinder reasoning.
6. **Build determinism into the data model.** For latest, first, top-K, or pagination, choose authoritative keys, comparators, tie-breakers, and snapshots. Arrival order is not occurrence time, and timestamps alone may not reflect causal sequence.
7. **Test ordering as part of the contract.** Assert positions when order matters, assert set equality when order is irrelevant, and avoid testing guarantees the API never promised.

In functional programming, the goal is not writing the longest method chain. The goal is **expressing transformations through functions with clear inputs and outputs, preserving accurate data without hiding side effects**. A sound pipeline lets any reader answer: **"Which values are kept, which are dropped, which comes first, why, and does that hold under parallelism or changed data sources?"**
