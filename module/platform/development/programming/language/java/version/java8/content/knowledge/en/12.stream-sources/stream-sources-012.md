# Bounding Infinite Streams and Managing Source Resources in Java Streams

## 1. Objectives and Core Mindset

Java's Stream API has existed since Java 8 and **remains current on maintained JDKs**. A Stream source can be finite like `List.stream()`, `Arrays.stream(...)`, `Files.lines(path)`, or **have no natural stopping point** like `Stream.generate(supplier)` and `Stream.iterate(seed, next)`. Even though elements are generated or read **lazily** on demand, a pipeline can still overload CPU, grow memory endlessly, hold files/sockets/connections open too long, or never finish if bounds and source closing mechanisms are missing.

This lesson answers two distinct yet related questions:

1. **How do you bound work and output?** Using `limit`, terminating conditions, short-circuiting terminals, stage ordering, input-attempt caps, and timeout/cancellation controls at the orchestration layer.
2. **How do you manage source resources?** Distinguishing pure collection/generator streams from streams holding external resources; using `try-with-resources`, `close()`, `onClose`, handling I/O failures, and managing source lifecycle.

This lesson draws sharp distinctions among:

- **Finite source**: a source with a finite number of elements.
- **Conceptually infinite source**: a source capable of generating elements whenever requested, without a natural upper bound.
- **Short-circuit**: an operation **capable** of completing before consuming all inputs.
- **Bounded output**: results capped at a finite element count, **which does not mean** processing cost or duration is bounded.
- **Closed resource**: a source's underlying resource has actually been closed, **which does not mean** merely that a terminal operation finished.

At the end is a Java 17+ program that creates a temp file, finds a line via `findFirst`, verifies the close handler ran, and demonstrates an infinite generator truncated with `limit`. Sections using APIs introduced in Java 9+ are labeled separately rather than misattributed to Java 8.

## 2. Pipeline Model and Where Risks Arise

~~~text
Source
  ├── List / array / finite range                  → finite
  ├── Stream.generate / Stream.iterate              → potentially unbounded
  └── Files.lines / Files.walk / socket-adapter      → may hold resources
       │
       ▼
Intermediate stages
  filter / map / distinct / sorted / limit / takeWhile ...
       │
       ▼
Terminal
  findFirst / anyMatch / collect / count / forEach ...
       │
       ├── Completes in finite time?
       ├── Bounds CPU / count / memory?
       └── Closes file / directory / connection?
~~~

**Lazy evaluation** means intermediate operations such as `filter` and `map` generally do not pull from the source until a terminal operation begins traversal. Lazy **does not** mean a source cannot block: a Supplier can wait on a network call, a file stream can fail mid-read, and `collect(toList())` can request infinitely many elements.

~~~java
java.util.stream.Stream<Integer> pending =
    java.util.stream.Stream.iterate(0, n -> n + 1);
// Has not pulled all data yet, yet still has no stopping bound.

java.util.List<Integer> firstFive = pending
    .limit(5)
    .collect(java.util.stream.Collectors.toList());
// [0, 1, 2, 3, 4]
~~~

`pending` has been consumed by the `collect` terminal; never invoke a second terminal on the same stream. If another computation is needed, create a **fresh stream** from the source or use a supplier constructing a fresh pipeline.

Not every stream needs `close()` after each computation. Collection/array streams or pure generators normally hold no external resources; streams from `Files.lines`/`Files.walk` do. Therefore, lifecycle management must depend on **source kind**, not on whether `limit` was called.

## 3. Common Infinite Sources

### 3.1. `Stream.generate(Supplier)`

~~~java
java.util.List<String> result =
    java.util.stream.Stream.generate(() -> "tick")
        .limit(3)
        .collect(java.util.stream.Collectors.toList());
// [tick, tick, tick]
~~~

`generate` returns a **sequential, unordered, conceptually infinite** stream. `Supplier.get()` is invoked whenever the pipeline requests another element. The API itself has no element-count parameter or stopping condition. Once enough elements arrive, `limit(3)` lets the pipeline stop.

Never infer that `generate` has a stable encounter order just because a Supplier increments a counter. Especially when calling `parallel()`, a stateful Supplier or mutable counter can run from multiple threads. `AtomicInteger` guarantees atomic increments, **not** an ordering contract on an unordered source.

### 3.2. `Stream.iterate(seed, next)`

~~~java
java.util.List<Integer> result =
    java.util.stream.Stream.iterate(10, n -> n + 10)
        .limit(4)
        .collect(java.util.stream.Collectors.toList());
// [10, 20, 30, 40]
~~~

`iterate(seed,next)` returns a **sequential, ordered, conceptually infinite** stream; each next value depends on the previous value. It does not automatically stop if an integer overflows, if values repeat, or if a state looks "done." Explicit bounds are required.

Both `generate` and the two-argument `iterate` exist since Java 8; **neither** has built-in timeouts, reactive-streams backpressure, or guarantees to stop after a fixed number of Supplier/next calls.

### 3.3. `Stream.iterate(seed, hasNext, next)` (Java 9+)

~~~java
java.util.List<Integer> bounded =
    java.util.stream.Stream.iterate(
        1,
        n -> n <= 10,
        n -> n + 3)
      .collect(java.util.stream.Collectors.toList());
// [1, 4, 7, 10]
~~~

The three-argument overload exists **since Java 9**. It evaluates `hasNext` before emitting each value. Thus candidate 13 is never emitted, and if the seed fails the predicate initially, the stream is empty. This is a natural way to express "iterate until a stop condition." Still, it is finite **only** if the condition actually becomes false during state transitions.

