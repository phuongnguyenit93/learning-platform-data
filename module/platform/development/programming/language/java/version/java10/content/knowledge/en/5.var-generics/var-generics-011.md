# `var` with Intermediate Steps of a Stream in Java 10+

*Parent topic: `var` and generics. This lesson presents how static types are inferred when using `var` to hold intermediate stages of a Stream pipeline, along with Stream rules that continue to apply in modern Java. All complete programs use JDK 17 or later.*

## 1. What Will You Be Able to Do After This Lesson?

You will know how to:

1. Distinguish a **Stream source**, an **intermediate operation**, and a **terminal operation**.
2. Read the static type inferred by `var` at each step, including `Stream<T>`, `IntStream`, `Optional<T>`, and `List<T>`.
3. Track how the generic type parameter `T` transforms across `filter`, `map`, `flatMap`, `sorted`, and `distinct`.
4. Understand why assigning an intermediate step to `var` **does not execute the pipeline immediately**, and why a Stream is meant for only a single processing sequence.
5. Avoid wrongly inferring `Object` when the initializer is an under-constrained generic factory; avoid confusing intermediate streams with collections and terminal results.
6. Choose when to split a pipeline into multiple `var` variables for debugging, when to keep a fluent chain, and when to write explicit types.

`var` was introduced in Java 10 for **local variables with an initializer**. Java remains a **statically typed** language: the compiler determines a single type for the variable; `var` is not `dynamic`, does not change type per element flowing through the Stream, and does not alter API signatures.

## 2. Stream Pipelines and Where `var` Fits In

A pipeline typically has the structure:

```text
Collection or other source
    .stream()              -> Stream<T>
    .filter(predicate)     -> Stream<T>
    .map(function)         -> Stream<R>
    .flatMap(function)     -> Stream<R>
    .distinct() / .sorted() -> Stream<R>
    .toList() / .count() / .collect(...) -> Terminal result
```

Example:

```java
var words = java.util.List.of("java", "stream", "api"); // List<String>
var source = words.stream();                           // Stream<String>
var filtered = source.filter(s -> s.length() > 3);     // Stream<String>
var lengths = filtered.map(String::length);            // Stream<Integer>
var output = lengths.toList();                         // List<Integer>
```

Each variable has its **own static type** inferred from the return value of the method on the right-hand side. Even though all use `var`, `source` and `output` are **different kinds of values**: one is a Stream object describing the processing; the other is a List holding the result produced by the terminal operation.

Look at the key signatures:

| API | Input / Return Type | What Type Does `var` Receive? |
| --- | --- | --- |
| `Collection<T>.stream()` | `Stream<T>` | `Stream<T>` |
| `Stream<T>.filter(Predicate<? super T>)` | `Stream<T>` | Still `Stream<T>` |
| `Stream<T>.map(Function<? super T, ? extends R>)` | `Stream<R>` | New element type `R` |
| `Stream<T>.flatMap(Function<? super T, ? extends Stream<? extends R>>)` | `Stream<R>` | Flattened Stream |
| `Stream<T>.distinct()` | `Stream<T>` | Element type unchanged |
| `Stream<T>.sorted()` | `Stream<T>` | Element type unchanged |
| `Stream<T>.mapToInt(ToIntFunction<? super T>)` | `IntStream` | `IntStream`, not `Stream<Integer>` |
| `IntStream.boxed()` | `Stream<Integer>` | Back to an object Stream |
| `Stream<T>.toList()` | `List<T>` | Result list |
| `Stream<T>.count()` | `long` | Primitive `long` type |
| `Stream<T>.findFirst()` | `Optional<T>` | Possibly absent value |

In the table above, `T` is the element type before transformation; `R` is the element type after transformation. The `? super` and `? extends` bounds in generic parameters express the ability to pass compatible functions/predicates; this is checked by `javac`, not decided by `var`.

**Type-reading rule:** look at **the return type of the method at the final step of the initializer expression**, then trace backward to determine `T` or `R`. Do not rely only on variable names or printed values.

## 3. Complete Program: Holding Each Intermediate Step with `var`

Create a file **`StreamStageDemo.java`**:

```java
import java.util.List;

public class StreamStageDemo {
    public static void main(String[] args) {
        var names = List.of("  An  ", "Binh", "An", "Chi", "Binh", " ");

        var source = names.stream();
        var trimmed = source.map(String::trim);
        var nonBlank = trimmed.filter(s -> !s.isBlank());
        var unique = nonBlank.distinct();
        var sorted = unique.sorted();
        var result = sorted.toList();

        System.out.println(result);
        System.out.println(names.size());

        var lengths = result.stream().mapToInt(String::length);
        System.out.println(lengths.sum());
    }
}
```

Run with JDK 17 or later:

```bash
javac --release 17 StreamStageDemo.java
java StreamStageDemo
```

Exact stdout:

```text
[An, Binh, Chi]
6
9
```

### 3.1. Reading each inferred type

| Variable | Compile-Time Type | Reason |
| --- | --- | --- |
| `names` | `List<String>` | `List.of(...)` has `String` elements |
| `source` | `Stream<String>` | `stream()` takes `List`'s `String` elements |
| `trimmed` | `Stream<String>` | `String::trim` returns `String` |
| `nonBlank` | `Stream<String>` | `filter` only selects elements, does not change type |
| `unique` | `Stream<String>` | `distinct` only deduplicates by `equals` |
| `sorted` | `Stream<String>` | `sorted` only sorts, does not change type |
| `result` | `List<String>` | `Stream.toList()` is a terminal operation |
| `lengths` | `IntStream` | `mapToInt` switches to a primitive stream |

When `result` is produced, the trimmed names are filtered, deduplicated, and sorted into `[An, Binh, Chi]`. The original `names` list still has **6 elements**; Stream operations do not mutate the source collection.

Afterward, `mapToInt(String::length)` produces an `IntStream` containing the lengths `2`, `4`, `3`. `sum()` returns a primitive `int` with value `9`.

### 3.2. Why does splitting stages with `var` still work?

Both ways of writing describe the same pipeline, given the same source and functions.

**Combined into a fluent chain:**

```java
// Illustrative snippet inside a method that has variable names:
var result = names.stream()
        .map(String::trim)
        .filter(s -> !s.isBlank())
        .distinct()
        .sorted()
        .toList();
```

**Naming the steps** as in the complete program:

```java
var source = names.stream();
var trimmed = source.map(String::trim);
var nonBlank = trimmed.filter(s -> !s.isBlank());
var unique = nonBlank.distinct();
var sorted = unique.sorted();
var result = sorted.toList();
```

Splitting steps is useful when:

- You want to **inspect types** at `map`/`flatMap`/`mapToInt` boundaries.
- Naming clarifies data meaning, such as `nonBlank`, `unique`.
- A generic error appears at some step and you need to narrow down its location.
- You want to explain the pipeline in documentation or while learning.

Short, clear pipelines can stay in chained form to avoid too many local variables. Regardless of style, **each Stream that has participated in a pipeline cannot be reused to build a second pipeline**. This detail is especially easy to overlook when holding multiple `var` variables pointing to stages.

## 4. Distinguishing Intermediate Operations by Type Impact

### 4.1. `filter`, `distinct`, `sorted`, and `limit` preserve `T`

```java
// Snippets inside a method:
var source = List.of(5, 2, 5, 8, 1).stream(); // Stream<Integer>
var filtered = source.filter(n -> n > 2);     // Stream<Integer>
var unique = filtered.distinct();            // Stream<Integer>
var sorted = unique.sorted();                // Stream<Integer>
var limited = sorted.limit(2);               // Stream<Integer>
var result = limited.toList();               // List<Integer>
```

`filter` only decides whether to keep or drop elements. `distinct` checks duplicates using `equals`. `sorted` preserves `Integer` (the type must have valid comparison rules); `limit` only caps element count. None of these steps introduces a new element type `R`.

`skip`, `takeWhile`, and `dropWhile` do not change the element type either; ordering and stop conditions affect results, not the overall return type `Stream<T>`.

### 4.2. `map` transforms `T` into `R`

```java
var texts = List.of("one", "two").stream();  // Stream<String>
var lengths = texts.map(String::length);    // Stream<Integer>
var values = lengths.toList();              // List<Integer>
```

