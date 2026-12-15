# Distinguishing Java 10 Collectors from Java 16+ `Stream.toList()`

## Lesson Objective

Java 10 added collectors such as `Collectors.toUnmodifiableList()` and `Collectors.toUnmodifiableSet()`, allowing stream elements to be gathered into **unmodifiable** collections. Starting in **Java 16**, the `Stream` interface gained the `toList()` terminal method. Despite similar names, these are **not the same API**, and they have practical differences in `null` handling, generic type inference, usability as downstream collectors, and result types.

After this lesson, you can:

- Distinguish `stream.collect(Collectors.toUnmodifiableList())` (Java 10+) from `stream.toList()` (Java 16+).
- Understand that `Collectors.toUnmodifiableSet()` creates a **Set**, which cannot be directly replaced by `Stream.toList()` returning a **List**.
- Know when a stream containing `null` can be processed with `toList()`, while `toUnmodifiableList()`/`toUnmodifiableSet()` reject it.
- Compare both methods against `Collectors.toList()`, which guarantees neither implementation type nor result mutability.
- Choose the right API for ordered streams, duplicate data, nested collectors in `groupingBy`, and explicit generic types.
- Run a Java 17+ program with deterministic output.

> This content uses only mechanisms still applicable in modern Java. Older APIs such as `Collectors.toList()` remain valid and useful, yet their contracts should not be equated with `Stream.toList()`.

## 1. Three Methods Containing `toList` with Different Contracts

~~~java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

// Examples placed inside a method:
List<String> a = Stream.of("A", "B")
        .collect(Collectors.toUnmodifiableList()); // Available since Java 10

List<String> b = Stream.of("A", "B").toList();     // Available since Java 16

List<String> c = Stream.of("A", "B")
        .collect(Collectors.toList());           // Collectors API available since Java 8
~~~

In all three cases, the result has static type `List<String>`. However, **contracts for mutability, `null` policy, and API call form differ**.

| Criterion | `collect(Collectors.toUnmodifiableList())` | `Stream.toList()` | `collect(Collectors.toList())` |
| --- | --- | --- | --- |
| API available since | Java 10+ | Java 16+ | Java 8+, still used today |
| Usage | `Collector` passed to `collect` | Terminal method on `Stream` | `Collector` passed to `collect` |
| Result type | `List<T>` | `List<T>` | `List<T>` |
| Ordering | Preserves encounter order if stream is ordered | Preserves encounter order if stream is ordered | Preserves encounter order if stream is ordered |
| Modifiable result? | **No** | **No** | **No guarantee** on mutability |
| `null` elements | **Rejected**, throws `NullPointerException` | **May contain `null`** | Do not rely on an unguaranteed `null` policy in the contract |
| Usable as downstream collector? | **Yes** | **No** | **Yes** |
| Preserves duplicates? | Yes | Yes | Yes |

Both results from `toUnmodifiableList()` and `Stream.toList()` reject `add`, `remove`, `set`, or other structural mutations. Yet this does **not** mean they are the same object, share the same internal implementation class, or are interchangeable in every context.

## 2. `Collectors.toUnmodifiableList()` — The Java 10 Collector

Syntax:

~~~java
var names = Stream.of("An", "Binh", "An")
        .collect(Collectors.toUnmodifiableList());
~~~

`toUnmodifiableList()` is a **factory returning `Collector<T, ?, List<T>>`**. `collect(...)` is the Stream terminal operation: it takes the collector and runs its accumulation/combining/finishing steps.

Key properties:

- Result is an **unmodifiable** `List<T>`.
- Preserves elements **in encounter order** when the stream is ordered, and **does not automatically deduplicate**.
- Rejects `null` elements; throws `NullPointerException` if the stream passes `null`.
- Can be passed into other `collect` operations, especially as a **downstream collector** for `groupingBy` or `mapping`.
- Guarantees no concrete implementation class for the resulting List; do not use `getClass()` to infer semantics.

Example:

~~~java
var names = Stream.of("An", "Binh", "An")
        .collect(Collectors.toUnmodifiableList());

