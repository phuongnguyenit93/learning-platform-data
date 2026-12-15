# `iterator()`, `spliterator()`, and Manual Traversal Control in Java Stream

**Scope:** Java 8 and later; the APIs below remain supported on modern JDKs. Main examples are written in Java 17+. This lesson belongs to the **Stream terminal operations** group, focusing on two ways to take direct control over consuming elements from a pipeline. When you only need ordinary filtering, searching, statistics, or collecting, prefer higher-level terminal operations.

## 1. Why Are `iterator()` and `spliterator()` Terminal Operations?

A pipeline typically looks like:

```text
Data source -> filter/map/... (intermediate, lazy) -> terminal operation
                                                     |
                               iterator()/spliterator(): returns traverser
                                                     |
                                           your code pulls the next step
```

- `stream.iterator()` returns an `Iterator<T>`; `stream.spliterator()` returns a `Spliterator<T>` (`IntStream`, `LongStream`, and `DoubleStream` provide specialized variants). **Both are terminal operations**, even though most elements have not been traversed yet when they are called.
- They are two "escape hatches" from the Stream's internal iteration model: caller code decides **when to pull the next element**, **where to stop**, and, with `Spliterator`, **how to split the source into parts**.
- Unlike `count()`, `collect()`, or `forEach()`, these two methods do not necessarily traverse the entire source before returning. `filter`, `map`, and other lazy stages typically run when the traverser is asked for data. **Look-ahead** buffering may occur, so a single `hasNext()` call does not equate to processing exactly one source element.
- Once you obtain an `Iterator` or `Spliterator`, consider the original pipeline **consumed**: do not call other terminal or intermediate operations on the same stream object; create a new stream from the source if another pass is needed. Re-executing a consumed stream is invalid.
- Do not confuse them with `Collection.iterator()` / `Collection.spliterator()`: those iterate the collection directly. `stream.filter(...).iterator()` and `stream.map(...).spliterator()` traverse **the output of the pipeline**, not merely the original source.

| Tool | Manual control | Splittability | When appropriate |
| --- | --- | --- | --- |
| `Iterator<T>` | `hasNext()`, `next()`, `while` loop; exit with `break` | No | Sequential on-demand consumption, integrating APIs expecting an iterator |
| `Spliterator<T>` | `tryAdvance()`, `forEachRemaining()` | `trySplit()` if supported | Low-level processors, work splitting, `StreamSupport` integration |
| `forEach()/forEachOrdered()` | Per-element callback, no normal `break` | Stream decides | Processing all elements |
| `findFirst()/anyMatch()/limit()/takeWhile()` | Express conditions inside the pipeline | Stream coordinates | Searching, conditional stopping, or bounding results |

## 2. Traversing with `Iterator<T>`

The `Iterator<T>` interface has these primary operations:

- `hasNext()`: checks whether another element remains; may trigger upstream processing.
- `next()`: retrieves the next element; throws `NoSuchElementException` when exhausted. Pair with `hasNext()` or clear control logic.
- `forEachRemaining(action)`: processes all remaining elements, with no direct way to `break` from inside the callback.
- `remove()` is an *optional* `Iterator` operation; do not assume a stream's iterator supports removal. If the goal is to modify a collection, operate directly on the collection with an appropriate API such as `removeIf`.

### Runnable Example: Stopping When a Desired Element Is Encountered

Save as **`ManualTraversalDemo.java`**:

```java
import java.util.Iterator;
import java.util.Spliterator;
import java.util.StringJoiner;
import java.util.stream.Stream;

public class ManualTraversalDemo {
    public static void main(String[] args) {
        iteratorExample();
        spliteratorExample();
    }

    private static void iteratorExample() {
        Iterator<String> iterator = Stream.of("  Lan  ", " ", " Minh ", "An")
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .iterator();

        while (iterator.hasNext()) {
            String name = iterator.next();
            System.out.println(name);
            if (name.equals("Minh")) {
                break;
            }
        }
    }

    private static void spliteratorExample() {
        Spliterator<Integer> remaining = Stream.of(1, 2, 3, 4, 5, 6)
                .map(n -> n * 10)
                .spliterator();

        Spliterator<Integer> prefix = remaining.trySplit();
        StringJoiner output = new StringJoiner(" ");

        if (prefix != null) {
            prefix.forEachRemaining(n -> output.add(String.valueOf(n)));
        }
        remaining.forEachRemaining(n -> output.add(String.valueOf(n)));
        System.out.println(output);
    }
}
```

