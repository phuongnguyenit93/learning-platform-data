# Stream Is a Processing Pipeline Rather Than Data Storage (Java 8)

## 1. Understanding the True Nature of `Stream`

In Java, **`java.util.stream.Stream<T>` represents a sequence of elements processed through a pipeline of operations**, **not a data structure for storing elements** like `List`, `Set`, or an array. A Stream describes a **data source** and **the computations to be performed on elements from that source**; those computations can be executed when a **terminal operation** requests a result.

For example:

```java
List<String> names = Arrays.asList("An", "Binh", "Chi");

List<String> result = names.stream()
        .filter(s -> s.length() >= 3)
        .map(String::toUpperCase)
        .collect(Collectors.toList());
```

This is an **illustrative code snippet inside a method**, with imports from `java.util` and `java.util.stream.Collectors`. `names` is the **collection storing the data**; `names.stream()` is the **processing stream** passing through filtering and transformation steps. `result` is the **new collection** created at the `collect` step. The Stream in between **does not itself hold a list of filtered elements** for you to access by index.

**Lesson objectives:**

- Distinguish between **data source**, **stream pipeline**, and **terminal result**.
- Grasp the core characteristics: **no storage**, **lazy intermediate operations**, **single-use/consumable**, potential **short-circuiting**, and aggregate processing.
- Explain why `filter` and `map` do not automatically modify the source `List`, while `collect` creates a concrete result destination.
- Understand how a stream begins evaluation and the cases where a stream cannot be reused after a terminal operation.
- Apply the **non-interference** and **stateless behavioral parameters** principles to avoid bugs when the source changes or when running in parallel.
- Know when to use `Stream`, when to keep `Collection`, and how to convert between the two models.
- Recognize misconceptions about laziness, side effects, `count`, `forEach`, `Stream.toList()`, and infinite elements.

**Scope:** the principles below were introduced in Java 8 and **still apply in modern Java**. This lesson uses current APIs and does not teach obsolete or legacy mechanisms. The main examples run on JDK 17+ and only use features available since Java 8.

## 2. Collection Stores Data; Stream Describes Computations

| Aspect | `Collection` such as `List`, `Set` | `Stream` |
| --- | --- | --- |
| Primary goal | **Manage and access elements** | **Describe and execute aggregate processing operations** |
| Element storage | Yes; the collection holds/structures the elements | **Not itself a storage repository for elements** |
| Index access | `List.get(index)` may be supported | No `stream.get(index)` |
| Multiple traversals | Usually creates a new iterator to traverse the collection again | A stream pipeline can only be **consumed once** |
| Element mutation | Has APIs like `add`, `remove`, `set` depending on type | `map` and `filter` describe a processing view, not writing back into the source |
| Result | Collection continues managing its own data | Terminal operation can return a collection, number, boolean, `Optional`, array, or perform a side effect |
| Laziness | Calling `add`/`get` takes effect immediately per contract | Intermediate operations are **lazy**; a terminal operation triggers processing |
| Size | Collections are usually finite and have `size()` | Streams can be finite or **unbounded in the number of elements** |

**Key takeaway:** Collection answers *"Where does the data live, how is it stored and accessed?"*; Stream answers *"What computation do we want to perform on a sequence of elements?"*.

A `Stream` can originate from a `List`, `Set`, array, `IntStream.range`, a generator, a file/I/O source, or another source that supplies elements. **A Stream and its data source are not the same entity.** Creating a stream from a collection does not turn the collection into a stream or transfer ownership of all elements to the stream.

### Do Not Confuse with `InputStream`

`java.io.InputStream` is an API for reading **bytes from an input source**; `java.util.stream.Stream<T>` is an abstraction for processing **elements of type T** via a pipeline. Both classes have "Stream" in their name, but their contracts are different. For example, `Files.lines(path)` can return a `Stream<String>` reading data from a file and requires proper resource management, but that does not turn `Stream<String>` into an `InputStream`.

## 3. Pipeline Structure: Source → Intermediate → Terminal

A stream pipeline consists of:

```text
Data source
  │  list / array / generator / file / ...
  ▼
Stream source
  │
  ├── filter(...)      intermediate, lazy
  ├── map(...)         intermediate, lazy
  ├── distinct(...)    intermediate, lazy (may hold internal state)
  └── sorted(...)      intermediate, lazy (may need to buffer elements)
  │
  ▼
Terminal operation
  ├── collect(...)     -> Collection/Map or aggregate result
  ├── count()          -> long
  ├── reduce(...)      -> combined result
  ├── findFirst()      -> Optional<T>
  ├── anyMatch(...)    -> boolean
  └── forEach(...)     -> side effect (void)
```

**Source:** where elements originate. For example, `users.stream()` uses `users` as its source; `IntStream.range(0, 10)` generates integer elements from 0 to 9 without needing an initial `List<Integer>`.

**Intermediate operation:** takes a stream and returns a **new stream** to continue describing the computation, such as `filter`, `map`, `flatMap`, `distinct`, `sorted`, `limit`, `skip`. **Calling an intermediate operation does not itself start traversing the source.**

**Terminal operation:** requests a result or side effect, such as `collect`, `reduce`, `count`, `sum`, `forEach`, `findFirst`. With these standard terminal operations, they trigger pipeline processing and consume the stream. The `iterator()` and `spliterator()` operations are specialized exceptions allowing caller-controlled traversal; do not ignore the single-use nature of streams because of that exception.

For example:

```java
long count = java.util.stream.Stream.of("a", "bb", "ccc")
        .filter(s -> s.length() >= 2)
        .count(); // 2
```

`Stream.of(...)` provides the source, `filter` describes the condition, and `count` requests the number of matching elements.

## 4. Lazy Does Not Mean Data Has Already Been Preprocessed

**Intermediate operations are lazy.** When you write:

```java
Stream<String> pipeline = names.stream()
        .filter(s -> !s.isEmpty())
        .map(String::toUpperCase);
```

the compiler creates a **pipeline description**. At this point, no pre-computed list of uppercase strings is materialized just because you called `map`, nor is there a loop iterating over all of `names` to filter immediately in place.

When you write:

```java
List<String> output = pipeline.collect(Collectors.toList());
```

`collect` triggers traversal of the needed elements, passes them through the appropriate operations, and produces the resulting collection. The two snippets above require imports for `Stream`, `List`, `Collectors`, and a `names` variable; the standalone program in Section 9 will demonstrate this via stdout.

### Processing Order Is Often "Fused" Per Element

With a sequential pipeline:

```java
numbers.stream()
        .filter(n -> n % 2 == 0)
        .map(n -> n * n)
        .forEach(System.out::println);
```

Java can often process **element by element** across multiple stages of the pipeline without creating an intermediate collection at each `filter`/`map`. That differs from the manual approach:

```java
List<Integer> evens = new ArrayList<>();
for (Integer n : numbers) {
    if (n % 2 == 0) evens.add(n);
}
List<Integer> squares = new ArrayList<>();
for (Integer n : evens) {
    squares.add(n * n);
}
```

These are **illustrative code fragments inside a method**, with `numbers` and corresponding imports. Creating `ArrayList` twice is a manual choice by the programmer; the Stream API can organize the pipeline to avoid materializing such intermediate lists.

**However, do not interpret "no storage" as "a stream never needs intermediate memory".** **Stateful** operations such as `sorted`, `distinct`, some `limit` operations on parallel/ordered pipelines, or collectors can still require buffers or internal data structures. A Stream is not a storage repository, but **how the computation is executed** can still use memory.

## 5. Terminal Operation Turns a Processing Description into a Result

Example on a list:

```java
List<String> source = Arrays.asList("An", "Binh", "Chi");

List<String> longNames = source.stream()
        .filter(s -> s.length() >= 3)
        .collect(Collectors.toList());
```

This is an illustrative code snippet inside a method, with imports `java.util.List`, `java.util.Arrays`, and `java.util.stream.Collectors`.

After running:

- `source` still contains the elements `["An", "Binh", "Chi"]`: the `filter` operation **does not remove elements from the source collection**.
- `longNames` contains `["Binh", "Chi"]`: the result has been **materialized** into a collection.
- `source` and `longNames` are **two different collections**. However, if the elements are mutable objects and you only filter, both collections **can reference the same element objects**, with no automatic deep copy.

