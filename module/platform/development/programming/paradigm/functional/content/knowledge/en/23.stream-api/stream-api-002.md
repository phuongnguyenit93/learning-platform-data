# Data Sources, Intermediate Operations, and Terminal Operations

The Java Stream API provides a way to describe a **data processing workflow** using operations such as `filter`, `map`, `flatMap`, `sorted`, and `reduce`. Instead of writing multiple step-by-step control loops, we express **where the data comes from**, **how it should be transformed**, and **what operation extracts the final result**.

The easiest mistake is treating `Stream<T>` as another `List<T>`. **A Stream is not a storage container for elements**: it is a way to consume a data source as a pipeline, typically evaluated **lazily** and actually executing intermediate operations only when driven by a **terminal operation**. A standard stream is meant for **a single pass of consumption**.

This lesson belongs to the **Stream API** chapter of the **FUNCTIONAL_PROGRAMMING** module. We apply pure-function thinking, immutable data, higher-order functions, composition, and lazy evaluation to accurately understand the three components **data source → intermediate operations → terminal operation**, along with side effects, resource control, and trade-offs in Java system design.

> **Environment:** Examples primarily target Java 17 and later. APIs available since Java 8 will be distinguished from `Stream.toList()` (Java 16), `takeWhile`/`dropWhile`/`ofNullable` (Java 9), and newer APIs. Each code snippet may be a standalone example if variable or class names overlap.

## 1. Learning Outcomes

After this lesson, you can:

1. Classify a Stream operation as **source**, **intermediate**, or **terminal**, and explain the contract of each category.
2. Write typed pipelines using `map`, `filter`, `flatMap`, `distinct`, `sorted`, `limit`, and common terminal operations.
3. Explain **lazy evaluation**, **short-circuiting**, element-by-element **stream fusion**, and why you must not rely on callbacks with side effects.
4. Distinguish a Stream from a Collection, recognize that a stream is consumed only once, and know when to **create a new stream source**.
5. Choose the appropriate terminal operation: `toList`, `collect`, `reduce`, `count`, `findFirst`, `anyMatch`, `forEach`, or primitive streams.
6. Recognize differences between **encounter order**, **result order**, **callback execution order**, and the effects of parallel streams.
7. Properly close I/O sources, avoid shared mutable state, and design testable pipelines using pure functions.

## 2. The Three-Stage Model

A typical pipeline has the form:

\[
\underbrace{\text{source}}_{\text{source}}
\;\longrightarrow\;
\underbrace{\text{intermediate}_1\longrightarrow\cdots
\longrightarrow\text{intermediate}_n}_{\text{transformation description}}
\;\longrightarrow\;
\underbrace{\text{terminal}}_{\text{triggers consumption}}.
\]

~~~java
import java.util.List;

List<String> names = List.of(" An ", "Binh", "  ", "Chi", "An");

List<String> result = names.stream()  // SOURCE
    .map(String::trim)                // INTERMEDIATE
    .filter(s -> !s.isEmpty())        // INTERMEDIATE
    .distinct()                       // INTERMEDIATE
    .sorted()                         // INTERMEDIATE
    .toList();                        // TERMINAL (Java 16+)

System.out.println(result); // [An, Binh, Chi]
~~~

Three questions to distinguish:

- **Source:** Where are the elements pulled from?
- **Intermediate:** As an element flows through the pipeline, how can it be filtered, transformed in type, split into multiple elements, or sorted?
- **Terminal:** How is the result computed, checked, collected, or used?

~~~mermaid
flowchart LR
    A["List: An, Binh, empty, Chi, An"] --> B["stream(): source"]
    B --> C["map(trim)"]
    C --> D["filter(nonEmpty)"]
    D --> E["distinct()"]
    E --> F["sorted()"]
    F --> G["toList(): terminal"]
    G --> H["[An, Binh, Chi]"]
~~~

It is **not** the case that each intermediate step creates a full intermediate list. For many sequential pipelines, Java can pass each element through the steps before pulling the next element. However, stateful operations such as `sorted` may need to accumulate information before emitting results.

## 3. How Does a Stream Differ from a Collection?

~~~java
List<Integer> numbers = List.of(1, 2, 3);

// Collection: holds data and can be used multiple times.
int size1 = numbers.size();
int size2 = numbers.size();

// Stream: pipeline that consumes data.
long total = numbers.stream()
    .mapToLong(Integer::longValue)
    .sum();
~~~

| Criterion | `Collection<T>` | `Stream<T>` |
|---|---|---|
| Primary role | Represents and manages a group of elements | Expresses computation over a sequence of elements |
| Multiple passes | Usually possible | Each stream has only one consumption pass |
| Add/remove elements? | Depends on the collection | No `add`/`remove` API on Stream |
| Execution style | Via iterator, collection methods… | Intermediate/terminal pipeline |
| Lazy evaluation | Not a general property of all Collections | Intermediate operations are generally lazy |
| Infinite data | Not a typical finite collection model | Can have potentially infinite sources |
| Needs closing? | Ordinary collections do not | I/O-backed streams may require `close` |

**A Stream is a view/consumption of a source**, not equivalent to having copied the source. If the source collection is improperly modified while the pipeline is running, results can be wrong or `ConcurrentModificationException` can occur depending on the source.

### A Stream Does Not Have to Hold All Data

~~~java
import java.util.stream.Stream;

Stream<Integer> source = Stream.iterate(1, n -> n + 1);
List<Integer> firstFive = source.limit(5).toList();

System.out.println(firstFive); // [1, 2, 3, 4, 5]
~~~

A `Stream.iterate` source can generate elements on demand. Without a bound or a terminal operation capable of stopping early, an operation that must traverse the entire source may **never terminate**.

## 4. Common Stream Sources

Java supports several ways to create sources:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.IntStream;
import java.util.stream.Stream;

// 1. From a Collection
Stream<String> fromList = List.of("A", "B").stream();

// 2. From explicit values
Stream<String> fromValues = Stream.of("A", "B");

// 3. From an array
Stream<String> fromArray =
    Arrays.stream(new String[]{"A", "B"});

// 4. Empty stream
Stream<String> empty = Stream.empty();