`String::length` yields `int`, yet `Stream.map` is a generic object Stream, so the `int` result is boxed into `Integer`. Therefore `lengths` is `Stream<Integer>`, and `values` is `List<Integer>`.

`map` does not force the type to change. For instance, `.map(String::toUpperCase)` still yields `Stream<String>`. Type `R` depends on the return type of the lambda or method reference.

Another example:

```java
var labels = List.of("a", "bbb").stream()
        .map(s -> s.length() > 1); // Stream<Boolean>
```

The primitive boolean from the comparison expression is boxed into `Boolean` in the object Stream.

### 4.3. `mapToInt`, `mapToLong`, `mapToDouble` create primitive streams

Instead of `Stream<Integer>`, you can use a primitive Stream:

```java
var lengths = List.of("a", "bbb").stream()
        .mapToInt(String::length);       // IntStream
var total = lengths.sum();             // int
```

`IntStream` supports `sum`, `average`, `summaryStatistics`, `min`, and `max` on primitive data without requiring boxing per element like `Stream<Integer>`. `average()` returns `OptionalDouble` to represent the empty-stream case.

Converting between primitive and object streams:

```java
var numbers = java.util.stream.IntStream.rangeClosed(1, 3); // IntStream
var boxed = numbers.boxed();                                // Stream<Integer>
var list = boxed.toList();                                  // List<Integer>
```

**There is no `IntStream.toList()`** in the Java 17 API: if `List<Integer>` is needed, use `boxed().toList()` or an appropriate collector; if a primitive array is needed, `IntStream.toArray()` returns `int[]`. Do not guess types from variable names like `numbers` or `list`; read the exact return type of the terminal operation.

### 4.4. `flatMap` changes the type and flattens the structure

Consider `List<List<String>>`:

```java
var groups = List.of(
        List.of("java", "stream"),
        List.of("var", "java")
); // List<List<String>>

var outer = groups.stream();               // Stream<List<String>>
var flat = outer.flatMap(List::stream);     // Stream<String>
var unique = flat.distinct();              // Stream<String>
var result = unique.sorted().toList();     // List<String>
```

`flatMap` takes each `List<String>` and produces a `Stream<String>`; it concatenates the sub-streams into one flat pipeline. If `map(List::stream)` were used instead, the result would be `Stream<Stream<String>>`, **unflattened**.

When combining `var` with `flatMap`, read carefully **which element type's Stream** the lambda returns; this is a common source of generic errors. Hovering over `flat` in an IDE helps check whether a nested type was accidentally kept.

### 4.5. Operations that change types indirectly

- `mapMulti` (available in modern Java since Java 16) can emit 0, 1, or more output elements per input element. Its signature carries the result parameter `R`, so watch out for type inference, especially when a method chain lacks context; write an explicit target type or generic parameter hint if needed.
- `Stream.ofNullable(value)` creates a Stream of 0 or 1 element. If only the `null` literal is passed with no type context, `var s = Stream.ofNullable(null);` usually infers `Stream<Object>`; if `Stream<String>` is desired, write `Stream.<String>ofNullable(null)` or an explicit target declaration.
- `Stream.empty()` with `var` and no target type is normally `Stream<Object>`. When `String` elements are needed, use `Stream.<String>empty()` or `Stream<String> s = Stream.empty();`.

## 5. Laziness: Assigning a Stage to `var` Does Not Traverse Elements Yet

Intermediate operations such as `filter`, `map`, `flatMap`, and `sorted` mainly **construct the pipeline**. Element processing is triggered when a terminal operation requests a result, such as `toList`, `sum`, `count`, or `findFirst`.

Create a file **`LazyPipelineDemo.java`**:

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