Compile and run:

```bash
javac --release 17 ManualTraversalDemo.java
java ManualTraversalDemo
```

**Exact stdout:**

```text
Lan
Minh
10 20 30 40 50 60
```

In `iteratorExample`, `map(String::trim)` and `filter` are still applied; the loop simply **prints** up to `Minh` and breaks. Do not conclude that element `An` was definitely never touched: an implementation may read ahead while checking `hasNext()`. If the stopping condition depends purely on element values, `findFirst`, `anyMatch`, or `takeWhile` usually expresses the intent more clearly.

### When Is a Loop Outside the Stream Needed?

Examples include: handing over one element at a time to a request–response protocol; pausing between steps; passing an iterator into a library that only accepts `Iterator`; or terminating when an external signal changes. If the logic is purely "take the first 10 elements", using `limit(10)` is simpler and easier to optimize.

## 3. Traversing with `Spliterator<T>`

A `Spliterator` is a traverser that can **traverse** and **partition**; it does not spawn threads itself. Key operations:

- `boolean tryAdvance(Consumer<? super T>)`: if an element remains, passes **at most one** element to the callback and returns `true`; otherwise returns `false` without invoking the callback.
- `void forEachRemaining(Consumer<? super T>)`: passes all remaining elements sequentially to the callback on the calling thread; do not use when you need to stop early mid-way.
- `Spliterator<T> trySplit()`: attempts to split off part of the work into a **new** spliterator, or returns `null` if unsplittable. The split-off portion is **no longer covered by** the original spliterator. For an `ORDERED` spliterator, the new piece is a **prefix** in encounter order. Branch sizes are not fixed.
- `estimateSize()`: **estimated** number of remaining elements; may be `Long.MAX_VALUE` if unknown or too expensive to compute. `getExactSizeIfKnown()` returns the exact count when `SIZED` is present, otherwise `-1`.
- `characteristics()` and `hasCharacteristics(flags)`: inspect the characteristics **declared by that spliterator itself**, rather than guessing from the source type.

### Step-by-Step Control Example with `tryAdvance`

```java
import java.util.Spliterator;
import java.util.stream.Stream;

public class AdvanceDemo {
    public static void main(String[] args) {
        Spliterator<Integer> cursor = Stream.of(12, 24, 36).spliterator();
        int consumed = 0;

        while (consumed < 2) {
            if (!cursor.tryAdvance(System.out::println)) {
                break;
            }
            consumed++;
        }
    }
}
```

Run `javac --release 17 AdvanceDemo.java` then `java AdvanceDemo`; output:

```text
12
24
```

Element `36` has not yet been passed to the callback and can continue to be traversed using `cursor`, provided no error occurs or source usage rules are violated. In `ManualTraversalDemo`, if `trySplit()` returns a prefix, the program processes **the prefix first and the remainder second**, keeping the printed order deterministic. Do not predict the number of elements in the prefix or assume `trySplit()` always succeeds.

### Understanding the Eight Common Characteristics

| `Spliterator` flag | Practical meaning |
| --- | --- |
| `ORDERED` | Has an encounter order; `tryAdvance` follows order, `trySplit` splits off a prefix. |
| `DISTINCT` | No two elements are equal by `equals` among the traversed elements. |
| `SORTED` | Elements follow a sort order; `getComparator()` is valid only when `SORTED` is set. |
| `SIZED` | Size estimate is exact under the API contract conditions. |
| `SUBSIZED` | Child spliterators created by `trySplit` are also `SIZED` and `SUBSIZED`; implies `SIZED`. |
| `NONNULL` | Guarantees no `null` elements. |
| `IMMUTABLE` | Source is guaranteed not to be structurally modified during traversal per the spliterator contract. |
| `CONCURRENT` | Source permits concurrent modification during traversal; **does not** make callbacks or accumulators thread-safe. |

Example inspecting flags without assuming a specific flag set:

```java
import java.util.List;
import java.util.Spliterator;

public class CharacteristicsDemo {
    public static void main(String[] args) {
        Spliterator<String> source = List.of("A", "B", "C").spliterator();

        if (source.hasCharacteristics(Spliterator.ORDERED)) {
            System.out.println("Có thứ tự duyệt");
        }
        System.out.println("Kích thước chính xác nếu biết: "
                + source.getExactSizeIfKnown());
    }
}
```

With `List.of("A", "B", "C")` on JDK 17+, stdout:

```text
Có thứ tự duyệt
Kích thước chính xác nếu biết: 3
```

Having a known-sized source **does not mean every pipeline built from it still carries `SIZED`**: for instance, `filter` makes the final count unknown in advance. A flag is a guarantee only when reported; the **absence** of a flag does not prove the data necessarily lacks that property.

## 4. `trySplit()` and Parallel Processing: What Is Guaranteed?

Suppose ordered data is `[10, 20, 30, 40, 50, 60]`. Calling `trySplit()` on an `ORDERED` spliterator requires the returned split to cover **a strict prefix** and the original to cover the remainder. However, it might split 1–5 elements or return null; split sizes depend on source type, traversal state, and implementation.

- Calling `trySplit()` **before starting traversal**, then handing each split to an independent task, is the typical strategy. Splitting too finely increases overhead; uneven splits hurt load balancing.
- Do not let two threads concurrently call `tryAdvance`/`trySplit` on **the same instance** without proper synchronization; most spliterators are not designed for that.
- If branches write to the same `ArrayList`/`StringBuilder` or an unsynchronized counter, a data race still occurs. You need result partitioning, a combining mechanism, or a thread-safe data structure.
- `stream.parallel().iterator()` or `stream.parallel().spliterator()` **does not automatically turn an external loop into multi-threaded execution**. Iterating/splitting and scheduling after obtaining the traverser is the caller's responsibility; for ordinary parallel tasks, let Stream handle it via `parallelStream()`/`parallel()` and an appropriate terminal operation after benchmarking.
- Do not modify the source collection while traversing the pipeline, unless the source type and API contract explicitly allow it. Even with concurrent sources, visibility of updates depends on the specific collection's guarantees.

In algorithms requiring encounter order, results from parallel branches must be **merged in the right order**; printing directly to the console from multiple threads does not guarantee output order.

## 5. Comparing with More Suitable Terminal and Intermediate Operations

When the goal is data-driven termination, manual cursor manipulation is usually unnecessary:

| Goal | Express with Stream | Notes |
| --- | --- | --- |
| Get first matching element | `filter(...).findFirst()` | Returns `Optional`; on ordered sources, preserves first-element semantics. |
| Check existence | `anyMatch(...)` | Short-circuits, can stop once found. |
| Cap at N results | `limit(n)` | Intermediate operation, paired with a terminal operation. |
| Take until condition fails | `takeWhile(predicate)` | Available since **Java 9**; on ordered streams, takes longest contiguous matching prefix. |
| Drop matching prefix | `dropWhile(predicate)` | Available since **Java 9**. |
| Visit all elements with side effect | `forEach(...)` or `forEachOrdered(...)` | In parallel streams, `forEach` makes no order promise; `forEachOrdered` preserves encounter order when present. |
| Build a list | `toList()` | Available since **Java 16**, returns unmodifiable list; when a mutable list is needed, choose a collector or instantiate the desired list type. |
| Search / aggregate metrics | `count()`, `reduce()`, `sum()`, `collect()` | Lets Stream manage the traversal loop. |

Example replacing a search loop:

```java
import java.util.Optional;
import java.util.stream.Stream;

public class FindDemo {
    public static void main(String[] args) {
        Optional<String> found = Stream.of("An", "Bình", "Minh")
                .filter(name -> name.startsWith("M"))
                .findFirst();
        System.out.println(found.orElse("không tìm thấy"));
    }
}
```

Stdout when run on Java 17+:

```text
Minh
```

`findFirst()` expresses finding a result; `iterator()` is better suited if the program must react or pause **after each element** based on external state. On a `Stream` with an infinite source, avoid `forEachRemaining()` without a finite stopping condition; you can use `limit()` or control traversal via `tryAdvance()`.

## 6. Resource Management When Stopping Early

Most collection-backed streams own no closeable resources. File- or I/O-backed streams **can own resources**; for example, `Files.lines(...)` opens a file-reading resource. Breaking out of a loop, exhausting an iterator, or returning from `tryAdvance` **does not automatically close the stream**. Always wrap I/O streams in `try-with-resources`.

The template below is a **snippet inside a method** and requires a real file to run:

```java
Path path = Path.of("app.log");
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    Iterator<String> errors = lines
            .filter(line -> line.contains("ERROR"))
            .iterator();

    int shown = 0;
    while (shown < 3 && errors.hasNext()) {
        System.out.println(errors.next());
        shown++;
    }
} // close() is called whether stopping after 3 lines or on exception
```