// 5. Primitive stream (0,1,2,3,4)
IntStream range = IntStream.range(0, 5);

// 6. Generate elements on demand
Stream<String> repeated = Stream.generate(() -> "ping");

// 7. Iterate a state transition
Stream<Integer> sequence = Stream.iterate(1, n -> n + 1);
~~~

Each stream variable above describes **a separate pipeline**. You do not need to call `close` on every stream merely to “free a list”; cases involving I/O resources are handled separately in Section 18.

### Sources from Collections

~~~java
List<String> words = List.of("functional", "java");

long longWords = words.stream()
    .filter(word -> word.length() >= 5)
    .count();

System.out.println(longWords); // 1 ("functional")
~~~

`words.stream()` obtains a sequential stream backed by the collection. If you need to traverse it again, **call `words.stream()` again**; do not reuse the old stream.

### Sources from Primitive Types

~~~java
import java.util.stream.IntStream;

int sum = IntStream.rangeClosed(1, 5).sum(); // 15
long count = IntStream.range(1, 5).count();  // 4
~~~

`range(1, 5)` has an exclusive upper bound `5`, whereas `rangeClosed(1, 5)` includes `5`. `IntStream`, `LongStream`, and `DoubleStream` help avoid unnecessary boxing compared to many operations on `Stream<Integer>`, `Stream<Long>`, or `Stream<Double>`.

### Sources from I/O

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

Path path = Path.of("names.txt");