A Stream does not "remember" its result to return again on a subsequent `collect` call. If you need a result set that can be accessed multiple times or passed to multiple places, **store the result** in a collection or an appropriate value object.

### Collectors and Materialized Results

- `collect(Collectors.toList())`: creates a `List<T>` result. The contract **does not guarantee** a specific implementation type, mutability, serializability, or thread safety. Do not rely on `ArrayList` if the API does not promise it.
- `collect(Collectors.toCollection(ArrayList::new))`: when you genuinely need a new `ArrayList` by contract.
- `collect(Collectors.toSet())`: creates a Set result, but does not automatically guarantee the encounter order of the Set.
- `collect(Collectors.groupingBy(...))`: materializes data into groups.
- `Stream.toList()`: API added in **Java 16**, still used in modern Java; the result is **unmodifiable**. Do not use it when source code must run directly on Java 8, and do not treat it as completely equivalent to `Collectors.toList()`.

A terminal operation can also return a **scalar** such as `long` from `count()`, `int` from `sum()`, **boolean** from `anyMatch`, or **`Optional<T>`** from `findFirst`. Not every stream has to end with a List.

## 6. Stream Is Single-Use: A Pipeline Can Only Be Consumed Once

Once a terminal operation has run, the stream pipeline is considered **consumed**. You cannot turn it into a collection that is traversed infinitely many times.

```java
Stream<Integer> stream = Stream.of(1, 2, 3);
long count = stream.count();
// stream.collect(Collectors.toList()); // Cannot reuse the stream.
```

This is a snippet inside a method with `Stream` and `Collectors` imported. Reusing a consumed stream violates the contract and usually leads to `IllegalStateException`. Java may detect some forms of reuse earlier, even before the terminal operation; **do not rely on the exception always appearing in one exact spot** to drive logic.

If you need to traverse the **source** again, create a new stream:

```java
List<Integer> source = Arrays.asList(1, 2, 3);
long count = source.stream().count();
int sum = source.stream().mapToInt(Integer::intValue).sum();
```

You can create **multiple distinct streams from the source collection**. That is completely different from calling multiple terminal operations on **the same Stream instance**.

If an API accepts `Supplier<Stream<T>>`, the caller can invoke `supplier.get()` to create a **new stream** each time, but the supplier must be designed to actually create a new pipeline and properly manage sources/resources.

## 7. The Source Is Not Modified by `map` and `filter`, but Data Can Change Externally

A stream pipeline using `filter` and `map` on a collection **does not itself alter the structure of the source collection**. For example:

```java
List<String> raw = new ArrayList<>(Arrays.asList(" a ", "b "));
List<String> clean = raw.stream()
        .map(String::trim)
        .collect(Collectors.toList());
```

After the terminal operation, `raw` is still `[" a ", "b "]`, and `clean` is `["a", "b"]`. `map` produces new results according to the transformation function and **does not call `raw.set` to write back**.

However, three things must be distinguished:

1. **The Stream API does not itself mutate the source**: true for pure operations like filter/map; there is no promise that a user-written lambda cannot cause side effects.
2. **A lambda is still Java code**: if you manually call `source.add(...)`, mutate a shared object, or perform I/O inside a lambda, you have introduced side effects into the pipeline. Java Stream does not block all side effects through the type system.
3. **The resulting collection does not automatically deep-copy elements**: if `filter` returns the same object references, changes to an object's state can be observed through both source and result. Only **the resulting container structure** is separate according to the collector that created it.

### Non-Interference: Do Not Modify the Source During Traversal

Stream documentation requires ordinary behavioral parameters to be **non-interfering** (*do not interfere with the source*). If a stream is backed by an `ArrayList` or a source that does not support concurrent modification, modifying the source **while the terminal operation is traversing** can cause `ConcurrentModificationException`, incorrect results, or undefined behavior under the contract.

An **intentionally wrong example, do not put into a runnable program**:

```java
List<String> source = new ArrayList<>(Arrays.asList("a", "b"));
source.stream().forEach(s -> source.add(s)); // Should not be done.
```