Corresponding imports: `java.nio.file.Path`, `java.nio.file.Files`, `java.nio.charset.StandardCharsets`, `java.util.Iterator`, `java.util.stream.Stream`; the enclosing method must handle or declare `IOException`. Distinguish `Stream.close()` from `Iterator`: an iterator normally has no `close()`. Certain I/O errors occurring during traversal may be wrapped in `UncheckedIOException`.

## 7. Converting Between Iterator, Spliterator, and Stream

`StreamSupport` helps construct a stream from a spliterator when bridging low-level APIs:

```java
import java.util.Iterator;
import java.util.List;
import java.util.Spliterator;
import java.util.Spliterators;
import java.util.stream.Stream;
import java.util.stream.StreamSupport;

public class AdapterDemo {
    public static void main(String[] args) {
        Iterator<Integer> source = List.of(2, 4, 6).iterator();
        Spliterator<Integer> cursor =
                Spliterators.spliteratorUnknownSize(source, Spliterator.ORDERED);
        Stream<Integer> stream = StreamSupport.stream(cursor, false);
        System.out.println(stream.mapToInt(Integer::intValue).sum());
    }
}
```

Output:

```text
12
```

`spliteratorUnknownSize` declares an unknown size upfront, so do not advertise `SIZED`/`SUBSIZED` when you cannot guarantee them. The second parameter of `StreamSupport.stream(cursor, false)` selects **sequential** mode; passing `true` only enables parallel stream mode and does not guarantee faster execution. This is an API-integration technique; when you already have a `Collection`, calling `collection.stream()` is simpler.

## 8. Practical Pitfalls and How to Avoid Them

1. **Reusing the same stream:** `Stream<T> s = ...; s.iterator(); s.count();` is invalid. Create a fresh stream from the source when a second pass is needed.
2. **Assuming `iterator()` immediately traverses everything:** lazy evaluation of intermediate steps happens largely as elements are pulled from the traverser. Never rely on `peek`/`map` invocation counts as a side-effect counter.
3. **Assuming `hasNext()` has no side effects:** some pipelines must look ahead for a valid element; therefore, side effects inside `filter`/`map` are error-prone design.
4. **Calling `next()` when exhausted:** check `hasNext()`; understand `NoSuchElementException`.
5. **Confusing `trySplit()` with spawning a thread:** splitting data does not create threads; moreover, the two resulting halves must not overlap by contract.
6. **Assuming `SIZED`/`ORDERED` always remain:** check `hasCharacteristics`, especially after intermediate operations and on sources without encounter order.
7. **Using `forEachRemaining` when mid-way exit is needed:** choose a `while` loop or `tryAdvance`. Never use exceptions as a `break`; if a callback throws an exception, the spliterator's subsequent state may be undefined.
8. **Forgetting to close a file stream on break:** keep the `Stream` inside a `try-with-resources` block.
9. **Mutating the source or sharing a traverser carelessly across threads:** can lead to unpredictable results, `ConcurrentModificationException`, or data races depending on source/implementation. Do not rely on fail-fast checks as synchronization.
10. **Writing custom parallel splitting for everyday tasks:** adds complexity, scheduling overhead, and difficulty preserving order. Use low-level splitting only when genuine coordination needs exist and benchmarks justify it.

## 9. Knowledge Self-Check

- When calling `Stream.of(1, 2, 3).filter(n -> n > 1).iterator()`, which call begins pulling elements through the pipeline? Why might `hasNext()` do more work than a single check?
- An `ORDERED` `Spliterator` splits into two halves: what order is guaranteed when processing the split prefix first and the remainder second? Can you predict the exact split ratio?
- Why does `Files.lines` combined with `iterator()` and `break` still require `try-with-resources`?
- If you only need the first matching element, would you choose `findFirst` or an `Iterator` loop? When does step-by-step interaction change that choice?

**Key takeaway:** `iterator()` and `spliterator()` end **pipeline construction** while handing **traversal control** over to the caller. `Iterator` serves sequential traversal with stopping; `Spliterator` adds step-by-step control, characteristic metadata, and splitting capability. Let Stream execute high-level terminal operations whenever you do not truly need this manual control.

## Official API References

- Stream and terminal/lazy behavior: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html
- `BaseStream.iterator()` and `BaseStream.spliterator()`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/BaseStream.html
- `Iterator`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Iterator.html
- `Spliterator` (traverse, split, characteristics): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterator.html
- `StreamSupport`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/StreamSupport.html