try (Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {
    long nonEmptyLines = lines
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .count();

    System.out.println(nonEmptyLines);
}
~~~

Unlike streams from `List.of`, a `Files.lines` source is tied to a file resource. Closing via `try-with-resources` is **part of the contract for proper usage**; a terminal operation **does not automatically close every stream**.

## 5. Intermediate Operations: Describing the Pipeline

An **intermediate operation** returns a new Stream (or another stream flavor such as `IntStream`), allowing further computations to be chained:

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<String> pipeline = List.of(" a ", "bb", "ccc").stream()
    .map(String::trim)
    .filter(word -> word.length() >= 2);

// Up to here, there is no terminal operation yet.
List<String> result = pipeline.toList();

System.out.println(result); // [bb, ccc]
~~~

By the Stream API contract, **most intermediate operations are lazy**: they construct the pipeline rather than starting processing immediately. This connects directly to *lazy evaluation* in functional programming.

### Common Intermediate Operations

| Operation | Meaning | Input → output example |
|---|---|---|
| `filter(predicate)` | Keeps only elements satisfying the condition | `[1,2,3] → [2]` |
| `map(mapper)` | Transforms each element to another value | `["a","bb"] → [1,2]` |
| `flatMap(mapper)` | Each element produces a substream, then flattens | `[[1,2],[3]] → [1,2,3]` |
| `distinct()` | Removes duplicate elements per `equals` | `[1,1,2] → [1,2]` |
| `sorted()` | Sorts by natural order or `Comparator` | `[3,1,2] → [1,2,3]` |
| `limit(n)` | Takes at most the first `n` elements | `[1,2,3] → [1,2]` with `n=2` |
| `skip(n)` | Skips the first `n` elements | `[1,2,3] → [3]` with `n=2` |
| `peek(action)` | Performs an action as elements pass through, mainly for debugging | Should not be used for core business logic |
| `takeWhile(predicate)` | Keeps consecutive prefix matching the condition (Java 9+) | `[1,2,0,3] → [1,2]` with `n>0` on an ordered stream |
| `dropWhile(predicate)` | Drops consecutive prefix matching the condition (Java 9+) | `[1,2,0,3] → [0,3]` with `n>0` on an ordered stream |

`map` and `filter` are normally not terminal operations. They **do not automatically force** the entire source into a list; collecting results requires an appropriate terminal operation.

## 6. filter: Selecting Elements by Condition

~~~java
import java.util.List;

record Order(String id, long totalInCents, boolean paid) {}

List<Order> orders = List.of(
    new Order("A", 50_000, true),
    new Order("B", 10_000, false),
    new Order("C", 80_000, true)
);

List<Order> largePaidOrders = orders.stream()
    .filter(Order::paid)
    .filter(order -> order.totalInCents() >= 60_000)
    .toList();

System.out.println(largePaidOrders.size()); // 1
System.out.println(largePaidOrders.get(0).id()); // C
~~~

`Predicate<Order>` in `filter` receives an order and returns a boolean. Two consecutive `filter` operations express **AND** logic for the retained elements:

\[
\operatorname{filter}(q,\operatorname{filter}(p,xs))
\equiv \operatorname{filter}(x\mapsto p(x)\land q(x),xs)
\]

for **pure** predicates and compatible short-circuit evaluation.

**Caution with side effects:** if `p` or `q` logs, mutates objects, or throws errors depending on invocation timing, the two ways of writing it can differ in observable behavior and optimization. Do not treat laws of pure lists as a guarantee that arbitrary callbacks run a fixed number of times.

## 7. map: Transforming One Element Into Another

~~~java
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi");

List<Integer> lengths = names.stream()
    .map(String::length)
    .toList();

System.out.println(lengths); // [2, 4, 3]
~~~

Conceptually, `map` has the signature:

\[
\operatorname{map}:(A\to B)\to\operatorname{Stream}(A)
\to\operatorname{Stream}(B).
\]

It is a transformation from **one input element to one output value**. When the return type is a Collection, `map` **does not flatten** that collection:

~~~java
List<List<Integer>> nested = List.of(
    List.of(1, 2),
    List.of(3, 4)
);

List<Integer> sizes = nested.stream()
    .map(List::size)
    .toList();

System.out.println(sizes); // [2, 2]
~~~

If the mapper returns a substream and you need to concatenate all elements of those substreams into one stream, use `flatMap`.

## 8. flatMap: Expanding and Flattening

~~~java
import java.util.List;

List<List<String>> groups = List.of(
    List.of("A", "B"),
    List.of("C"),
    List.of()
);

List<String> allMembers = groups.stream()
    .flatMap(List::stream)
    .toList();

System.out.println(allMembers); // [A, B, C]
~~~

Each `List<String>` element is converted into a `Stream<String>`; `flatMap` concatenates the contents of those substreams according to pipeline semantics. With an ordered sequential stream, the result preserves the encounter order of the groups and sub-elements.

### map and flatMap Differ

~~~java
List<String> words = List.of("java", "fp");

List<String[]> arrays = words.stream()
    .map(word -> word.split(""))
    .toList();
// List containing 2 String[] arrays.

List<String> letters = words.stream()
    .flatMap(word -> java.util.Arrays.stream(word.split("")))
    .toList();
// [j, a, v, a, f, p]
~~~

Do not confuse `flatMap` with “running all computations in parallel”. It describes **result structure** and **substream composition**. Whether a stream executes sequentially or in parallel is an orthogonal property.

### Modeling One-to-Many Relationships

~~~java
record Team(String name, List<String> members) {}

List<Team> teams = List.of(
    new Team("A", List.of("Lan", "Minh")),
    new Team("B", List.of("Hà"))
);

List<String> members = teams.stream()
    .flatMap(team -> team.members().stream())
    .toList();

System.out.println(members); // [Lan, Minh, Hà]
~~~

In practice, input lists should remain stable during traversal. If record components contain mutable lists that are modified elsewhere, using a Stream does not automatically guarantee consistent results.

## 9. Intermediate Operations Do Not Execute Immediately

Let us observe **when the mapper is called**:

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<Integer> pipeline = List.of(1, 2, 3).stream()
    .map(n -> {
        System.out.println("map " + n);
        return n * 10;
    });

System.out.println("Pipeline created");
List<Integer> result = pipeline.toList();
System.out.println(result);
~~~

Illustrative output for a typical sequential pipeline:

~~~text
Pipeline created
map 1
map 2
map 3
[10, 20, 30]
~~~

`map` is **declared** first, while the mapper body only needs to run when the terminal operation `toList()` consumes the pipeline. That is **laziness**, not Java eagerly computing and hiding results.

### Per-Element Evaluation, Not Necessarily Stage-by-Stage

~~~java
List<Integer> output = List.of(1, 2, 3).stream()
    .filter(n -> {
        System.out.println("filter " + n);
        return n >= 2;
    })
    .map(n -> {
        System.out.println("map " + n);
        return n * 10;
    })
    .toList();
~~~

With this simple sequential pipeline, we typically observe:

~~~text
filter 1
filter 2
map 2
filter 3
map 3
~~~

That is, element `2` can pass through both `filter` and `map` before Java processes `3`. Treat this as a **demand-driven processing model** helpful for understanding streams, not a promise that side-effecting callbacks will always be invoked in this exact log order across every pipeline and optimization.

## 10. Terminal Operations: When the Pipeline Is Consumed

A **terminal operation** completes consumption and produces a final result, performs an action, or tests a condition. Some terminal operations return a value; some return `void`.

| Terminal operation | Result type/meaning | Use case |
|---|---|---|
| `toList()` | Unmodifiable `List<T>` (Java 16+) | Retrieving resulting elements |
| `collect(collector)` | Result determined by Collector | Grouping, building Maps, summarizing |
| `count()` | `long` | Counting |
| `reduce(...)` | Accumulated value/`Optional<T>` | Combining data with an associative operator |
| `findFirst()` | `Optional<T>` | Getting the first element by encounter order |
| `findAny()` | `Optional<T>` | Getting an arbitrary element |
| `anyMatch` / `allMatch` / `noneMatch` | `boolean` | Checking conditions across all/some elements |
| `min` / `max` | `Optional<T>` | Finding extrema |
| `forEach(action)` | `void` | Performing an action on elements |
| `toArray()` | Array | Converting results to an array |
| `sum()` / `average()` | Primitive stream results | Numeric sum and average |

`collect` and `reduce` may **process the entire source**; `findFirst`, `anyMatch`, and `limit` combined with terminal/match operations can **short-circuit**. Do not assume every terminal operation always traverses all elements.

### Examples Sharing the Same Source

~~~java
List<Integer> data = List.of(2, 4, 7, 9);

long countEven = data.stream()
    .filter(n -> n % 2 == 0)
    .count(); // 2

boolean hasOdd = data.stream()
    .anyMatch(n -> n % 2 != 0); // true

int firstLarge = data.stream()
    .filter(n -> n > 5)
    .findFirst()
    .orElse(-1); // 7
~~~

Notice each computation above calls a **new `data.stream()`**. Do not reuse a Stream object after it has executed a terminal operation.

## 11. A Stream Has a Single Use

Counterexample:

~~~java
import java.util.stream.Stream;

Stream<Integer> numbers = Stream.of(1, 2, 3);
long count = numbers.count(); // 3

// INVALID to reuse the same Stream:
// long sum = numbers.mapToInt(Integer::intValue).sum();
// Usually throws IllegalStateException.
~~~

The Stream API requires a stream to be operated on/consumed once. Some implementations detect reuse and throw `IllegalStateException`; the specification does not require every reuse to be detected in all cases. **Do not rely on the absence of an exception** to reuse a stream.

### The Right Way: Create a New Stream from a Repeatable Source

~~~java
List<Integer> numbers = List.of(1, 2, 3);

long count = numbers.stream().count(); // 3
int sum = numbers.stream().mapToInt(Integer::intValue).sum(); // 6
~~~

If you want to recreate a defined pipeline:

~~~java
import java.util.function.Supplier;
import java.util.stream.Stream;

Supplier<Stream<Integer>> positiveNumbers =
    () -> Stream.of(-1, 2, 3, 0, 4).filter(n -> n > 0);

long count = positiveNumbers.get().count(); // 3
int sum = positiveNumbers.get()
    .mapToInt(Integer::intValue)
    .sum(); // 9
~~~

`Supplier<Stream<T>>` returns a **new stream on every call** if implemented as in the example. `Supplier` itself does not guarantee the underlying source can be replayed: for sockets, single-pass iterators, or closed files, a separate **source-reopening** contract is required.

## 12. Short-Circuiting: Not Every Element Is Processed

With an operation that can finish early, a Stream may not need to run mappers/predicates over the entire source:

~~~java
import java.util.List;

int first = List.of(1, 2, 3, 4, 5).stream()
    .filter(n -> n % 2 == 0)
    .map(n -> n * 10)
    .findFirst()
    .orElse(-1);

System.out.println(first); // 20
~~~

An ordered sequential pipeline only needs to find the first even element (`2`), then transform it to `20`. Subsequent elements do not have to be traversed.

### anyMatch, allMatch, and noneMatch

~~~java
List<Integer> values = List.of(2, 4, 7, 8);

boolean anyOdd = values.stream()
    .anyMatch(n -> n % 2 != 0); // true

boolean allPositive = values.stream()
    .allMatch(n -> n > 0); // true

boolean noneNegative = values.stream()
    .noneMatch(n -> n < 0); // true
~~~

With an **empty** source, following quantifier rules:

~~~java
import java.util.stream.Stream;

boolean any = Stream.<Integer>empty()
    .anyMatch(n -> n > 0); // false

boolean all = Stream.<Integer>empty()
    .allMatch(n -> n > 0); // true

boolean none = Stream.<Integer>empty()
    .noneMatch(n -> n > 0); // true
~~~

`allMatch` is true on an empty set because there is no counterexample; `noneMatch` is true because no element satisfies the condition. This is mathematically consistent behavior, not a bug.

### Infinite Sources Need a Stopping Path

~~~java
import java.util.stream.Stream;

List<Long> powers = Stream.iterate(1L, n -> n * 2)
    .limit(5)
    .toList();

System.out.println(powers); // [1, 2, 4, 8, 16]
~~~

`limit(5)` is a **short-circuiting intermediate operation**; `toList` is **terminal**. If `limit` is omitted, `toList` attempts to collect an unbounded source, which may run forever or exhaust memory.

## 13. Stateful Intermediate Operations: sorted and distinct

Not every intermediate operation can process elements independently without retaining state:

~~~java
List<Integer> numbers = List.of(4, 2, 4, 1, 3);

List<Integer> result = numbers.stream()
    .distinct()
    .sorted()
    .toList();

System.out.println(result); // [1, 2, 3, 4]
~~~

`distinct` needs to recognize previously seen elements (by `equals`); `sorted` needs to know the ordering of elements. On a finite source that is not pre-sorted, `sorted` usually needs to accumulate data before emitting sorted results.

**Consequences:**

- `sorted` on an unbounded infinite source generally **cannot emit the first element in general**.
- `distinct` on an unbounded source may have to retain a large number of seen elements.
- `sorted().limit(10)` cannot necessarily stop right after seeing 10 elements, because it must find the 10 smallest elements in order.
- `limit(10).sorted()` selects **the first 10 elements in encounter order** and then sorts those 10 elements; this is a **different problem**.

~~~java
List<Integer> data = List.of(9, 7, 5, 3, 1);

List<Integer> a = data.stream()
    .sorted()
    .limit(2)
    .toList(); // [1, 3]

List<Integer> b = data.stream()
    .limit(2)
    .sorted()
    .toList(); // [7, 9]
~~~

**The order of operations matters.** Only reorder steps when you have proof that the corresponding transformation rule preserves both the result and important observable behaviors.

## 14. takeWhile and dropWhile Differ from filter

`filter` inspects **every element** against a predicate; `takeWhile` and `dropWhile`, on streams with encounter order, operate on a **contiguous prefix**:

~~~java
import java.util.List;

List<Integer> nums = List.of(2, 4, 1, 6, 8);

List<Integer> filtered = nums.stream()
    .filter(n -> n % 2 == 0)
    .toList(); // [2, 4, 6, 8]

List<Integer> prefix = nums.stream()
    .takeWhile(n -> n % 2 == 0)
    .toList(); // [2, 4]

List<Integer> remainder = nums.stream()
    .dropWhile(n -> n % 2 == 0)
    .toList(); // [1, 6, 8]
~~~

`takeWhile` stops taking elements upon hitting `1` which fails the predicate, even though later elements (`6`, `8`) match again. `dropWhile` discards the matching prefix and keeps all remaining elements. On a stream **without encounter order**, subset selection details are more flexible per the spec; if a meaningful prefix is needed, ensure the source **is ordered**.

The `takeWhile`/`dropWhile` APIs arrived in **Java 9**; on Java 8 you need a different organization or custom stateful logic instead of assuming the method names exist.

## 15. Terminal Operations Returning Optional

A source can be empty, so terminal operations like `findFirst`, `findAny`, `min`, `max`, and the `reduce(BinaryOperator)` overload return `Optional<T>`:

~~~java
import java.util.List;
import java.util.Optional;

Optional<Integer> firstEven = List.of(1, 3, 5).stream()
    .filter(n -> n % 2 == 0)
    .findFirst();

System.out.println(firstEven.isPresent()); // false

int selected = firstEven.orElse(-1); // -1
~~~

`Optional.empty()` represents **no matching element**, rather than inventing an overloaded null value.

### orElse and orElseGet

~~~java
Optional<String> maybeName = Optional.of("An");

String defaultValue = maybeName.orElse("Guest");
String lazyDefault = maybeName.orElseGet(() -> "Guest");
~~~

`orElse` takes an already-evaluated argument value; `orElseGet` takes a `Supplier` and invokes it only when the Optional is empty. If constructing the default is expensive or performs I/O, distinguishing **eager** vs. **lazy fallback** is critical.

### Watch Out for null Elements

`findFirst`/`findAny` do not have a contract permitting returning a `null` element as a valid Optional value. If the source contains null elements and the find operation selects that element, a `NullPointerException` may occur. Normalize the source or use `filter(java.util.Objects::nonNull)` when nulls can appear and skipping nulls matches business semantics.

## 16. toList, collect, and Collectors

Since Java 16, `Stream.toList()` returns an **unmodifiable List**:

~~~java
import java.util.List;

List<String> words = List.of("a", "bb", "ccc").stream()
    .filter(word -> word.length() > 1)
    .toList();

System.out.println(words); // [bb, ccc]
// words.add("dddd"); // Throws UnsupportedOperationException.
~~~

With Java 8, you can use `collect(Collectors.toList())`:

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> result = List.of("a", "bb", "ccc").stream()
    .filter(word -> word.length() > 1)
    .collect(Collectors.toList());
~~~

**Do not confuse their contracts:**

- `Stream.toList()`: returns an **unmodifiable** List per Java documentation.
- `Collectors.toList()`: **does not guarantee** the implementation, concrete type, mutability, or thread safety of the resulting List.
- `Collectors.toCollection(ArrayList::new)`: explicitly choose a collection type if you genuinely need a mutable `ArrayList`.
- `Collectors.toUnmodifiableList()` (Java 10+) produces an unmodifiable List and rejects null elements; null handling of other APIs can differ.

### Grouping

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Item(String category, String name) {}

List<Item> items = List.of(
    new Item("book", "A"),
    new Item("tool", "B"),
    new Item("book", "C")
);

Map<String, List<Item>> groups = items.stream()
    .collect(Collectors.groupingBy(Item::category));

System.out.println(groups.get("book").size()); // 2
~~~

`groupingBy` is a terminal operation via `collect`; it organizes elements by key. The Map implementation and key iteration order are not guaranteed to be `HashMap` or `LinkedHashMap` unless an appropriate map factory is supplied.

### Converting to a Map and Duplicate Keys

~~~java
import java.util.Map;
import java.util.stream.Collectors;

record User(long id, String name) {}

List<User> users = List.of(
    new User(1, "An"),
    new User(2, "Bình")
);

Map<Long, String> byId = users.stream()
    .collect(Collectors.toMap(User::id, User::name));
~~~

If two elements share the same key and you use the `toMap(keyMapper, valueMapper)` overload, the collector throws `IllegalStateException` due to a duplicate key. When duplicate keys are valid, define an appropriate **merge function**:

~~~java
Map<Long, String> firstNameById = users.stream()
    .collect(Collectors.toMap(
        User::id,
        User::name,
        (earlier, later) -> earlier
    ));
~~~

`(earlier, later) -> earlier` is an example policy keeping the earlier value on collision during merging. In parallel streams or when encounter order is not guaranteed, do not assume “earlier” always means the first record by business intent; explicitly specify ordering and merge requirements.

## 17. reduce: Aggregating with an Associative Operation

`reduce` uses an operation to combine multiple elements into a single result:

~~~java
import java.util.List;

int sum = List.of(1, 2, 3, 4).stream()
    .reduce(0, Integer::sum);

System.out.println(sum); // 10
~~~

`0` is the **identity** of addition; `Integer::sum` is the combining operation (on Java ints, including modulo overflow semantics of `int` addition). In the general model:

\[
\operatorname{reduce}(e,\oplus,[x_1,\ldots,x_n])
=e\oplus x_1\oplus\cdots\oplus x_n.
\]

To reduce in parallel and group elements in arbitrary ways while still getting a contract-compliant result, the combining operator must satisfy **associativity** and the identity must be valid:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c),\quad
e\oplus a=a\oplus e=a.
\]