System.out.println(names); // [An, Binh, An]
// names.add("Chi");       // UnsupportedOperationException
~~~

Duplicates are preserved because this is a **List**, not a Set.

## 3. `Stream.toList()` — Method Added in Java 16

More concise syntax:

~~~java
var names = Stream.of("An", "Binh", "An").toList();
~~~

Here `toList()` is a **method on `Stream<T>`**, not on `Collectors`. It is a *terminal operation* that directly returns `List<T>`.

Core contract:

- Result is **unmodifiable**; calling operations that alter List contents throws `UnsupportedOperationException`.
- Preserves encounter order if the stream has an encounter order; otherwise, do not guess any specific order.
- Preserves **duplicate elements**.
- Can contain `null` elements, unlike `Collectors.toUnmodifiableList()`.
- Guarantees no implementation class, serializability, or object identity; the result may be a *value-based* object.

~~~java
var result = Stream.<String>of("An", null, "Binh").toList();

System.out.println(result.size());          // 3
System.out.println(result.contains(null));  // true
// result.add("Chi");                       // UnsupportedOperationException
~~~

Accepting `null` **does not mean `null` is a good design choice**. You still need a clear policy for missing data. If the goal is removing `null`, filter per business rules before creating the List.

Do not confuse `Stream.toList()` with `List.of(...)` or `List.copyOf(collection)`: those two List factories reject `null` elements. Consequently, passing a `Stream.toList()` result into `List.copyOf` **can throw `NullPointerException`** if the List contains `null`.

## 4. `Collectors.toUnmodifiableSet()` — Also Added in Java 10

`Stream.toList()` is not an equivalent replacement for `Collectors.toUnmodifiableSet()`, because **List and Set have different contracts**.

~~~java
var uniqueNames = Stream.of("An", "Binh", "An")
        .collect(Collectors.toUnmodifiableSet());

System.out.println(uniqueNames.size());          // 2
System.out.println(uniqueNames.contains("An"));  // true
~~~

Important points:

- `Collectors.toUnmodifiableSet()` returns an **unmodifiable** `Set<T>`.
- It removes duplicates under `equals`; if there are distinct yet equal objects, **no specific representative is guaranteed to be kept**.
- It **does not accept `null`**.
- It is a collector with **no iteration order guarantee**, even when the source stream is ordered.
- Differs from `Stream.toList()`: List keeps duplicates and order when encounter order exists.

Comparing on one source:

~~~java
var list = Stream.of("A", "B", "A").toList();
var set = Stream.of("A", "B", "A")
        .collect(Collectors.toUnmodifiableSet());

System.out.println(list.size()); // 3
System.out.println(set.size());  // 2
~~~

If you want a unique List preserving first-appearance order in an ordered stream, you can use `stream.distinct().toList()`. However, if an API requires a `Set<T>` to express uniqueness and membership queries, use an appropriate Set collector. Never force a Set into a List just for shorter syntax.

## 5. `null`: The Most Error-Prone Distinction

Observe the same sequence of values:

~~~java
var allowed = Stream.<String>of("A", null, "B").toList();
// allowed has 3 elements, including null.

var rejected = Stream.<String>of("A", null, "B")
        .collect(Collectors.toUnmodifiableList());
// Throws NullPointerException: no result List is created.
~~~

Note that these are **two separate streams** created from the same data. A stream already consumed by a terminal operation cannot be reused to collect a second time.

The Java 10 Set collector also rejects `null`:

~~~java
// Throws NullPointerException:
Stream.<String>of("A", null)
        .collect(Collectors.toUnmodifiableSet());
~~~

**Quick selection rule when the source may contain `null`:**

1. If `null` is a data error, validate or filter beforehand; use `toUnmodifiableList()` to keep enforcing the strict constraint, or report a clear error yourself before collecting.
2. If business rules genuinely allow retaining `null` in the List, `Stream.toList()` can preserve the data; code consuming the List afterward must still handle `null` safely.
3. If the goal is an unmodifiable Set, `toUnmodifiableSet()` has no option to keep `null`; sanitize data or represent missing values differently before collecting.