Do not explain this away by saying "a stream does not store data so modifying the list is fine." A stream reads elements from the source and is affected by the source's structure and consistency. For concurrent data structures with specific contracts, behavior may differ, but do not assume every stream is concurrent-safe.

### Source Modified After the Terminal Operation

Once `collect` has completed, modifying the source `List` **afterward** does not cause an already-materialized `List<String>` result to automatically update according to the old pipeline. If you want to compute results with the updated source, create a **new stream** and run the computation again.

For sources with **late-binding** characteristics, changes made **before terminal traversal begins** may be observed by the stream; do not treat calling `source.stream()` as a fixed snapshot in all cases. If a snapshot is needed, intentionally create a copy of the data first and then process it.

## 8. Short-Circuit: Not Necessarily Processing the Entire Source

A Stream can **consume elements only as needed**. Several terminal operations finish early:

- `findFirst()`: can stop once the first element in encounter order is found.
- `anyMatch(predicate)`: can stop once at least one matching element is found.
- `allMatch(predicate)`: can stop at the first non-matching element.
- `noneMatch(predicate)`: can stop once a matching element is found.
- `limit(n)`: a short-circuiting intermediate operation; downstream terminals may only need at most `n` elements depending on the pipeline.

For example:

```java
Optional<Integer> first = Stream.of(1, 3, 5, 8, 10)
        .filter(n -> n % 2 == 0)
        .findFirst(); // Optional[8]
```

This is a snippet inside a method with `Optional` and `Stream` imported. There is no need to evaluate `10` to know that the first even element of this ordered sequential stream is `8`.

### Infinite or Unbounded Sources

A collection normally has a finite number of elements, but a stream can be created from a generator with no natural endpoint:

```java
List<Integer> firstFive = Stream.iterate(1, n -> n + 1)
        .limit(5)
        .collect(Collectors.toList());
```

The result is `[1,2,3,4,5]` in this illustrative example (requires `List`, `Stream`, `Collectors`). `limit(5)` makes it possible for processing to terminate. Never call `collect(toList())` on an infinite generator **without an appropriate bounding/termination step** and expect it to return.

**Performance note:** stateful operations like `sorted` on an unbounded stream without proper bounds may never terminate, or may need to hold an uncontrollable amount of memory. Laziness helps optimize, but it does not eliminate the mathematical constraints of the computation.

## 9. Standalone Java Program: Same Source, Different Pipelines and Results