### Counterexample: Subtraction Is Not Associative

~~~java
int result = List.of(10, 3, 2).stream()
    .reduce(0, (a, b) -> a - b);
~~~

Do not use subtraction as the accumulator in `reduce(identity, accumulator)` when you expect a result independent of grouping: `(10 - 3) - 2 = 5` differs from `10 - (3 - 2) = 9`. Nor is `0` a two-sided identity for subtraction. With parallel pipelines, using a non-associative operator can yield unexpected results.

### count, sum, and Primitive Streams Are Often Clearer

~~~java
List<Integer> numbers = List.of(1, 2, 3, 4);

int total = numbers.stream()
    .mapToInt(Integer::intValue)
    .sum(); // 10

double average = numbers.stream()
    .mapToInt(Integer::intValue)
    .average()
    .orElse(0.0); // 2.5
~~~

`average()` returns `OptionalDouble` because the stream may be empty. When dedicated numeric operations exist, using `IntStream`/`LongStream`/`DoubleStream` is often easier to read and can reduce boxing.

## 18. I/O Sources: Terminal Does Not Replace close

`Stream` extends `AutoCloseable`, yet terminal operations **do not automatically close** a stream. Most in-memory sources like `List.stream()` do not need closing, while file-backed sources can hold handles:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

class FileReaderExample {
    static List<String> readNonEmpty(Path path) throws IOException {
        try (Stream<String> lines =
                 Files.lines(path, StandardCharsets.UTF_8)) {
            return lines
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .toList();
        }
    }
}
~~~