Example intentionally filtering `null`:

~~~java
var names = Stream.<String>of("An", null, "Binh")
        .filter(java.util.Objects::nonNull)
        .toList();

System.out.println(names); // [An, Binh]
~~~

This is **behavior performed by `filter`**, not `Stream.toList()` automatically removing `null`.

## 6. `Collectors.toList()` Is Not `Stream.toList()`

This is a common confusion:

~~~java
var byCollector = Stream.of("A", "B")
        .collect(Collectors.toList());

var byStream = Stream.of("A", "B").toList();
~~~

`Collectors.toList()` has existed since Java 8 and remains in use. Its contract **offers no guarantees** about concrete List type, mutability, thread-safety, or serializability of the result. On common JDKs, the result is often a mutable `ArrayList`, yet **that implementation detail must not be treated as a program contract**.

Conversely, `Stream.toList()` **guarantees unmodifiability**. Therefore, **do not mechanically replace**:

~~~java
var names = stream.collect(Collectors.toList());
// with:
var names = stream.toList();
~~~

if subsequent code calls `add`, `remove`, or `set`, or relies on mutability not guaranteed by `Collectors.toList()`.

When **a mutable list must be guaranteed**, state it explicitly:

~~~java
var writable = Stream.of("A", "B")
        .collect(Collectors.toCollection(java.util.ArrayList::new));

writable.add("C");
System.out.println(writable); // [A, B, C]
~~~

`Collectors.toCollection(ArrayList::new)` explicitly states the mutable collection type to build, avoiding reliance on `Collectors.toList()`'s implicit implementation.

## 7. When a Downstream Collector Is Needed, `Stream.toList()` Cannot Substitute

`Stream.toList()` is a **terminal operation returning a List**, not a `Collector` object. Therefore it cannot be passed directly where a downstream collector is required.

Example grouping strings by length and creating an unmodifiable List per group:

~~~java
var groups = Stream.of("a", "cat", "dog")
        .collect(Collectors.groupingBy(
                String::length,
                Collectors.toUnmodifiableList()
        ));
~~~

`groups` has corresponding type `Map<Integer, List<String>>`. Each group's List is built by `toUnmodifiableList()`, so it cannot be modified:

~~~java
System.out.println(groups.get(3)); // [cat, dog]
// groups.get(3).add("fox");       // UnsupportedOperationException
~~~

Meanwhile, the following line is **invalid**, because `Stream.toList()` is not a Collector to pass into `groupingBy`:

~~~java
// Invalid API usage, does not compile:
// Stream.of("a", "cat").collect(
//     Collectors.groupingBy(String::length, Stream.toList())
// );
~~~

Note: each group's List being unmodifiable **does not itself make the enclosing Map unmodifiable**. If the contract requires an unmodifiable Map snapshot, handle the Map layer separately, for example applying `Map.copyOf(groups)` when the source is suitable. `Map.copyOf` does not deep-copy values, so using unmodifiable Lists here helps reduce the risk of mutating group contents through references.

These collectors can be used inside `mapping`, `filtering`, `flatMapping`, or other grouping operations when an API signature expects a `Collector`. `Stream.toList()` is called when you want a resulting List at the **end** of a pipeline.

## 8. Generic Inference: `toList()` Can Differ from `collect`

Syntactically and in type inference, `Stream.toList()` returns `List<T>` matching the exact type parameter `T` of the current stream. It does not use the assignment's target type to change the already-determined stream element type.

~~~java
List<CharSequence> fromCollector =
        Stream.of("An", "Binh").collect(Collectors.toList());

List<CharSequence> fromStream =
        Stream.<CharSequence>of("An", "Binh").toList();
~~~

Both declarations are valid. On the first line, calling `collect` with a generic method can leverage target typing during inference; on the second line, `<CharSequence>` is specified directly on the stream factory to produce `Stream<CharSequence>`.

Meanwhile:

~~~java
// Compile error: Stream.of("An", "Binh") infers Stream<String>
// and Stream.toList() returns List<String>.
// List<CharSequence> invalid = Stream.of("An", "Binh").toList();
~~~