public class LazyPipelineDemo {
    public static void main(String[] args) {
        var observed = new AtomicInteger();

        var pipeline = List.of(1, 2, 3, 4, 5).stream()
                .filter(n -> {
                    observed.incrementAndGet();
                    return n % 2 == 0;
                })
                .map(n -> n * 10);

        System.out.println("before=" + observed.get());

        var result = pipeline.toList();

        System.out.println("result=" + result);
        System.out.println("after=" + observed.get());
    }
}
```

Run:

```bash
javac --release 17 LazyPipelineDemo.java
java LazyPipelineDemo
```

Exact stdout of this sequential program:

```text
before=0
result=[20, 40]
after=5
```

At the time `pipeline` is assigned, `filter` has not run yet, so the counter is `0`. After `toList()`, the elements have been tested through `filter`, and the result is `[20, 40]`. The example uses `AtomicInteger` **solely to illustrate processing timing**; production code should prefer side-effect-free lambdas and retrieve data through terminal operations.

**Do not take this example as a reason to design pipelines around side effects.** Streams can optimize certain operations, short-circuit evaluation, or run in parallel. In particular, some terminal operations like `count()` can deduce element counts from the source size and skip unnecessary `peek` or `map` steps. Side effects in `peek`/`map`/`filter` are not a reliable work-tracking mechanism for every pipeline.

### 5.1. Short-circuiting

`findFirst`, `anyMatch`, `allMatch`, `noneMatch`, and `limit` can stop a pipeline early depending on the source, ordering, and condition. For example:

```java
var firstEven = List.of(1, 3, 4, 6).stream()
        .filter(n -> n % 2 == 0)
        .findFirst(); // Optional<Integer> containing 4
```

The runtime is not required to process every element in order to find `4`. Therefore, do not design logic assuming "every element will definitely pass through `map`" when a terminal operation can short-circuit.

### 5.2. A Stream can be used for only one pipeline

**Intentionally invalid** example:

```java
var source = List.of("a", "b").stream();
var upper = source.map(String::toUpperCase);
var output = upper.toList();      // [A, B]
// source.count();                // Invalid: source has already participated in a pipeline
// upper.findFirst();             // Invalid: pipeline has already terminated
```

Under the Stream contract, a stream cannot be operated on again after an intermediate/terminal operation has already acted on it; many JVMs throw `IllegalStateException` if reuse is attempted. You should not rely on which implementation detects every kind of reuse.

To produce another result, call `.stream()` **again on the data source**:

```java
var values = List.of("a", "b");
var uppercase = values.stream().map(String::toUpperCase).toList();
var count = values.stream().count(); // 2L
```

`uppercase` is `List<String>`; `count` is primitive `long`. The two Streams are independent pipelines even though they share the same collection.

## 6. Example of Generics and `flatMap` with Structured Data

Create a file **`FlatMapStageDemo.java`**:

```java
import java.util.List;

public class FlatMapStageDemo {
    record Project(String name, List<String> labels) {}

    public static void main(String[] args) {
        var projects = List.of(
                new Project("Core", List.of("java", "api")),
                new Project("Portal", List.of("ui", "java"))
        );

        var tags = projects.stream()
                .flatMap(p -> p.labels().stream());

        var selected = tags.distinct().sorted().toList();

        var projectNames = projects.stream()
                .map(Project::name)
                .sorted()
                .toList();

        var labelCount = projects.stream()
                .flatMap(p -> p.labels().stream())
                .count();

        System.out.println(selected);
        System.out.println(projectNames);
        System.out.println(labelCount);
    }
}
```

Run:

```bash
javac --release 17 FlatMapStageDemo.java
java FlatMapStageDemo
```

Stdout:

```text
[api, java, ui]
[Core, Portal]
4
```

Here:

1. `projects` has type `List<Project>` (the `Project` record is officially supported since Java 16).
2. `projects.stream()` has type `Stream<Project>`.
3. `p.labels()` returns `List<String>`; `p.labels().stream()` is `Stream<String>`.
4. `flatMap(...)` therefore returns `Stream<String>`, so `tags` is no longer `Stream<Project>`.
5. `selected` is `List<String>`, consisting of 3 unique labels after `distinct()`/`sorted()`.
6. `projectNames` is `List<String>` because `Project::name` returns `String`.
7. `labelCount` is `long` and equals `4` because it counts **the total number of labels before deduplication**.

You can see that `var` avoids manually writing complex intermediate types, yet it can also make readers overlook a type-changing step. When hard to follow, use IDE hover to view generic signatures and add explicit type annotations where truly helpful.

## 7. Type Inference Trap: `var` Supplies No Target Context

### 7.1. Generic factories with unknown element type

`var` requires the type to be inferred from the **initializer**, whereas an explicit type on the left can supply context for a generic method/constructor.

```java
// Illustrative snippets inside a method:
var loose = java.util.stream.Stream.empty();       // Stream<Object>
var typed = java.util.stream.Stream.<String>empty(); // Stream<String>
java.util.stream.Stream<String> declared =
        java.util.stream.Stream.empty();            // Stream<String>