`try-with-resources` establishes a clear scope:

1. **Acquire:** call `Files.lines` to open the managed source.
2. **Use:** terminal `toList` consumes data through intermediate steps.
3. **Release:** call `close` upon leaving `try`, even if processing throws an error.

### Counterexample: Returning a Stream Dependent on a Closed File

~~~java
// DO NOT DO THIS:
static Stream<String> brokenLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(s -> !s.isBlank());
    }
}
~~~

The method returns an **unconsumed** pipeline, yet the `try` block has already closed the source. The caller may encounter an error when starting a terminal operation. This is a bug of **a lazy computation escaping its resource ownership scope**.

Solutions:

- **Consume inside `try`** and return materialized data when size permits.
- Or **transfer ownership** of an open source to the caller, document the `close` responsibility, and ensure all usage paths close the source.
- For large datasets, design a callback/bracket API so the caller consumes the stream **within the scope**.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;
import java.util.stream.Stream;

static <R> R withLines(
    Path path,
    Function<Stream<String>, R> consume
) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return consume.apply(lines);
    }
}
~~~

**Contract of `withLines`:** the callback must finish all operations still needing the file **before returning**, and must not return a lazy stream/iterator that continues reading the file after it is closed. This generic signature does not automatically stop the callback from doing the wrong thing; API discipline or stronger ownership types are needed.

## 19. Side Effects in Pipelines: Must Be Controlled

Stream operations are designed to compose best when callbacks are **stateless** and **non-interfering**:

- **Stateless:** the result for an element does not depend on mutable state changing across invocations.
- **Non-interfering:** the callback does not modify the stream's data source while the pipeline is traversing it in a contract-breaking way.