`List<String>` cannot be assigned to `List<CharSequence>` because Java generics are **invariant**. `Stream.toList()` does not automatically convert `List<String>` to `List<CharSequence>`.

The fix is to declare the right stream type if business logic truly needs `CharSequence`:

~~~java
var chars = Stream.<CharSequence>of("An", "Binh").toList();
// chars has type List<CharSequence>.
~~~

This shows that “both return a List” does not mean generic expressions share identical inference rules.

## 9. Complete Java 17+ Program

Save to file **CollectorVsToListDemo.java**:

~~~java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class CollectorVsToListDemo {
    private static void showAdd(String label, List<String> values) {
        try {
            values.add("C");
            System.out.println(label + ": add supported");
        } catch (UnsupportedOperationException e) {
            System.out.println(label + ": UnsupportedOperationException");
        }
    }

    public static void main(String[] args) {
        var byCollector = Stream.of("A", "B", "A")
                .collect(Collectors.toUnmodifiableList());
        var byStream = Stream.of("A", "B", "A").toList();
        var byOldCollector = Stream.of("A", "B", "A")
                .collect(Collectors.toList());

        System.out.println("collector list: " + byCollector);
        System.out.println("stream list: " + byStream);
        System.out.println("collect toList size: " + byOldCollector.size());
        showAdd("collector list", byCollector);
        showAdd("stream list", byStream);

        var listWithNull = Stream.<String>of("A", null, "B").toList();
        System.out.println(
                "stream list contains null: " + listWithNull.contains(null)
        );

        try {
            Stream.<String>of("A", null, "B")
                    .collect(Collectors.toUnmodifiableList());
        } catch (NullPointerException ex) {
            System.out.println(
                    "unmodifiable collector null: NullPointerException"
            );
        }

        var set = Stream.of("A", "B", "A")
                .collect(Collectors.toUnmodifiableSet());
        System.out.println("unmodifiable set size: " + set.size());
        System.out.println("unmodifiable set has B: " + set.contains("B"));

        try {
            Stream.<String>of("A", null)
                    .collect(Collectors.toUnmodifiableSet());
        } catch (NullPointerException ex) {
            System.out.println(
                    "unmodifiable set null: NullPointerException"
            );
        }

        var grouped = Stream.of("a", "cat", "dog")
                .collect(Collectors.groupingBy(
                        String::length,
                        Collectors.toUnmodifiableList()
                ));
        System.out.println("length 3: " + grouped.get(3));

        try {
            grouped.get(3).add("fox");
        } catch (UnsupportedOperationException ex) {
            System.out.println(
                    "downstream list: UnsupportedOperationException"
            );
        }
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac CollectorVsToListDemo.java
java CollectorVsToListDemo
~~~

Expected output:

~~~text
collector list: [A, B, A]
stream list: [A, B, A]
collect toList size: 3
collector list: UnsupportedOperationException
stream list: UnsupportedOperationException
stream list contains null: true
unmodifiable collector null: NullPointerException
unmodifiable set size: 2
unmodifiable set has B: true
unmodifiable set null: NullPointerException
length 3: [cat, dog]
downstream list: UnsupportedOperationException
~~~

**Analysis:**

1. Both `toUnmodifiableList()` and `Stream.toList()` keep `[A, B, A]` in encounter order; both Lists reject `add`.
2. `Collectors.toList()` is still invoked validly; the example prints only its size, without guessing mutability of this collector's result.
3. `Stream.toList()` keeps `null`. The `toUnmodifiableList()` collector rejects `null` with `NullPointerException`.
4. `toUnmodifiableSet()` keeps only two unique values and rejects `null`. The example uses `size` and `contains`, without printing Set iteration order.
5. `groupingBy` combined with the `toUnmodifiableList()` downstream collector creates unmodifiable Lists per group.

The program does not depend on internal implementation classes, specific exception messages, or Set/Map iteration order, so stdout is deterministic.

## 10. Encounter Order, Duplicates, and Parallel Streams

### Ordered Streams

With `Stream.of("A", "B", "A")`, encounter order is defined by the order elements were supplied. Both `Stream.toList()` and `Collectors.toUnmodifiableList()` preserve that order; since this is a List, duplicates are also kept.

### Streams Without Guaranteed Order

For example, a stream obtained from a `HashSet` does not guarantee encounter order. Calling `toList()` or collecting with `toUnmodifiableList()` does not automatically establish a meaningful business order. If a fixed order is needed, apply `sorted()` with a suitable comparator before collecting.

### Parallel Streams

Both List-creation approaches work with parallel pipelines when adhering to Stream contracts. Do not conclude one is faster merely from shorter syntax; performance depends on size, source, pipeline, environment, JDK, and benchmarking methodology.

In all cases, a stream **cannot be reused after a terminal operation**:

~~~java
var stream = Stream.of("A", "B");
var first = stream.toList();

// Invalid due to consumed stream state:
// var second = stream.collect(Collectors.toUnmodifiableList());
~~~

If comparison is needed, create **two fresh streams** from the same data, as shown in the complete program example.

## 11. Unmodifiable Structure Does Not Mean Deeply Immutable Elements

A List returned by `Stream.toList()` or `Collectors.toUnmodifiableList()` blocks `add`, `remove`, `set`, yet **does not automatically deep-copy** individual elements:

~~~java
var builder = new StringBuilder("old");
var byStream = Stream.of(builder).toList();
var byCollector = Stream.of(builder)
        .collect(Collectors.toUnmodifiableList());

builder.append("-new");

System.out.println(byStream.get(0));    // old-new
System.out.println(byCollector.get(0)); // old-new
~~~

Both Lists hold references to the same `StringBuilder`. External state changes on the object remain observable through the List. If business logic requires immutable data, consider immutable elements or intentionally copy state before collecting.

This also applies to Sets from `Collectors.toUnmodifiableSet()`. With a Set, mutating fields participating in `equals`/`hashCode` after insertion can cause logic bugs; prefer immutable elements when used as Set elements.

## 12. Selection Rules in Application Code

| Scenario | Consider | Why |
| --- | --- | --- |
| Using Java 17+; need an unmodifiable List accepting existing data | `stream.toList()` | Concise, terminal operation, preserves encounter order |
| Need an unmodifiable List rejecting `null` elements | `collect(Collectors.toUnmodifiableList())` | Java 10 collector with `null`-rejection contract |
| Need an unmodifiable Set, unique elements, no `null` | `collect(Collectors.toUnmodifiableSet())` | Proper `Set<T>` type, removes duplicates |
| Need a List per group in `groupingBy` or `mapping` | `Collectors.toUnmodifiableList()` as downstream | `Stream.toList()` is not a Collector |
| Need a guaranteed mutable List | `collect(Collectors.toCollection(ArrayList::new))` | Explicitly specifies a mutable implementation |
| Existing code using `collect(Collectors.toList())` | Check post-collect usage | Contract does not guarantee mutability; avoid mechanical `toList()` swap |
| Want to deduplicate while keeping first-appearance order in an ordered stream | `stream.distinct().toList()` | List keeps encounter order after `distinct()` |
| Need deterministic order from an unordered source | `stream.sorted(...).toList()` | Sort before collecting |
| Need `List<CharSequence>` from `String` literals with `Stream.toList()` | `Stream.<CharSequence>of(...).toList()` | Specify stream element type before calling `toList()` |

If supporting Java 10–15 runtimes, code calling `Stream.toList()` cannot compile for those versions; the Java 10 collectors are the right choice when unmodifiable output is needed. If targeting Java 17+ like the examples in this lesson, both options are available.

## 13. Common Mistakes

**Mistake 1 — Equating `Stream.toList()` with `Collectors.toList()`:** the former guarantees an unmodifiable List, whereas the latter **makes no guarantee** whether the List is modifiable. Do not treat mutability observed on one JDK as an API design basis.

**Mistake 2 — Thinking `toUnmodifiableList()` is always equivalent to `Stream.toList()`:** the two methods **differ when `null` is present** and in their API role (`Collector` vs. terminal operation).

**Mistake 3 — Using `Stream.toList()` when a Set is intended:** List keeps duplicates, whereas `toUnmodifiableSet()` removes duplicates. Pick the result type per the business contract, not merely for concise syntax.

**Mistake 4 — Thinking `toUnmodifiableSet()` preserves stream order:** there is no iteration order guarantee. Using Set's `toString()` for comparisons can make tests implementation-dependent.

**Mistake 5 — Trying to pass `Stream.toList()` where a `Collector` is expected:** `toList()` returns a List; downstream requires a Collector such as `Collectors.toUnmodifiableList()`.

**Mistake 6 — Reusing a Stream after calling a terminal operation:** the stream is consumed; create a new stream if you need to collect again differently.

**Mistake 7 — Thinking unmodifiable means elements are immutable:** mutable objects can still change state, even though the List/Set structure cannot be modified.

**Mistake 8 — Overlooking generic invariance:** `Stream<String>.toList()` returns `List<String>`; it does not automatically become `List<CharSequence>`. Choose the right stream type or use a generic method with proper target typing.

## 14. Self-Check

Treat the following snippets as standalone illustrations with suitable imports:

~~~java
var a = Stream.of("x", "y", "x").toList();
var b = Stream.of("x", "y", "x")
        .collect(Collectors.toUnmodifiableList());
var c = Stream.of("x", "y", "x")
        .collect(Collectors.toUnmodifiableSet());

var d = Stream.<String>of("x", null).toList();
// var e = Stream.<String>of("x", null)
//         .collect(Collectors.toUnmodifiableList());
~~~

Answer the following:

1. What are the sizes of `a`, `b`, and `c`?
2. Can `a.add("z")` or `b.add("z")` succeed?
3. Is `d` created successfully?
4. Why will line `e`, if uncommented, fail at runtime?
5. When using `groupingBy(..., downstream)`, do you use `Stream.toList()` or `Collectors.toUnmodifiableList()`?
6. Does `Collectors.toList()` guarantee the result is a mutable `ArrayList`?

**Answers:** (1) `a=3`, `b=3`, `c=2`; (2) no, both throw `UnsupportedOperationException`; (3) yes, `d` contains `"x"` and `null`; (4) `toUnmodifiableList()` rejects `null`, throwing `NullPointerException`; (5) use `Collectors.toUnmodifiableList()` because it is a Collector; (6) no, there is no such guarantee in the API.

## 15. Takeaways and Standard Documentation

- **Java 10:** `Collectors.toUnmodifiableList()` and `Collectors.toUnmodifiableSet()` are **collectors** creating unmodifiable collections; they reject `null`.
- **Java 16:** `Stream.toList()` is a **terminal operation** returning an unmodifiable List that retains `null` if the stream contains `null`.
- **Java 8+:** `Collectors.toList()` remains valid, yet **does not guarantee List mutability**. When a guaranteed mutable List is needed, use `toCollection(ArrayList::new)`.
- List keeps duplicates and encounter order if present; Set removes duplicates and `toUnmodifiableSet()` guarantees no iteration order.
- `Stream.toList()` cannot replace collectors in APIs requiring a `Collector`, such as `groupingBy` downstream.
- Both unmodifiable List forms **do not deep-copy** elements; design separately if deep immutability is desired.

Official documentation still applicable:

- [Java SE 17 — `Stream.toList()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html#toList())
- [Java SE 17 — `Collectors.toUnmodifiableList()`, `toUnmodifiableSet()`, `toList()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Collectors.html)
- [Java SE 17 — `Collectors.groupingBy` and downstream collectors](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Collectors.html#groupingBy(java.util.function.Function,java.util.stream.Collector))
- [Java SE 17 — `List` and unmodifiable List](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html)

**Conclusion:** When reading modern Java code, do not compare just the `toList` name. Check the **Java version**, **List vs. Set result type**, **mutability**, **`null` policy**, **generic type inference**, and **whether the API requires a Collector or a terminal operation**. These are the differences that determine when to use the Java 10 collectors versus Java 16's `Stream.toList()`.