```

With no elements, `Stream.empty()` used with `var` has no narrower constraint and infers `Object`. This is a **generic inference issue**, not that `var` automatically chooses `Object` for every expression. `var text = "x";` is still `String` and `var one = List.of("x");` is still `List<String>`.

A similar trap:

```java
var rawLooking = new java.util.ArrayList<>();        // ArrayList<Object>
var typedList = new java.util.ArrayList<String>(); // ArrayList<String>
java.util.List<String> asList = new java.util.ArrayList<>();
```

`rawLooking` is not the raw `ArrayList` type; it is still **`ArrayList<Object>`**. However, the broad element type can cause assigning to `String` to fail compilation later.

### 7.2. Inferred types of terminal results are not Stream types

| Initializer Expression | Type of `var` | Notes |
| --- | --- | --- |
| `List.of("a").stream()` | `Stream<String>` | Stream source |
| `List.of("a").stream().map(String::length)` | `Stream<Integer>` | Intermediate object map step |
| `List.of("a").stream().mapToInt(String::length)` | `IntStream` | Intermediate primitive step |
| `List.of("a").stream().map(String::length).toList()` | `List<Integer>` | Unmodifiable terminal result |
| `List.of("a").stream().count()` | `long` | Element count |
| `List.of("a").stream().findFirst()` | `Optional<String>` | May or may not have a value |
| `List.of("a").stream().mapToInt(String::length).sum()` | `int` | Primitive sum result |
| `List.of("a").stream().mapToInt(String::length).average()` | `OptionalDouble` | Absent when `IntStream` is empty |

If the IDE shows `var` yet calling a method like `.sum()` fails, check whether the variable is actually `Stream<Integer>` or `IntStream`. The two types have different APIs, even though both deal with integers.

### 7.3. `map` and `flatMap`: inspect generics before guessing the result

```java
var teams = List.of(List.of("A", "B"), List.of("C"));

var nested = teams.stream().map(List::stream);
// nested: Stream<Stream<String>>

var flat = teams.stream().flatMap(List::stream);
// flat: Stream<String>
```

You cannot directly obtain `List<String>` from `nested.toList()`, because that result is `List<Stream<String>>`. If a flat list of names is wanted, use `flatMap` before `toList`. This is a classic case for placing a `var` variable at a suspect boundary and hovering to verify its type.

## 8. `toList`, `collect`, and Mutability of the Result

Since Java 16, `Stream.toList()` returns a **List that cannot be modified** via `add`, `remove`, or `set`; calling mutating operations throws `UnsupportedOperationException`. This **does not** mean every element object inside the list is immutable.

```java
var immutableResult = List.of("a", "b").stream()
        .map(String::toUpperCase)
        .toList();  // Unmodifiable List<String>

var mutableResult = List.of("a", "b").stream()
        .map(String::toUpperCase)
        .collect(java.util.stream.Collectors.toCollection(
                java.util.ArrayList::new)); // Mutable ArrayList<String>

mutableResult.add("C"); // Valid
```

If using `collect(Collectors.toList())`, the API contract does not specifically guarantee whether the returned list is always mutable or which class it belongs to. If mutability is required, choose `toCollection(ArrayList::new)`. With `Stream.toList()`, you know for certain it cannot be modified via the `List` API.

One detail that is easy to confuse: `Stream.toList()` can contain `null` elements if the pipeline produces them, whereas `List.of(...)` rejects `null` elements. That is a rule of the collection-creating APIs, not of `var`.

## 9. How to Debug When a Pipeline Has Many Intermediate Types

Suppose code has a compile error:

```java
// Intentionally erroneous example if uncommented:
var lengths = List.of("a", "bb").stream()
        .map(String::length); // Stream<Integer>
// int total = lengths.sum(); // Error: Stream<Integer> does not have sum()
```

There are two ways to fix this according to intent:

```java
// Option 1: use primitive IntStream from the start
var ints = List.of("a", "bb").stream()
        .mapToInt(String::length);