Example to avoid:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> source = List.of(1, 2, 3);
List<Integer> output = new ArrayList<>();

source.stream()
    .map(n -> {
        output.add(n * 2); // Shared side effect.
        return n * 2;
    })
    .count();
~~~

The issue is not merely style: **the Stream API has the right to optimize away executing certain callbacks** if doing so does not affect the terminal result per contract. For instance, `count()` on a sized source can compute the element count without running `map`.

### Better Approach: Return Data, Do Not Mutate Outside State

~~~java
List<Integer> doubled = source.stream()
    .map(n -> n * 2)
    .toList();

System.out.println(doubled); // [2, 4, 6]
~~~

If logging or I/O is truly needed, perform it at a **side-effect boundary** after deciding values clearly, or use an appropriate terminal operation per contract. Even with `forEach`, consider ordering and concurrency; do not treat it as a pure transformation.

## 20. peek Should Not Hold Critical Business Logic

`peek` is useful for temporarily observing an element being processed:

~~~java
List<Integer> output = List.of(1, 2, 3).stream()
    .peek(n -> System.out.println("source=" + n))
    .filter(n -> n > 1)
    .map(n -> n * 10)
    .toList();
~~~

However, `peek` **is an intermediate operation**, so the callback runs only when and if an element needs to be processed. In a pipeline like:

~~~java
long count = List.of(1, 2, 3).stream()
    .peek(System.out::println)
    .count();
~~~

Java can immediately return `3` **without invoking `peek` on any element** because the source size is known. Therefore, do not put **data writes, billing, cache updates, or mandatory event emission** inside `peek` and assume it runs completely.

A terminal operation like `forEach` expresses action intent more clearly, though that **does not permit arbitrarily mutating the source** or ignoring concurrency and I/O errors.

## 21. Encounter Order, findFirst, and findAny

**Encounter order** is the element order that the source and operations preserve when applied. For instance, `List.stream()` follows list index order; some sources like `HashSet.stream()` do not promise an encounter order.

~~~java
List<Integer> values = List.of(3, 1, 2);

List<Integer> sameOrder = values.stream()
    .map(n -> n * 10)
    .toList(); // [30, 10, 20]

List<Integer> sorted = values.stream()
    .sorted()
    .toList(); // [1, 2, 3]
~~~

`map` does not arbitrarily reorder; `sorted` establishes order by natural order or a comparator.

### findFirst vs. findAny

~~~java
import java.util.Optional;

Optional<Integer> first = values.parallelStream()
    .filter(n -> n > 1)
    .findFirst(); // 3, by List encounter order.

Optional<Integer> any = values.parallelStream()
    .filter(n -> n > 1)
    .findAny(); // Could be 3 or 2.
~~~

`findAny` lets the runtime pick a convenient element, especially in parallel pipelines; do not rely on a specific element if the problem requires **the first element in order**.

### forEach Does Not Guarantee Encounter Order in Parallel

~~~java
List.of(1, 2, 3, 4).parallelStream()
    .forEach(System.out::println);
// Print order is not guaranteed.

List.of(1, 2, 3, 4).parallelStream()
    .forEachOrdered(System.out::println);
// Prints in encounter order: 1, 2, 3, 4.
~~~

`forEachOrdered` preserves action order according to the encounter order of an ordered stream, though it can reduce parallel benefits. To favor immutable results, it is often better to **collect data** and then perform I/O at an explicitly ordered boundary.

## 22. Parallel Streams and Callback Conditions

~~~java
import java.util.List;

long total = List.of(1, 2, 3, 4, 5).parallelStream()
    .mapToLong(n -> (long) n * n)
    .sum(); // 55
~~~

Here we have a transformation that does not mutate shared state and an appropriate numeric reduction. Yet **parallel does not automatically make a pipeline faster**: work-splitting overhead, result merging, small data sizes, stateful operations, or slow I/O can degrade performance.

### Counterexample: Shared Mutable Accumulator

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> shared = new ArrayList<>();

List.of(1, 2, 3, 4, 5).parallelStream()
    .forEach(shared::add); // Unsafe: ArrayList is not synchronized.
~~~

When multiple threads call `add` concurrently on an `ArrayList`, the program can lose elements or corrupt state; small inputs happening to succeed do not prove thread safety.

Solution:

~~~java
List<Integer> collected = List.of(1, 2, 3, 4, 5)
    .parallelStream()
    .map(n -> n * 2)
    .toList();
// [2, 4, 6, 8, 10], preserving List encounter order.
~~~

Standard collectors used per contract can coordinate parallel accumulation without requiring the user to mutate a shared list manually. Even so, your mappers/accumulators/comparators must still satisfy **stateless, non-interfering, and associativity** requirements as appropriate.

### Distinguishing Results from Action Order

A parallel pipeline can **preserve result order in `toList()`** while executing mappers across multiple threads in different schedules. Do not infer from an ordered `toList()` result that `System.out.println` calls inside a mapper also execute in that order.

## 23. Pipeline Optimization Does Not Mean Changing Semantics

Java Streams have the right to skip unnecessary work to arrive at the final result per contract. For example:

~~~java
long count = List.of(10, 20, 30).stream()
    .map(n -> n * 100)
    .count(); // 3
~~~

Because `map` does not change element count, Java can deduce `count = 3` from the source size. The result is correct under **counting** semantics, even without calling the mapper. If the mapper has side effects, expecting “map runs 3 times” is not guaranteed.

Optimization opportunities are typically affected by:

- Whether the source has a known size (e.g., `SIZED` characteristic of `Spliterator`).
- Whether intermediate operations can change element count (`filter`) or not (`map`).
- Whether the pipeline contains stateful operations such as `sorted`/`distinct`.
- Whether the source has an encounter order.
- Whether the terminal operation needs the entire result or only a condition/short-circuit.

What matters in functional design is writing callbacks **that do not depend on exactly how many times or in what order Java invokes them** unless the API promises it.

## 24. Complete Example: Processing Order Data

An application receives order lines and wants to get the product IDs of paid orders with a positive total amount, sorted from highest to lowest total.

~~~java
import java.util.Comparator;
import java.util.List;