Create the file **`StreamPipelineDemo.java`**. The program includes an auxiliary counter inside `map` **solely to illustrate evaluation timing**, not as a production pipeline design. It uses a sequential pipeline where `map` contributes to the values collected via `collect`, then inspects both result and source.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public class StreamPipelineDemo {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>(
                Arrays.asList("  apple  ", " ", " banana", " pear "));
        AtomicInteger visited = new AtomicInteger();

        Stream<String> pipeline = source.stream()
                .map(s -> {
                    visited.incrementAndGet(); // Demo only: avoid side effects in production.
                    return s.trim();
                })
                .filter(s -> !s.isEmpty())
                .map(String::toUpperCase);

        System.out.println("beforeTerminal=" + visited.get());
        List<String> result = pipeline.collect(Collectors.toList());
        System.out.println("afterTerminal=" + visited.get());
        System.out.println("result=" + result);
        System.out.println("source=" + source);

        source.set(0, "changed"); // Done only after the terminal operation.
        System.out.println("sourceNow=" + source.get(0));
        System.out.println("resultFirst=" + result.get(0));

        try {
            pipeline.collect(Collectors.toList());
        } catch (IllegalStateException expected) {
            System.out.println("reused=illegal");
        }

        List<String> fresh = source.stream()
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .map(String::toUpperCase)
                .collect(Collectors.toList());
        System.out.println("fresh=" + fresh);

        Optional<String> first = Stream.of("ant", "bee", "cat", "dog")
                .filter(s -> s.startsWith("c"))
                .findFirst();
        System.out.println("first=" + first.orElse("none"));

        int sum = IntStream.rangeClosed(1, 5)
                .filter(n -> n % 2 == 0)
                .map(n -> n * n)
                .sum();
        System.out.println("sumEvenSquares=" + sum);
    }
}
```

**Compile and run with JDK 17+**, using only Java 8-compatible APIs:

```bash
javac StreamPipelineDemo.java
java StreamPipelineDemo
```

**Exact stdout:**

```text
beforeTerminal=0
afterTerminal=4
result=[APPLE, BANANA, PEAR]
source=[  apple  ,  ,  banana,  pear ]
sourceNow=changed
resultFirst=APPLE
reused=illegal
fresh=[CHANGED, BANANA, PEAR]
first=cat
sumEvenSquares=20
```

### Line-by-Line Explanation

**`beforeTerminal=0`**: before `collect`, no elements have been passed through `map`; the pipeline has only been constructed with intermediate operations.

**`afterTerminal=4`**: for this specific sequential pipeline, `collect` needs the values produced by `map` for the four source elements; the first stage processes four elements, while the whitespace-only string is dropped by `filter`.

**`result=[APPLE, BANANA, PEAR]`**: `trim`, removing empty strings, and `toUpperCase` produce an output containing three strings.

**`source=[  apple  ,  ,  banana,  pear ]`**: the source collection still retains the four original strings with whitespace; `map`/`filter` do not write back to the List.

**`sourceNow=changed`**: the program modifies the first element **after `collect` has finished**, rather than mutating the source while the stream is traversing.

**`resultFirst=APPLE`**: the materialized result List keeps the first uppercase string value. Modifying `source[0]` afterward does not automatically re-run the pipeline. The example uses immutable `String`s so the independence of the two containers is easy to observe.

**`reused=illegal`**: calling a second terminal operation on the same pipeline is invalid; in this program Java throws `IllegalStateException`.

**`fresh=[CHANGED, BANANA, PEAR]`**: creating a new `source.stream()` and running the pipeline again sees the source **in its new state**.

**`first=cat`**: `findFirst` on the ordered stream finds the first element starting with `c`.

**`sumEvenSquares=20`**: `IntStream` generates 1..5; filters even numbers 2, 4; squares them to 4, 16; terminal `sum()` returns 20, **without needing a `List<Integer>`** at each step.

### Why Should the `visited` Counter Only Be Used for Illustration?

Stream documentation warns that side effects in callbacks are generally **not guaranteed to always execute**: an implementation can optimize away stages that do not affect the result. For instance, `source.stream().peek(log).count()` may **not invoke `peek` for every element** if the size is known and traversal is unnecessary. With parallel streams, the timing and threads executing callbacks are even harder to predict.

In the program above, `map` is genuinely needed to produce the strings collected by `collect` and runs sequentially, so the output is verified. **Do not copy the pattern of counting/accumulating mutable state inside `map` as a production solution.** When you need to count, use `count`; when you need a sum, use `sum`/`reduce`; when you need a collection, use `collect`.

## 10. Non-Interference and Statelessness: Conditions for a Correct Pipeline

Java Streams enable declarative functional-style operations. Lambdas/method references passed to `map`, `filter`, and `reduce` should be:

- **Non-interfering:** do not modify the stream source during traversal, except for concurrent sources specifically designed and permitted by contract.
- **Stateless:** the processing result of an element does not depend on shared mutable state modified by other elements.

Recommended example:

```java
List<Integer> squares = numbers.stream()
        .filter(n -> n > 0)
        .map(n -> n * n)
        .collect(Collectors.toList());
```

This illustrative snippet uses an already-declared `numbers` list. `n -> n > 0` and `n -> n * n` are pure transformations on `Integer` values in the example.

Example to avoid:

```java
List<Integer> output = new ArrayList<>();
numbers.parallelStream()
        .filter(n -> n > 0)
        .forEach(output::add); // Shared ArrayList is unsafe.
```

This is an **intentionally wrong pattern**, not for use in runnable examples. `ArrayList` is not thread-safe when multiple workers add elements concurrently. Replace it with:

```java
List<Integer> output = numbers.parallelStream()
        .filter(n -> n > 0)
        .collect(Collectors.toList());