### 3.4. Finite Sources Do Not Need to Be Simulated with iterate

For finite integer intervals, `IntStream.range(0, 10)` or `rangeClosed(1, 10)` states explicit bounds and is usually clearer than generating an infinite source and truncating it. For `List` data, use `list.stream()`. For files, pick a file-traversal API matching memory and lifecycle needs.

~~~java
int sum = java.util.stream.IntStream.rangeClosed(1, 4)
    .sum();
// 10
~~~

Do not use `Stream.generate`/`iterate` merely because everything can be written as a Stream. Picking a source with the right semantics reduces risks of non-termination or lost ordering.

## 4. `limit(n)`: Bounds Output Count, Not Total Cost

`Stream.limit(long maxSize)` is a **stateful short-circuiting intermediate operation**, returning a stream truncated to at most `maxSize` elements. `maxSize` must be non-negative; `limit(0)` yields an empty result; `limit(-1)` throws `IllegalArgumentException`.

~~~java
java.util.List<Integer> page =
    java.util.stream.Stream.iterate(1, n -> n + 1)
        .limit(5)
        .collect(java.util.stream.Collectors.toList());
// [1, 2, 3, 4, 5]
~~~

In this pipeline, `limit` sits directly after a non-blocking iterate source, so collecting only pulls the corresponding elements to build a finite list.

### 4.1. `limit` After `filter`: Unknown How Many Inputs Must Be Traversed

~~~java
java.util.List<Integer> firstThreeMultiples =
    java.util.stream.Stream.iterate(1, n -> n + 1)
        .filter(n -> n % 7 == 0)
        .limit(3)
        .collect(java.util.stream.Collectors.toList());
// [7, 14, 21]
~~~

Output has three elements, yet the source must supply **at least up to 21** sequentially to find three matching elements. If the predicate never becomes true on an unbounded source, `limit(3)` **cannot conjure matching elements**; traversal may never finish.

~~~java
// DO NOT RUN: filter is always false on an infinite source.
// Stream.generate(() -> 1)
//     .filter(n -> n == 2)
//     .limit(1)
//     .collect(Collectors.toList());
~~~

Conversely:

~~~java
java.util.List<Integer> firstFive =
    java.util.stream.Stream.iterate(1, n -> n + 1)
        .limit(5)
        .filter(n -> n % 7 == 0)
        .collect(java.util.stream.Collectors.toList());
// []  (examines only 1..5)
~~~

**Operation order changes meaning**: `filter().limit(3)` means "the first three values passing the condition"; `limit(5).filter()` means "among the first five source values, keep those passing the condition." Never reorder them casually for speed.

### 4.2. `limit` Before or After `sorted`

~~~java
java.util.List<Integer> a =
    java.util.stream.Stream.iterate(1, n -> n + 1)
        .limit(5)
        .sorted(java.util.Comparator.reverseOrder())
        .collect(java.util.stream.Collectors.toList());
// [5, 4, 3, 2, 1]
~~~

~~~java
// DO NOT RUN with an unbounded source:
// Stream.iterate(1, n -> n + 1)
//     .sorted()
//     .limit(5)
//     .collect(Collectors.toList());
~~~

`sorted` is a **stateful intermediate operation** that normally needs to see all input to sort accurately. When `sorted` sits **before** `limit` on an infinite source, sorting all input never finishes. `limit` downstream cannot unblock an upstream stage that emits nothing yet.

### 4.3. `distinct` Can Also Prevent a Limit from Ever Being Reached

~~~java
// DO NOT RUN: only one unique value exists, cannot obtain 2 distinct.
// Stream.generate(() -> "A")
//     .distinct()
//     .limit(2)
//     .collect(Collectors.toList());
~~~

`distinct` must remember seen values to emit only unseen ones. If the source keeps yielding `"A"`, the pipeline finds only one distinct value and can never fill `limit(2)`. **`limit(2)` does not prove a pipeline terminates in finite time**.

On streams producing continuously novel values, `distinct` can also grow memory with the count of unique elements encountered. Define **input bounds**, **unique-count bounds**, and **memory bounds** instead of relying on a trailing `limit` as a general overload safeguard.

### 4.4. `skip` Does Not Turn Infinite into Finite

~~~java
// Has no stopping point:
// Stream.iterate(0, n -> n + 1)
//     .skip(10)
//     .collect(Collectors.toList());
~~~

`skip(10)` only discards the first 10 elements; the remainder stays infinite. For finite output, use `skip(offset).limit(size)` with validated offset and size. With large offsets, skipped elements still incur traversal cost; in database apps, paginate at the source when appropriate.

## 5. Short-Circuiting Terminals and Logical Bounds

A **short-circuiting terminal** can stop once enough information is seen to decide:

| Terminal | When can it finish early? | What if condition never occurs on an infinite source? |
| --- | --- | --- |
| `findFirst()` | Once the first element in encounter order is determined | Can wait forever if a preceding filter lets nothing through |
| `findAny()` | Once any matching element is found | Can wait forever if no element passes stages |
| `anyMatch(p)` | When an element satisfies `p` | Can run forever if `p` is never true |
| `allMatch(p)` | When an element fails `p` | Can run forever if every element always satisfies `p` |
| `noneMatch(p)` | When an element satisfies `p` | Can run forever if no element ever satisfies `p` |

~~~java
boolean found =
    java.util.stream.Stream.iterate(0, n -> n + 1)
        .anyMatch(n -> n == 4);
// true
~~~

In this finitely-bounded work example, the predicate hits at 4 so `anyMatch` finishes early. However:

~~~java
// DO NOT RUN on an unbounded source:
// Stream.generate(() -> 1).anyMatch(n -> n == 2);
~~~

never satisfies the condition. **"May stop"** in the definition of short-circuiting does not mean "always stops."

### 5.1. `findFirst` and `findAny`

- `Stream.iterate` creates an ordered source, so `findFirst` preserves "first in encounter order."
- `Stream.generate` creates an unordered source, so there is no promise of "first supplier value" in a business-order sense when parallel.
- `findAny` can return any matching element, useful when order is unneeded.
- On object streams, `findFirst`/`findAny` return `Optional<T>`, which cannot wrap null: if the selected element is null, `NullPointerException` can occur.

Do not write parallel stream tests asserting exact predicate call counts or specific threads; that is not a general Stream API output contract.

### 5.2. `takeWhile` Since Java 9+: Truncating by a Prefix

~~~java
// Java 9+ only:
java.util.List<Integer> firstFive =
    java.util.stream.Stream.iterate(1, n -> n + 1)
        .takeWhile(n -> n <= 5)
        .collect(java.util.stream.Collectors.toList());
// [1, 2, 3, 4, 5]
~~~

On an **ordered stream**, `takeWhile` yields the longest prefix matching the predicate. It can turn an infinite pipeline finite if the predicate eventually becomes false. `takeWhile` **differs** from `filter`: once a non-matching element is encountered, `takeWhile` does not continue looking for later matching elements in encounter order.

~~~java
// Java 9+; on an ordered source:
java.util.List<Integer> prefix =
    java.util.stream.Stream.of(1, 2, 0, 3, 4)
        .takeWhile(n -> n > 0)
        .collect(java.util.stream.Collectors.toList());
// [1, 2]
~~~

`dropWhile` also exists since Java 9+, yet **is not a short-circuiting operation that bounds total output**: it skips a matching prefix and passes everything afterward. Never rely on `dropWhile` alone to terminate an infinite source.

### 5.3. Stopping via Predicate at the Source

~~~java
// Java 9+: source itself has a stop condition.
java.util.List<Integer> bounded =
    java.util.stream.Stream.iterate(
        0, n -> n < 5, n -> n + 1)
      .collect(java.util.stream.Collectors.toList());
// [0, 1, 2, 3, 4]
~~~

Placing the stop condition **right at the source** often makes semantics clearer when a problem inherently has state bounds; test the condition against seed, step, null, and overflow. If the predicate never turns false, even the three-argument overload remains infinite.

## 6. Bounding Element Count Differs from Timeouts, Cancellation, and Backpressure

A pipeline with `limit(100)` does not guarantee completing within 100 ms or performing only 100 reads:

- A network-reading Supplier can block indefinitely on the very first call.
- A `filter` might examine millions of elements before finding 100 matches.
- An upstream `sorted` may need all inputs.
- An I/O source may fail or drop its connection mid-traversal.
- A parallel pipeline may have in-flight elements already processing before short-circuiting takes effect.
- A `map` can run heavy CPU work per element.
- Unbounded source data with `collect(toList())` before application-level limiting can exhaust memory.

Distinguish **four kinds of budgets**:

| Budget | Example constraint | Appropriate mechanism |
| --- | --- | --- |
| **Output** element count | Max 100 records | `limit(100)` or bounded source |
| **Input/attempt** count | Read no more than 1,000 candidates | Put `limit(1000)` **before** the filter when appropriate, or enforce budget at source |
| **Time** | Abort request after a deadline | Executor/I/O timeouts and cancellation at the orchestration layer; not `limit` alone |
| **Memory/resource** | Do not buffer whole file or leak open socket | Stream element-by-element, avoid barriers, close source in scope |

**Semantics warning:** `source.limit(1000).filter(...).limit(100)` does not demand "return 100 results"; it states "inspect at most the first 1,000 inputs to find up to 100 results." Fewer results may be returned when the input budget runs out. Document this in the API.

### 6.1. An External Timeout Does Not Automatically Stop Inner Workers

For example, timing out a Future on the calling thread stops the caller from waiting, yet background tasks or blocked I/O **may keep running** without cooperative cancellation at the underlying layer. A Stream API does not provide backpressure between a remote producer and consumer; for network or message-broker sources, use streaming/cancellation APIs with proper lifecycle contracts from maintained libraries.

When designing services, account for deadlines, cancel propagation, interrupt handling, resource cleanup in `finally`/`try-with-resources`, and request/byte quotas. Never treat `limit` as a standalone system protection mechanism.

### 6.2. Validating User-Supplied Limits

~~~java
static int validatedPageSize(int requested) {
    if (requested < 0 || requested > 500) {
        throw new IllegalArgumentException("pageSize must be 0..500");
    }
    return requested;
}
~~~

This is an **illustrative method fragment**, not a standalone file. It shows you must separate application validation logic from `limit(maxSize)`'s contract (which rejects only negative values, not huge values). Maximum upper bounds are a business requirement.

Check `offset`/`pageSize`, overflow when computing `page * size`, data shifts across pages, and remember source-level (database) pagination is usually far better than streaming everything and calling `skip`.

## 7. When Must a Stream Be Closed?

`Stream<T>` extends `BaseStream<T,Stream<T>>`, implements `AutoCloseable`, and supports `close()`/`onClose(Runnable)`. Yet actual resources **are owned by the source**:

| Source | Holds external resource needing close? | Best practice |
| --- | --- | --- |
| `List.stream()`, `Arrays.stream(...)` | Usually no | Consume once; no need to close just because it is a Stream |
| `Stream.generate`/`iterate` with pure functions | Usually no | Set bounds; avoid shared mutable state |
| `Files.lines(path)` | **Yes**: open file | Use `try-with-resources` wrapping the **entire traversal** |
| `Files.list(dir)` | **Yes**: open directory | Close stream after processing |
| `Files.walk(dir)` / `Files.find(...)` | **Yes**: may open directory resources | Close stream |
| `BufferedReader.lines()` | Owning reader may need closing | Manage/close the owning **BufferedReader** |
| Stream from database/network adapter | Depends on library contract | Verify exact owner and close semantics; typically scoped resource/transaction |

**Crucial distinction:** `BufferedReader.lines()` streams over a reader; do not assume `stream.close()` closes every `BufferedReader` the way `Files.lines()` does. Check the close contract of external sources. When you open the reader yourself, the clearest pattern is:

~~~java
// Inside a method declaring throws IOException or handling checked exceptions:
try (java.io.BufferedReader reader =
         java.nio.file.Files.newBufferedReader(
             path, java.nio.charset.StandardCharsets.UTF_8)) {
    java.util.Optional<String> first = reader.lines()
        .filter(s -> s.startsWith("WARN"))
        .findFirst();
    // Reader resource closes upon leaving the block.
}
~~~

Similarly, never assume a stream returned by an HTTP client or DB driver closes an entire connection pool or returns a connection to the pool unless docs/frameworks guarantee it.

## 8. `Files.lines` and `try-with-resources`: Standard Pattern

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;
import java.util.stream.Stream;

// Fragment inside a method handling IOException:
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    Optional<String> firstWarning = lines
        .filter(s -> s.startsWith("WARN"))
        .findFirst();
    // Use firstWarning inside or extract value out of the block.
}
~~~

`Files.lines` opens the file and returns a **lazily populated stream**. Per Javadoc, the file is closed when the stream is closed; use try-with-resources or an equivalent construct. `findFirst` usually avoids reading the whole file, yet **finding a result does not call `lines.close()` automatically**. The resource is released by `try` on scope exit, even when exceptions occur.

### 8.1. Creating a Stream Inside a Block and Closing Too Early

~~~java
// Do not do this:
Stream<String> lines;
try (Stream<String> opened = Files.lines(path)) {
    lines = opened;
}
// lines is already closed; running a terminal here violates lifecycle.
~~~

When returning results, return an **appropriate materialized value** such as `Optional<String>`, a bounded `List<String>`, or a DTO; never return a closed lazy stream. If an API intentionally returns an open `Stream`, document clearly that **the caller is the owner and must close it**, and write tests proving cleanup happens. Returning open streams can help in some libraries, yet increases leak risk without strict ownership discipline.

### 8.2. Close When Done — Never Wait for GC

Relying on garbage collection/finalization to close files is unreliable and fails to close promptly. In busy servers, leaked file descriptors can prevent the entire service from opening new files or sockets. Use `try-with-resources` and check scoping even on short-circuit, failure, or cancellation.

### 8.3. Terminal Operations Do Not Imply Closing

~~~java
// May finish reading, yet the Files.lines source still needs close.
Stream<String> lines = Files.lines(path);
long count = lines.limit(10).count();
// Do not omit lines.close(); proper code uses try-with-resources.
~~~

The snippet above is an **illustrative anti-pattern**, not recommended practice. With a `List` stream, finishing the terminal is usually enough since no file/socket needs releasing; this does not extend to I/O sources.

## 9. `onClose` and Propagation Through Pipelines

`BaseStream.onClose(Runnable)` registers an action to run when `close()` is called on the stream/pipeline. This is useful for wiring lifecycle cleanup into custom sources or observing closure in tests.

~~~java
java.util.concurrent.atomic.AtomicBoolean closed =
    new java.util.concurrent.atomic.AtomicBoolean(false);

try (java.util.stream.Stream<Integer> stream =
         java.util.stream.Stream.iterate(1, n -> n + 1)
             .onClose(() -> closed.set(true))) {
    long count = stream.limit(2).count();
    // count == 2, yet closed may still be false inside the block.
}
// try-with-resources calls close(), handler sets true.
// closed.get() == true
~~~

**Key point:** `onClose` **does not** mean "run this after every terminal operation"; it runs when the pipeline is **closed**. The runtime does not automatically close a stream merely because `count`, `findFirst`, or `collect` finished. When close handlers must run, explicitly invoke `close()` or use try-with-resources.

### 9.1. A Close Handler Is Not a Per-Element Callback

Never use `onClose` to process the last record or drive data counters. It is a stream lifecycle callback, not `peek` and not tied to individual Supplier invocations.

### 9.2. Multiple Close Handlers and Exceptions

Per the `BaseStream` API, close handlers run in the order added; if one handler throws an exception, the framework still invokes subsequent handlers. The first exception is thrown and remaining exceptions are attached as **suppressed exceptions**. Write safe, idempotent handlers and test cleanup when multiple resources exist.

~~~java
// Fragment:
Stream<String> stream = Stream.of("A")
    .onClose(() -> System.out.print("A"))
    .onClose(() -> System.out.print("B"));
// Calling stream.close() runs handlers in order A then B.
~~~

Avoid having a close handler throw an exception that obscures the primary business error; logging and suppressed-exception inspection should follow the application's exception policy.

### 9.3. Close Propagation Across Combinators

`Stream.concat(a, b)` creates a new stream; closing the concatenated stream invokes close handlers of both `a` and `b` per API contract. `flatMap` handles inner streams and closes each mapped stream once its contents have been pushed into the outer stream. Still, that **does not remove** the responsibility to close **the outer resource-owning stream** when needed.