record OrderLine(
    String orderId,
    String productId,
    long totalInCents,
    boolean paid
) {}

class OrderPipeline {
    static List<String> topPaidProducts(
        List<OrderLine> lines,
        int maximum
    ) {
        if (maximum < 0) {
            throw new IllegalArgumentException("maximum < 0");
        }

        return lines.stream()  // SOURCE
            .filter(OrderLine::paid) // INTERMEDIATE
            .filter(row -> row.totalInCents() > 0)
            .sorted(Comparator.comparingLong(
                (OrderLine row) -> row.totalInCents()
            ).reversed())
            .map(OrderLine::productId)
            .limit(maximum)
            .toList();         // TERMINAL
    }

    public static void main(String[] args) {
        List<OrderLine> lines = List.of(
            new OrderLine("A", "book", 90_000, true),
            new OrderLine("B", "pen", 12_000, true),
            new OrderLine("C", "bag", 80_000, false),
            new OrderLine("D", "lamp", 60_000, true)
        );

        System.out.println(topPaidProducts(lines, 2));
        // [book, lamp]
    }
}
~~~

Breakdown:

1. **Source:** `lines.stream()` creates a stream from input data.
2. **Filter:** discards unpaid lines and non-positive totals.
3. **Sorted:** orders remaining lines by `totalInCents` descending.
4. **Map:** extracts only `productId`.
5. **Limit:** selects at most `maximum` product IDs.
6. **Terminal:** `toList()` produces the result for use outside the pipeline.

If you want results **unique by productId**, you can add `distinct()` **after** `map` and **before** `limit`. Order is critical: `limit(2).distinct()` could return fewer than two unique codes if the first two lines share the same product.

### Pure Contract of the Example

Assuming `lines` is not mutated concurrently and `OrderLine` records contain stable components, `topPaidProducts` performs no I/O and does not mutate its parameters. However, it **can throw errors** if `maximum < 0` or data violates expectations (e.g., null elements). If typed error results are needed instead of exceptions, the application layer can use `Result`/`Either` or validate before calling.

## 25. Common Mistakes

| Mistake | Why it is wrong or dangerous | How to fix |
|---|---|---|
| Treating a Stream like a List | Has no storage and cannot arbitrarily reuse one Stream | Create a new stream from a replayable source |
| Calling `map` and thinking data is processed | Intermediate ops are usually lazy | Add an appropriate terminal operation |
| Reusing a stream after `count` | Single consumption pass | Obtain a fresh stream from the source |
| Not closing `Files.lines` | Can leak I/O handles | Use `try-with-resources` |
| Returning an I/O stream from a closed `try` | Lazy pipeline uses an expired resource | Consume within scope or transfer ownership explicitly |
| Using `peek` to update a database | Callback might not run completely | Place effects at clear boundaries |
| Using mutable `ArrayList` in parallel `forEach` | Race condition | Use an appropriate collector/`toList` |
| Using subtraction in parallel `reduce` | Non-associative, wrong identity | Use an operator satisfying the required laws |
| Confusing `takeWhile` with `filter` | One handles a prefix; the other checks the entire source | Choose based on business requirements |
| Assuming `findAny` returns the first element | Does not guarantee first-element order | Use `findFirst` when required |
| Assuming `sorted().limit(n)` equals `limit(n).sorted()` | Pipeline order changes the result | Verify semantics before reordering |
| Assuming `Stream.toList()` is a mutable ArrayList | Returns an unmodifiable List | Use a collector with explicit list/map factory |
| Trusting `Collectors.toList()` to always be mutable | Not guaranteed by the API | Use `toCollection(ArrayList::new)` |
| Assuming record inputs are deeply immutable | May hold mutable lists/objects | Snapshot and control ownership |
| Assuming parallel is always faster | Has coordination overhead and may hold state | Benchmark on real data |

## 26. Testing Pipelines by Values and Properties

Most pipelines are easy to test if mappers/predicates are pure and sources are stable:

~~~java
import java.util.List;

class StreamTests {
    static List<Integer> positiveSquares(List<Integer> values) {
        return values.stream()
            .filter(n -> n > 0)
            .map(n -> n * n)
            .toList();
    }

    public static void main(String[] args) {
        assert positiveSquares(List.of()).isEmpty();
        assert positiveSquares(List.of(-2, 0, 3))
            .equals(List.of(9));
        assert positiveSquares(List.of(1, 2, 3))
            .equals(List.of(1, 4, 9));
    }
}
~~~

Run with `java -ea` when using Java assertions. In larger projects, use JUnit and property-based testing to check **properties** independent of how the pipeline is optimized:

- **Filter:** output contains no elements violating the predicate.
- **Map:** with a pure mapper, the order of an ordered source is preserved.
- **Distinct:** no two output elements are equal by `equals`.
- **Sorted:** every adjacent pair conforms to the comparator.
- **Limit:** `result.size() <= maximum` (for `maximum >= 0`).
- **Reduce:** result is correct for empty, single-element, and variously grouped inputs; accumulator satisfies required laws.
- **I/O sources:** stream is closed on success, error, and early termination.
- **Single-use:** design does not rely on reusing the same Stream instance.

**Do not test that a side-effecting `peek` or `map` ran exactly `n` times** unless that is genuinely part of the chosen method's contract; many Stream API optimizations allow skipping callbacks that do not affect the terminal result.

## 27. Practice Exercises

**Exercise 1 — Classify operations.** Given `List.of(1, 2, 3).stream().filter(n -> n > 1).map(n -> n * 2).toList()`. Identify source, intermediate, and terminal operations; compute the result.

**Exercise 2 — Laziness.** A pipeline has `.map(n -> { log(n); return n * 2; })` with no terminal operation yet. Can we assert `log` has run? What happens when `count()` is added?

**Exercise 3 — Reusing a stream.** Why shouldn't you call `count()` and then `findFirst()` on the same `Stream`? If the source is a `List`, what is the simplest fix?

**Exercise 4 — map and flatMap.** From `List.of(List.of(1, 2), List.of(3))`, write a pipeline producing `List<Integer>` equal to `[1, 2, 3]`. What result type does `map(List::stream)` produce?