```

That is a different snippet inside a method, not to be combined with the `output` declaration above. The Collector is coordinated by the Stream API to build the result per contract; avoid manual shared mutable accumulation.

**Note:** a parallel stream is not automatically faster. Data size, per-element cost, splitting/merging, ordering, and contention all affect performance. Benchmark with realistic workloads and verify thread safety; do not turn on `parallelStream()` just to replace a `for` loop.

## 11. Element Order and Side-Effect Order Are Not the Same

A `List` has a clear **encounter order**. Many pipelines preserve that order—for example, `list.stream().map(...).collect(Collectors.toList())` normally returns results in the corresponding encounter order.

However:

- `HashSet` does not promise a fixed traversal order; a stream from it should not be treated like a list-ordered stream.
- `forEach` in a parallel stream **does not guarantee** callbacks execute in encounter order.
- `forEachOrdered` respects encounter order if the source has an encounter order, though it may add overhead.
- `findAny` may select any element; `findFirst` must return the first element in encounter order if an order exists.
- `unordered()` can relax ordering constraints when the computation does not require order, but do not use it if business logic requires stability.

Do not rely on **the order of side-effect callbacks** to determine the business result of a parallel stream. Rely on reduction/collector results and encounter-order contracts rather than logs or shared variables as the source of truth.

## 12. When Stream Is Appropriate and When It Is Not

**Stream is appropriate when:**

- You need multi-step **filter–transform–aggregate** logic in a readable pipeline.
- You need to find the first matching element, any matching element, or check `anyMatch`, `allMatch`.
- You need sum, count, min/max, grouping, partitioning, or mapping.
- Data comes from a stream-accessible source and you want to avoid writing multiple loops and intermediate collections.
- You want to reuse functional transformations such as `Function` and `Predicate` across APIs.

**Collection is appropriate when:**

- You need **long-term storage of results**, index access, membership management, or in-place add/remove/sort.
- You need to traverse the same stable data multiple times.
- You need to control the state and mutability of a data structure.
- You need the specific semantics of `List`, `Set`, or `Map` that Stream itself does not provide.

**A regular loop is appropriate when:**

- Logic involves complex branching control flow or state updates that must be expressed explicitly.
- Processing has mandatory side effects requiring strict ordering or transactions.
- Using a stream makes the code harder to understand than a simple `for` loop.

Do not treat Stream as "mandatory better" than every loop. The goal is code that is **contract-correct, clear, and easy to test**, not the longest method chain.

## 13. Common Mistakes About Streams Not Storing Data

| Misconception | Correct Understanding |
| --- | --- |
| "Stream is just another kind of List." | A Stream is not a storage repository and has no `get(index)`. |
| "Calling `filter` deletes elements from the source List." | `filter` describes which elements flow downstream; it does not mutate the source. |
| "Calling `map` modifies objects in the List." | `map` does not write back into the source structure; a callback you write **can** cause mutation if coded improperly. |
| "Once `map` is written, every element is already computed." | Intermediate operations are lazy; traversal occurs when a terminal operation demands it. |
| "The same Stream can call `count` and then `collect`." | Streams are single-use; create a new stream from the source for another pass. |
| "Streams use zero intermediate memory." | Some stateful stages and terminal collectors may require buffers/storage. |
| "A Stream is a fixed snapshot of the source." | Not by default; many sources have late-binding behavior. |
| "Using `peek` for logging guarantees logging every element." | Side effects in a pipeline may be elided by optimizations, especially `count()`. |
| "Parallel `forEach` always follows List order." | No; use the proper contract and avoid unnecessary side effects. |
| "A `collect` result deep-copies all objects." | No; for mutable objects, element references can be shared. |
| "`Stream.toList()` has existed since Java 8." | It was introduced in Java 16; use `Collectors.toList()` if source must run on Java 8. |
| "Every `collect(toList())` result is a mutable `ArrayList`." | The collector does not promise a specific implementation or mutability. |
| "An infinite Stream with `collect(toList())` always finishes because it is lazy." | No; an appropriate bound/short-circuit is required. |
| "Creating a Stream from a file requires no resource closing." | An I/O-backed Stream may require `close`/try-with-resources. |

## 14. I/O-Backed Streams Require Resource Management

Most streams from collections or arrays do not require closing. However, some I/O-backed streams such as `Files.lines(path)` hold **external resources** and should use **try-with-resources**:

```java
try (Stream<String> lines = java.nio.file.Files.lines(path)) {
    long nonEmpty = lines.filter(s -> !s.isEmpty()).count();
    System.out.println(nonEmpty);
}
```

This is a snippet inside a method that has a `path` variable of type `Path`, handles/declares `IOException`, and includes the appropriate `Stream` import; **it is not a standalone program**. `try-with-resources` guarantees `close` is called even if processing throws an exception.

Do not assume every terminal operation automatically calls `close()` on your stream. **Single-use** and **resource management** are two distinct concepts. A consumed stream does not necessarily mean the underlying I/O resource has been closed.

## 15. Questions and Answers

**1.** Has `names.stream().filter(...)` created a new List yet?  
**Not yet.** That is an intermediate Stream; to obtain a List, use a terminal collector such as `collect(toList())` or an equivalent API appropriate for your version.

**2.** Does `source.stream().map(String::trim).collect(toList())` modify the original strings in `source`?  
**No.** `trim` returns a value per its contract and `collect` builds the result; `String` is immutable. Do not extend this conclusion to a callback that mutates objects directly.

**3.** Why shouldn't two terminal operations be run on the same `Stream<T>`?  
Because a Stream is **single-use**; after a terminal operation, the pipeline is consumed.

**4.** What should you do when you need to process the same List again?  
Create a **new** stream via `source.stream()` or store the result in a collection beforehand if you want to reuse it.

**5.** Why might `findFirst` not read the entire source?  
It is a **short-circuiting terminal operation**, which can stop once it finds the first element matching encounter order.

**6.** Does `collect(toList())` deep-copy object elements?  
**No.** It creates a result collection, but object references can be shared.

**7.** Does `peek(System.out::println).count()` guarantee printing the entire source?  
**No.** A Stream implementation may optimize `count` without running unnecessary stages, so do not rely on side effects.

**8.** Can a `Stream<Integer>` from an infinite generator safely call `collect(toList())`?  
Not without an appropriate bounding/termination mechanism. You typically need `limit(n)` or a short-circuiting terminal operation.

**9.** Are `Stream.toList()` and `Collectors.toList()` completely identical?  
**No.** `Stream.toList()` was added in Java 16 and returns an unmodifiable List; `Collectors.toList()` makes no guarantees about concrete type or mutability.

**10.** Should you use `parallelStream().forEach(output::add)` if `output` is a shared `ArrayList`?  
**No.** Adding elements concurrently to an ArrayList is not thread-safe; use an appropriate collector.

**11.** What extra handling does a Stream from `Files.lines(path)` need compared to a collection stream?  
I/O resource management using `try-with-resources` or `close`.

**12.** Why can a Stream backed by a List avoid needing an intermediate list at every stage?  
Because Stream organizes a pipeline to execute stages when the terminal operation runs; stateless operations can be **fused**.

## 16. Conclusion and Official References

**A Stream is a data-processing model, not a place to store data.** It pulls elements from a source, constructs a lazy pipeline of transformations and filters, and executes the necessary computations when a terminal operation runs. A Stream can produce a `List`, `Map`, number, boolean, `Optional`, or perform an action; the stream itself does not replace a data structure for storing results.

Remember five rules: **no storage; lazy intermediates; single-use; non-interference/statelessness; terminal produces result/side effect**. Use `collect` when you need to materialize results, create a new stream if you want to process the source again, avoid mutating the source during traversal, and do not rely on `map`/`peek` side effects as business logic requirements. These principles continue to hold true in modern Java.

**Official sources:**

- [Java SE — `java.util.stream` package summary](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html): stream vs. collection comparison, laziness, single-use, non-interference, ordering, and side effects.
- [Java SE — `Stream` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): source/intermediate/terminal, `count`, `findFirst`, `collect`, `toList`, `peek`.
- [Java SE — `Collectors` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): materializing results via collectors.
- [Java SE — `BaseStream` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/BaseStream.html): single-use, close, iterator/spliterator, and sequential/parallel execution.