Never assume every custom operator/gatherer/plugin shares identical close propagation; check the specific operator's contract, especially if it opens external resources or shifts execution across threads.

## 10. I/O Errors During Traversal and Exception Management

With `Files.lines`, file-open failures at invocation time can throw checked `IOException`. Read errors occurring **later while the terminal traverses the stream** can be wrapped in `UncheckedIOException`; close errors can also surface per contract. Therefore:

- Put both **source opening and terminal traversal** inside the resource-managed scope.
- Handle/log errors at the proper boundary; never swallow exceptions and claim success.
- When both business logic and closing fail, understand try-with-resources suppressed-exception behavior.
- Never treat `findFirst` as proof "the whole file is error-free"; it only reads far enough to find a match, leaving later file sections unread.

~~~java
// Requires throws IOException or catching IOException on the method:
try (Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {
    lines.filter(s -> !s.isEmpty())
         .limit(100)
         .forEach(System.out::println);
} catch (java.io.UncheckedIOException ex) {
    // Error during reading/closing file: handle or propagate to caller.
    throw ex;
}
~~~

**Note:** catching `UncheckedIOException` here does not catch checked `IOException` when `Files.lines(...)` opens the file; surrounding code still needs `throws IOException` or a separate catch. Never use this snippet to hide I/O failures.

### When Using `Files.walk`

`Files.walk(start)` creates a Path stream that may open multiple directory resources; cap depth with `Files.walk(start, maxDepth)` when requirements allow, and use try-with-resources. Placing `limit(10)` on `Files.walk` **does not replace** depth/permission/symlink policies and does not automatically close directories on early stop.

~~~java
// Fragment inside a method declaring throws IOException:
try (Stream<Path> paths = Files.walk(root, 2)) {
    long fileCount = paths
        .filter(Files::isRegularFile)
        .count();
}
~~~

This example computes `fileCount` after capping depth. In production, account for symbolic links, untrusted paths, access controls, file-tree mutations, and file metadata cost; if you only need the first file, use `findFirst` while still closing the stream.

## 11. Standalone Java 17+ Program Verifying Both Bounds and Source Closing

Create UTF-8 file **`BoundedSourcesDemo.java`**. The program runs on Java 17+ (the APIs used here have existed since Java 8) with no external libraries. It:

1. Creates an unconsumed `generate` stream, proving laziness.
2. Takes exactly three elements and collects results.
3. Creates a conceptually infinite `iterate` stream and takes the first four elements.
4. Limits before sorting to produce a finite result.
5. Tests `limit(0)` on a generating source.
6. Creates a temp file, reads with `Files.lines` and `findFirst`, and closes via try-with-resources.
7. Creates a generator stream with a close handler, proving terminal `count` does not replace closing the stream.
8. Cleans up the temp file even on error.

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class BoundedSourcesDemo {
    public static void main(String[] args) throws Exception {
        AtomicInteger calls = new AtomicInteger();

        Stream<String> generated = Stream.generate(() -> {
            calls.incrementAndGet();
            return "ping";
        });

        System.out.println("generate-before: " + calls.get());

        List<String> result = generated.limit(3)
            .collect(Collectors.toList());
        System.out.println("generate: " + result);
        System.out.println("generate-after: " + calls.get());

        List<Integer> numbers = Stream.iterate(1, n -> n + 1)
            .limit(4)
            .collect(Collectors.toList());
        System.out.println("iterate: " + numbers);

        List<Integer> sorted = Stream.iterate(1, n -> n + 1)
            .limit(4)
            .sorted((a, b) -> Integer.compare(b, a))
            .collect(Collectors.toList());
        System.out.println("sort-limited: " + sorted);

        long zero = Stream.generate(() -> "X")
            .limit(0)
            .count();
        System.out.println("limit-zero: " + zero);

        Path temp = Files.createTempFile("bounded-stream-", ".txt");
        AtomicBoolean fileClosed = new AtomicBoolean(false);

        try {
            Files.write(
                temp,
                Arrays.asList(
                    "INFO: boot",
                    "WARN: one",
                    "WARN: two"),
                StandardCharsets.UTF_8);

            Optional<String> first;
            try (Stream<String> lines =
                     Files.lines(temp, StandardCharsets.UTF_8)
                         .onClose(() -> fileClosed.set(true))) {
                first = lines
                    .filter(s -> s.startsWith("WARN"))
                    .findFirst();
            }

            System.out.println("file-first: "
                + first.orElse("none"));
            System.out.println("file-close: " + fileClosed.get());
        } finally {
            Files.deleteIfExists(temp);
        }

        AtomicBoolean generatedClosed = new AtomicBoolean(false);
        long count;
        try (Stream<Integer> source =
                 Stream.iterate(10, n -> n + 1)
                     .onClose(() -> generatedClosed.set(true))) {
            count = source.limit(2).count();
        }

        System.out.println("generated-count: " + count);
        System.out.println("generated-close: " + generatedClosed.get());
    }
}
~~~

Compile/run with a modern JDK supporting target 17:

~~~text
javac --release 17 -encoding UTF-8 BoundedSourcesDemo.java
java BoundedSourcesDemo
~~~

**Exact stdout — 10 lines:**

~~~text
generate-before: 0
generate: [ping, ping, ping]
generate-after: 3
iterate: [1, 2, 3, 4]
sort-limited: [4, 3, 2, 1]
limit-zero: 0
file-first: WARN: one
file-close: true
generated-count: 2
generated-close: true
~~~

**Output analysis:**

- Before the terminal operation, `calls == 0`, showing the generate source has not been pulled yet.
- `limit(3).collect(toList())` retrieves three `ping` strings. In this **specific sequential pipeline**, Supplier ran three times; never use Supplier call counts as a contract for arbitrary parallel pipelines.
- `iterate(1,n->n+1).limit(4)` generates 1,2,3,4. `limit(4).sorted(reverse)` sorts **after** truncating to four elements, yielding 4,3,2,1.
- `limit(0)` yields an empty stream with `count` 0.
- `Files.lines` finds the first WARN line and then try-with-resources closes the stream. `onClose` confirms `fileClosed == true`. The temp file is deleted in `finally` after the stream closes.
- `Stream.iterate` carries a close handler even though the pure source holds no file descriptor. The program explicitly closes the stream via try-with-resources, so `generatedClosed == true`; terminal `count` is not treated as closing.

The program uses a random temp file path **without printing the filename**, keeping stdout deterministic. It needs no network or external framework beyond Java SE. If the environment forbids creating temp files or hits an I/O error, the program throws instead of faking success; handle that in restricted-filesystem CI environments rather than dropping lifecycle checks.

## 12. Dedicated Sample for Java 8 (No Java 9+ APIs)

This is standalone file **`BoundedJava8Demo.java`** using APIs present since Java 8:

~~~java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class BoundedJava8Demo {
    public static void main(String[] args) {
        List<Integer> values =
            Stream.iterate(0, n -> n + 2)
                .limit(4)
                .collect(Collectors.toList());

        List<String> repeated =
            Stream.generate(() -> "OK")
                .limit(2)
                .collect(Collectors.toList());

        System.out.println(values);
        System.out.println(repeated);
    }
}
~~~

Compile on a modern JDK supporting release 8:

~~~text
javac --release 8 -encoding UTF-8 BoundedJava8Demo.java
java BoundedJava8Demo
~~~

Stdout:

~~~text
[0, 2, 4, 6]
[OK, OK]
~~~

Never compile snippets containing `takeWhile` or `iterate(seed,hasNext,next)` with `--release 8`: those two features were added in Java 9. Java 8-origin `limit`, `Files.lines`, `onClose`, and try-with-resources remain widely used on modern JDKs; do not label them legacy merely because of their version origin.

## 13. Special Considerations When Streams Have External Sources

### 13.1. File Handles and Directory Handles

File and directory streams can hold descriptors/handles. In a web API, leaking one handle per request can cause "too many open files" errors or prevent deleting/renaming files on some operating systems. Never rely on the garbage collector to close promptly. Verify via repeated tests, resource-usage logging in test environments, and code review of TWR scoping.

### 13.2. Database Cursors and Transactions

Some ORMs/drivers expose query methods returning Streams, yet their contract **is not a uniform JDK Stream standard for opening/closing JDBC resources**. Some libraries require an active transaction throughout traversal and closing the stream, while others own separate statements/result sets. Read the docs of your exact library version, place traversal **inside** the transaction/resource scope, and write integration tests covering early stop and exceptions.

Never return a lazy query stream after the transaction scope has closed. Conversely, avoid keeping a transaction open too long while consuming an unbounded source. Pagination/batching or an explicit-lifecycle cursor API may be preferable.

### 13.3. Networks, Message Brokers, and Infinite Producers

A Stream adapter over a socket does not inherently provide demand/backpressure/cancel semantics just by returning `java.util.stream.Stream`. The producer may keep sending data even after the consumer hits `limit` and stops pulling. If a source involves listeners/threads/background tasks, build a close handler or subscription-cancellation mechanism per the library and verify it **actually stops the producer**.

Use a reactive API with backpressure when workloads need producer/consumer rate coordination, instead of collecting unboundedly into a List. Do not conflate the Stream API with reactive APIs that carry different contracts.

### 13.4. Third-Party Data Can Mutate

A file modified while `Files.lines` traverses it yields unexpected semantics; docs advise against modifying files while terminals run. With network/DB sources, results can shift when requests paginate over time. Establish the snapshot/isolation/version guarantees required for API correctness rather than assuming Stream takes an immutable data snapshot.

## 14. Parallel Streams and Risks When Bounding

On an ordered parallel stream, `limit(n)` may have to retain **exactly the first n elements** in encounter order, increasing synchronization/buffering. `unordered()` can cut overhead, **only** when business logic does not require the first results in order.

~~~java
java.util.List<Integer> values =
    java.util.stream.IntStream.range(0, 1000)
        .parallel()
        .limit(3)
        .boxed()
        .collect(java.util.stream.Collectors.toList());
// Result in source order is [0, 1, 2] for this pipeline.
~~~

When ordering is unnecessary, `findAny` instead of `findFirst` can help; however, you cannot write tests asserting `findAny` always returns a fixed element.

**Avoid shared-state Suppliers:**

~~~java
// Avoid interpreting this as "first 10 consecutive numbers" in parallel:
// AtomicInteger counter = new AtomicInteger();
// Stream.generate(counter::incrementAndGet).parallel()
//     .limit(10).collect(Collectors.toList());
~~~

Atomic updates do not mean elements have an encounter order. When a finite, evenly splittable range is needed, `IntStream.range` or `LongStream.range` is usually better.

**Optimizations and side effects:** Stream implementations are permitted to skip behavioral parameter calls when the result is unaffected. `peek` is not a reliable audit/metering tool across pipelines; specifically `count()` on sources with exact size metadata may skip traversing elements. Never measure "elements read" via `peek` side effects and rely on it as a global security quota. Enforce budgets at the source/connector layer and test them.

## 15. Selection Table by Problem Type

| Problem | Approach | Primary risk |
| --- | --- | --- |
| Take first 20 elements of a simple generated sequence | `generate(...).limit(20)` or `iterate(...).limit(20)` | Shared state, output count |
| Take elements up to a state milestone | Java 9+ bounded `iterate(seed,hasNext,next)` | Non-terminating predicate, overflow |
| Find first line containing ERROR in a large log | `Files.lines` + `filter` + `findFirst` in TWR | File handle leak, read-time IOException |
| Take first N lines of a file | `Files.lines` + `limit(N)` in TWR | N needs validation, file still needs close |
| Walk directory tree with depth bound | `Files.walk(root,maxDepth)` in TWR | Symlink policy, handle/depth |
| Find N matching values from an infinite source | `filter` + `limit(N)` **plus** input budget/deadline | Fewer than N matches causing non-termination |
| Need to sort an entire infinite stream | Change requirement/algorithm; never `sorted()` an unbounded source | Never terminates, memory exhaustion |
| Top-k from a large finite source | Heap/selection or `sorted().limit(k)` if reasonable | Memory, tie-breaking, comparator |
| Batch millions of DB records | Explicit-lifecycle pagination/cursor API | Transaction/cursor leak, DB load |
| Continuous network feed | Streaming API with cancellation and backpressure | Unbounded rate/resources |
| Read data into document/report | Cap line/byte counts and materialize needed results within resource scope | Unbounded output, latency |

**Streams are not required in every situation.** A `for` loop with an explicit read-attempt counter, timeout/cancellation checks, and TWR-scoped resources sometimes expresses contracts more cleanly than a pipeline with multiple stateful stages.

## 16. Common Misconceptions and Mistakes

### 16.1. "Lazy means you can never run out of memory"

False. Laziness only defers traversal. `Stream.generate(...).collect(toList())` can append to a List indefinitely until memory runs out.

### 16.2. "Having `limit(10)` guarantees Supplier runs at most 10 times"

Not a universal contract across pipelines, especially with filters, parallel stages, or optimizers. `limit` guarantees **maximum result size** at its position, not exact callback invocation counts across every execution.

### 16.3. "`filter` stops automatically when the predicate is false"

False. `filter` only skips the current element; it does not signal the source to stop. `takeWhile` has prefix semantics since Java 9+, differing from `filter`, and stops at the first non-matching element on an ordered stream.

### 16.4. "`skip` turns an infinite source finite"

False. `skip(n)` only drops the first n elements. What remains can still be infinite.

### 16.5. "`sorted().limit(10)` is always safe on an infinite source"

False. Upstream `sorted` needs all input before yielding results; an infinite source prevents sorting from ever completing.

### 16.6. "`findFirst` closes the file once data is found"

False. `findFirst` is a short-circuiting terminal, **not** a `close()` call on a file-backed stream. Use TWR.

### 16.7. "All Java Streams must be closed like files"

Incorrect. Streams from collections/pure generators normally hold no external resources. Close streams that need closing and streams with close handlers for lifecycle correctness, without inventing artificial close rituals on every `List` stream.

### 16.8. "`BufferedReader.lines()` is closed identically to `Files.lines()`"

Do not infer that. For a reader you opened, put the **reader** in TWR; `Files.lines()` is specifically documented so closing the stream closes the file opened for that stream.

### 16.9. "`onClose` runs after every terminal"

No. It runs when `close` is invoked. Verify with `AtomicBoolean` as in Section 11's example.

### 16.10. "When a timeout finishes, the I/O task has also been canceled"

Not guaranteed. A Future timeout may only stop the caller from waiting. You need cooperative cancellation and explicit source/I/O shutdown.

### 16.11. "Parallel makes `limit` always faster"

No. With encounter order, parallel limit can require synchronization and buffering. Get semantics right first, then benchmark.

### 16.12. "Using `Files.walk` removes security concerns"

False. You must manage maxDepth, symlinks, path permissions, TOCTOU, and resources. Streams do not sandbox or guard file access automatically.

### 16.13. "No exceptions can happen once a file is opened"

Read errors can surface **mid-traversal** as `UncheckedIOException`, not just when `Files.lines` opens the file. Resource-closing scope and exception handling must cover the terminal operation.

### 16.14. "An infinite source can always be bounded by `count`"

False. `count` is a counting reduction, not an element-count limit when a source has no finite size; never call it directly on an infinite source.

## 17. Production Checklist

- [ ] Determined whether source is finite, conceptually infinite, or an unknown-length external feed.
- [ ] Set an explicit output bound (max records), validating `limit` receives a non-negative number.
- [ ] Set input/attempt and time budgets when a `filter` might rarely match.
- [ ] Avoided blocking stateful stages on unbounded streams.
- [ ] Picked `findFirst`, `findAny`, `anyMatch` per real semantics and termination conditions.
- [ ] Wrapped `Files.lines`, `Files.list`, `Files.walk`/`find` in TWR.
- [ ] For readers/DB/network, identified exact owner and close/cancel contract.
- [ ] Avoided returning closed lazy streams out of scope; documented caller ownership when returning open streams.
- [ ] Understood that terminal completion **does not** call `close`; close handlers run only on close.
- [ ] Checked open/read/close errors; avoided swallowing errors or leaking sensitive file paths in public logs.
- [ ] Added separate timeout/cancellation/backpressure for I/O or continuous feeds, not just `limit`.
- [ ] Avoided mutable shared Suppliers as sequence sources in parallel.
- [ ] Respected encounter order or explicitly dropped it when semantics permit.
- [ ] Evaluated buffering costs of `sorted`/`distinct` and memory usage before collecting.
- [ ] Used version-appropriate APIs: bounded iterate and `takeWhile` are Java 9+; Java 8 APIs remain supported.
- [ ] Wrote regression tests for leaks, prematurely closed sources, non-terminating sources, and mid-traversal I/O errors.
- [ ] Selected maintained JDKs/tooling per project policy; avoided obsolete resource-closing idioms.

## 18. Exercises with Guided Answers

**Exercise 1 — Simple limit.** What does `Stream.generate(() -> "x").limit(4).collect(toList())` produce? **Answer:** `[x, x, x, x]`. Explain why an infinite collection does not need to be pre-allocated.

**Exercise 2 — Input budget vs. output limit.** On `Stream.iterate(1,n->n+1)`, try `filter(n->n%100==0).limit(2)`. Answer is `[100,200]`; getting 2 outputs requires inspecting at least up to 200 sequentially. Adding `limit(150)` before the filter yields only `[100]`.

**Exercise 3 — Non-terminating filter.** Why shouldn't `Stream.generate(()->1).filter(n->n==2).limit(1).collect(toList())` be run? Because the source forever produces 1 and the filter lets nothing through.

**Exercise 4 — Rare distinct.** Why doesn't `Stream.generate(()->"A").distinct().limit(2)` terminate? Because only one distinct value exists, so a second never arrives.

**Exercise 5 — Sort.** Change `Stream.iterate(1,n->n+1).sorted().limit(5)` to `limit(5).sorted()`. Explain why the latter can complete.

**Exercise 6 — Finite predicate.** `Stream.iterate(0,n->n<5,n->n+1)` (Java 9+) produces `[0,1,2,3,4]`; explain that seed is tested before emission and 5 is excluded.

**Exercise 7 — Short-circuiting terminal.** `Stream.iterate(0,n->n+1).anyMatch(n->n==3)` is true. Replace the predicate with a condition never satisfied on a constant source of all 1s to see the non-termination hazard.

**Exercise 8 — Files.lines.** Write `try (Stream<String> lines = Files.lines(path))` with `filter`/`findFirst`. Return `Optional<String>` from the method after closing the stream; never return `lines` out of scope.

**Exercise 9 — Close handler.** Create `AtomicBoolean closed`, attach `onClose` to a stream, run `count`, and check `closed` inside and after the TWR block. Answer: terminal does not implicitly invoke the handler; after TWR, `closed==true`.

**Exercise 10 — Files.walk.** Create a temp directory with a few files, call `Files.walk(root,2)` in TWR, and count regular files. Verify no directory handle leaks and clean up the temp tree properly.

**Exercise 11 — I/O errors.** Design a test where the source fails mid-traversal, verifying `UncheckedIOException` and resource closure. Never claim `Files.lines` reads the whole file upon opening.

**Exercise 12 — Server API.** An endpoint needs at most 50 results, yet the source may contain millions of non-matching items. Design an output limit, input attempt cap, deadline, and meaningful error response. Why is merely putting `limit(50)` after `filter` insufficient?

**Exercise 13 — Parallel.** Compare `IntStream.range(0,1000).parallel().limit(3)` with `Stream.generate(counter::incrementAndGet).parallel().limit(3)`. Answer: range has ordering/interval semantics; generate is unordered and a shared counter does not define "the first three values."

**Exercise 14 — DB cursor.** If a repository returns a stream from a query inside an open transaction, determine who closes the stream, when the transaction ends, and test short-circuiting. Never return the stream outside a closed transaction scope.

**Exercise 15 — Stream vs. reactive.** An endless feed has a producer faster than the consumer. Explain why Stream API `limit` provides no backpressure or cancel propagation. Suggest suitable APIs supported by the ecosystem.

**Exercise 16 — Comprehensive review.** Given `Files.lines(path).filter(expensivePredicate).limit(100).collect(toList())`, write a checklist covering file handles, input bounds, CPU, timeouts, PII logging, exception handling, and tests. Demonstrate that `limit(100)` bounds only output, not time or lines actually read.

**Success criteria:** You can explain why **bounding output ≠ bounding input/time/memory**, distinguish short-circuiting from guaranteed termination, place `limit` on the right side of stateful stages, use `try-with-resources` for I/O sources, and verify `onClose` runs only on close. You can run `BoundedSourcesDemo.java` with **10 lines of stdout**; if temp-file permissions are restricted, adjust the test environment rather than skipping resource-lifecycle checks.

## 19. Official Documentation Still Applicable

- **Java SE 25 Stream API:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html
- **Java SE 25 BaseStream.close / onClose / AutoCloseable:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/BaseStream.html
- **Java SE 25 java.util.stream package summary:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html
- **Java SE 25 Files.lines / Files.walk / Files.list / Files.find:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html
- **Java SE 25 java.nio.file.Path:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Path.html
- **Java SE 25 AutoCloseable / try-with-resources:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/AutoCloseable.html
- **Java SE 25 UncheckedIOException:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/UncheckedIOException.html
- **Dev.java — Stream API:** https://dev.java/learn/api/streams/

**Remember:** Streams are consumed lazily, which **does not guarantee finiteness**; `limit` is neither a timeout nor backpressure. `Files.lines`/`Files.walk` carry resource lifecycles distinct from `List.stream()`; terminal completion does not mean the source has closed. Reliable programming means **bounding inputs/outputs/resources and closing at the proper owner**, testing results, termination, cancellation, and resource cleanup on a maintained JDK.