**Exercise 5 — filter and takeWhile.** Given `[2, 4, 1, 6]` and predicate `n % 2 == 0`, compute `filter`, `takeWhile`, and `dropWhile`.

**Exercise 6 — Order of sorted/limit.** Given `[9, 8, 1, 2]`, compare the results of `sorted().limit(2)` and `limit(2).sorted()`.

**Exercise 7 — Optional.** On a list with no negative numbers, what does `filter(n -> n < 0).findFirst()` return? Write how to obtain `-1` as a default when none is found.

**Exercise 8 — toList and collectors.** Does `Stream.toList()` allow `add`? If a mutable `ArrayList` is needed, which collector should be used?

**Exercise 9 — toMap with duplicate keys.** If two `User` objects share the same `id`, how does `Collectors.toMap(User::id, User::name)` behave? Write a merge function keeping the longer name.

**Exercise 10 — Reduce.** State two important requirements on identity/accumulator when wanting parallel reduce to be independent of grouping. Why is subtraction unsuitable for a total-sum example?

**Exercise 11 — Infinite sources.** Write a pipeline taking the first 5 odd numbers from `Stream.iterate(1, n -> n + 1)`. What is the risk if you drop `limit` and call `toList()`?

**Exercise 12 — I/O and lazy streams.** Explain why you should not return `Files.lines(path).filter(...)` from an already-closed `try-with-resources`. Propose a safe way to return data.

**Exercise 13 — Parallel side effects.** State the risk of `parallelStream().forEach(list::add)` when `list` is a shared `ArrayList`. Rewrite it using `map` and `toList`.

**Exercise 14 — Encounter order.** When using `findFirst` and `findAny` on a parallel stream from `List.of(1, 2, 3)`, what can be guaranteed? How does `forEachOrdered` differ from `forEach`?

**Exercise 15 — Business pipeline.** From the `OrderLine` items in Section 24, add a uniqueness condition on `productId` while still limiting the number of product IDs. Where should `distinct` be placed?

### Suggested Answers

1. `stream()` is the source, `filter` and `map` are intermediate, `toList` is terminal; result `[4, 6]`.
2. Without a terminal operation, the mapper normally has not run. Even with `count()`, Java may optimize away invoking the mapper if source size is known; do not rely on logs to prove processing.
3. A Stream has only a single consumption pass. Create `list.stream().count()` and `list.stream().findFirst()` separately.
4. Use `flatMap(List::stream).toList()`. `map(List::stream)` yields `Stream<Stream<Integer>>` before terminal; collecting with `toList` would produce a list of substreams.
5. `filter`: `[2, 4, 6]`; `takeWhile`: `[2, 4]`; `dropWhile`: `[1, 6]`.
6. `sorted().limit(2)` gives `[1, 2]`; `limit(2).sorted()` gives `[8, 9]`.
7. `Optional.empty()`; use `findFirst().orElse(-1)`.
8. `Stream.toList()` is unmodifiable. Use `collect(Collectors.toCollection(ArrayList::new))` when an `ArrayList` is needed.
9. The two-argument overload throws `IllegalStateException` on duplicate keys. Example merge function: `(a, b) -> a.length() >= b.length() ? a : b`; define tie-breakers if important to business logic.
10. The accumulator must be **associative** and the identity must be a valid identity element. Subtraction is not associative and `0` is not a two-sided identity, so the result depends on grouping.
11. `Stream.iterate(1, n -> n + 1).filter(n -> n % 2 != 0).limit(5).toList()` → `[1, 3, 5, 7, 9]`. Without `limit`, a terminal collecting the entire source may never terminate or may exhaust resources.
12. A file-backed stream needs an open handle; the resource was closed when exiting `try`. Collect results inside `try` and return a `List`, or keep scope via a callback function to consume inside the open block.
13. `ArrayList` is not thread-safe for concurrent mutation; use `source.parallelStream().map(f).toList()` with a pure `f`.
14. `findFirst` preserves the first element in encounter order (if any survives filtering); `findAny` may pick any matching element. `forEachOrdered` preserves action order per encounter order; `forEach` does not guarantee order on parallel streams.
15. `.map(OrderLine::productId).distinct().limit(maximum).toList()`; `distinct` must come before `limit` if you want up to `maximum` **unique** codes.

## 28. Stream Pipeline Design Checklist

1. **Source:** Can the source be replayed or read only once? Does it require opening/closing resources?
2. **Types:** Should you use `Stream<T>` or `IntStream`/`LongStream`/`DoubleStream`?
3. **Pipeline:** Do `filter`, `map`, and `flatMap` match the right types and data semantics?
4. **Order:** Does reordering `sorted`, `distinct`, `limit`, and `filter` change the result?
5. **Laziness:** Is any code assuming intermediate ops run without a terminal operation?
6. **Terminal:** Is the right terminal action chosen (`toList`, `collect`, `reduce`, `findFirst`, `anyMatch`, …)?
7. **Single-use:** Is the same Stream accidentally reused after a terminal operation?
8. **Short-circuit:** Can it stop early as required, or must it traverse the whole source?
9. **Infinite source:** Does the pipeline have a finite termination path before collecting results?
10. **Optional:** Is “not found” handled properly as `Optional.empty`?
11. **Side effects:** Are callbacks stateless and non-interfering? Does anything depend on logs inside `peek`/`map`?
12. **Parallel:** Are associativity, shared data, and encounter order respected?
13. **Final collection:** Do you need an unmodifiable list, mutable list, Map with a merge policy, or another result type?
14. **Resources:** Are `Files.lines`/I/O streams closed even on errors or early termination?
15. **Testing:** Have empty sources, duplicates, nulls (if applicable), ordering, limits, and large inputs been covered?

**Summary:** Read a Java Stream pipeline in three layers: **data source → intermediate operations → terminal operation**. The source determines the elements and resource responsibilities; intermediate operations describe transformations that are typically **lazy** and composed from small functions; the terminal operation **consumes** the pipeline to produce a result or perform an action. Understanding single-use, short-circuiting, execution ordering, optimizations, and side effects lets you use the Stream API as a reliable functional programming tool rather than merely loop replacement syntax.
