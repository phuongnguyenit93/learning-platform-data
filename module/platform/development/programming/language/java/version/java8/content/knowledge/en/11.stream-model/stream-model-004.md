# Single-Use Streams and Recreating from the Source in Java

## Learning Objectives

A **Java Stream** is a pipeline describing how to process elements from a data source. A **Stream** object is designed to be **single-use**: once the pipeline has been consumed by a terminal operation, or closed, you cannot treat that same Stream object like a list to traverse again. If you need multiple passes, **create a new Stream from a re-traversable source**, or create a **factory** supplying a fresh Stream for each pass.

After this lesson, you will be able to:

- Explain **source**, **intermediate operation**, and **terminal operation** in a pipeline.
- Distinguish **creating a new Stream** from **re-invoking a consumed Stream**.
- Understand why **IllegalStateException** may appear when reusing a Stream, without relying on exceptions to catch every misuse.
- Create multiple independent pipelines from a **Collection**, array, fixed values, or a **Supplier<Stream<T>>** factory.
- Distinguish **re-traversable sources** from **single-pass sources** such as an iterator, an exhausted reader, or a resource stream.
- Use **try-with-resources** for Streams holding resources, especially **Files.lines(...)**.
- Avoid forking one Stream into multiple pipelines, avoid unsafe side effects, and understand the impact of mutating the source.
- Choose when to run multiple passes versus when to collect results in a single pass for reuse.

This knowledge has existed since Java 8 and still applies in modern Java (including JDK 17+). Complete programs use Java 8-compatible APIs so you can compile and run on JDK 8 and above.

## 1. A Stream Is Not a Data-Storing Collection

A **List** holds elements that can be traversed many times. A **Stream** is different: it represents a **sequence of operations processing data from a source**, not necessarily storing all elements upfront.

For example:

~~~java
List<String> names = Arrays.asList("An", "Binh", "Chi");

long count = names.stream()
    .filter(name -> name.length() >= 3)
    .count();
~~~

This is an illustrative snippet requiring imports **java.util.List**, **java.util.Arrays** inside a method. **names** is a List; **names.stream()** creates a new Stream object. **filter(...)** is an intermediate operation, and **count()** is a terminal operation. The count result is **2**, corresponding to "Binh" and "Chi".

If you want to process the same List again, call **names.stream()** again:

~~~java
long countAgain = names.stream()
    .filter(name -> name.length() >= 3)
    .count();
~~~

These two passes do not reuse the same Stream. They use **two distinct Stream objects**, each drawing data from **the same source List**.

**Core point:** a source can be used to create multiple Streams, which does not mean **a single Stream** can be consumed multiple times.

## 2. Source – Intermediate – Terminal: Where One Processing Pass Happens

A typical pipeline:

~~~text
List<String> names
       |
       | names.stream()        <-- creates a new Stream
       v
filter(name -> name.length() >= 3)
       |
       |                        <-- intermediate: builds pipeline, usually lazy
       v
map(String::toUpperCase)
       |
       v
collect(toList())             <-- terminal: consumes the pipeline
       |
       v
[BINH, CHI]                  <-- result stored in a new List
~~~

The three parts play distinct roles:

| Component | Examples | Meaning |
| --- | --- | --- |
| **Source** | List, array, generator, file | Supplies data for the pipeline to process |
| **Intermediate operation** | filter, map, sorted, limit | Builds/transforms the pipeline; usually lazy |
| **Terminal operation** | count, collect, forEach, reduce, findFirst | Triggers processing to produce a result or side effect |

**Intermediate operations typically do not traverse data immediately.** When you write **stream.filter(...)**, you are defining a pipeline stage; actual processing normally happens when a terminal operation is invoked.

**A terminal operation ends the usage lifecycle of the pipeline.** After **collect(...)**, **count()**, **findFirst()**, etc., the Stream object involved in the pipeline is no longer permitted to launch a new traversal pass.

Some terminal operations **short-circuit**: **findFirst()**, **anyMatch()**, **noneMatch()** may not traverse every element. This does not make the Stream "unfinished and therefore reusable." It has been consumed under the Stream API contract.

## 3. Incorrect Example: Calling a Terminal Operation Twice on the Same Stream

Look at the following code:

~~~java
Stream<String> stream = names.stream();
long count = stream.count();
long secondCount = stream.count();  // Wrong: reusing the Stream.
~~~

This is an illustrative snippet; it requires declaring `names` and importing `Stream`. After the first **count()** call, **stream** can no longer be used for another terminal operation.

On standard JDK Stream implementations, the second call typically throws:

~~~text
java.lang.IllegalStateException: stream has already been operated upon or closed
~~~

**Do not rely on the exact exception message** as a stable contract. Moreover, the Java Stream API specifies that **a Stream may only be operated on once**; implementations may detect reuse and throw `IllegalStateException`, but **there is no guarantee every misuse is detected**. Therefore:

- If reuse throws an error: fix the design.
- If a reuse case does not throw an error: **do not conclude it is valid**.
- Do not use `try`/`catch` on `IllegalStateException` as a way to "reset" a Stream.
- Do not expect a Stream to have **reset()**, **rewind()**, or **restart()** methods.

Correct approach:

~~~java
long firstCount = names.stream().count();
long secondCount = names.stream().count();
~~~

The two `count` passes use **two independent Streams**. If the List does not change between passes, the results will match.

## 4. Complete Program: Demonstrating the Error and Creating a Fresh Stream

Create the file **StreamSingleUseDemo.java**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class StreamSingleUseDemo {

    public static void main(String[] args) {
        List<String> names = Arrays.asList("An", "Binh", "Chi");

        Stream<String> selected = names.stream()
            .filter(name -> name.length() >= 3);

        System.out.println("First count: " + selected.count());

        try {
            selected.count();
        } catch (IllegalStateException ex) {
            System.out.println("Second use: IllegalStateException");
        }

        List<String> upper = names.stream()
            .map(String::toUpperCase)
            .collect(Collectors.toList());

        long freshCount = names.stream()
            .filter(name -> name.length() >= 3)
            .count();

        System.out.println("Upper: " + upper);
        System.out.println("Fresh count: " + freshCount);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 StreamSingleUseDemo.java
java StreamSingleUseDemo
~~~

Expected output on standard JDK Stream implementations:

~~~text
First count: 2
Second use: IllegalStateException
Upper: [AN, BINH, CHI]
Fresh count: 2
~~~

**Explanation:**

1. **selected** holds the filter pipeline; the first **count()** consumes that pipeline.
2. The second **selected.count()** call violates the Stream usage rule. The JDK implementation detects it and throws `IllegalStateException`, so the program prints a message written by the catch block rather than depending on the JDK's exception text.
3. **names.stream()** when building `upper` is a brand-new Stream; it does not re-invoke `selected`.
4. **names.stream()** for `freshCount` is also a new Stream. The source list has not changed, so the count of elements with length 3 or more remains 2.
5. **upper** is a List collected via `collect`; unlike a Stream, the resulting List can be traversed multiple times under the Collection contract.

Do not treat the exception example as a trick to probe reusability. Correct usage must be guaranteed by program structure, not by checking for runtime exceptions.

## 5. One Stream Cannot Be "Forked" into Two Independent Pipelines

Another subtle mistake:

~~~java
Stream<String> base = names.stream();

Stream<String> longer = base.filter(s -> s.length() >= 3);
Stream<String> upper = base.map(String::toUpperCase); // Wrong.
~~~

This is an illustrative snippet requiring `names` to be declared. The error does not necessarily wait for a terminal operation. Calling an intermediate operation on a Stream **also counts as operating upon the Stream** and links it into a pipeline. Once branch **longer** has been created from `base`, continuing to use **base** to create another branch is not a valid pattern.

Better:

~~~java
Stream<String> longer = names.stream()
    .filter(s -> s.length() >= 3);

Stream<String> upper = names.stream()
    .map(String::toUpperCase);
~~~

Each pipeline has a **fresh Stream input**. Just remember to **consume each pipeline at most once**. For Streams holding resources, an additional closing policy is needed, discussed later.

### Why Doesn't the API Allow Forking a Stream Directly?

A pipeline may read incrementally from a source, produce side effects, or consume I/O. If two branches shared a single source cursor/state, behavior would be hard to predict. The Stream API does not aim to provide a fork/replay mechanism for a data stream.

If multiple computations are needed:

- Create two Streams from a **re-traversable source**.
- Or compute multiple statistics **within a single terminal operation**.
- Or **materialize** the data into a Collection and create new Streams over that Collection.

Which approach to choose depends on source traversal cost, memory, and data freshness constraints.

## 6. Collection Sources Can Create New Streams Repeatedly

With a Collection, the simplest approach:

~~~java
List<Integer> values = Arrays.asList(3, 7, 5);

long count = values.stream().count();

int total = values.stream()
    .mapToInt(Integer::intValue)
    .sum();
~~~

These are illustrative snippets. **count = 3**, **total = 15**. The two **values.stream()** calls create two fresh pipelines over the same Collection.

Typical reusable sources:

| Source | How to Create a New Stream |
| --- | --- |
| **List<T>** | `list.stream()` |
| **Set<T>** | `set.stream()` |
| **Collection<T>** | `collection.stream()` |
| **T[]** | `Arrays.stream(array)` |
| **int[]**, **long[]**, **double[]** | `Arrays.stream(primitiveArray)` |
| Fixed values | `Stream.of(value1, value2, ...)` each time |
| Numeric range | `IntStream.range(start, end)` each time |
| Recomputable sequence | `Stream.iterate(...)` or `Stream.generate(...)` with fresh supplier/state as needed |

**Warning:** "can create a new Stream" does not mean "results are always identical." If the source is a **mutable List** modified between passes, the new Stream may see the updated data. With a `Set` lacking a guaranteed iteration order, element order may differ from expectations. With external data, the source may change over time.

At the same time, do not perform unsupported modifications to a Collection **while a pipeline is traversing it**. That can cause `ConcurrentModificationException` or undefined behavior depending on the source and operations. Distinguish **modifying between two passes** from **modifying while a traversal pass is running**.

## 7. `Supplier<Stream<T>>`: A Factory Creating Fresh Pipelines

When a method needs to perform multiple analysis passes, you can pass a **Supplier<Stream<T>>** instead of a single Stream.

Avoid writing:

~~~java
Stream<String> stream = names.stream();
Supplier<Stream<String>> bad = () -> stream;
~~~

This is an illustrative snippet. **bad.get()** merely returns **the exact same Stream object** every time. The Supplier does not magically make the Stream fresh, so this design still violates the single-use rule.

The right way is to place the **Stream creation call** inside the supplier body:

~~~java
Supplier<Stream<String>> fresh = () -> names.stream();
~~~

Each call to **fresh.get()** executes the lambda and calls a fresh **names.stream()**. Each returned Stream object is consumed only once.

You can also build the pipeline inside the factory:

~~~java
Supplier<Stream<String>> selected = () ->
    names.stream().filter(s -> s.length() >= 3);
~~~

Now **selected.get().count()** and **selected.get().map(...).collect(...)** use two independent pipelines.

**Important keyword:** the factory must create **fresh** streams. Merely wrapping an existing reference in a `Supplier` is not enough.

## 8. Complete Program: Factory and Source Modified Between Passes

Create the file **StreamFactoryDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.Supplier;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class StreamFactoryDemo {

    public static void main(String[] args) {
        List<String> names = new ArrayList<>(
            Arrays.asList("An", "Binh", "Chi"));

        Supplier<Stream<String>> fresh = () ->
            names.stream().filter(name -> name.length() >= 3);

        System.out.println("Count: " + fresh.get().count());

        List<String> upper = fresh.get()
            .map(String::toUpperCase)
            .collect(Collectors.toList());

        System.out.println("Upper: " + upper);

        names.add("Dung");

        System.out.println(
            "Count after add: " + fresh.get().count());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 StreamFactoryDemo.java
java StreamFactoryDemo
~~~

Output:

~~~text
Count: 2
Upper: [BINH, CHI]
Count after add: 3
~~~

**Analysis:**

1. In **fresh**, the expression **names.stream()** is executed when `get()` is called, not when the `Supplier` is created.
2. The first pass filters and counts on a fresh Stream.
3. The second pass calls `fresh.get()` again, obtaining a new Stream so `map`/`collect` is valid.
4. When `"Dung"` is added **between completed passes**, the next factory call inspects the updated List and sees one more qualifying element. The count increases from 2 to 3.
5. The Supplier holds a **reference to the `names` List**; it does not automatically copy the List's contents. If each pass must observe a fixed snapshot, create a snapshot deliberately.

### Designing an API That Accepts a Supplier

You can define a simple API:

~~~java
static long countLongNames(
        java.util.function.Supplier<
            java.util.stream.Stream<String>> factory) {
    return factory.get()
        .filter(name -> name.length() >= 4)
        .count();
}
~~~

This is an illustrative method that needs to be inside a class. The caller can write **countLongNames(() -> names.stream())**. However, if the source is a file or closable resource, how this API consumes the Stream may need **try-with-resources**; do not assume a supplier always yields in-memory data.

To prevent bugs, document in the contract that **each call to `get()` must return a fresh Stream**, never an old Stream or an already-closed Stream.

## 9. Do Not Confuse a Fresh Stream with Always-Reset Data

Especially with **Stream.generate(Supplier<T>)**, a Stream factory can create a new Stream object yet still use **the same generator state**.

For example:

~~~java
AtomicInteger counter = new AtomicInteger();

Supplier<Stream<Integer>> streams = () ->
    Stream.generate(counter::incrementAndGet).limit(3);
~~~

This is an illustrative snippet requiring imports `java.util.concurrent.atomic.AtomicInteger`, `java.util.function.Supplier`, and `java.util.stream.Stream`. Each **streams.get()** creates a new Stream, but both Streams reference the same **counter**.

- The first pass can yield **[1, 2, 3]**.
- The second pass can yield **[4, 5, 6]**.

Both passes are valid regarding **single-use Stream** rules, yet the data does not reset.

To give each pass independent state, create a **new `AtomicInteger` inside the factory**. Complete example:

~~~java
Supplier<Stream<Integer>> restarting = () -> {
    AtomicInteger local = new AtomicInteger();
    return Stream.generate(local::incrementAndGet).limit(3);
};
~~~

Now every call to **restarting.get()** gets both a fresh Stream and fresh generator state.

**Distinguish two concepts:**

- **Fresh stream**: a new, unconsumed Stream object.
- **Fresh data/state**: the source or computation state is also intentionally recreated.

Having a fresh stream alone **does not guarantee** the input data is unchanged, independent, or starts from the beginning.

## 10. Complete Program: Shared-State Supplier vs. Reset-State Supplier

Create the file **StatefulSourceDemo.java**:

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class StatefulSourceDemo {

    static List<Integer> takeThree(Stream<Integer> stream) {
        return stream.collect(Collectors.toList());
    }

    public static void main(String[] args) {
        AtomicInteger shared = new AtomicInteger();

        Supplier<Stream<Integer>> sharing = () ->
            Stream.generate(shared::incrementAndGet).limit(3);

        Supplier<Stream<Integer>> resetting = () -> {
            AtomicInteger local = new AtomicInteger();
            return Stream.generate(local::incrementAndGet).limit(3);
        };

        System.out.println("Shared first: " +
            takeThree(sharing.get()));

        System.out.println("Shared second: " +
            takeThree(sharing.get()));

        System.out.println("Reset first: " +
            takeThree(resetting.get()));

        System.out.println("Reset second: " +
            takeThree(resetting.get()));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 StatefulSourceDemo.java
java StatefulSourceDemo
~~~

Output on the sequential execution path of this example:

~~~text
Shared first: [1, 2, 3]
Shared second: [4, 5, 6]
Reset first: [1, 2, 3]
Reset second: [1, 2, 3]
~~~

Explanation:

- **sharing.get()** creates a new Stream each time yet still uses the same **AtomicInteger shared**.
- **resetting.get()** creates a new Stream and a new **AtomicInteger local** each time.
- Both kinds of Streams are used only once; there is no reused-Stream error here.
- **limit(3)** bounds a `Stream.generate` that would otherwise be infinite; calling an exhaustive terminal operation without a bound could fail to terminate.
- The example runs sequentially. When switching to a parallel stream or generator logic with side effects, do not assume the same order or number of side-effect invocations as this pattern. Avoid stateful side effects when unnecessary.

Deeper lesson: **a factory for creating a pipeline** is different from **a factory that recreates the underlying data source and state**. Choose the right one based on business requirements.

## 11. Streams from an Iterator or Spliterator Can Be Single-Pass Sources

Not every source supports re-traversal.

For example, a standard **Iterator** advances cursor-by-cursor. After it has traversed all elements, wrapping **the same Iterator** in a new Stream usually cannot make the data reappear.

Illustrative example:

~~~java
Iterator<String> iterator = names.iterator();

Stream<String> once = StreamSupport.stream(
    Spliterators.spliteratorUnknownSize(
        iterator, Spliterator.ORDERED),
    false);
~~~

Requires importing `java.util.Iterator`, `java.util.Spliterator`, `java.util.Spliterators`, and `java.util.stream.StreamSupport`. **once** is a Stream wrapping an existing Iterator.

To traverse the List again, get a **new `names.iterator()`** or more simply **names.stream()**. Do not reuse the old Iterator assuming it resets.

With sources such as a message queue, socket, HTTP response body, or sequential reader, there may be no concept of "rewinding to the start." You must decide:

- Open/subscribe to a **new source** using the system's mechanism, if the source supports it.
- **Store the read data** (materialize) if size and access rules permit.
- Design a **single-pass** algorithm that does not require re-traversal.

**Not every Stream factory can truly generate fresh data** when the underlying source is a forward-only cursor. Read the source's contract rather than inferring from the fact that a new Stream object was created.

## 12. Streams from Files: Recreating by Reopening the Resource

The **Files.lines(Path, Charset)** API creates a Stream of text lines read from a file. This Stream is tied to an **I/O resource** that must be closed.

To count lines and then read them again, the valid approach is to **open a new Stream from Path** for each pass:

~~~java
try (Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {
    long count = lines.count();
}

try (Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {
    // Another operation with a fresh Stream.
}
~~~

This is an illustrative snippet; it requires imports `java.nio.file.Files`, `java.nio.file.Path`, `java.nio.charset.StandardCharsets`, and `java.util.stream.Stream`. `Path` is just the file location; each **Files.lines(...)** call opens a new reading resource.

**Critically important point:** a terminal operation such as **count()** **does not automatically close the Stream**. With I/O Streams, use **try-with-resources** to invoke `close` even when an exception occurs.

With a Stream merely traversing an in-memory List, closing is normally unnecessary. However, with a Stream wrapping a resource, omitting `close` can hold file handles or system resources longer than desired.

## 13. Complete Program: Reading a File in Two Passes and Closing Resources

Create the file **FileStreamReplayDemo.java**:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class FileStreamReplayDemo {

    public static void main(String[] args) throws Exception {
        Path path = Files.createTempFile(
            "java-stream-replay-", ".txt");

        try {
            Files.write(path,
                Arrays.asList("alpha", "beta", "gamma"),
                StandardCharsets.UTF_8);

            long lineCount;

            try (Stream<String> lines =
                     Files.lines(path, StandardCharsets.UTF_8)) {
                lineCount = lines.count();
            }

            List<String> startingB;

            try (Stream<String> lines =
                     Files.lines(path, StandardCharsets.UTF_8)) {
                startingB = lines
                    .filter(line -> line.startsWith("b"))
                    .collect(Collectors.toList());
            }

            System.out.println("Lines: " + lineCount);
            System.out.println("Starts with b: " + startingB);
        } finally {
            Files.deleteIfExists(path);
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 FileStreamReplayDemo.java
java FileStreamReplayDemo
~~~

Output:

~~~text
Lines: 3
Starts with b: [beta]
~~~

**Analysis:**

1. The program creates a temporary file containing exactly three lines.
2. The first pass opens **Files.lines(...)** in try-with-resources, calls `count()`, and exits the `try` block. The resource is closed at the end of the block.
3. The second pass calls **Files.lines(...)** again, creating a new Stream and a new reading resource, then filters lines starting with `"b"`.
4. **finally** deletes the temporary file even if processing fails, within operating system I/O rules.
5. Reopening the file can read updated data if the file is modified between passes. In this example the file is unchanged, so the result is deterministic.

**Note on errors:** `Files.lines` can throw `IOException` when opening the source; errors during reading/traversal can be represented by an appropriate exception such as `UncheckedIOException` per the API. Production code needs an error-handling policy and guaranteed resource closure.

### Why Not Create a `Supplier<Stream<String>>` Directly from `Files.lines`?

**Supplier.get()** does not declare checked exceptions. Meanwhile, **Files.lines(...)** can throw **IOException** when opening the file. Writing a direct lambda without handling the exception will fail to compile.

If you want a file stream factory, you can:

- Define a specialized functional interface with **throws IOException**.
- Handle `IOException` intentionally inside the lambda, e.g., wrapping it into `UncheckedIOException` when the application contract allows.
- Or simply use a method that opens a new Stream inside each **try-with-resources**, which is often clearer for I/O operations.

Whichever approach you choose, the consumer must still **close each opened Stream**. A `Supplier` does not automatically execute `close`.

## 14. `close()` and Terminal Operations: Two Different Things

A Stream can be in a consumed state from a terminal operation without having **close()** called on it. Conversely, once a Stream is closed, it can no longer be used for new pipeline operations.

For example:

~~~java
Stream<String> stream = Stream.of("A", "B");
long n = stream.count();
~~~

After `count()`, the Stream is consumed. Calling `close()` afterward does not "reset" it. For in-memory Streams like `Stream.of`, closing is normally unnecessary to release system resources.

For resource streams, use:

~~~java
try (Stream<String> stream = openResourceStream()) {
    // One terminal operation on stream.
}
~~~

This is an illustrative snippet, assuming a method **openResourceStream()** returns a Stream and responsibility for closing belongs to the caller.

**BaseStream.close()** closes a Stream and triggers close handlers registered with **onClose(...)**, according to the API rules. Calling `close()` does not turn a Stream into a reusable collection.

### Can the Same Stream Be Used Multiple Times Just Because It Hasn't Been Closed?

No. Consumption by a terminal operation already counts as a single use, regardless of whether you have called `close` or not. **Not closed** does not mean **still traversable**.

### Can You Only Call `close` Without a Terminal Operation?

Yes, you can create a Stream and close it without traversing. Once closed, it cannot be used as a fresh Stream. With resource streams, closing early can be the right behavior if you decide to abort processing.

## 15. Materializing: Collecting Data into a List When Reuse Is Needed

If a source cannot be reopened, sometimes the best approach is to **read once and save the result**:

~~~java
List<String> snapshot;

try (Stream<String> stream = openResourceStream()) {
    snapshot = stream.collect(Collectors.toList());
}
~~~

This is an illustrative snippet; it requires an appropriate `openResourceStream`. Once you have **snapshot** (a List), you can create multiple Streams from **snapshot.stream()**, without reopening the original source.

Advantages:

- No need to re-read the I/O source for each computation.
- Stored elements can be reused.
- Gives snapshot data at a specific processing point (depending on element nature).

Trade-offs:

- **Uses memory** proportional to the collected data; unsuitable if data is infinite or huge.
- A collection snapshot may only be a **shallow copy**; mutable elements can still change.
- If the source data genuinely updates over time, the snapshot can become **stale** relative to the current source.
- If the source has massive data, single-pass streaming is usually better.

**In Java 8**, use **collect(Collectors.toList())** to collect into a List. The **Stream.toList()** API was added in newer JDKs (Java 16); it remains a modern API, but cannot be used in programs that must compile on JDK 8. They also differ in mutability of the result, so do not replace mechanically without checking the contract.

## 16. Running Multiple Aggregations in a Single Pass

Sometimes you want **count, sum, min, max** from the same numeric source. You do not necessarily have to create four Streams and traverse four times: you can use **summaryStatistics()**.

For example:

~~~java
IntSummaryStatistics stats = values.stream()
    .mapToInt(Integer::intValue)
    .summaryStatistics();
~~~

This is an illustrative snippet requiring import `java.util.IntSummaryStatistics` and a `List<Integer> values`. **summaryStatistics()** is a terminal operation computing statistics in one pipeline.

A complete program:

~~~java
import java.util.Arrays;
import java.util.IntSummaryStatistics;
import java.util.List;

public class SinglePassStatisticsDemo {

    public static void main(String[] args) {
        List<Integer> values = Arrays.asList(3, 7, 5);

        IntSummaryStatistics stats = values.stream()
            .mapToInt(Integer::intValue)
            .summaryStatistics();

        System.out.println("Count: " + stats.getCount());
        System.out.println("Sum: " + stats.getSum());
        System.out.println("Min: " + stats.getMin());
        System.out.println("Max: " + stats.getMax());
    }
}
~~~

Save as **SinglePassStatisticsDemo.java**, then:

~~~bash
javac -encoding UTF-8 SinglePassStatisticsDemo.java
java SinglePassStatisticsDemo
~~~

Output:

~~~text
Count: 3
Sum: 15
Min: 3
Max: 7
~~~

One **terminal operation** computed multiple results via `IntSummaryStatistics`. You do not need to reuse the old Stream to ask for each statistic. This fits well when you want to reduce traversal passes and can accept all statistics on a single processing snapshot.

For large numeric sources, choosing the primitive stream **mapToInt** also avoids boxing individual numeric results during the statistics phase. However, do not optimize by guesswork; prioritize clarity and measure actual performance.

## 17. Ordering, Laziness, and Side Effects When Recreating Streams

Each fresh Stream can execute its pipeline once, but **the order** and **number of lambda invocations** are not always things you are allowed to predict by intuition.

### Lazy Pipelines Do Not Run When Declared

~~~java
Stream<String> pipeline = names.stream()
    .filter(name -> name.startsWith("A"));
~~~

The line above only describes a pipeline. Filtering usually occurs when a terminal operation is invoked. Do not confuse having an unused Stream with having the data List already copied.

### Short-Circuiting and Optimization

**findFirst()**, **anyMatch()**, and **limit()** can stop processing all elements. Some implementations can optimize terminal operations based on source/pipeline characteristics. Therefore **peek(...)** or side effects in intermediate operations are not reliable ways to verify "each element passed through exactly once."

Do not rely on logic like:

~~~java
// Illustrates an error-prone way of thinking:
// Stream.of(1, 2, 3).peek(System.out::println).count();
~~~

Even though a Stream has not been consumed when constructing the pipeline, do not assume every side-effect expression will always run three times across all optimizations and JDK versions.

### Do Not Modify the Source While Traversing

If the source is an `ArrayList` and you add elements while a Stream is processing it, that is not a way to "update Stream data mid-pass." Sources/Streams have **non-interference** rules; unsupported modification of the source during traversal can cause errors or unpredictable results.

Better:

1. Finish the first pipeline.
2. Modify the List through permitted APIs.
3. Create a new Stream.
4. Run the second pipeline.

For concurrent sources and specially designed collectors, rules may differ, but never extrapolate the single-use lesson into advice to use arbitrary side effects on Streams.

## 18. Both Sequential and Parallel Streams Are Single-Use

A **parallel stream** is no exception:

~~~java
long count = names.parallelStream()
    .filter(s -> s.length() >= 3)
    .count();
~~~

This is an illustrative snippet. A parallel Stream is still consumed once and cannot be reused. If another parallel pass is needed, call a fresh **names.parallelStream()** or build a new factory.

Switching between **sequential()** and **parallel()** on a Stream is also not a reset action. It is pipeline configuration, not recreating the data source for infinite re-runs.

With parallel Streams:

- Avoid stateful side effects unless properly synchronized and clearly justified.
- Do not assume per-element processing order matches a sequential Stream.
- Some terminal operations like `forEach` do not guarantee encounter order; use the right API and contract when order matters.
- Recreating pipelines does not automatically make code thread-safe when the source or callbacks hold mutable state.

**Single-use** is a general property of the Stream API, independent of sequential or parallel execution.

## 19. Should an API Accept `Stream` or `Supplier<Stream<T>>`?

This is an important design decision.

| API Need | Parameter Type to Consider | Reason |
| --- | --- | --- |
| Process data in one pass | `Stream<T>` | Caller transfers ownership of a Stream for the method to consume |
| Process the same source in multiple passes | `Supplier<Stream<T>>` | Each `get()` creates a new pipeline |
| Source is a re-traversable Collection | `Collection<T>` or `Iterable<T>` | Can create new Streams as needed, clear contract |
| Source is a reopenable file/resource | `Path` or factory with explicit `throws`/`close` | Closes the resource on each pass |
| Want a snapshot for multi-pass analysis | `List<T>` after collecting | Materialize once then reuse |
| Want multiple statistics in one pass | `Stream<T>` with an aggregating terminal | No need to read the source multiple times |

### When Passing `Stream<T>` Directly

An API accepting a `Stream` normally means it is allowed to **consume** the Stream. Document clearly whether the API **closes the Stream**. In particular, when a method receives a Stream from a caller and calls `count()`, the caller must not continue using that Stream.

For example:

~~~java
static long countNonBlank(java.util.stream.Stream<String> input) {
    return input.filter(s -> !s.trim().isEmpty()).count();
}
~~~

This is an illustrative method. It consumes the passed Stream. If the caller passes a file Stream, there must be a clear contract on who is responsible for closing it. Do not implicitly close a caller-owned Stream unless the API specifies so.

### When Passing `Supplier<Stream<T>>`

Each `get()` **must return a fresh Stream**; the API can then perform two separate passes. However, if the factory involves I/O or mutable state, documentation must clarify error handling, resource closing, and data consistency.

### When Accepting `Collection<T>`

If an API truly needs to traverse an existing Collection multiple times, accepting `Collection` can be simpler and more explicit than `Supplier`. This also prevents a caller from accidentally passing a supplier that returns an old Stream.

There is no single perfect parameter type for every situation; the choice depends on **ownership**, **re-traversability of the source**, **resource requirements**, and **number of reads**.

## 20. Common Mistakes and Fixes

| Mistake | Why It Is Wrong or Dangerous | Correct Approach |
| --- | --- | --- |
| Calling **count()** twice on the same Stream | Stream has already been consumed | Create a new Stream from the source |
| Calling **collect(...)** then trying to reuse the Stream | Terminal operation ended the usage pass | Use the resulting Collection or create a new Stream |
| Using **findFirst()** and thinking the rest is untraversed and reusable | Short-circuiting still consumes the pipeline | New Stream for a new pass |
| Creating two branches from one base Stream | Forking a Stream is not supported | Create two Streams from the source |
| **`Supplier<Stream<T>> f = () -> oldStream`** | Returns the same old Stream | Put **source.stream()** inside the lambda |
| Thinking a new Stream always yields identical data | Source or generator state may change | Control snapshots and state |
| Creating a new Stream from an exhausted Iterator | Iterator is a single-pass cursor | Get a new Iterator or materialize |
| Calling `count()` on `Files.lines` without closing | Terminal operation does not auto-close resources | `try-with-resources` |
| Trusting `IllegalStateException` to catch all reuse bugs | API does not guarantee detecting every case | Design to avoid reuse from the start |
| Thinking `close()` resets a Stream | `close()` ends/releases resources | Open a new Stream if the source allows |
| Modifying `ArrayList` while a pipeline is traversing | May violate non-interference | Modify between completed passes |
| Using infinite `Stream.generate` with full `collect` | May never terminate or run out of memory | Appropriate `limit`/termination condition |
| Using side effects in `peek` to count passes | Optimizations/short-circuiting can invalidate assumptions | Use an aggregating terminal with a clear contract |
| Using parallel stream and predicting side-effect order | Parallel does not guarantee processing order | Avoid side effects and pick appropriate APIs |
| Collecting huge datasets just to "replay" | Uses excessive memory and risks OOM | Process in one pass, batch, or reopen source |
| Assuming `Stream.toList()` always exists on JDK 8 | This API appeared in Java 16 | Use `Collectors.toList()` for JDK 8 |

## 21. Practice Exercises with Answers

### Exercise 1 — Reusing a Stream

Given:

~~~java
Stream<String> s = Stream.of("A", "B");
long a = s.count();
long b = s.count();
~~~

**Question:** Is this snippet valid?

**Answer:** No. After the first `count`, the Stream is consumed. The second `count` violates the single-use rule; the implementation may throw `IllegalStateException`. Create a fresh `Stream.of(...)` for each pass.

### Exercise 2 — Two Passes from a List

Given `List<String> names = Arrays.asList("A","BB")`. How do you both count and collect an uppercase list?

**Answer:**

~~~java
long count = names.stream().count();
List<String> upper = names.stream()
    .map(String::toUpperCase)
    .collect(Collectors.toList());
~~~

Two illustrative lines requiring imports. Two **names.stream()** calls create two independent Streams.

### Exercise 3 — Right or Wrong Supplier?

~~~java
Stream<Integer> once = Stream.of(1, 2, 3);
Supplier<Stream<Integer>> factory = () -> once;
~~~

**Answer:** This factory is wrong if you want multiple passes. Each `get()` returns the same `once` Stream. Write **`() -> Stream.of(1,2,3)`** instead.

### Exercise 4 — Modified Source

You counted a List using one Stream. Then you added an element to the List and called a new `list.stream().count()`. Will the result always equal the first count?

**Answer:** No. The new Stream reads the List's state when the second pass runs; if the List has added elements, the count can increase. If a consistent snapshot is required, deliberately copy the data.

### Exercise 5 — Generator Sharing State

Two Streams are created via **Stream.generate(sharedCounter::incrementAndGet)**, each with `limit(3)`. Why doesn't the second pass start at 1?

**Answer:** The Stream objects are new, but `AtomicInteger`/`sharedCounter` is still the same instance. If a reset is needed, create a new counter inside the factory.

### Exercise 6 — Single-Pass Iterator

You created a Stream from an Iterator and consumed it completely. Is creating a new Stream from that same Iterator enough to re-read the old elements?

**Answer:** No. The Iterator is normally at the end. If the source supports it, obtain a new Iterator from the Collection; otherwise, materialize while possible or design a single-pass algorithm.

### Exercise 7 — `Files.lines`

You want to count lines and filter a type of line in the same file, each step in one pass. Can you share one Stream from `Files.lines`?

**Answer:** No. Open a new **Files.lines(path)** for each pass in separate **try-with-resources** blocks, or compute both in one pass if an appropriate algorithm exists.

### Exercise 8 — Does a Terminal Operation Auto-Close?

**Answer:** No. `count()`, `collect()`, and `forEach()` are terminal operations, but they do not automatically call `close()` to release I/O resources. Resource-holding Streams must be closed per contract.

### Exercise 9 — Short-Circuit

`findFirst()` reads only the first element. Afterward, can you call `collect()` on the same Stream to read the remaining elements?

**Answer:** No. `findFirst()` is a terminal operation and has consumed the Stream under the contract, even though it may not have traversed the entire source.

### Exercise 10 — One Pass Instead of Multiple Passes

You need the count, sum, min, and max of a `List<Integer>`. Do you need to create four Streams?

**Answer:** Not necessarily. Use **values.stream().mapToInt(Integer::intValue).summaryStatistics()** to gather multiple statistics in one terminal operation.

### Exercise 11 — Parallel Stream

Can you call another terminal operation on the same Stream after it has run a parallel `count()`?

**Answer:** No. Parallel execution does not remove the single-use restriction. Create a new `parallelStream()` if another pass is needed.

### Exercise 12 — Distinguishing Source and Pipeline

Which is suited by default for traversing multiple times: **List** or **Stream**?

**Answer:** `List` can be traversed multiple times. `Stream` is a single-use pipeline; create a fresh Stream from the `List` for each pass.

## 22. Checklist Before Writing Multi-Pass Processing Code

**Identify the source:**

- Is the source a re-traversable Collection, an array, a generator, or a single-pass resource?
- Can the source change between reads?
- Is a consistent snapshot required?
- Is the element count bounded? Could the source be infinite?

**Identify the pipeline:**

- Does each Stream have exactly one processing path and one terminal operation?
- Are you attempting to fork two branches from the same base Stream?
- Are you re-invoking a Stream after `count`/`collect`/`findFirst`/`forEach`/`close`?
- If using `Supplier<Stream<T>>`, does `get()` genuinely create a fresh Stream?

**Identify resources:**

- Does the Stream hold a file descriptor, socket, or reader?
- Who owns and closes the Stream?
- After the terminal operation executes, has the resource been closed?
- Does a factory opening new resources have clear checked-exception and close policies?

**Identify the multi-pass strategy:**

- Can fresh Streams be created directly from the source?
- Should the source Stream be materialized into a snapshot List for reprocessing?
- Can statistics be combined into one pass using a single terminal operation?
- Are there stateful generators or side effects that cause data to differ between passes?

**Verify results:**

- Write tests for two independent passes.
- Test source modification between two passes if allowed.
- Test stateful sources such as Iterators or generators.
- Test file closing on both normal and error paths.
- Never treat the absence of a reused-Stream exception as proof that the code is correct.

## Summary

**Streams in Java are designed to be operated upon once.** A terminal operation consumes the pipeline; afterward, you must not reuse that same Stream for another terminal operation. Reuse may throw **IllegalStateException**, though Java does not guarantee every invalid case is caught by an exception.

**The right way to reprocess is to create a fresh Stream from an appropriate source**: call **collection.stream()**, **Arrays.stream(...)**, **Stream.of(...)**, or use a **Supplier<Stream<T>>** that genuinely builds a new pipeline each time. If the source is single-pass, reopen the source as supported, collect data into a Collection, or design a single-pass computation.

With **resource streams** like `Files.lines`, a terminal operation **does not replace `close()`**: use `try-with-resources` for each pass. With stateful generators, a new Stream **does not automatically reset state**; with mutable Collections, a new Stream **does not automatically preserve an old snapshot**. Clearly understanding the distinctions among **data source**, **source state**, **Stream object**, and **consumption pass** will help you write correct, testable, and safe pipelines in modern Java.