int total1 = ints.sum(); // 3

// Option 2: if already Stream<Integer>, convert to a new IntStream
var boxedLengths = List.of("a", "bb").stream()
        .map(String::length);
int total2 = boxedLengths.mapToInt(Integer::intValue).sum(); // 3
```

When errors involve Streams and `var`, proceed in order:

1. **Hover each variable** and inspect the type inferred by the IDE, especially before/after `map`, `flatMap`, `mapToInt`, and terminal operations.
2. **Read method signatures:** for `map`, what `R` does the lambda return; for `flatMap`, what `Stream<R>` does the lambda produce; for primitive streams, what type does the API return?
3. **Evaluate whether the initializer has generic context.** `Stream.empty()` and `new ArrayList<>()` without elements/target type can infer `Object`.
4. **Recompile at the project's exact language level**; use `javac --release 17 File.java` for examples and `-Xdiags:verbose` when clearer generic error diagnostics are needed.
5. **Do not try to reuse a Stream** after another step has operated on it; create a new Stream from the source if a second pass is needed.
6. **Check the terminal operation.** `toList` returns `List<T>`, `count` returns `long`, `findFirst` returns `Optional<T>`; they do not preserve `Stream<T>`.
7. **Choose the clearest expression:** chain to keep flow readable; split `var` when a domain step needs a name or type inspection; declare explicit types when emphasizing an API contract.

You do not need to convert every `var` into long declarations to fix errors. Real issues usually lie in input element types, generic signatures, wrong Stream kinds, or pipeline reuse.

## 10. Notes on Performance, Parallel Processing, and Resources

### 10.1. `var` does not optimize Streams for you

`var` is syntax that lets the compiler infer local types. It **does not** alter Stream laziness, boxing counts, or parallel execution mechanics.

- `Stream<Integer>` and `IntStream` differ: when processing numbers repeatedly, primitive streams can reduce boxing and provide suitable aggregations. Measure in practice before claiming something is faster.
- `parallel()` creates a parallel execution path; it does not automatically improve performance and incurs splitting/merging overhead. With small datasets, lightweight work, or transformations with side effects, results can be slower or wrong due to race conditions.
- Use `forEachOrdered` if observation order on a pipeline with encounter order is genuinely needed; a parallel stream's `forEach` does not guarantee that order.
- Do not replace aggregations with an external variable like `int[] sum = {0};` mutated inside a lambda. With parallel streams, this risks data races and breaks the declarative intent of Streams; use `sum`, `reduce`, or an appropriate collector.
- Some `stateful` intermediate operations, such as `sorted` and `distinct`, may need to buffer/coordinate extra data; `limit` and `skip` affect the amount of work. Do not optimize based solely on the number of `var` variables.

### 10.2. Resource-backed Streams must be closed

Streams from `List.stream()` do not own I/O resources needing closure in the examples above. Conversely, a Stream from `Files.lines(path)` holds an associated file resource; use try-with-resources:

```java
// Illustrative snippet in a method declaring IOException;
 // path is an existing java.nio.file.Path variable:
try (var lines = java.nio.file.Files.lines(path)) {
    var cleaned = lines.map(String::strip)
            .filter(s -> !s.isBlank())
            .toList();
    System.out.println(cleaned.size());
}
```

Here `lines` is inferred as `Stream<String>` and is closed upon exiting the try block. `cleaned` is a `List<String>` already materialized before the Stream closes. This is an illustrative snippet depending on `path`; it is not a standalone runnable program.

## 11. Misconceptions to Avoid

| Misconception | Reality |
| --- | --- |
| "`var stream = list.stream().filter(...)` has already filtered the entire list." | `filter` is intermediate, typically lazy; a terminal operation triggers element traversal. |
| "After `filter`, the variable automatically narrows to a more specific element type." | `filter` returns `Stream<T>`, and does not change the generic type merely because a predicate checks values. |
| "`map(String::length)` produces `IntStream`." | `map` yields `Stream<Integer>`; for primitive streams use `mapToInt`. |
| "`map(List::stream)` flattens nested lists." | `map` produces `Stream<Stream<T>>`; use `flatMap` to flatten. |
| "You can reuse `source` after creating `mapped = source.map(...)`." | One Stream belongs to one pipeline; obtain a fresh Stream from the source for another branch. |
| "`var` is dynamic so each step can change type per element." | Every `var` variable has exactly one static type determined at compile time. |
| "`Stream.empty()` with `var` will infer the type I want." | Without generic context, it may infer `Object`; specify target/generic type explicitly. |
| "`toList()` returns a Stream or a mutable List." | `toList()` returns an unmodifiable List under the modern contract. |
| "`parallelStream()` is always fast and safe." | Check operations, shared state, ordering, and benchmark performance. |
| "`peek` always runs exactly once for every element." | Do not rely on side effects in `peek`; pipelines can optimize or short-circuit. |

## 12. Exercises with Answers

**Exercise 1 — Reading types step by step.** Examine the code:

```java
var a = List.of("a", "abcd").stream();
var b = a.filter(s -> s.length() > 1);
var c = b.map(String::length);
var d = c.toList();
```

Determine the type of each variable.

**Answer:** `a` is `Stream<String>`, `b` is `Stream<String>`, `c` is `Stream<Integer>`, and `d` is `List<Integer>` with value `[4]`. `filter` does not change type; `map` changes element type; `toList` terminates the pipeline.

**Exercise 2 — Sum of lengths.** Why does this code fail to compile on the `sum` line?

```java
var lengths = List.of("abc", "de").stream()
        .map(String::length);
// var total = lengths.sum();
```

**Answer:** `lengths` is `Stream<Integer>`, so it has no `sum()`. Write `mapToInt(String::length).sum()` on a new Stream to obtain a primitive `int` equal to `5`, or convert with `lengths.mapToInt(Integer::intValue).sum()` within the same pipeline.

**Exercise 3 — Counting with deduplication.** Given:

```java
var result = List.of("b", "a", "b").stream()
        .distinct()
        .sorted()
        .toList();
```

What are the result and type?

**Answer:** `result` is `List<String>` with value `[a, b]`. `distinct` does not change generic `String`; `sorted` sorts; `toList` creates an unmodifiable result list.

**Exercise 4 — Can a Stream be used twice?**

```java
var stream = List.of(1, 2, 3).stream();
var mapped = stream.map(n -> n * 2);
var first = mapped.findFirst();
// var count = mapped.count();
```

**Answer:** The line `mapped.count()` is invalid usage: `mapped` was already consumed by the terminal `findFirst()`. If you want to count, create a new Stream from the `List`. `first` is `Optional<Integer>` containing `2`.

**Exercise 5 — Determining `flatMap` output.**

```java
var nested = List.of(List.of(1, 2), List.of(3));
var flatten = nested.stream().flatMap(List::stream);
var sum = flatten.mapToInt(Integer::intValue).sum();
```

**Answer:** `flatten` has type `Stream<Integer>`; `sum` is `int` equal to `6`. `flatMap` flattens from `Stream<List<Integer>>` to `Stream<Integer>`.

**Exercise 6 — Recognizing `Object` inference.** Why is `var items = Stream.empty();` not necessarily `Stream<String>`?

**Answer:** There are no elements and no `String` target type in the `var` context, so `T` is inferred as `Object`. If `String` is needed, use `var items = Stream.<String>empty();` or `Stream<String> items = Stream.empty();`.

## 13. Summary of the Mental Model

When reading `var` in a Stream pipeline, trace **the data types flowing through each step**, not just the final result:

- Start from the source: `Collection<T>.stream()` creates `Stream<T>`.
- Some steps only filter/order while preserving `T`: `filter`, `distinct`, `sorted`, `limit`.
- Some steps transform types: `map` and `flatMap` yield `Stream<R>`; `mapToInt` switches to `IntStream`.
- Terminal steps convert the processing description into a result: `toList`, `count`, `sum`, `findFirst`, or `collect`.
- All of the above types are determined **at compile time**, even though element operations are normally evaluated only when the terminal operation runs.
- Each Stream belongs to one pipeline; to reuse data, obtain a fresh Stream from the source and consider resource handling.

With those principles, `var` keeps Stream code concise while remaining type-clear. When pipelines grow complex, meaningful intermediate names, reading API signatures, and checking via IDE/`javac` preserve Java's full type safety.
